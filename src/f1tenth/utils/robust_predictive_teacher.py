"""Privileged shooting teacher with lateral-route choices and curvature feedback.

Training/benchmark controller only: uses the map, exact simulator state and
response hypothesis. It is never mislabeled as a LiDAR-only deployable policy.
"""
import numpy as np
from numba import njit

from utils.response_learning import ResponseTeacher,nearest_route,route_boxes
from utils.racing_line import geometry


@njit(cache=True)
def predictive_offsets(state,p,last,history,desired,speed,line,arc,kappa,boxes,
                       distance_map,origin,resolution,offset_width,horizon):
    best_cost=1e30;best_s=desired;best_v=speed
    length=arc[-1];dt=.025
    for side in (-1.,0.,1.):
        offset=side*offset_width
        for scale in (1.,.85,.65,.4):
            for ci in range(35):
                candidate=(-.48+.06*ci if ci<17 else
                    desired+(ci-21)*.015 if ci<26 else last[0]+(ci-30)*.015)
                candidate=min(.48,max(-.48,candidate))
                x,y,delta,v,yaw=state[:5]
                cs,cv=last
                commands=np.zeros((96,2));commands[:16]=history
                cost=.5*(candidate-desired)**2+2.*(candidate-last[0])**2+1.5*(1.-scale)**2+.5*offset*offset
                first_s=0.;old_travel=0.
                for k in range(horizon):
                    nearest,near_d,fraction=nearest_route(x,y,line,boxes)
                    s=arc[nearest]+fraction*(arc[nearest+1]-arc[nearest])
                    if k==0:first_s=s
                    travel=(s-first_s+length/2)%length-length/2
                    dx=line[nearest+1,0]-line[nearest,0];dy=line[nearest+1,1]-line[nearest,1]
                    heading=np.arctan2(dy,dx)
                    refx=line[nearest,0]+fraction*dx;refy=line[nearest,1]+fraction*dy
                    cross=-np.sin(heading)*(x-refx)+np.cos(heading)*(y-refy)
                    angle=(yaw+p[11]*delta+p[12]-heading+np.pi)%(2*np.pi)-np.pi
                    cost+=2.*(cross-offset)**2+.15*angle**2-.5*(travel-old_travel)
                    old_travel=travel
                    target_s=candidate
                    if k>=6:
                        preview=(s+.04*v)%length
                        curvature=np.interp(preview,arc,kappa)
                        # Feedback is about the route's curvature, rather than
                        # a fixed pure-pursuit tail that may cut tight corners.
                        desired_k=curvature/(max(.5,1.-offset*curvature))-1.6*angle-2.*(cross-offset)
                        target_s=min(.48,max(-.48,(np.arctan(.35*desired_k)-p[1])/p[0]))
                    cs+=min(3.5*dt,max(-3.5*dt,target_s-cs))
                    cv+=min(3.*dt,max(-4.*dt,speed*scale-cv))
                    commands[16+k]=[cs,cv]
                    si=max(0.,16+k-p[3]/dt);vi=max(0.,16+k-p[8]/dt)
                    sa=int(si);sb=min(16+k,sa+1);va=int(vi);vb=min(16+k,va+1)
                    delayed_s=commands[sa,0]*(1.-si+sa)+commands[sb,0]*(si-sa)
                    delayed_v=commands[va,1]*(1.-vi+va)+commands[vb,1]*(vi-va)
                    delta+=min(p[4],max(-p[4],(p[0]*delayed_s+p[1]-delta)/p[2]))*dt
                    v=max(0.,v+min(p[9],max(-p[10],(max(0.,p[5]*delayed_v+p[6])-v)/p[7]))*dt)
                    omega=v*np.tan(delta)/.35;beta=p[11]*delta+p[12]
                    x+=v*np.cos(yaw+beta+omega*dt/2)*dt;y+=v*np.sin(yaw+beta+omega*dt/2)*dt;yaw+=omega*dt
                    for longitudinal in (-.285,0.,.285):
                        for lateral in (-.145,0.,.145):
                            px=x+longitudinal*np.cos(yaw)-lateral*np.sin(yaw)
                            py=y+longitudinal*np.sin(yaw)+lateral*np.cos(yaw)
                            ix=int((px-origin[0])/resolution);iy=int((py-origin[1])/resolution)
                            clearance=0.
                            if 0<=iy<distance_map.shape[0] and 0<=ix<distance_map.shape[1]:clearance=distance_map[iy,ix]
                            cost+=400.*max(0.,.12-clearance)**2
                            if clearance<.065:cost+=600.
                    if cost>best_cost+1500.:break
                if cost<best_cost:best_cost,best_s,best_v=cost,candidate,speed*scale
    return best_s,best_v


class RobustPredictiveTeacher(ResponseTeacher):
    def __init__(self,track,parameters,config,options):
        super().__init__(track,parameters,config,options)
        _,k=geometry(self.line[:-1]);self.kappa=np.r_[k,k[0]]
        self.boxes=route_boxes(self.line)
        self.offset_width=float(options.get('offset_width',.15))
        self.prediction_steps=int(options.get('prediction_steps',60))
        if not 16<=self.prediction_steps<=80:raise ValueError('Invalid shooting horizon')
        extra_margin=float(options.get('planning_extra_margin',0.))
        if not np.isfinite(extra_margin) or not 0.<=extra_margin<=.1:raise ValueError('Invalid planning margin')
        if extra_margin>0.:self.distance_map=np.maximum(self.distance_map-extra_margin,0.)

    def command(self,raw,state):
        self.command_history.append(np.array([self.steer,self.speed]))
        future={k:(np.array(v,copy=True) if isinstance(v,(list,np.ndarray)) else v) for k,v in raw.items()}
        horizon=(self.p[3]+.5*self.p[2])*self.horizon_scale
        heading=state[4]+state[6]+state[5]*horizon/2
        future['poses_x'][0]=state[0]+state[3]*np.cos(heading)*horizon
        future['poses_y'][0]=state[1]+state[3]*np.sin(heading)*horizon
        future['poses_theta'][0]=state[4]+state[5]*horizon
        future['poses_x'][0]-=self.rear_offset*np.cos(future['poses_theta'][0])
        future['poses_y'][0]-=self.rear_offset*np.sin(future['poses_theta'][0])
        speed,desired=self.planner.plan(future,self.work)
        desired=np.clip((desired-self.p[1])/self.p[0],-.48,.48)
        speed=np.clip((speed-self.p[6])/self.p[5],0.,8.)
        steering,target=predictive_offsets(state,self.p,np.array([self.steer,self.speed]),np.array(self.command_history),
            desired,speed,self.line,self.arc,self.kappa,self.boxes,self.distance_map,
            self.map_origin,self.resolution,self.offset_width,self.prediction_steps)
        self.target=np.array([steering,target],np.float32)
        self.steer+=np.clip(steering-self.steer,-3.5*self.dt,3.5*self.dt)
        self.speed+=np.clip(target-self.speed,-4.*self.dt,3.*self.dt)
        return np.array([self.steer,self.speed],np.float32)
