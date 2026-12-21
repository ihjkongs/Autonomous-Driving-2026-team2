"""Historical teacher that produced Model9's accepted base BC labels.

Keep its0.8s/50ms shooting forecast and previous-command delay approximation.
Only the configurable physical speed ceiling is extended for the8m/s variant.
The current improved teacher remains available for recovery data.
"""
import numpy as np
from numba import njit
from utils.response_learning import ResponseTeacher

ARCHIVED_SOURCE_SHA256 = 'b347b95ffed0481d83154b129ba0d3564f40f1cb995388275f4c7ecc96f73353'


@njit(cache=True)
def historical_predictive_teacher(state, p, last, desired, speed, line, arc, distance_map, origin, resolution):
    """Small discrete shooting controller, teacher only, including footprint.

    First 0.2s is the candidate command; a route feedback tail scores its future.
    All simulation state and map arguments are excluded from the learner input.
    """
    best_cost = 1e30
    best_s, best_v = desired, speed
    length = arc[-1]
    for scale in (1., .8, .6):
        for ci in range(35):
            candidate = (-.48+.06*ci if ci<17 else
                         desired+(ci-21)*.015 if ci<26 else last[0]+(ci-30)*.015)
            candidate=min(.48,max(-.48,candidate))
            x, y, delta, v, yaw = state[:5]
            command_s, command_v = last[0], last[1]
            cost = .5*(candidate-desired)**2+3.*(candidate-last[0])**2+2.*(1-scale)**2
            old_s = 0.
            start_s = 0.
            for k in range(16):
                dt = .05
                nearest = 0; near_d = 1e30; fraction = 0.
                for j in range(len(line)-1):
                    dx, dy = line[j+1, 0]-line[j, 0], line[j+1, 1]-line[j, 1]
                    f = min(1., max(0., ((x-line[j, 0])*dx+(y-line[j, 1])*dy)/(dx*dx+dy*dy+1e-12)))
                    d = (x-line[j, 0]-f*dx)**2+(y-line[j, 1]-f*dy)**2
                    if d<near_d: nearest, near_d, fraction = j, d, f
                s = arc[nearest]+fraction*(arc[nearest+1]-arc[nearest])
                if k==0: start_s=s
                travel = (s-start_s+length/2)%length-length/2
                heading = np.arctan2(line[nearest+1, 1]-line[nearest, 1], line[nearest+1, 0]-line[nearest, 0])
                angle = (yaw-heading+np.pi)%(2*np.pi)-np.pi
                cost += 2.*near_d+.1*angle**2-.4*(travel-old_s)
                old_s=travel
                target_s = candidate
                if k>=4:
                    aim_s=(s+.8+.05*v)%length
                    ax=np.interp(aim_s, arc, line[:, 0])-x
                    ay=np.interp(aim_s, arc, line[:, 1])-y
                    curvature=2*(-np.sin(yaw)*ax+np.cos(yaw)*ay)/(ax*ax+ay*ay+1e-6)
                    target_s=min(.48,max(-.48,(np.arctan(.35*curvature)-p[1])/p[0]))
                command_s += min(3.5*dt,max(-3.5*dt,target_s-command_s))
                command_v += min(2.*dt,max(-3.*dt,speed*scale-command_v))
                delayed_s=last[0] if k*dt<p[3] else command_s
                delayed_v=last[1] if k*dt<p[8] else command_v
                delta += min(p[4],max(-p[4],(p[0]*delayed_s+p[1]-delta)/p[2]))*dt
                v=max(0.,v+min(p[9],max(-p[10],(max(0.,p[5]*delayed_v+p[6])-v)/p[7]))*dt)
                omega=v*np.tan(delta)/.35
                beta=p[11]*delta+p[12]
                x+=v*np.cos(yaw+beta+omega*dt/2)*dt
                y+=v*np.sin(yaw+beta+omega*dt/2)*dt
                yaw+=omega*dt
                for longitudinal in (-.285, 0., .285):
                    for lateral in (-.145, .145):
                        px=x+longitudinal*np.cos(yaw)-lateral*np.sin(yaw)
                        py=y+longitudinal*np.sin(yaw)+lateral*np.cos(yaw)
                        ix=int((px-origin[0])/resolution); iy=int((py-origin[1])/resolution)
                        clearance=0.
                        if 0<=iy<distance_map.shape[0] and 0<=ix<distance_map.shape[1]:
                            clearance=distance_map[iy,ix]
                        cost+=300.*max(0.,.10-clearance)**2
                        if clearance<.025: cost+=500.
                if cost>best_cost+1000.: break
            if cost<best_cost:
                best_cost,best_s,best_v=cost,candidate,speed*scale
    return best_s,best_v


class Model9BaseTeacher(ResponseTeacher):
    def command(self, raw, state):
        future = {k: (np.array(v, copy=True) if isinstance(v, (list, np.ndarray)) else v)
                  for k, v in raw.items()}
        horizon = (self.p[3]+.5*self.p[2])*self.horizon_scale
        heading = state[4]+state[6]+state[5]*horizon/2
        future['poses_x'][0] = state[0]+state[3]*np.cos(heading)*horizon
        future['poses_y'][0] = state[1]+state[3]*np.sin(heading)*horizon
        future['poses_theta'][0] = state[4]+state[5]*horizon
        # Pure pursuit tracks a virtual rear axle, whereas scan registration
        # describes base_link translation with a fitted lateral-motion angle.
        future['poses_x'][0] -= self.rear_offset*np.cos(future['poses_theta'][0])
        future['poses_y'][0] -= self.rear_offset*np.sin(future['poses_theta'][0])
        speed, desired = self.planner.plan(future, self.work)
        steering = np.clip((desired-self.p[1])/self.p[0], -.48, .48)
        target = np.clip((speed-self.p[6])/self.p[5], 0., self.max_speed)
        if self.mpc:
            steering,target=historical_predictive_teacher(state,self.p,np.array([self.steer,self.speed]),
                steering,target,self.line,self.arc,self.distance_map,self.map_origin,self.resolution)
        # These become training labels, not deployment postprocessing.
        self.steer += np.clip(steering-self.steer, -self.steering_slew*self.dt, self.steering_slew*self.dt)
        self.speed += np.clip(target-self.speed, -3.*self.dt, 2.*self.dt)
        return np.array([self.steer, self.speed], dtype=np.float32)

