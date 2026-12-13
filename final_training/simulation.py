"""Closed-loop 40Hz PF-family simulations, privileged teacher, unprivileged LiDAR student.

The learned policy gets four 1080-ray scans only. Map, route phase, plant parameters
and opponent state are used ONLY by the simulator/teacher/scorer, never the student.
"""
import os
import math
import time
import traceback
from collections import deque
from pathlib import Path

from common import ROOT, SRC, UPSTREAM, MAPS, patch_track_lookup
import numpy as np
import torch
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
import cv2
import yaml

torch.set_num_threads(1)
os.chdir(str(SRC))
patch_track_lookup()
import hj_tacar
from hj_collect_cnn_recovery_data import config_for
from utils.env import F1Wrapper
from utils.experiment import apply_experiment
from utils.racing_clearance import RasterBodyClearance
from f1tenth_gym.envs.longitudinal import LongitudinalResponse

DT=.025
ENV=UPSTREAM/'.local/hj/worktrees/ppo/src/f1tenth/configs/hj_ppo_environment.yaml'
PLANTS={
 'PF':dict(k=1.30,b=-.025,Ku=.09,tau=.04,delay=0,s=1.07,acc=2.,dec=3.,tc=.18,ld=.075,scan_delay=1),
 'slow_steer':dict(k=1.25,b=-.015,Ku=.10,tau=.07,delay=1,s=1.08,acc=2.,dec=2.5,tc=.25,ld=.10,scan_delay=1),
 'weak_brake':dict(k=1.30,b=-.025,Ku=.09,tau=.04,delay=0,s=1.08,acc=2.5,dec=2.,tc=.25,ld=.125,scan_delay=2),
 'strong_steer':dict(k=1.35,b=-.04,Ku=.08,tau=.04,delay=1,s=1.04,acc=2.,dec=3.2,tc=.15,ld=.05,scan_delay=1),
 'nominal':dict(k=1.,b=0.,Ku=.008,tau=0.,delay=0,s=1.,acc=2.5,dec=3.5,tc=.15,ld=.05,scan_delay=0),
}


class Route:
    def __init__(self, name, cap, lateral=3.8):
        d=MAPS/name
        if not d.is_dir():d=SRC/'installation/maps'/name
        c=np.loadtxt(d/(name+'_centerline.csv'),delimiter=',')
        self.p=c[:,:2]; self.closed=np.r_[self.p,self.p[:1]]
        self.s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(self.closed,axis=0),axis=1))]
        self.length=float(self.s[-1]); self.tree=cKDTree(self.p)
        self.widths=c[:,2:4]
        d0=self.p-np.roll(self.p,2,0);d1=np.roll(self.p,-2,0)-self.p
        da=np.arctan2(d1[:,1],d1[:,0])-np.arctan2(d0[:,1],d0[:,0]);da=(da+np.pi)%(2*np.pi)-np.pi
        curvature=da/np.maximum((np.linalg.norm(d0,axis=1)+np.linalg.norm(d1,axis=1))*.5,.01)
        self.curvature=gaussian_filter1d(curvature,1.,mode='wrap')
        ds=float(np.median(np.diff(self.s)))
        sharp=np.maximum.reduce([np.roll(abs(self.curvature),i) for i in range(-4,4)])
        self.v=np.minimum(cap,np.sqrt(lateral/np.maximum(sharp,.025)))
        # Backward/forward reachable velocity profile for actual PF acceleration/braking.
        for _ in range(4):
            for i in range(len(self.v)-1,-1,-1):
                self.v[i]=min(self.v[i],math.sqrt(self.v[(i+1)%len(self.v)]**2+2*2.2*ds))
            for i in range(len(self.v)):
                self.v[i]=min(self.v[i],math.sqrt(self.v[i-1]**2+2*1.8*ds))
        md=yaml.safe_load((d/(name+'_map.yaml')).read_text())
        bitmap=cv2.imread(str(d/md['image']),0)[::-1].copy()
        self.distance=cv2.distanceTransform(bitmap,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)*md['resolution']
        self.res=md['resolution'];self.origin=np.asarray(md['origin'][:2])

    def at(self, s, offset=0.):
        s=np.asarray(s)%self.length
        ix=np.clip(np.searchsorted(self.s,s,side='right')-1,0,len(self.p)-1)
        frac=(s-self.s[ix])/np.maximum(self.s[ix+1]-self.s[ix],1e-6)
        delta=self.closed[ix+1]-self.closed[ix]
        p=self.closed[ix]+frac[...,None]*delta
        yaw=np.arctan2(delta[...,1],delta[...,0])
        p=p+np.stack([-np.sin(yaw),np.cos(yaw)],axis=-1)*np.asarray(offset)[...,None]
        return p,yaw,ix

    def project(self, xy, previous=None):
        _, ids=self.tree.query(xy,k=min(8,len(self.p)))
        ids=np.unique(np.r_[ids,(ids-1)%len(self.p)])
        aa=self.closed[ids];dd=self.closed[ids+1]-aa
        fr=np.clip(((xy-aa)*dd).sum(1)/np.maximum((dd*dd).sum(1),1e-8),0.,1.)
        point=aa+fr[:,None]*dd
        s=self.s[ids]+fr*(self.s[ids+1]-self.s[ids])
        errors=np.linalg.norm(xy-point,axis=1)
        if previous is not None:
            jump=abs((s-previous+self.length/2)%self.length-self.length/2)
            errors=errors+np.maximum(jump-1.,0.)*20.
        i=int(np.argmin(errors)); tangent=dd[i]/np.linalg.norm(dd[i])
        lateral=float(np.cross(tangent,xy-point[i]))
        return float(s[i]%self.length),lateral,float(math.atan2(tangent[1],tangent[0]))

    def clearance(self, points):
        ij=np.floor((np.asarray(points)-self.origin)/self.res).astype(int)
        good=(ij[:,0]>=0)&(ij[:,1]>=0)&(ij[:,0]<self.distance.shape[1])&(ij[:,1]<self.distance.shape[0])
        out=np.zeros(len(ij));out[good]=self.distance[ij[good,1],ij[good,0]]
        return out

    def body_margin(self,s,offset):
        p,yaw,_=self.at(np.asarray(s),offset)
        local=np.array([[-.285,-.145],[.285,-.145],[.285,.145],[-.285,.145],[0.,0.]])
        c=np.cos(yaw)[:,None];sn=np.sin(yaw)[:,None]
        x=p[:,0,None]+c*local[:,0]-sn*local[:,1]
        y=p[:,1,None]+sn*local[:,0]+c*local[:,1]
        return float(self.clearance(np.stack([x,y],axis=-1).reshape(-1,2)).min())


class Limiter:
    def __init__(self,a=4.,d=7.):self.v=0.;self.a=a;self.d=d
    def step(self,target):
        self.v=max(0.,self.v+float(np.clip(target-self.v,-self.d*DT,self.a*DT)))
        return self.v


class Teacher:
    def __init__(self, route, plant, cap, lateral=3.8):
        self.route=route;self.plant=plant;self.cap=cap
        self.pass_side=0.;self.offset=0.;self.pass_started=False;self.base_offset=0.;self.merge_hold=0.

    def act(self, state, s, lateral, opp=None):
        route=self.route;v=max(0.,float(state[3]));yaw=float(state[4])
        _,_,idx=route.at(s)
        # Look ahead in the braking profile for latency; do not accelerate towards a near corner.
        ahead=np.arange(0.,max(.5,v*.25),.15)
        _,_,ii=route.at(s+ahead)
        speed=min(self.cap,float(route.v[ii].min()))
        gap=None
        if opp is not None:
            gap=(opp['s']-s+route.length/2)%route.length-route.length/2
            if self.pass_side and gap < -1.1:
                self.pass_side=0.
            if self.pass_side:
                future=s+np.linspace(0.,max(4.,v*1.2),25)
                _,_,fi=route.at(future)
                if abs(route.curvature[fi]).max()>.40 or route.body_margin(future,self.pass_side)<.09:
                    if -1.1<gap<1.5:self.merge_hold=self.pass_side
                    self.pass_side=0.
            if self.merge_hold and (gap>1.5 or gap<-1.1):self.merge_hold=0.
            if 1.3 < gap < 7. and not self.pass_side and opp['v'] < self.cap*.85:
                relative=v-max(opp['v'],opp.get('cruise_speed',opp['v']))
                a=max(.5,min(1.8,self.plant['acc']))
                duration=(-relative+math.sqrt(relative**2+2*a*(gap+1.4)))/a
                needed=max(7.,v*duration+.5*a*duration**2+max(v,3.)*.9)
                ss=s+np.linspace(.2,min(needed,25.),45)
                # Pass only in a corridor with enough body clearance and mild curvature.
                _,_,qi=route.at(ss)
                if float(abs(route.curvature[qi]).max()) < .5:
                    choices=[]
                    for offset in (.36,-.36,.44,-.44,.50,-.50):
                        margin=route.body_margin(ss,offset)
                        if margin > .10 and abs(offset-opp.get('lateral',0.))>.40:
                            choices.append((margin,offset))
                    if choices:self.pass_side=max(choices)[1]
            target_offset=self.merge_hold if self.merge_hold else (self.pass_side if self.pass_side else self.base_offset)
            self.offset+=float(np.clip(target_offset-self.offset,-.65*DT,.65*DT))
            lateral_separation=abs(lateral-opp.get('lateral',0.))
            if -.3 < gap < 9. and (not self.pass_side or lateral_separation < .39):
                # Moving/stopped obstacle following with delay and a nonzero bumper gap.
                available=gap-.57-.65-.20*v
                safe=math.sqrt(max(0.,opp['v']**2+2*min(2.,self.plant['dec'])*available))
                feedback=max(0.,opp['v']+(gap-.57-.85)/.8)
                speed=min(speed,safe,feedback)
                if gap < 1.0:speed=0.
            if self.merge_hold:speed=0.
        else:
            self.offset+=float(np.clip(self.base_offset-self.offset,-.65*DT,.65*DT))
        ld=float(np.clip(.48+.16*v,.55,1.45))
        point,_,_=route.at(s+ld,self.offset)
        dx,dy=point-state[:2];alpha=(math.atan2(dy,dx)-yaw+np.pi)%(2*np.pi)-np.pi
        kappa=2*math.sin(alpha)/max(.35,math.hypot(dx,dy))
        desired=math.atan(.35*kappa*(1+self.plant['Ku']*v*v))
        steer=float(np.clip((desired-self.plant['b'])/self.plant['k'],-.48,.48))
        # Limit actual corner speed where requested curvature saturates the real steering.
        required=abs(kappa)
        speed=min(speed,math.sqrt(4.0/max(required,.035)))
        if abs(lateral-self.offset)>.20:speed=min(speed,2.5)
        if abs(alpha)>.65 or abs(lateral-self.offset)>.38:speed=min(speed,1.5)
        return steer,float(np.clip(speed,0.,self.cap))


def make_plant(name, rng, randomized=False):
    p=dict(PLANTS[name])
    if randomized:
        p.update(k=rng.uniform(1.20,1.36),b=rng.uniform(-.05,.015),Ku=rng.uniform(.075,.12),
                 tau=rng.uniform(.025,.075),s=rng.uniform(1.02,1.10),acc=rng.uniform(1.7,2.8),
                 dec=rng.uniform(2.0,3.5),tc=rng.uniform(.12,.28),ld=rng.uniform(.05,.125))
    return p


def episode(job):
    """One complete independent episode; only a selected student controls scored runs."""
    t0=time.monotonic();env=None
    row={k:job.get(k) for k in ('id','map','seed','cap','laps','scenario','plant','policy','role')}
    row.update(outcome='error',laps_done=0,physical_vehicle_validated=False)
    try:
        rng=np.random.default_rng(job['seed']);cap=float(job['cap'])
        pl=make_plant(job.get('plant','PF'),rng,job.get('randomized',False))
        route=Route(job['map'],cap,lateral=job.get('lateral_acceleration',3.8))
        opposite=job.get('scenario','solo')!='solo';na=2 if opposite else 1
        cfg=config_for(job['seed'],100000);apply_experiment(cfg,ENV)
        cfg.update(num_agents=na,min_speed=0.,max_speed=8.,lidar_frames=4,obs_dim=4320,
                   reset_config={'type':'cl_grid_static'},max_episode_steps=100000)
        # Source wrapper concatenation is unused: build ego-only histories from obs_dict.
        env=F1Wrapper(cfg,[job['map']]);_,info=env.reset(seed=job['seed'],options={'map':job['map']})
        core=env.unwrapped
        phase=float(job.get('start_phase',rng.uniform(0,route.length)))%route.length
        lat=float(job.get('lateral_offset',rng.uniform(-.08,.08) if job.get('randomized') else 0.))
        p,yaw,_=route.at(phase,lat);poses=np.zeros((na,3));poses[0]=[p[0],p[1],float(yaw)+rng.uniform(-.035,.035)]
        lead_distance=float(job.get('lead_distance',rng.uniform(3.,8.)))
        opponent_lateral=float(job.get('opponent_lateral',rng.choice([-.12,.12])))
        if job.get('scenario')=='pass':
            lead_distance=2.7
            candidates=[]
            for candidate in np.linspace(0.,route.length,120,endpoint=False):
                ss=candidate+np.linspace(0.,10.,35)
                _,_,qi=route.at(ss)
                if abs(route.curvature[qi]).max()>.4:continue
                for side in (-.36,.36):
                    margin=route.body_margin(ss,side)
                    if margin>.10:candidates.append((margin,float(candidate),side))
            if candidates:
                _,phase,side=candidates[int(rng.integers(len(candidates)))]
                opponent_lateral=-math.copysign(.12,side)
                p,yaw,_=route.at(phase);poses[0]=[p[0],p[1],yaw]
            row['pass_opportunity']=bool(candidates)
        op_phase=(phase+lead_distance)%route.length
        if opposite:
            p,yaw,_=route.at(op_phase,opponent_lateral)
            poses[1]=[p[0],p[1],yaw]
            hj_tacar.sample(rng) if job.get('randomized') else hj_tacar.install()
        else:hj_tacar.uninstall()
        _,info=env.reset(seed=job['seed'],options={'map':job['map'],'poses':poses})
        for i in range(na):
            pplant=pl if i==0 else dict(pl,acc=2.,dec=3.5,tc=.12,ld=.05)
            lon=dict(acceleration=pplant['acc'],deceleration=pplant['dec'],time_constant=pplant['tc'],
                     delay=pplant['ld'],command_acceleration=4.,command_deceleration=7.)
            agent=core.sim.agents[i];agent.response_parameters=lon;agent.longitudinal_response=LongitudinalResponse(lon,agent.time_step)
        guard=RasterBodyClearance(core.track.occupancy_map,core.track.spec.origin,core.track.spec.resolution)
        raw=info['obs_dict'];initial=np.asarray(raw['scans']).reshape(na,1080)[0].astype(np.float32)
        q=deque([initial.copy()]*(pl['scan_delay']+1),maxlen=pl['scan_delay']+1)
        history=deque([initial.copy()]*4,maxlen=4)
        teacher=Teacher(route,pl,cap)
        op_pl=dict(PLANTS['nominal']);op_teacher=Teacher(route,op_pl,cap=4.)
        op_teacher.base_offset=opponent_lateral;op_teacher.offset=opponent_lateral
        limiter=Limiter();op_limiter=Limiter()
        if job.get('scenario')=='pass' and row.get('pass_opportunity',False):
            # A separate moving-start passing scenario; solo/follow/stop retain standing starts.
            for i,velocity in enumerate((2.5,float(job.get('opponent_speed',1.5)))):
                core.sim.agents[i].state[3]=velocity
                lon=core.sim.agents[i].longitudinal_response
                lon.command=velocity;lon.first=False
                lon.queue=deque([velocity]*lon.delay_steps)
            limiter.v=2.5/pl['s'];op_limiter.v=float(job.get('opponent_speed',1.5))
            row['initial_speeds_mps']=[2.5,float(job.get('opponent_speed',1.5))]
        model=None
        if job.get('policy'):
            model=torch.jit.load(job['policy'],map_location='cpu').eval()
            if hasattr(model,'reset'):model.reset()
        queue=deque([0.]*(pl['delay']+1),maxlen=pl['delay']+1);lag=0.
        prog=oprog=0.;previous=phase;op_previous=op_phase
        minclear=100.;min_car=100.;hits_wall=hits_car=False
        samples=[];labels=[];hard=[];traces=[];phases=[]
        beta=float(job.get('beta',0.));prefix=int(job.get('teacher_prefix',0))
        last_steer=0.;rough=0.;takeovers=0;passes=0;pass_ready=True
        lead_v=float(job.get('opponent_speed',rng.uniform(1.2,3.8)))
        scenario=job.get('scenario','solo');stop_at=float(job.get('stop_at_s',rng.uniform(3.,7.)))
        stop_duration=float(job.get('stop_duration_s',rng.uniform(1.,3.)))
        lap_times=[];last_cross=0.;slow=0;speed_sum=0.;vmax=0.;tight_frames=0
        max_seconds=float(job.get('max_seconds',max(90.,job.get('laps',1)*route.length/.75+30)))
        max_steps=int(max_seconds/DT)
        collect=bool(job.get('collect',False));record_trace=bool(job.get('trace',False))
        row.update(plant_parameters=pl,track_length_m=route.length,lead_speed_mps=lead_v if opposite else None)
        for step in range(max_steps):
            now=step*DT
            if job.get('wall_deadline') and time.time()>job['wall_deadline']:
                row['outcome']='deadline';break
            state=np.asarray(core.sim.agents[0].state)
            v=max(0.,float(state[3]));phase,lat,route_yaw=route.project(state[:2],previous)
            opp=None
            if opposite:
                op_state=np.asarray(core.sim.agents[1].state)
                op_phase,op_lat,_=route.project(op_state[:2],op_previous)
                opp=dict(s=op_phase,v=max(0.,float(op_state[3])),lateral=op_lat,cruise_speed=lead_v)
            oracle=np.array(teacher.act(state,phase,lat,opp),np.float32)
            inp=np.concatenate(list(history)).astype(np.float32)
            if model is None:action=oracle.copy()
            else:
                with torch.inference_mode():action=model(torch.from_numpy(inp[None])).numpy().reshape(-1).astype(np.float32)
                if len(action)!=2 or not np.isfinite(action).all():
                    raise ValueError('Invalid student output')
            if collect:
                samples.append(history[-1].astype(np.float16));labels.append(oracle)
                hard.append(bool(opposite or oracle[1]<1. or abs(oracle[0]-action[0])>.045 or abs(oracle[1]-action[1])>.5 or step%4==0))
            takeover=collect and model is not None and (step<prefix or abs(lat-teacher.offset)>.30 or rng.random()<beta or
                       (minclear<.055 and step>5))
            if takeover:action=oracle.copy();takeovers+=1
            command_steer=float(np.clip(action[0],-.48,.48));target=float(np.clip(action[1],0.,cap))
            command_speed=limiter.step(target)
            transformed=command_steer*pl['k']+pl['b'];queue.append(transformed);transformed=queue[0]
            if pl['tau']>0:lag+=min(1.,DT/pl['tau'])*(transformed-lag);transformed=lag
            actual_steer=math.atan(math.tan(transformed)*(1+.008*v*v)/(1+pl['Ku']*v*v))
            actions=[[actual_steer,min(8.,command_speed*pl['s'])]]
            if opposite:
                ost,osp=op_teacher.act(op_state,op_phase,op_lat,None)
                # Opponent has a stable, slower centerline policy and independent braking.
                osp=min(osp,lead_v)
                if scenario in ('brake','stop') and stop_at<=now<stop_at+stop_duration:
                    osp=0. if scenario=='stop' else min(.6,lead_v*.25)
                if scenario=='variable':osp=min(osp,max(.5,lead_v*(.75+.35*math.sin(now*.6))))
                if np.asarray(raw['collisions']).reshape(-1)[1]:osp=0.
                actions.append([ost,op_limiter.step(osp)])
            raw,_,_,truncated,_=core.step(np.asarray(actions,float))
            st=np.asarray(core.sim.agents[0].state);newphase,_,_=route.project(st[:2],previous)
            delta=(newphase-previous+route.length/2)%route.length-route.length/2
            if abs(delta)>1.0:row['outcome']='progress_discontinuity';break
            prog+=delta;previous=newphase
            clearance,inside=guard.measure([[st[0],st[1],st[4]]])
            minclear=min(minclear,float(clearance[0]))
            collisions=np.asarray(raw['collisions']).reshape(-1)
            if opposite:
                ost=np.asarray(core.sim.agents[1].state)
                newop,_,_=route.project(ost[:2],op_previous)
                oprog+=(newop-op_previous+route.length/2)%route.length-route.length/2;op_previous=newop
                # Full-body collision and clearance are independent of the visible LiDAR box.
                import shapely
                def rectangle(s):
                    local=np.array([[-.285,-.145],[.285,-.145],[.285,.145],[-.285,.145]])
                    c,sn=math.cos(s[4]),math.sin(s[4]);return shapely.Polygon(local@np.array([[c,sn],[-sn,c]])+s[:2])
                car_distance=float(rectangle(st).distance(rectangle(ost)))
                min_car=min(min_car,car_distance)
                rel=prog-oprog-lead_distance
                if rel>.9 and pass_ready and min_car>0.:
                    passes+=1;pass_ready=False
                if rel<-1.:pass_ready=True
                hits_car=car_distance<=1e-7
            hits_wall=not bool(inside[0])
            if hits_wall or hits_car or bool(collisions[0]):
                row['outcome']='collision_car' if hits_car else ('collision_wall' if hits_wall else 'collision_native')
                row['native_collision']=bool(collisions[0]);break
            new=np.asarray(raw['scans']).reshape(na,1080)[0].astype(np.float32).copy()
            new=np.nan_to_num(new,nan=30.,posinf=30.,neginf=0.)
            if job.get('sensor_noise',False):
                new+=rng.normal(0.,rng.uniform(.002,.015),1080).astype(np.float32)
                far=(new>rng.uniform(8.5,11.))&(rng.random(1080)<.85);new[far]=30.
                missing=rng.random(1080)<.001;new[missing]=30.
                # Recorded pitch effects are a randomized hypothesis, not a calibrated fault model.
                if command_speed<v-.2 and rng.random()<.04:
                    center=int(rng.integers(470,610));new[center-2:center+3]=rng.uniform(3.,5.)
                new=np.clip(new,.02,30.)
            q.append(new);history.append(q[0])
            speed_sum+=float(st[3]);vmax=max(vmax,float(st[3]));rough+=(command_steer-last_steer)**2;last_steer=command_steer
            tight_frames+=int(clearance[0]<.04)
            if record_trace and step%2==0:
                traces.append([now,*st[:5],command_steer,command_speed,*oracle,float(clearance[0]),prog,
                               *(list(core.sim.agents[1].state[:5]) if opposite else [np.nan]*5)])
            if prog >= (len(lap_times)+1)*route.length:
                lap_times.append((step+1)*DT-last_cross);last_cross=(step+1)*DT
            if len(lap_times)>=job.get('laps',1):row['outcome']='complete';break
            slow=slow+1 if st[3]<.05 else 0
            if slow*DT>20. and (not opposite or scenario not in ('stop','brake')):
                row['outcome']='stalled';break
            if truncated:row['outcome']='timeout';break
        else:row['outcome']='timeout'
        steps=step+1
        row.update(steps=steps,simulation_seconds=steps*DT,progress_laps=prog/route.length,laps_done=len(lap_times),
                   lap_times_s=lap_times,minimum_wall_clearance_m=minclear,minimum_car_clearance_m=min_car if opposite else None,
                   overtakes=passes,wall_contact=hits_wall,car_contact=hits_car,takeover_frames=takeovers,
                   steering_step_rms=math.sqrt(rough/max(1,steps)),mean_speed_mps=speed_sum/max(1,steps),
                   maximum_speed_mps=vmax,frames_below_4cm_clearance=tight_frames,
                   elapsed_wall_s=time.monotonic()-t0)
        if collect:
            if row['outcome'].startswith('collision'):
                hard[max(0,len(hard)-16):]=[False]*min(16,len(hard))
            output=Path(job['output']);output.parent.mkdir(parents=True,exist_ok=True)
            np.savez(output,scans=np.asarray(samples,np.float16),actions=np.asarray(labels,np.float32),mask=np.asarray(hard,bool))
            row['dataset']=str(output)
        if record_trace:
            output=Path(job['trace_output']);output.parent.mkdir(parents=True,exist_ok=True)
            np.savez_compressed(output,trace=np.asarray(traces,np.float32));row['trace_file']=str(output)
        return row
    except Exception:
        row['traceback']=traceback.format_exc();row['elapsed_wall_s']=time.monotonic()-t0;return row
    finally:
        if env is not None:env.close()
