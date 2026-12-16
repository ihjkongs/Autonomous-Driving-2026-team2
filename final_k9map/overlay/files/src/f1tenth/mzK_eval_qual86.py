"""[mzK copy: MAP from env MZK_MAP (default Qualifying_20261201) + route guard for multi-route maps]
86a evaluator on Qualifying_20261201 (simulation only, evaluation only). COPY of .local/hj/261202/qual_eval/hj_eval_qual.py
(itself a copy of hj_eval_realtrack.py: config_for + hj_ppo_environment randomization, cl_grid_static, 3 laps, cap clip, actuator-only steer
mismatch cmd*k+b after the clip, collision stop, body clearance measured). Additions (policy unaware), all marked # 86:
  * delay  : LiDAR delay via utils.policy_evaluation.ScanObservation (85 strict queue, scan_delay_frames; 2 = 50 ms, 4 = 100 ms)
  * s      : speed mismatch exactly as hj_screen85.drive85: policy sees true/s, vehicle receives clip(s*cmd, 0, cap)
  * stuck  : measured-speed telemetry stuck: the speed input is held at STUCK_V=2.1 m/s during sim time windows STUCK_WINDOWS
             (2 windows of 4 s each: [8,12) and [30,34) s; fixed before any result)
  * policy loaded fresh for each run; '.ts' (team TorchScript, 4320 input) supported as in the original.
Safety: steer clip +-0.48, speed clip 0..cap (cap <= 6), simulator limits untouched.
CLI: python hj_eval_qual86.py OUT_JSON SEEDS(comma) COND label=path ...   COND e.g. cap6 | cap1.5 | k0.80 | off-0.03 | delay100 | s1.14 | stuck"""
import json,os,sys,hashlib
from pathlib import Path
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
SRC=Path(__file__).resolve().parent
import numpy as np
import torch
ENV=SRC.parents[1]/'.local/hj/worktrees/ppo/src/f1tenth/configs/hj_ppo_environment.yaml'
MAP=os.environ.get('MZK_MAP','Qualifying_20261201')
STUCK_V=2.1;STUCK_WINDOWS=((8.,12.),(30.,34.))
torch.set_num_threads(1)


def _mzk_route_guard():
    """mzK: if installation/maps/<MAP>/<MAP>_route.png exists, a car whose centre leaves that mask (= drives into the
    other branch of a multi-route map) is marked as collided by the simulator, so every K loop (eval, dev, dagger,
    SAC env, gate) ends the episode exactly like a wall hit. The LiDAR map itself is not changed. Never active on Q."""
    route=SRC/'installation/maps'/MAP/(MAP+'_route.png')
    if not route.is_file():return None
    import yaml
    from PIL import Image
    import f1tenth_gym.envs.base_classes as bc
    if getattr(bc.Simulator,'_mzk_route',None):return bc.Simulator._mzk_route
    spec=yaml.safe_load((SRC/'installation/maps'/MAP/(MAP+'_map.yaml')).read_text())
    res=float(spec['resolution']);ox,oy=float(spec['origin'][0]),float(spec['origin'][1])
    ok=np.array(Image.open(route).convert('L'))[::-1]>127          # row 0 = lowest y
    H,W=ok.shape
    orig_set_map,orig_step=bc.Simulator.set_map,bc.Simulator.step
    def set_map(self,map):
        if isinstance(map,str):name=map
        else:
            name=Path(str(getattr(map,'filepath','') or '')).name
            name=name[:-4] if name.endswith('_map') else name
        self._mzk_on=(name==MAP or name.startswith(MAP+'_'))      # W020: wall variants <MAP>_x share the grid and the route mask
        return orig_set_map(self,map)
    def step(self,control_inputs):
        out=orig_step(self,control_inputs)
        if getattr(self,'_mzk_on',False):
            for i in range(1 if getattr(bc.Simulator,'_mzk_opp_free',False) else self.num_agents):      # W020: a lead car on the other route
                c=int(np.floor((self.agent_poses[i,0]-ox)/res));r=int(np.floor((self.agent_poses[i,1]-oy)/res))
                if not(0<=r<H and 0<=c<W and ok[r,c]):
                    self.collisions[i]=1.0;self._mzk_violations=getattr(self,'_mzk_violations',0)+1
        return out
    bc.Simulator.set_map=set_map;bc.Simulator.step=step;bc.Simulator._mzk_route=str(route)
    return str(route)


MZK_ROUTE=_mzk_route_guard() if MAP!='Qualifying_20261201' else None
CONDITIONS={'cap6':dict(cap=6.),'cap3':dict(cap=3.),'cap1.5':dict(cap=1.5),'k0.80':dict(k=.8),'k0.85':dict(k=.85),'k1.15':dict(k=1.15),
    'off-0.03':dict(b=-.03),'off+0.03':dict(b=.03),'delay50':dict(delay=2),'delay100':dict(delay=4),'s1.14':dict(s=1.14),'stuck':dict(stuck=True)}
CONDITIONS.update({     # INFORMATION ONLY (root 18:00, 12/1 bag sysid); not Q gates. Added 18:05 after r1-r2; Q1/Q2 code paths unchanged
    'sysid_mid':dict(k=1.05,b=-.014,Ku=.055,steer_delay=2,steer_tau=.08,s=1.13),'sysid_weak':dict(k=.9,b=-.025,Ku=.07,steer_delay=3,steer_tau=.12,s=1.13,delay=2)})
INFO=['sysid_mid','sysid_weak']
Q1=['cap6','cap3','cap1.5'];Q2=['k0.80','k0.85','k1.15','off-0.03','off+0.03','delay50','delay100','s1.14','stuck']
SEEDS5=[930120,930121,930122,930123,930124];SEEDS3=[930120,930121,930122]


def source_sha():return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def make_policy(path):
    if path.endswith('.ts'):
        m=torch.jit.load(path,map_location='cpu').eval()
        def f(obs,v):
            with torch.inference_mode():a=m(torch.from_numpy(np.asarray(obs,np.float32)[None])).numpy().reshape(-1)
            return float(a[0]),float(a[1])
        return f
    from utils.policy_contract import PolicyContract
    actor=torch.load(path,map_location='cpu',weights_only=False).eval()
    if hasattr(actor,'reset_episode'):actor.reset_episode()
    native=PolicyContract.from_actor(actor)
    assert actor.obs_dim==4321 and actor.speed_input
    def f(obs,v):
        x=np.r_[obs,v].astype(np.float32)
        with torch.inference_mode():n=actor.action_mean(torch.from_numpy(x)).numpy()
        s,sp=native.decode(n);return float(s),float(sp)
    return f


def drive(seed,policy,cap=6.,k=1.,b=0.,delay=0,s=1.,stuck=False,name=MAP,max_steps=30000,Ku=0.,steer_delay=0,steer_tau=0.):
    from hj_collect_cnn_recovery_data import config_for
    from utils.env import F1Wrapper
    from utils.experiment import apply_experiment
    from utils.rule_based import nearest_point_on_trajectory
    from utils.racing_clearance import RasterBodyClearance
    from utils.policy_evaluation import ScanObservation
    if cap>6.:raise ValueError('cap above 6')
    config=config_for(seed,max_steps);apply_experiment(config,ENV)
    config.min_speed=0.;config.max_speed=8.;config.reset_config={'type':'cl_grid_static'};config.num_agents=1
    if delay:config.update(dict(lidar_anomaly='none',scan_delay_frames=int(delay)))      # 86
    env=F1Wrapper(config,[name])
    try:
        obs,info=env.reset(seed=seed,options={'map':name})
        sensor=None
        if delay:sensor=ScanObservation(config);obs=env.getObs(sensor.observe(info['obs_dict'],0),reset=True)     # 86
        track=env.unwrapped.track
        guard=RasterBodyClearance(track.occupancy_map,track.spec.origin,track.spec.resolution)
        src=np.loadtxt(SRC/'installation/maps'/name/(name+'_centerline.csv'),delimiter=',')
        closed=np.vstack([src[:,:2],src[:1,:2]])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))];L=float(arc[-1])
        def pos(raw):
            _,_,fr,i=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),closed)
            return float(arc[i]+fr*(arc[i+1]-arc[i]))
        raw=info['obs_dict'];prev=pos(raw);prog=0.;t0=float(env.unwrapped.current_time)
        cross=[];rows=[];outcome='timeout';minclr=np.inf;minat=None
        from collections import deque;sq=deque([0.]*(steer_delay+1),maxlen=steer_delay+1);lag=[0.]
        for step in range(max_steps):
            v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
            t=float(env.unwrapped.current_time)-t0
            vin=v/s                                                            # 86 (s=1 -> unchanged)
            if stuck and any(a<=t<bb for a,bb in STUCK_WINDOWS):vin=STUCK_V   # 86
            steer,speed=policy(obs,vin)
            cmd=np.clip([steer,speed],[-.48,0.],[.48,cap])
            cmd[0]=cmd[0]*k+b
            cmd[1]=float(np.clip(s*cmd[1],0.,cap))                            # 86 (s=1 -> unchanged)
            if steer_delay or steer_tau or Ku:                                 # info-only sysid actuator: delay -> first-order lag -> extra understeer
                sq.append(float(np.clip(cmd[0],-.48,.48)));x=sq[0]
                if steer_tau:lag[0]+=min(1.,.025/steer_tau)*(x-lag[0]);x=lag[0]
                cmd[0]=float(np.clip(x*(1+.008*v*v)/(1+Ku*v*v),-.48,.48))
            tb=float(env.unwrapped.current_time);pb=prog
            raw,_,_,trunc,_=env.unwrapped.step(cmd)
            st=np.asarray(env.unwrapped.sim.agents[0].state,float)
            d,inside=guard.measure([[st[0],st[1],st[4]]]);c=float(d[0]) if inside[0] else 0.0
            if c<minclr:minclr=c;minat=(round(st[0],2),round(st[1],2),round(prog%L,1))
            obs=env.getObs(sensor.observe(raw,step+1)) if sensor is not None else env.getObs(raw)
            cur=pos(raw);dl=(cur-prev+L/2)%L-L/2;prev=cur;prog+=dl
            rows.append((tb-t0,st[0],st[1],st[3],cmd[0],cmd[1],c,prog))
            lap=len(cross)+1
            if lap<=3 and pb<lap*L<=prog:cross.append(tb-t0)
            if np.asarray(raw['collisions']).any():outcome='collision';break
            if len(cross)==3:outcome='complete';break
            if trunc:break
        Rr=np.array(rows);laps=np.diff(np.r_[0.,cross]).tolist()
        return dict(map=name,seed=seed,outcome=outcome,laps_done=len(cross),lap_times_s=[round(x,2) for x in laps],
            lap23_median_s=float(np.median(laps[1:3])) if len(laps)==3 else None,min_clearance_m=float(minclr),min_clearance_at=minat,
            clearance_lt5cm_steps=int((Rr[:,6]<.05).sum()),peak_speed=round(float(Rr[:,3].max()),2),mean_speed=round(float(Rr[:,3].mean()),2),
            progress_m=round(prog,1),track_m=round(L,1),
            ok5=bool(outcome=='complete' and minclr>=.05)),Rr
    finally:env.close()


def run_cond(path,cond,seed,name=MAP,max_steps=30000):
    kw=dict(CONDITIONS[cond]);r,Rr=drive(seed,make_policy(path),name=name,max_steps=max_steps,**kw);r.update(condition=cond,condition_parameters=kw);return r,Rr


if __name__=='__main__':
    out,seeds,cond=sys.argv[1],[int(x) for x in sys.argv[2].split(',')],sys.argv[3];res={}
    for spec in sys.argv[4:]:
        label,path=spec.split('=',1);res[label]=[]
        for sd in seeds:
            r,_=run_cond(path,cond,sd);res[label].append(r);print(label,json.dumps(r),flush=True)
    Path(out).write_text(json.dumps(dict(evaluator_sha256=source_sha(),results=res),indent=1))
