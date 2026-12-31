"""HJ88 evaluator on Qualifying_20261201 (simulation only; SOLO qualifying; brief .local/hj/261203/BRIEF_88.md section 1.1).
COPY of hj_eval_qual87.drive (87 file imported read-only for CONDITIONS / seeds, never modified), without layers / obstacles
(brief 1.5: no protection layer in training or evaluation). Identical simulator setup: config_for + hj_ppo_environment, cl_grid_static,
3 laps, lap = median of laps 2-3, command clip steer +-0.48 / speed 0..cap (cap<=6), collision stop, body clearance raster,
LiDAR delay queue (ScanObservation), speed scale s (vehicle gets clip(s*cmd,0,cap)), stuck windows.

Actuator paths:
  act='87' (all pre-existing conditions incl. sysid_mid / sysid_weak; reproduced bit-for-bit from 87):
        cmd = k*clip(u)+b ; if sysid: delay queue of clip(cmd,+-0.48) -> lag -> clip(x*(1+.008v^2)/(1+Ku v^2), +-0.48)
        (panel: the second +-0.48 clip after k is a DEFECT: with k>1 the extra low-speed gain the car really has is cut off.)
  act='real' (NEW, sysid_real only):
        x = k*clip(u,+-0.48) + b           NOT clipped again: k models the real servo/linkage gain BEHIND the command clip
                                           (12/1 sysid: low-speed effective gain 1.00-1.13 of the commanded angle), so the
                                           physical wheel angle may exceed 0.48 when k>1. The command clip (safety) is unchanged.
        delay queue (steer_delay frames of 25 ms) -> first-order lag tau (same discretisation as 87)
        understeer in CURVATURE, no angle clip: the simulator's own single-track model has an understeer of about 0.008 s^2/m^2
        (the 87 convention), so the issued simulator angle is delta = atan(tan(x)*(1+.008v^2)/(1+Ku v^2)), i.e. the resulting
        path curvature is tan(x)/L/(1+Ku v^2). Simulator steering limit s_max is 1.0 rad (hj_ppo_environment), so no hidden clip.
Policies: '<file>.ts' (team TorchScript, 4320 raw scans -> [steer rad, speed m/s], e.g. model8.ts),
          'actor:<pt>' (4321 BC actor, via hj_eval_qual87.make_policy),
          'student:<pt>' (hj_dagger88 checkpoint: TemporalLidarPolicy state dict, decoded like PhysicalLidarPolicy min 1 / max 6),
          'teacher88:<json params>' (hj_teacher88.Teacher88; privileged, knows the condition dynamics).
CLI: python hj_eval_qual88.py run OUT_JSON WORKERS CONDS(comma|all|gates) label=spec ...
     python hj_eval_qual88.py table OUT_JSON"""
import json,os,sys,hashlib,time,traceback
from pathlib import Path
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
SRC=Path(__file__).resolve().parent
import numpy as np
import torch
import hj_eval_qual87 as E87
ENV=E87.ENV;MAP=E87.MAP;STUCK_V=E87.STUCK_V;STUCK_WINDOWS=E87.STUCK_WINDOWS
torch.set_num_threads(1)
CONDITIONS={c:dict(v) for c,v in E87.CONDITIONS.items() if not c.startswith('box')}
REAL=dict(k=1.12,Ku=.06,b=-.014,steer_delay=1,steer_tau=.08,s=1.13,delay=1,act='real')
CONDITIONS.update({'sysid_real':dict(REAL),'sysid_real_cap3':dict(REAL,cap=3.),'sysid_real_cap1.5':dict(REAL,cap=1.5)})
SEEDS5=[930120,930121,930122,930123,930124];SEEDS3=[930120,930121,930122]
CAPS=['cap6','cap3','cap1.5']
G_COND=['k0.85','k1.15','off-0.03','off+0.03','delay50','delay100','s1.14','stuck']
INFO=['sysid_weak','k0.80']
# full table: cap conditions 5 seeds; sysid_real (cap6) 5 seeds; everything else 3 seeds
ALL=CAPS+['sysid_real']+G_COND+['sysid_mid','sysid_mid_cap3','sysid_mid_cap1.5','sysid_real_cap3','sysid_real_cap1.5']+INFO
def seeds_for(c):return SEEDS5 if c in CAPS or c=='sysid_real' else SEEDS3
_cl=E87._cl


def source_sha():return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def load_student(path):
    from hj_dagger88 import build_actor
    ck=torch.load(path,map_location='cpu',weights_only=False)
    a=build_actor(ck.get('variant','a'));a.load_state_dict(ck['state_dict']);return a.eval(),ck.get('variant','a')


def make_policy(spec):
    """returns policy object: p(obs,vin,raw,ctx)->(steer,speed); optional p.bind(core,ctx) at reset."""
    if spec.startswith('teacher88:'):
        import hj_teacher88 as T
        params=json.loads(spec[10:])
        class P:
            def bind(self,core,ctx):self.t=T.Teacher88(core.track,ctx,params)
            def __call__(self,obs,v,raw,ctx):return self.t.act(raw)
        return P()
    if spec.startswith('student:'):
        actor,var=load_student(spec[8:])
        if var=='b':
            from hj_dagger88b import StudentRunnerB      # variant b: own 8-frame + last-4-issued-command history
            return StudentRunnerB(actor)
        from hj_dagger88 import StudentRunner
        return StudentRunner(actor,var)
    return E87.make_policy(spec)


def drive(seed,policy,cap=6.,k=1.,b=0.,delay=0,s=1.,stuck=False,name=MAP,max_steps=30000,Ku=0.,steer_delay=0,steer_tau=0.,act='87',
          laps=3,start_pose=None,on_step=None,want_trace=False):
    from hj_collect_cnn_recovery_data import config_for
    from utils.env import F1Wrapper
    from utils.experiment import apply_experiment
    from utils.rule_based import nearest_point_on_trajectory
    from utils.racing_clearance import RasterBodyClearance
    from utils.policy_evaluation import ScanObservation
    if cap>6.:raise ValueError('cap above 6')
    config=config_for(seed,max_steps);apply_experiment(config,ENV)
    config.min_speed=0.;config.max_speed=8.;config.reset_config={'type':'cl_grid_static'};config.num_agents=1
    if delay:config.update(dict(lidar_anomaly='none',scan_delay_frames=int(delay)))
    env=F1Wrapper(config,[name])
    try:
        obs,info=env.reset(seed=seed,options={'map':name})
        core=env.unwrapped
        if start_pose is not None:
            poses=core.sim.agent_poses.copy();poses[0,:3]=start_pose(poses[0,:3].copy())
            obs,info=env.reset(seed=seed,options={'map':name,'poses':poses})
        sensor=None
        if delay:sensor=ScanObservation(config);obs=env.getObs(sensor.observe(info['obs_dict'],0),reset=True)
        ctx=dict(k=k,b=b,Ku=Ku,steer_delay=steer_delay,steer_tau=steer_tau,s=s,cap=cap,delay=delay,act=act)
        if hasattr(policy,'bind'):policy.bind(core,ctx)
        track=core.track
        guard=RasterBodyClearance(track.occupancy_map,track.spec.origin,track.spec.resolution)
        closed=np.vstack([_cl[:,:2],_cl[:1,:2]])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))];L=float(arc[-1])
        def pos(raw):
            _,_,fr,i=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),closed)
            return float(arc[i]+fr*(arc[i+1]-arc[i]))
        raw=info['obs_dict'];prev=pos(raw);prog=0.;t0=float(core.current_time)
        cross=[];rows=[];outcome='timeout';minclr=np.inf;minat=None;slow=0
        from collections import deque;sq=deque([0.]*(steer_delay+1),maxlen=steer_delay+1);lag=[0.]
        for step in range(max_steps):
            v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
            t=float(core.current_time)-t0
            vin=v/s
            if stuck and any(a<=t<bb for a,bb in STUCK_WINDOWS):vin=STUCK_V
            ksc=(1+.008*v*v)/(1+Ku*v*v) if Ku else 1.
            steer,pspeed=policy(obs,vin,raw,dict(ctx,ksc=ksc))
            cmd=np.clip([steer,pspeed],[-.48,0.],[.48,cap])
            issued=(float(cmd[0]),float(cmd[1]))
            cmd[0]=cmd[0]*k+b
            cmd[1]=float(np.clip(s*cmd[1],0.,cap))
            if act=='real':
                sq.append(float(cmd[0]));x=sq[0]
                if steer_tau:lag[0]+=min(1.,.025/steer_tau)*(x-lag[0]);x=lag[0]
                cmd[0]=float(np.arctan(np.tan(x)*(1+.008*v*v)/(1+Ku*v*v)))
            elif steer_delay or steer_tau or Ku:
                sq.append(float(np.clip(cmd[0],-.48,.48)));x=sq[0]
                if steer_tau:lag[0]+=min(1.,.025/steer_tau)*(x-lag[0]);x=lag[0]
                cmd[0]=float(np.clip(x*(1+.008*v*v)/(1+Ku*v*v),-.48,.48))
            if on_step is not None:on_step(step,obs,raw,issued)
            tb=float(core.current_time);pb=prog
            raw,_,_,trunc,_=core.step(cmd)
            st=np.asarray(core.sim.agents[0].state,float)
            d,inside=guard.measure([[st[0],st[1],st[4]]]);c=float(d[0]) if inside[0] else 0.0
            if c<minclr:minclr=c;minat=(round(st[0],2),round(st[1],2),round(prog%L,1))
            obs=env.getObs(sensor.observe(raw,step+1)) if sensor is not None else env.getObs(raw)
            cur=pos(raw);dl=(cur-prev+L/2)%L-L/2;prev=cur;prog+=dl
            rows.append((tb-t0,st[0],st[1],st[3],cmd[0],cmd[1],c,prog,float(pspeed)))
            lap=len(cross)+1
            if lap<=laps and pb<lap*L<=prog:cross.append(tb-t0)
            if np.asarray(raw['collisions']).any():outcome='collision';break
            if len(cross)==laps:outcome='complete';break
            slow=slow+1 if st[3]<.05 else 0
            if slow>=80 and step>100:outcome='stalled';break
            if trunc:break
        Rr=np.array(rows);lp=np.diff(np.r_[0.,cross]).tolist()
        r=dict(map=name,seed=seed,outcome=outcome,laps_done=len(cross),lap_times_s=[round(x,2) for x in lp],
            lap23_median_s=float(np.median(lp[1:3])) if len(lp)==3 else None,min_clearance_m=float(minclr),min_clearance_at=minat,
            peak_speed=round(float(Rr[:,3].max()),2),mean_speed=round(float(Rr[:,3].mean()),2),progress_m=round(prog,1),track_m=round(L,1),
            ok7=bool(outcome=='complete' and minclr>=.07),steps=len(Rr))
        return r,(Rr if want_trace else None)
    finally:env.close()


def run_cond(spec,cond,seed,want_trace=False):
    kw=dict(CONDITIONS[cond]);r,Rr=drive(seed,make_policy(spec),want_trace=want_trace,**kw)
    r.update(condition=cond,condition_parameters=kw);return r,Rr


def _job(a):
    label,spec,cond,seed=a
    try:
        r,_=run_cond(spec,cond,seed);r.update(label=label);return r
    except Exception:return dict(label=label,condition=cond,seed=seed,outcome='error',traceback=traceback.format_exc(),progress_m=0.,laps_done=0)


def run_many(specs,conds,workers=20,seeds=None):
    from multiprocessing import get_context
    jobs=[(l,s,c,sd) for l,s in specs.items() for c in conds for sd in (seeds or seeds_for(c))]
    jobs.sort(key=lambda j:-(('1.5' in j[2])*2+('sysid' in j[2])))     # long episodes first
    out=[]
    with get_context('fork').Pool(int(workers),maxtasksperchild=4) as pool:
        for r in pool.imap_unordered(_job,jobs):out.append(r)
    return out


def summarize(results):
    T={}
    for r in results:T.setdefault(r['label'],{}).setdefault(r['condition'],[]).append(r)
    S={}
    for lab,C in T.items():
        for c,rr in C.items():
            rr=sorted(rr,key=lambda r:r['seed']);laps=[r['lap23_median_s'] for r in rr if r.get('lap23_median_s')]
            S.setdefault(lab,{})[c]=dict(runs=len(rr),complete=sum(r['outcome']=='complete' for r in rr),
                ok7=sum(bool(r.get('ok7')) for r in rr),progress_m=round(float(np.mean([r.get('progress_m',0) for r in rr])),1),
                min_clearance_m=round(min([r.get('min_clearance_m',0) for r in rr if r['outcome']=='complete'] or [0.]),3),
                lap=round(float(np.median(laps)),2) if laps else None,outcomes=[r['outcome'] for r in rr],
                errors=sum(r['outcome']=='error' for r in rr))
    return S


def table(S):
    lines=[]
    for lab,C in S.items():
        lines.append(lab+': '+' | '.join(f"{c} {v['complete']}/{v['runs']} lap {v['lap']} clr {v['min_clearance_m']} prog {v['progress_m']}" for c,v in C.items()))
    return '\n'.join(lines)


if __name__=='__main__':
    if sys.argv[1]=='run':
        out,workers,conds=sys.argv[2],int(sys.argv[3]),sys.argv[4]
        conds=ALL if conds=='all' else conds.split(',')
        specs=dict(x.split('=',1) for x in sys.argv[5:]);t0=time.time()
        res=run_many(specs,conds,workers);S=summarize(res)
        Path(out).write_text(json.dumps(dict(evaluator_sha256=source_sha(),specs=specs,summary=S,results=res,wall_s=time.time()-t0),indent=1,default=str))
        print(table(S));print('wall',round(time.time()-t0))
    else:
        d=json.loads(Path(sys.argv[2]).read_text());print(table(d['summary']))
