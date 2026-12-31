"""99d COPY of hj_sim99a.py (99a file untouched). Only change: COMBOS gains K9 (8/4/4, BRIEF_99d_K9). Original 99a docstring:
99a COPY of hj_sim98a.py (98a file untouched; itself a copy of panel/m8comp/sim.py). Only change: COMBOS gains
K5 (8/2/4), K6 (8/3/5), K7 (8/4/6), K8 (8/5/6) of BRIEF_99_COMMON. Same TM scaling (x a/2, d/3) and harness cap rule as 98a/98j.
--- original 98a docstring follows ---
98a COPY of .local/hj/disposable/261204/panel/m8comp/sim.py (original untouched) for the limit combos of BRIEF_98_COMMON.
Changes vs the original (everything else is byte-identical code):
  * Pol: speed limiter / compensation guard Lim(acc, dec) from pol['acc'], pol['dec'] (default 2 / 3 = original),
         optional pol['tm_lon_scale'] = [fa, fd, ca, cd]: after reset, the env-default RANDOM LON of the episode (TM plant, lon None)
         is rebuilt with acceleration*fa, deceleration*fd, command_acceleration ca, command_deceleration cd (same draw, scaled).
  * job(): drive98 = verbatim copy of hj_eval_qual88.drive with the cap guard raised 6 -> 8 (vehicle target = clip(s*cmd, 0, cap)).
  * COMBOS / lon_combo / pol_combo helpers.
At K0 (6/2/3) the results must equal the original sim.py exactly (checked, progress.log).
run from src/f1tenth. python hj_sim98a.py OUT.json WORKERS LAPS SEEDS(comma) JOBS.json   (JOBS: list of {label, plant:{...}, pol:{...}})"""
import json,os,sys,math,time,traceback
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import numpy as np,torch
from collections import deque
import hj_eval_qual88 as E88
torch.set_num_threads(1)
M8=str(Path(E88.SRC).parents[1]/'.local/hj/261202/qual_eval/model8.ts')
COMP=dict(G=1.1110080989599023,O=0.025469051857294648,LD=0.06889337769905056,TAU=0.02,MC=.12,sg=0.9262546236733744,so=0.1)
REAL=dict(E88.REAL)
CL=E88._cl[:,:2];ARC=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.vstack([CL,CL[:1]]),axis=0),axis=1))];TL=float(ARC[-1])
def sof(xy):
    d=np.linalg.norm(CL[None]-xy[:,None],axis=2);return (ARC[d.argmin(1)]-.46)%TL
class Lim:
    def __init__(s,a=2.,d=3.):s.a=a;s.d=d;s.v=0.;s.t=None
    def up(s,target,now):
        if s.t is None:s.t=now;return s.v
        dt=min(now-s.t,.1);s.v=max(0.,s.v+min(s.a*dt,max(-s.d*dt,target-s.v)));s.t=now;return s.v
class Pol:
    def __init__(self,pol):
        self.p=dict(pol);self.m=torch.jit.load(self.p.get('model') or M8,map_location='cpu').eval();self.log=[]
    def bind(self,core,ctx):
        lon=self.p.get('lon')
        if lon:
            from f1tenth_gym.envs.longitudinal import LongitudinalResponse
            a=core.sim.agents[0];a.response_parameters=dict(lon);a.longitudinal_response=LongitudinalResponse(dict(lon),a.time_step)
        tls=self.p.get('tm_lon_scale')
        if tls and not lon:
            from f1tenth_gym.envs.longitudinal import LongitudinalResponse
            a=core.sim.agents[0];rp=dict(a.response_parameters);fa,fd,ca,cd=tls
            rp.update(acceleration=rp['acceleration']*fa,deceleration=rp['deceleration']*fd,command_acceleration=float(ca),command_deceleration=float(cd))
            a.response_parameters=rp;a.longitudinal_response=LongitudinalResponse(dict(rp),a.time_step)
        ac,dc=float(self.p.get('acc',2.)),float(self.p.get('dec',3.))
        self.k=0;self.h=None;self.lim=Lim(ac,dc);self.glim=Lim(ac,dc);self.d=0.;self.pv=None;self.out=None;self.lp=0.
        self.rng=np.random.default_rng(self.p.get('seed',0))
    def __call__(self,obs,vin,raw,ctx):
        p=self.p;now=self.k*.025;self.k+=1
        obs=np.asarray(obs,np.float32)
        dr=p.get('drop')
        if dr:
            new=obs[-1080:].copy()
            rm=dr['rmax']+self.rng.uniform(-dr.get('jit',.7),dr.get('jit',.7))
            far=(new>rm)&(self.rng.random(1080)<dr.get('p',.85))
            if dr.get('fill')=='interp':
                idx=np.arange(1080);g=~far
                new=np.interp(idx,idx[g],new[g]).astype(np.float32) if g.any() else new
            else:new[far]=dr.get('fill',30.)
            if self.h is None:self.h=deque([new]*4,maxlen=4)
            else:self.h.append(new)
            obs=np.concatenate(list(self.h))
        if p.get('clipr'):obs=np.minimum(obs,p['clipr'])
        with torch.inference_mode():a=self.m(torch.from_numpy(obs[None])).numpy().reshape(-1)
        st,sp=float(a[0]),float(a[1]);limit=p.get('limit',3.)
        cs=self.lim.up(min(sp,limit),now);nst=st;fst=st
        c=p.get('comp')
        if c:
            if self.pv is not None:
                rawd=min(4.,max(-4.,(st-self.pv)/.025));self.d+=(1-math.exp(-.025/c['TAU']))*(rawd-self.d)
            self.pv=st
            lead=c['LD']*self.d;gain=(c['G']-1)*st
            if c.get('db'):lead=math.copysign(max(0.,abs(lead)-c['db']),lead)
            if c.get('gs'):
                a0,a1=c['gs'];self.lp+=.25*(abs(st)-self.lp);w=min(1.,max(0.,(self.lp-a0)/(a1-a0)));lead*=w
                if c.get('gs_gain'):gain*=w
            corr=min(c['MC'],max(-c['MC'],gain+c['O']+lead))
            fst=min(.48,max(-.48,st+corr))
            if c.get('rate') and self.out is not None:
                fst=min(self.out+c['rate']*.025,max(self.out-c['rate']*.025,fst))
            self.out=fst
            tgt=min(limit,max(0.,c['sg']*cs+c['so'])) if cs>0 else 0.
            cs=self.glim.up(tgt,now) if cs>0 else 0.
        self.log.append((now,float(raw['poses_x'][0]),float(raw['poses_y'][0]),float(raw['poses_theta'][0]),float(raw['ang_vels_z'][0]),
                         float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0])),nst,fst,sp,cs))
        return fst,cs
# ---- 98a: limit combos (BRIEF_98_COMMON) -----------------------------------------------------------------------------------
COMBOS={'K0':(6.,2.,3.),'K1':(8.,2.,3.),'K2':(6.,3.,4.),'K3':(8.,3.,4.),'K4':(8.,4.,5.),'K5':(8.,2.,4.),'K6':(8.,3.,5.),'K7':(8.,4.,6.),'K8':(8.,5.,6.),'K9':(8.,4.,4.)}   # 99a: K5-K8 added; 99d: K9 (8/4/4)
def lon_combo(c):
    cap,a,d=COMBOS[c];return dict(acceleration=a,deceleration=d,time_constant=.18,delay=.075,command_acceleration=a,command_deceleration=d)
def tm_scale(c):
    cap,a,d=COMBOS[c];return None if c=='K0' else [a/2.,d/3.,a,d]
def pol_combo(c,pn,model,**extra):
    """judged form of a TS under combo c on plant pn (TM: env-default random LON, scaled; others: combo LON)."""
    cap,a,d=COMBOS[c];p=dict(model=model,limit=cap,comp=None,drop=dict(rmax=9.5),acc=a,dec=d,**extra)
    if pn=='TM':
        if tm_scale(c):p['tm_lon_scale']=tm_scale(c)
    else:p['lon']=lon_combo(c)
    return p
from hj_eval_qual88 import MAP,ENV,STUCK_V,STUCK_WINDOWS,_cl


def drive98(seed,policy,cap=6.,k=1.,b=0.,delay=0,s=1.,stuck=False,name=MAP,max_steps=30000,Ku=0.,steer_delay=0,steer_tau=0.,act='87',
          laps=3,start_pose=None,on_step=None,want_trace=False):
    from hj_collect_cnn_recovery_data import config_for
    from utils.env import F1Wrapper
    from utils.experiment import apply_experiment
    from utils.rule_based import nearest_point_on_trajectory
    from utils.racing_clearance import RasterBodyClearance
    from utils.policy_evaluation import ScanObservation
    if cap>8.:raise ValueError('cap above 8')   # 98a: guard 6 -> 8 (BRIEF_98_COMMON: cap never above 8)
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




def hp(y):
    from scipy import signal
    return y-signal.savgol_filter(y,41,2)
def metrics(L):
    L=np.array(L);s=sof(L[:,1:3]);m=(s>=2)&(s<=13)&(L[:,0]>3)
    out=dict(v_mean=round(float(L[:,5].mean()),3),v_max=round(float(L[:,5].max()),2),sat=round(float((np.abs(L[:,7])>=.4799).mean()),3))
    # contiguous straight passes
    idx=np.where(m)[0];H=[];N=[];F=[];V=[];P=[];Y=[]
    if len(idx)>50:
        for seg in np.split(idx,np.where(np.diff(idx)>1)[0]+1):
            if len(seg)<60:continue
            th=np.unwrap(L[seg,3]);H.append(hp(th));N.append(hp(L[seg,6]));F.append(hp(L[seg,7]));V.append(L[seg,5]);P.append(L[seg,8]);Y.append(L[seg,4]-np.mean(L[seg,4]))
        if H:
            rms=lambda a:round(float(np.sqrt(np.mean(np.concatenate(a)**2))),4)
            out.update(st_head=rms(H),st_nst=rms(N),st_fst=rms(F),st_yaw=rms(Y),st_v=round(float(np.concatenate(V).mean()),2),st_psp=round(float(np.concatenate(P).mean()),2),
                       st_early_psp=round(float(np.mean([p[:60].mean() for p in P])),2))
    return out
def job(a):
    label,plant,pol,seed,laps=a
    try:
        P=Pol(dict(pol,seed=seed));kw=dict(REAL);kw.update(plant);kw.setdefault('cap',max(6.,float(pol.get('limit',6.))))   # 98a: harness cap = combo cap (limit 8); limit <= 6 -> 6 as the original
        r,_=drive98(seed,P,laps=laps,max_steps=int(laps*3200+2000),**kw)
        r.update(label=label,plant=plant,pol=pol,**metrics(P.log));return r
    except Exception:return dict(label=label,seed=seed,outcome='error',tb=traceback.format_exc())
def summarize(res):
    S={}
    for r in res:S.setdefault(r['label'],[]).append(r)
    rows=[]
    for l,rr in S.items():
        comp=[r for r in rr if r['outcome']=='complete'];laps=[x for r in comp for x in r['lap_times_s'][1:]]
        md=lambda k:round(float(np.median([r[k] for r in rr if k in r])),4) if any(k in r for r in rr) else None
        rows.append(dict(label=l,done='%d/%d'%(len(comp),len(rr)),laps=[r.get('laps_done') for r in rr],lap=round(float(np.median(laps)),2) if laps else None,
            minclr=round(min(r.get('min_clearance_m',0) for r in rr)*100,1),fail=[r.get('min_clearance_at') for r in rr if r['outcome']!='complete'][:3],
            **{k:md(k) for k in ('v_max','sat','st_head','st_nst','st_fst','st_v','st_psp','st_early_psp')}))
    return rows
if __name__=='__main__':
    out,workers,laps=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);seeds=[int(x) for x in sys.argv[4].split(',')]
    jobs=json.loads(Path(sys.argv[5]).read_text());t0=time.time()
    from multiprocessing import get_context
    J=[(j['label'],j.get('plant',{}),j.get('pol',{}),s,laps) for j in jobs for s in seeds]
    with get_context('fork').Pool(workers,maxtasksperchild=4) as pool:res=list(pool.imap_unordered(job,J))
    for r in res:
        if r['outcome']=='error':print(r['tb'])
    S=summarize(res);S.sort(key=lambda r:[j['label'] for j in jobs].index(r['label']))
    Path(out).write_text(json.dumps(dict(summary=S,results=res,wall=time.time()-t0),indent=1,default=str))
    for r in S:print(json.dumps(r,ensure_ascii=False))
    print('wall',round(time.time()-t0))
