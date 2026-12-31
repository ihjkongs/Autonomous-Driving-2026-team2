"""HJ87 evaluator on Qualifying_20261201 (simulation only, evaluation only; SOLO qualifying scope).
Derived from hj_eval_qual86.drive (unmodified, imported for CONDITIONS / seeds only). Same simulator setup (config_for + hj_ppo_environment,
cl_grid_static, 3 laps, command clip steer +-0.48 / speed 0..cap(<=6), actuator k*cmd+b after the clip, sysid actuator delay/lag/understeer,
LiDAR delay queue, speed-input scale / stuck windows, collision stop, body clearance). Additions:
  * policy spec:  'actor:<pt>' (4321 BC actor; NOT a guarded system), '<file>.ts' (team TorchScript 4320 input; the measured speed given to
                  the layer is the simulator measured speed seen by policies), 'teacher:<json>' (centerline PP on a reference csv with a level
                  and an optional section speed plan, hj_teacher87.make_teacher; plans on the simulator state; steer command = the label
                  (k / b / understeer compensated) exactly as collection labels; teacher state is not delayed).
  * layer:        'none' | 'V2f' (frozen V2f params, hj_lidar_following_guard_v2.guard_speed with per-episode memory, steer = policy steer)
                  | 'D' (hj_frontal_governor87.governor_limit with per-episode memory; optional params override json).
                  speed = min(policy speed, layer limit) BEFORE the cap clip (the layer can only lower speed).
  * obstacles:    'box_straight' / 'box_hairpin': 0.3 (along) x 0.5 (across) m static box on the centerline (utils.race_obstacles, applied
                  after reset; simulator LiDAR, collision and the clearance raster all use it). Outcome 'stopped' = speed < .05 for 2 s
                  (no further progress) without contact.
  * trace:        per-step (t,x,y,v,steer,speed_cmd,clr,prog,policy_speed,limit,d,latched) returned for figures.
CLI: python hj_eval_qual87.py OUT_JSON SEEDS COND LAYER label=spec ..."""
import json,os,sys,hashlib
from pathlib import Path
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
SRC=Path(__file__).resolve().parent
import numpy as np
import torch
import hj_eval_qual86 as E86
import hj_frontal_governor87 as G
ENV=E86.ENV;MAP=E86.MAP;STUCK_V=E86.STUCK_V;STUCK_WINDOWS=E86.STUCK_WINDOWS
V2F_PARAMS=SRC/'results/hj/261123/68_bc_compact_dagger_from67_4000_seed261123/evaluation/lidar_following_guard/frozen_V2f/guarded_V2f_params.json'
torch.set_num_threads(1)
CONDITIONS=dict(E86.CONDITIONS)
_cl=np.loadtxt(SRC/'installation/maps'/MAP/(MAP+'_centerline.csv'),delimiter=',')
def _box(i):
    p=_cl[i,:2];q=_cl[(i+1)%len(_cl),:2];yaw=float(np.arctan2(*(q-p)[::-1]))
    return dict(x=float(p[0]),y=float(p[1]),yaw=yaw,length=.3,width=.5)
OBSTACLES={'box_straight':_box(64),'box_hairpin':_box(134)}      # s 9.6 m (long straight, width 1.30 m) / s 20.0 m (left-hairpin exit, width 0.88 m)
CONDITIONS.update({'box_straight':dict(cap=6.,obstacle='box_straight'),'box_hairpin':dict(cap=6.,obstacle='box_hairpin')})
Q1=E86.Q1;Q2=E86.Q2;INFO=E86.INFO;SEEDS5=E86.SEEDS5;SEEDS3=E86.SEEDS3
CAP_SYSID={f'{c}_cap{x:g}':dict(CONDITIONS[c],cap=x) for c in INFO for x in (6.,3.,1.5)}
CONDITIONS.update(CAP_SYSID)


def source_sha():return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def make_policy(spec):
    """returns f(obs4320, vin, raw, ctx) -> (steer, speed) ; ctx has k,b,ksc (teacher compensation)."""
    if spec.startswith('teacher:'):
        import hj_teacher87 as T
        return T.make_eval_policy(json.loads(spec[8:]))
    if spec.endswith('.ts'):
        m=torch.jit.load(spec,map_location='cpu').eval()
        def f(obs,v,raw,ctx):
            with torch.inference_mode():a=m(torch.from_numpy(np.asarray(obs,np.float32)[None])).numpy().reshape(-1)
            return float(a[0]),float(a[1])
        return f
    path=spec[6:] if spec.startswith('actor:') else spec
    from utils.policy_contract import PolicyContract
    actor=torch.load(path,map_location='cpu',weights_only=False).eval()
    if type(actor).__name__=='GuardedPolicy':raise ValueError('pass the inner actor, not a guarded system')
    if hasattr(actor,'reset_episode'):actor.reset_episode()
    native=PolicyContract.from_actor(actor)
    assert actor.obs_dim==4321 and actor.speed_input
    def f(obs,v,raw,ctx):
        x=np.r_[obs,v].astype(np.float32)
        with torch.inference_mode():n=actor.action_mean(torch.from_numpy(x)).numpy()
        s,sp=native.decode(n);return float(s),float(sp)
    return f


def make_layer(layer,dparams=None):
    if layer=='none':return lambda o,st:(np.inf,{})
    if layer=='V2f':
        import hj_lidar_following_guard_v2 as V
        p=json.loads(V2F_PARAMS.read_text());mem=V.new_memory()
        def f(o,st):
            lim,dbg=V.guard_speed(o,st,p,mem);return lim,dict(d=dbg.get('gap_m'),latched=False)
        return f
    if layer=='D':
        p=dict(G.DEFAULT_PARAMS,**(dparams or {}));mem=G.new_memory()
        return lambda o,st:G.governor_limit(o,st,p,mem)
    raise ValueError(layer)


def drive(seed,policy,layer='none',cap=6.,k=1.,b=0.,delay=0,s=1.,stuck=False,name=MAP,max_steps=30000,Ku=0.,steer_delay=0,steer_tau=0.,obstacle=None,
          dparams=None,laps=3,want_trace=False):
    from hj_collect_cnn_recovery_data import config_for
    from utils.env import F1Wrapper
    from utils.experiment import apply_experiment
    from utils.rule_based import nearest_point_on_trajectory
    from utils.racing_clearance import RasterBodyClearance
    from utils.policy_evaluation import ScanObservation
    from utils.race_obstacles import RectangleObstacle,apply_obstacles
    if cap>6.:raise ValueError('cap above 6')
    config=config_for(seed,max_steps);apply_experiment(config,ENV)
    config.min_speed=0.;config.max_speed=8.;config.reset_config={'type':'cl_grid_static'};config.num_agents=1
    if delay:config.update(dict(lidar_anomaly='none',scan_delay_frames=int(delay)))
    env=F1Wrapper(config,[name]);lay=make_layer(layer,dparams)
    try:
        obs,info=env.reset(seed=seed,options={'map':name})
        core=env.unwrapped;box=None
        if obstacle:
            box=RectangleObstacle(**OBSTACLES[obstacle]);apply_obstacles(core,[box])
            raw,_,_,_,_=core.step(np.zeros(2));info=dict(obs_dict=raw);obs=env.getObs(raw,reset=True)      # re-scan with the box present
        sensor=None
        if delay:sensor=ScanObservation(config);obs=env.getObs(sensor.observe(info['obs_dict'],0),reset=True)
        track=core.track
        guard=RasterBodyClearance(track.occupancy_map,track.spec.origin,track.spec.resolution)
        closed=np.vstack([_cl[:,:2],_cl[:1,:2]])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))];L=float(arc[-1])
        def pos(raw):
            _,_,fr,i=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),closed)
            return float(arc[i]+fr*(arc[i+1]-arc[i]))
        raw=info['obs_dict'];prev=pos(raw);prog=0.;t0=float(core.current_time)
        cross=[];rows=[];outcome='timeout';minclr=np.inf;minat=None;slow=0;latch_t=None;min_box=np.inf
        from collections import deque;sq=deque([0.]*(steer_delay+1),maxlen=steer_delay+1);lag=[0.]
        for step in range(max_steps):
            v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
            t=float(core.current_time)-t0
            vin=v/s
            if stuck and any(a<=t<bb for a,bb in STUCK_WINDOWS):vin=STUCK_V
            ksc=(1+.008*v*v)/(1+Ku*v*v) if Ku else 1.
            steer,pspeed=policy(obs,vin,raw,dict(k=k,b=b,ksc=ksc))
            o4321=np.r_[np.asarray(obs,np.float64),vin]
            lim,dbg=lay(o4321,float(np.clip(steer,-.48,.48)))
            speed=G.apply_speed(pspeed,lim)
            cmd=np.clip([steer,speed],[-.48,0.],[.48,cap])
            cmd[0]=cmd[0]*k+b
            cmd[1]=float(np.clip(s*cmd[1],0.,cap))
            if steer_delay or steer_tau or Ku:
                sq.append(float(np.clip(cmd[0],-.48,.48)));x=sq[0]
                if steer_tau:lag[0]+=min(1.,.025/steer_tau)*(x-lag[0]);x=lag[0]
                cmd[0]=float(np.clip(x*(1+.008*v*v)/(1+Ku*v*v),-.48,.48))
            tb=float(core.current_time);pb=prog
            raw,_,_,trunc,_=core.step(cmd)
            st=np.asarray(core.sim.agents[0].state,float)
            d,inside=guard.measure([[st[0],st[1],st[4]]]);c=float(d[0]) if inside[0] else 0.0
            if c<minclr:minclr=c;minat=(round(st[0],2),round(st[1],2),round(prog%L,1))
            if box is not None:min_box=min(min_box,float(np.min(np.linalg.norm(box.vertices().mean(0)-st[:2]))))
            obs=env.getObs(sensor.observe(raw,step+1)) if sensor is not None else env.getObs(raw)
            cur=pos(raw);dl=(cur-prev+L/2)%L-L/2;prev=cur;prog+=dl
            dd=dbg.get('d');lt=bool(dbg.get('latched',False))
            if lt and latch_t is None:latch_t=tb-t0
            rows.append((tb-t0,st[0],st[1],st[3],cmd[0],cmd[1],c,prog,float(pspeed),float(lim) if np.isfinite(lim) else 99.,float(dd) if dd is not None and np.isfinite(dd) else 99.,float(lt)))
            lap=len(cross)+1
            if lap<=laps and pb<lap*L<=prog:cross.append(tb-t0)
            if np.asarray(raw['collisions']).any():outcome='collision';break
            if len(cross)==laps:outcome='complete';break
            slow=slow+1 if st[3]<.05 else 0
            if slow>=80 and step>100:outcome='stopped' if lt else 'stalled';break
            if trunc:break
        Rr=np.array(rows);lp=np.diff(np.r_[0.,cross]).tolist()
        eff=np.minimum(Rr[:,8],cap);cut=(Rr[:,9]<eff-.05)&(eff>.1)      # layer below the capped policy speed
        r=dict(map=name,seed=seed,layer=layer,outcome=outcome,laps_done=len(cross),lap_times_s=[round(x,2) for x in lp],
            lap23_median_s=float(np.median(lp[1:3])) if len(lp)==3 else None,min_clearance_m=float(minclr),min_clearance_at=minat,
            peak_speed=round(float(Rr[:,3].max()),2),mean_speed=round(float(Rr[:,3].mean()),2),progress_m=round(prog,1),track_m=round(L,1),
            ok5=bool(outcome=='complete' and minclr>=.05),layer_active_frac=float(cut.mean()),layer_mean_cut=float(np.mean(eff[cut]-Rr[cut,9])) if cut.any() else 0.,
            latch_time_s=latch_t,obstacle=obstacle,min_center_dist_to_box_m=None if box is None else round(min_box,3),
            d_p05=float(np.percentile(Rr[:,10],5)),d_min=float(Rr[:,10].min()))
        return r,(Rr if want_trace else None)
    finally:env.close()


def run_cond(spec,layer,cond,seed,dparams=None,want_trace=False):
    kw=dict(CONDITIONS[cond]);r,Rr=drive(seed,make_policy(spec),layer=layer,dparams=dparams,want_trace=want_trace,**kw)
    r.update(condition=cond,condition_parameters=kw,dparams=dparams);return r,Rr


if __name__=='__main__':
    out,seeds,cond,layer=sys.argv[1],[int(x) for x in sys.argv[2].split(',')],sys.argv[3],sys.argv[4];res={}
    for spec in sys.argv[5:]:
        label,path=spec.split('=',1);res[label]=[]
        for sd in seeds:
            r,_=run_cond(path,layer,cond,sd);res[label].append(r);print(label,json.dumps(r),flush=True)
    Path(out).write_text(json.dumps(dict(evaluator_sha256=source_sha(),results=res),indent=1))
