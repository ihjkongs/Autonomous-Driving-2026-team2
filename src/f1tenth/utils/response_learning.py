"""Experimental real-response learning tools. No vehicle configuration writes.

The effective-motion surrogate is not a measured digital twin. Map/pose are
available only to the simulated teacher and rollout scoring, never the learner.
"""
from collections import deque
from copy import deepcopy
import json
from pathlib import Path
import types

import numpy as np
from numba import njit
from scipy.optimize import least_squares


@njit(cache=True)
def route_boxes(line, block=16):
    """Exact segment bounding boxes, grouped for cheap nearest-route queries."""
    boxes=np.empty(((len(line)-2)//block+1,4))
    for group in range(len(boxes)):
        first=group*block;last=min(len(line),first+block+1)
        boxes[group]=np.array([np.min(line[first:last,0]),np.max(line[first:last,0]),
                               np.min(line[first:last,1]),np.max(line[first:last,1])])
    return boxes


@njit(cache=True)
def nearest_route(x,y,line,boxes,block=16):
    """Exact projection with bounding-box pruning, including original tie order."""
    lower=np.empty(len(boxes))
    for group in range(len(boxes)):
        dx=max(0.,boxes[group,0]-x,x-boxes[group,1])
        dy=max(0.,boxes[group,2]-y,y-boxes[group,3])
        lower[group]=dx*dx+dy*dy
    near_d=1e30;nearest=0;fraction=0.
    for group in np.argsort(lower):
        if lower[group]>near_d+1e-12:
            break
        for j in range(group*block,min(len(line)-1,(group+1)*block)):
            dx,dy=line[j+1,0]-line[j,0],line[j+1,1]-line[j,1]
            f=min(1.,max(0.,((x-line[j,0])*dx+(y-line[j,1])*dy)/(dx*dx+dy*dy+1e-12)))
            d=(x-line[j,0]-f*dx)**2+(y-line[j,1]-f*dy)**2
            if d<near_d or (d==near_d and j<nearest):
                nearest,near_d,fraction=j,d,f
    return nearest,near_d,fraction


@njit(cache=True)
def predictive_teacher(state, p, last, history, desired, speed, line, arc, distance_map, origin, resolution,
                       command_acceleration=2., command_deceleration=3., steering_slew=3.5):
    """Small discrete shooting controller, teacher only, including footprint.

    First 0.2s is the candidate command; a route feedback tail scores its future.
    All simulation state and map arguments are excluded from the learner input.
    """
    best_cost = 1e30
    best_s, best_v = desired, speed
    length = arc[-1]
    boxes=route_boxes(line)
    for scale in (1., .8, .6):
        for ci in range(35):
            candidate = (-.48+.06*ci if ci<17 else
                         desired+(ci-21)*.015 if ci<26 else last[0]+(ci-30)*.015)
            candidate=min(.48,max(-.48,candidate))
            x, y, delta, v, yaw = state[:5]
            command_s, command_v = last[0], last[1]
            commands=np.zeros((56,2));commands[:16]=history
            cost = .5*(candidate-desired)**2+3.*(candidate-last[0])**2+2.*(1-scale)**2
            old_s = 0.
            start_s = 0.
            for k in range(40):
                dt = .025
                nearest,near_d,fraction=nearest_route(x,y,line,boxes)
                s = arc[nearest]+fraction*(arc[nearest+1]-arc[nearest])
                if k==0: start_s=s
                travel = (s-start_s+length/2)%length-length/2
                heading = np.arctan2(line[nearest+1, 1]-line[nearest, 1], line[nearest+1, 0]-line[nearest, 0])
                angle = (yaw-heading+np.pi)%(2*np.pi)-np.pi
                cost += 2.*near_d+.1*angle**2-.4*(travel-old_s)
                old_s=travel
                target_s = candidate
                if k>=8:
                    aim_s=(s+.8+.05*v)%length
                    ax=np.interp(aim_s, arc, line[:, 0])-x
                    ay=np.interp(aim_s, arc, line[:, 1])-y
                    curvature=2*(-np.sin(yaw)*ax+np.cos(yaw)*ay)/(ax*ax+ay*ay+1e-6)
                    target_s=min(.48,max(-.48,(np.arctan(.35*curvature)-p[1])/p[0]))
                command_s += min(steering_slew*dt,max(-steering_slew*dt,target_s-command_s))
                command_v += min(command_acceleration*dt,max(-command_deceleration*dt,speed*scale-command_v))
                commands[16+k,0]=command_s;commands[16+k,1]=command_v
                si=max(0.,16+k-p[3]/dt);vi=max(0.,16+k-p[8]/dt)
                sa=int(si);sb=min(16+k,sa+1);va=int(vi);vb=min(16+k,va+1)
                delayed_s=commands[sa,0]*(1-si+sa)+commands[sb,0]*(si-sa)
                delayed_v=commands[va,1]*(1-vi+va)+commands[vb,1]*(vi-va)
                delta += min(p[4],max(-p[4],(p[0]*delayed_s+p[1]-delta)/p[2]))*dt
                v=max(0.,v+min(p[9],max(-p[10],(max(0.,p[5]*delayed_v+p[6])-v)/p[7]))*dt)
                omega=v*np.tan(delta)/.35
                beta=p[11]*delta+p[12]
                x+=v*np.cos(yaw+beta+omega*dt/2)*dt
                y+=v*np.sin(yaw+beta+omega*dt/2)*dt
                yaw+=omega*dt
                for longitudinal in (-.285, 0., .285):
                    for lateral in (-.145, 0., .145):
                        px=x+longitudinal*np.cos(yaw)-lateral*np.sin(yaw)
                        py=y+longitudinal*np.sin(yaw)+lateral*np.cos(yaw)
                        ix=int((px-origin[0])/resolution); iy=int((py-origin[1])/resolution)
                        clearance=0.
                        if 0<=iy<distance_map.shape[0] and 0<=ix<distance_map.shape[1]:
                            clearance=distance_map[iy,ix]
                        cost+=300.*max(0.,.10-clearance)**2
                        if clearance<.075: cost+=500.
                if cost>best_cost+1000.: break
            if cost<best_cost:
                best_cost,best_s,best_v=cost,candidate,speed*scale
    return best_s,best_v


@njit(cache=True)
def response_trace(p, t, command):
    out = np.zeros((len(t), 2))
    steering, velocity = 0., 0.
    for i in range(1, len(t)):
        dt = t[i]-t[i-1]
        desired = p[0]*np.interp(t[i]-p[3], t, command[:, 0])+p[1]
        steering += min(p[4], max(-p[4], (desired-steering)/p[2]))*dt
        speed = max(0., p[5]*np.interp(t[i]-p[8], t, command[:, 1])+p[6])
        velocity += min(p[9], max(-p[10], (speed-velocity)/p[7]))*dt
        out[i, 0] = velocity
        out[i, 1] = velocity*np.tan(steering)/.35
    return out


def load_record(directory):
    directory = Path(directory)
    z = dict(np.load(directory/'extracted.npz'))
    m = np.load(directory/'lidar_motion.npy')
    pred = z['_agent_prediction']
    lo, hi = pred[0, 0], pred[-1, 0]
    if np.max(np.diff(pred[:, 0])) > .25:
        raise ValueError('Identification expects one active prediction interval')
    t = np.arange(0., hi-lo, .01)
    drive = z['_drive']
    command = np.column_stack([np.interp(t+lo, drive[:, 0], drive[:, i]) for i in (1, 2)])
    good = ((m[:, 0] > lo+1.) & (m[:, 0] < hi-.2) & (m[:, 5] < .04)
            & (m[:, 7] < 40) & (m[:, 8] > .5) & (m[:, 8] < 9.))
    mt = m[good, 0]-lo
    measured_v = np.interp(mt+lo, z['core'][:, 0], z['core'][:, 8]/3350.)
    return dict(t=t, command=command, mt=mt, v=measured_v, w=m[good, 9], motion=m[good],
                info=json.loads((directory/'extraction.json').read_text()))


def identify(train_directory, validation_directory, output):
    train, validation = load_record(train_directory), load_record(validation_directory)
    x0 = [.95, -.015, .06, .07, 3., 1., 0., .15, .04, 3., 3.]
    low = [.65, -.05, .02, 0., 1.5, .85, -.1, .04, 0., 1.5, 1.5]
    high = [1.3, .05, .2, .2, 6., 1.15, .1, .5, .2, 5., 5.]

    def residual(p, d):
        y = response_trace(p, d['t'], d['command'])
        v = np.interp(d['mt'], d['t'], y[:, 0])
        w = np.interp(d['mt'], d['t'], y[:, 1])
        return np.r_[(v-d['v'])/.15, (w-d['w'])/.3]

    fit = least_squares(lambda p: residual(p, train), x0, bounds=(low, high),
                        loss='soft_l1', max_nfev=100, diff_step=1e-3)
    metrics = {}
    for key, d in [('identification', train), ('heldout', validation)]:
        e = residual(fit.x, d)
        n = len(d['mt'])
        metrics[key] = dict(samples=n, speed_rmse_mps=float(np.sqrt(np.mean((e[:n]*.15)**2))),
                            yaw_rate_rmse_radps=float(np.sqrt(np.mean((e[n:]*.3)**2))))
    names = ['steering_gain', 'steering_bias', 'steering_tau', 'steering_delay',
             'steering_rate', 'speed_gain', 'speed_bias', 'speed_tau', 'speed_delay',
             'acceleration', 'deceleration']
    m = train['motion']
    dx = m[:, 2]+.13*(1-np.cos(m[:, 4]))
    dy = m[:, 3]-.13*np.sin(m[:, 4])
    beta = np.arctan2(dy, dx)-m[:, 4]/2
    valid = (m[:, 8]>1.) & (abs(beta)<.5)
    lateral_fit = least_squares(lambda q: q[0]*m[valid, 10]+q[1]-beta[valid],
                                [.3, 0.], loss='soft_l1', f_scale=.025)
    parameters = np.r_[fit.x, lateral_fit.x]
    result = dict(schema='effective-response-learning-v1', parameters=parameters.tolist(),
        parameter_names=names+['effective_slip_gain', 'effective_slip_bias'],
        fit_success=bool(fit.success), metrics=metrics,
        training_source=train['info']['bag'], heldout_source=validation['info']['bag'],
        training_database_sha256=train['info']['database_sha256'],
        heldout_database_sha256=validation['info']['database_sha256'],
        bounds=dict(zip(names, zip(low, high))),
        near_bounds=[name for name, x, a, b in zip(names, fit.x, low, high)
                     if min(x-a, b-x)/(b-a)<.03],
        physical_ground_truth=False,
        limitations=['ERPM/3350 speed proxy and local undeskewed LiDAR yaw; no wheel-angle or ground-speed sensor.',
                     'Acceleration/rate parameters may be unidentifiable; randomization is a hypothesis.',
                     'Heldout cap6 record is excluded from parameter fitting and policy action labels.'])
    Path(output).write_text(json.dumps(result, indent=2)+'\n')
    return result


class EffectiveResponse:
    def __init__(self, parameters, dt):
        self.p = np.array(parameters, dtype=float)
        self.dt = float(dt)
        self.time = 0.
        self.history_t = deque([-.5, 0.], maxlen=100)
        self.history_s = deque([0., 0.], maxlen=100)
        self.history_v = deque([0., 0.], maxlen=100)

    def update(self, steering, speed, state):
        self.time += self.dt
        self.history_t.append(self.time)
        self.history_s.append(float(steering)); self.history_v.append(float(speed))
        p = self.p
        target = p[0]*np.interp(self.time-p[3], self.history_t, self.history_s)+p[1]
        delta = state[2]+np.clip((target-state[2])/p[2], -p[4], p[4])*self.dt
        target_v = max(0., p[5]*np.interp(self.time-p[8], self.history_t, self.history_v)+p[6])
        velocity = max(0., state[3]+np.clip((target_v-state[3])/p[7], -p[10], p[9])*self.dt)
        return float(np.clip(delta, -.6, .6)), float(velocity)


def randomized_parameters(base, seed, strength=1.):
    rng = np.random.RandomState(seed)
    p = np.array(base, dtype=float).copy()
    p[[0, 2, 4, 5, 7, 9, 10]] *= rng.uniform(1-.12*strength, 1+.12*strength, 7)
    # Do not silently treat arbitrary 12% steering loss as observed uncertainty.
    # Tight corners can be infeasible at the fixed +/-0.48 actuator limit.
    # This explicit +/-4% gain hypothesis is stress-tested at +/-5% finally.
    p[0] = base[0]*rng.uniform(1-.04*strength, 1+.04*strength)
    p[1] += rng.uniform(-.007, .007)*strength
    p[3] = np.clip(p[3]+rng.uniform(-.02, .02)*strength, 0., .2)
    p[8] = np.clip(p[8]+rng.uniform(-.02, .02)*strength, 0., .2)
    return p


def install_response(car, parameters):
    response = EffectiveResponse(parameters, car.time_step)

    def update_pose(self, steering, speed):
        dt = self.time_step
        delta, velocity = response.update(steering, speed, self.state)
        omega = velocity*np.tan(delta)/.35
        # Effective local translation angle, fitted from scans, not tire sensing.
        beta = response.p[11]*delta+response.p[12] if len(response.p)>11 else 0.
        heading = self.state[4]+beta+omega*dt/2
        self.state[0] += velocity*np.cos(heading)*dt
        self.state[1] += velocity*np.sin(heading)*dt
        self.state[2:] = [delta, velocity, (self.state[4]+omega*dt) % (2*np.pi), omega, beta]
        self.lidar_pos = self.state[:2]+self.lidar_pos_offset*np.array([np.cos(self.state[4]), np.sin(self.state[4])])
        return self.scan_simulator.scan(np.r_[self.lidar_pos, self.state[4]], self.scan_rng)

    car.update_pose = types.MethodType(update_pose, car)
    return response


class ResponseTeacher:
    """State-aware predictive teacher; final actuator-command labels.

    The learner does not receive this teacher, its pose, route or parameters.
    """
    def __init__(self, track, parameters, config, lookahead=1.):
        from utils.rule_based import PurePursuitPlanner
        self.planner = PurePursuitPlanner(track, .35, 'centerline')
        self.p = np.array(parameters)
        self.work = deepcopy(config.expert_parameters)
        options = lookahead if isinstance(lookahead, dict) else {'tlad': lookahead}
        self.max_speed = float(config.max_speed)
        distance = options.get('tlad', 1.)
        self.work.update(tlad=distance, max_lookahead=distance+.4,
                         lookahead_time=.05, reaction_time=.2)
        self.horizon_scale = options.get('horizon_scale', 1.)
        self.steering_slew = options.get('steering_slew', 2.)
        self.prediction_steering_slew = options.get('steering_slew', 3.5)
        self.command_acceleration = float(options.get('command_acceleration', 2.))
        self.command_deceleration = float(options.get('command_deceleration', 3.))
        if any(not np.isfinite(v) or v <= 0 for v in
               (self.steering_slew, self.command_acceleration, self.command_deceleration)):
            raise ValueError('Teacher command rates must be positive and finite')
        self.rear_offset = options.get('rear_offset', .35*self.p[11] if len(self.p)>11 else 0.)
        self.mpc = options.get('mpc', False)
        self.work.update({k: v for k, v in options.items() if k not in ('horizon_scale', 'steering_slew', 'rear_offset', 'mpc')})
        if self.mpc:
            from scipy.ndimage import distance_transform_edt
            if self.work.get('raceline_directory'):
                from utils.expert_config import ROOT
                from utils.racing_line import load_racing_waypoints
                directory = Path(self.work['raceline_directory'])
                if not directory.is_absolute():
                    directory = ROOT/directory
                self.line = load_racing_waypoints(directory/(track.name+'.npz'))[:, :2].astype(float)
            else:
                self.line = np.vstack([np.c_[track.centerline.xs, track.centerline.ys],
                                       [track.centerline.xs[0], track.centerline.ys[0]]]).astype(float)
            self.arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(self.line, axis=0),axis=1))]
            self.distance_map = distance_transform_edt(track.occupancy_map>0)*track.spec.resolution
            self.map_origin=np.array(track.spec.origin);self.resolution=track.spec.resolution
        self.dt = config.timestep
        self.speed = 0.
        self.steer = 0.
        self.command_history=deque([np.zeros(2)]*16,maxlen=16)

    def command(self, raw, state):
        self.command_history.append(np.array([self.steer,self.speed]))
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
            steering,target=predictive_teacher(state,self.p,np.array([self.steer,self.speed]),
                np.array(self.command_history),
                steering,target,self.line,self.arc,self.distance_map,self.map_origin,self.resolution,
                self.command_acceleration,self.command_deceleration,self.prediction_steering_slew)
        # These become training labels, not deployment postprocessing.
        self.steer += np.clip(steering-self.steer, -self.steering_slew*self.dt, self.steering_slew*self.dt)
        self.speed += np.clip(target-self.speed, -self.command_deceleration*self.dt,
                             self.command_acceleration*self.dt)
        return np.array([self.steer, self.speed], dtype=np.float32)
