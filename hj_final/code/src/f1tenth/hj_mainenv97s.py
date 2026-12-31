"""97s main-sim environment (simulation only; BRIEF_97_RULES_v2 item 1: G1-main yardstick). NEW file, nothing existing modified.

Step-wise copy of origin/main (fc62e01) src/f1tenth/utils/policy_evaluation.episode() on Qualifying_20261201 with
configs/experiment_qualifying_6mps.yaml via train_small_map_policy.configuration(): nominal gym single-track (legacy steering, steer buffer),
LON response acc 2 / dec 3 / tc .25 / delay .10 with the yaml's per-episode randomisation ranges, command slew 2/3, cap 6, lidar offset .13,
no scan delay, no k/b/s/Ku plant mapping, no node speed limiter (the LON command slew 2/3 plays that role, exactly as in main).
The code of main is imported from the read-only copy .local/hj/disposable/261204/finetune/main_src (== origin/main for every file used,
sha1 checked in progress.log); this module rewires sys.path so `utils` / `f1tenth_gym` resolve to that copy -> import it FIRST, in a
process that does not use the local hj_env97s (different `utils`).
Policy side = exactly main's policy_action(): TS output (float32) -> normalised with the TS metadata -> clip -> unnormalised.
Extra (not in main, does not change dynamics): lap-crossing times (progress >= k * L), body clearance (RasterBodyClearance copy, exact)
and EDT fast clearance + swept-body intrusion, reward and training-only terminations (same definitions as hj_env97s), flying starts.
CLI: python hj_mainenv97s.py verify OUT.json TS SEEDS LAPS  (main episode() vs MainEnv, same TS)"""
import os,sys,math,json,random
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[_k]='1'
from pathlib import Path
_HERE=Path(__file__).resolve().parent;REPO=_HERE.parents[1]
MAIN=REPO/'.local/hj/disposable/261204/finetune/main_src/src/f1tenth'
if 'utils' in sys.modules and not str(getattr(sys.modules['utils'],'__file__','')).startswith(str(MAIN)):
    raise ImportError('hj_mainenv97s must be imported before any local utils module')
_drop={str(_HERE),str(_HERE/'installation'),'','.','installation'}
sys.path[:]=[str(MAIN),str(MAIN/'installation')]+[p for p in sys.path if p not in _drop and not p.startswith(str(_HERE)+'/installation')]
sys.path.append(str(_HERE))          # for importing other hj_* modules that are pure (no utils): e.g. hj_sac97s
from copy import deepcopy
from collections import deque
import numpy as np
MAP='Qualifying_20261201'
_ARGS=None


def main_args(laps=10):
    global _ARGS
    if _ARGS is None:
        from train_small_map_policy import configuration
        from utils.expert_config import ROOT
        _ARGS=configuration(ROOT/'configs/experiment_qualifying_6mps.yaml')
    a=deepcopy(_ARGS);a.evaluation_laps=laps;return a


CL=np.loadtxt(MAIN/'installation/maps'/MAP/(MAP+'_centerline.csv'),delimiter=',')
WR=CL[:,2];WL=CL[:,3];_C=CL[:,:2];_CLOSED=np.vstack([_C,_C[:1]])
ARC=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(_CLOSED,axis=0),axis=1))];TL=float(ARC[-1])


def _curv():
    p=_C;n=len(p);k=np.zeros(n)
    for i in range(n):
        a,b,c=p[i-2],p[i],p[(i+2)%n];ab=b-a;bc=c-b;cr=ab[0]*bc[1]-ab[1]*bc[0]
        k[i]=2*cr/(np.linalg.norm(ab)*np.linalg.norm(bc)*np.linalg.norm(c-a)+1e-9)
    return np.convolve(np.r_[k[-2:],k,k[:2]],np.ones(5)/5,'valid')
KAPPA=_curv();LOOK=np.array([.5,1.,1.5,2.,3.,4.,5.,6.,8.,10.])


class RasterBodyClearance:
    """verbatim copy of local utils/racing_clearance.RasterBodyClearance (exact body-to-raster clearance)."""
    def __init__(self,bitmap,origin,resolution,length=.57,width=.29):
        import shapely
        self.shapely=shapely
        free=np.asarray(bitmap)>128
        edges=np.diff(np.pad(free.astype(np.int8),((0,0),(1,1))),axis=1)
        y0,x0=np.where(edges==1);y1,x1=np.where(edges==-1)
        if not len(y0) or not np.array_equal(y0,y1):raise ValueError('Invalid raster road runs')
        ox,oy=origin[:2];r=float(resolution)
        rectangles=shapely.box(ox+x0*r,oy+y0*r,ox+x1*r,oy+(y0+1)*r)
        self.road=shapely.union_all(rectangles);self.boundary=self.road.boundary
        self.local=np.array([[-length/2,-width/2],[length/2,-width/2],[length/2,width/2],[-length/2,width/2]],dtype=float)
    def measure(self,poses):
        shapely=self.shapely
        poses=np.asarray(poses,dtype=float).reshape(-1,3)
        c=np.cos(poses[:,2,None]);s=np.sin(poses[:,2,None]);x=self.local[:,0];y=self.local[:,1]
        corners=np.stack([poses[:,0,None]+c*x-s*y,poses[:,1,None]+s*x+c*y],axis=-1)
        bodies=shapely.polygons(corners);inside=shapely.covers(self.road,bodies);distances=shapely.distance(self.boundary,bodies)
        return np.where(inside,distances,0.),inside


class FastClear:
    """same as hj_env97s.FastClear (copied; that module imports local utils)."""
    def __init__(self,bitmap,origin,res,length=.57,width=.29,ds=.02):
        from scipy.ndimage import distance_transform_edt
        free=np.asarray(bitmap)>128;self.free=free;self.ox,self.oy=float(origin[0]),float(origin[1]);self.r=float(res)
        self.edt=distance_transform_edt(free).astype(np.float32)*self.r;H,W=free.shape;self.H,self.W=H,W
        L2,W2=length/2,width/2;pts=[]
        for (x0,y0),(x1,y1) in (((-L2,-W2),(L2,-W2)),((L2,-W2),(L2,W2)),((L2,W2),(-L2,W2)),((-L2,W2),(-L2,-W2))):
            n=max(2,int(math.ceil(math.hypot(x1-x0,y1-y0)/ds)))
            for t in np.arange(n)/n:pts.append((x0+t*(x1-x0),y0+t*(y1-y0)))
        self.loc=np.array(pts)
    def body(self,x,y,yaw):
        c,s=math.cos(yaw),math.sin(yaw);L=self.loc;return np.c_[x+c*L[:,0]-s*L[:,1],y+s*L[:,0]+c*L[:,1]]
    def clear_pts(self,P):
        px=(P[:,0]-self.ox)/self.r;py=(P[:,1]-self.oy)/self.r;ci=np.floor(px).astype(int);ri=np.floor(py).astype(int)
        ok=(ci>=0)&(ci<self.W)&(ri>=0)&(ri<self.H)
        if not ok.all() or not self.free[ri,ci].all():return 0.,True
        u=px-.5;v=py-.5;c0=np.clip(np.floor(u).astype(int),0,self.W-2);r0=np.clip(np.floor(v).astype(int),0,self.H-2)
        fu=np.clip(u-c0,0,1);fv=np.clip(v-r0,0,1);E=self.edt
        d=(E[r0,c0]*(1-fu)*(1-fv)+E[r0,c0+1]*fu*(1-fv)+E[r0+1,c0]*(1-fu)*fv+E[r0+1,c0+1]*fu*fv)-.5*self.r
        return float(max(0.,d.min())),False
    def swept(self,p0,p1,n=3):
        best=9.;hit=False;dyaw=(p1[2]-p0[2]+math.pi)%(2*math.pi)-math.pi
        for j in range(1,n+1):
            f=j/n;c,h=self.clear_pts(self.body(p0[0]+f*(p1[0]-p0[0]),p0[1]+f*(p1[1]-p0[1]),p0[2]+f*dyaw));best=min(best,c);hit=hit or h
        return best,hit


RW=dict(c_dst=.1,w_wall=.2,wall=.06,near=.015,pen=20.,c_rev=1.)
META=dict(max_steer=.48,min_speed=1.,max_speed=6.)      # model 8 / X9 / 97s TS metadata contract


def sample_plant(rng,*a,**k):
    return 'MAIN',{},None


def lon_for(pn):return None


class MainEnv:
    def __init__(self):self.env=None
    def close(self):
        if self.env is not None:self.env.close();self.env=None
    def reset(self,seed,plant=None,limit=6.,lon=None,drop=None,laps=10,max_steps=None,start=None,exact_clr=False,rw=None,cap=6.,train_term=True,mode='cl_grid_static'):
        from utils.env import F1Wrapper,unnormalize_speed
        from utils.rule_based import nearest_point_on_trajectory
        self._unn=unnormalize_speed;self._near=nearest_point_on_trajectory
        self.close()
        config=main_args(laps);config.seed,config.reset_config=seed,{'type':mode}
        if max_steps:config.max_episode_steps=int(max_steps)
        random.seed(seed);np.random.seed(seed)
        self.config=config;self.laps=int(config.evaluation_laps);self.strict=bool(config.get('full_progress_completion',False))
        self.limit=float(limit);self.rw=dict(RW,**(rw or {}));self.train_term=train_term
        if self.limit<6.:raise ValueError('main evaluator has no speed limiter; cap < 6 is not the main yardstick')
        env=F1Wrapper(config,[MAP]);self.env=env
        observation,info=env.reset(options={'map':MAP})
        core=env.unwrapped;self.core=core
        if start is not None:
            poses=core.sim.agent_poses.copy();poses[0,:3]=self._start_pose(start)
            observation,info=env.reset(options={'map':MAP,'poses':poses})
            if start.get('v0',0.)>0:self._flying(float(start['v0']))
        self.lon=core.sim.agents[0].response_parameters
        center=np.column_stack([core.track.centerline.xs,core.track.centerline.ys]).astype(np.float64)
        self.center=np.vstack([center,center[0]]);self.arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(self.center,axis=0),axis=1))]
        self.length=float(self.arc[-1])
        track=core.track;self.fc=FastClear(track.occupancy_map,track.spec.origin,track.spec.resolution)
        st0=core.sim.agents[0].state;self.fclr=self.fc.clear_pts(self.fc.body(st0[0],st0[1],st0[4]))[0]
        self.guard=RasterBodyClearance(track.occupancy_map,track.spec.origin,track.spec.resolution) if exact_clr else None
        self.raw=info['obs_dict'];self.previous=self._progress(self.raw);self.prog=0.;self.cross=[];self.step_i=0
        self.minclr=np.inf;self.minat=None;self.fminclr=np.inf;self.n_intr=0;self.outcome=None;self.done=False
        self.pst=0.;self.psp=0.;self.log=[];self.prev=self.previous
        self.max_steps=int(config.max_episode_steps)
        return np.asarray(observation,np.float32)
    def _start_pose(self,start):
        s=float(start['s'])%TL;i=int(np.searchsorted(ARC,s,side='right')-1);i=min(i,len(_C)-1)
        a=_CLOSED[i];b=_CLOSED[i+1];f=(s-ARC[i])/max(1e-9,ARC[i+1]-ARC[i]);p=a+f*(b-a);t=b-a;t=t/np.linalg.norm(t)
        nrm=np.array([-t[1],t[0]]);p=p+float(start.get('d',0.))*nrm;yaw=math.atan2(t[1],t[0])+float(start.get('dyaw',0.))
        return np.array([p[0],p[1],yaw])
    def _flying(self,v0):
        a=self.core.sim.agents[0];a.state[3]=v0;lr=a.longitudinal_response
        if lr is not None:lr.command=v0;lr.first=False;lr.queue=deque([v0]*lr.delay_steps)
    def _progress(self,raw):
        _,_,fraction,index=self._near(np.array([raw['poses_x'][0],raw['poses_y'][0]],dtype=np.float64),self.center)
        return float(self.arc[index]+fraction*(self.arc[index+1]-self.arc[index]))
    def priv(self):
        a=self.core.sim.agents[0];st=np.asarray(a.state,float);raw=self.raw
        p=np.array([raw['poses_x'][0],raw['poses_y'][0]]);q,d,fr,i=self._near(p,_CLOSED);s=float(ARC[i]+fr*(ARC[i+1]-ARC[i]))
        t=_CLOSED[i+1]-_CLOSED[i];t=t/np.linalg.norm(t);dv=p-q;lat=float(t[0]*dv[1]-t[1]*dv[0])
        hd=(st[4]-math.atan2(t[1],t[0])+math.pi)%(2*math.pi)-math.pi
        ks=np.interp((s+LOOK)%TL,ARC[:-1],KAPPA,period=TL);wr=float(np.interp(s,ARC[:-1],WR,period=TL));wl=float(np.interp(s,ARC[:-1],WL,period=TL))
        lr=a.longitudinal_response;lc=lr.command if lr is not None else st[3];L=self.lon or {}
        v=[st[3]/6.,st[5]/5.,st[6],st[2]/.6,lc/6.,lc/6.,lat,hd,wr/2.,wl/2.,math.cos(2*math.pi*s/TL),math.sin(2*math.pi*s/TL),
           (st[0]-10.)/10.,(st[1]-5.)/10.,math.cos(st[4]),math.sin(st[4]),self.pst/.48,self.pst/.48,self.pst/.48,self.pst/.48,self.psp/6.,
           min(self.fclr,.3)/.3,L.get('acceleration',2.)-2.,L.get('deceleration',3.)-3.,L.get('time_constant',.25)*4-1.,L.get('delay',.1)*10-1.,0.,0.,0.,1.]
        return np.r_[np.array(v,np.float32),(ks*.5).astype(np.float32)]
    def step(self,st_pol,sp_pol):
        """st_pol, sp_pol: the TS output (float32 like main's _ACTOR(...).numpy()). Returns obs, reward, terminal, truncated, info."""
        physical=np.array([st_pol,sp_pol],dtype=np.float32);contract=META
        normalized=np.array([physical[0]/contract['max_steer'],2.*(physical[1]-contract['min_speed'])/(contract['max_speed']-contract['min_speed'])-1.])
        action=np.clip(normalized,-1.,1.)
        config=self.config;core=self.core;rw=self.rw
        phys=np.array([action[0]*config.max_steer,self._unn(action[1],config.min_speed,config.max_speed)])
        a0=core.sim.agents[0];p0=(float(a0.state[0]),float(a0.state[1]),float(a0.state[4]))
        now=float(core.current_time);rawb=self.raw
        self.log.append((now,float(rawb['poses_x'][0]),float(rawb['poses_y'][0]),float(rawb['poses_theta'][0]),float(rawb['ang_vels_z'][0]),
                         float(a0.state[3]),float(phys[0]),float(phys[0]),float(phys[1]),float(phys[1])))
        raw,_,terminated,truncated,info=core.step(phys);self.raw=raw
        observation=self.env.getObs(raw);self.step_i+=1
        st=np.asarray(core.sim.agents[0].state,float)
        if self.guard is not None:
            d,inside=self.guard.measure([[st[0],st[1],st[4]]]);c=float(d[0]) if inside[0] else 0.
            if c<self.minclr:self.minclr=c;self.minat=(round(st[0],2),round(st[1],2),round(self.prog%self.length,1))
        if self.train_term:ns=3
        else:ns=max(3,int(math.ceil((math.hypot(st[0]-p0[0],st[1]-p0[1])+abs((st[4]-p0[2]+math.pi)%(2*math.pi)-math.pi)*.33)/.01)))
        fclr,hit=self.fc.swept(p0,(st[0],st[1],st[4]),ns);self.fclr=fclr;self.fminclr=min(self.fminclr,fclr);self.n_intr+=int(hit)
        current=self._progress(raw);delta=(current-self.previous+self.length/2.)%self.length-self.length/2.
        self.prog+=delta;self.previous=current;self.prev=current
        while len(self.cross)<self.laps and self.prog>=(len(self.cross)+1)*self.length:self.cross.append(float(core.current_time))
        collision=bool(core.collisions[0])
        reached=(self.strict and self.prog>=self.laps*self.length) or (not self.strict and self.laps>1 and self.prog>=self.laps*self.length-.5)
        reason=None;term=False
        if collision:reason='collision';term=True
        elif reached:reason='complete'
        elif truncated:reason='trunc'
        elif terminated and self.laps==1 and not self.strict:reason='checkpoint'
        tr=False
        if reason is None and self.train_term:
            if hit:tr=True;reason='intrusion'
            elif fclr<rw['near']:tr=True;reason='near'
            elif abs(delta)>.6:tr=True;reason='jump'
        if reason is None and self.step_i>=self.max_steps:reason='maxsteps'
        r=delta if delta>=0 else rw['c_rev']*delta
        r-=rw['c_dst']*abs(float(phys[0])-self.pst)
        if fclr<rw['wall']:r-=rw['w_wall']*(rw['wall']-fclr)/rw['wall']
        if term or tr:r-=rw['pen']
        self.pst,self.psp=float(phys[0]),float(phys[1])
        self.done=reason is not None;self.outcome=reason
        return np.asarray(observation,np.float32),float(r),bool(term or tr),bool(self.done and not (term or tr)),dict(reason=reason,v=float(st[3]),clr=fclr,dl=delta)
    def result(self):
        lp=np.diff(np.r_[0.,self.cross]).tolist()
        oc={'complete':'complete','collision':'collision'}.get(self.outcome,'timeout')
        r=dict(outcome=oc,reason=self.outcome,laps_done=len(self.cross),lap_times_s=[round(x,3) for x in lp],progress_m=round(self.prog,2),
               elapsed_s=float(self.core.current_time),steps=self.step_i,min_clearance_m=float(self.minclr) if self.guard is not None else None,
               min_clearance_at=self.minat,fast_min_clearance_m=float(self.fminclr),swept_intrusions=int(self.n_intr),lon=self.lon)
        r.update(wobble(self.log));return r


def wobble(L):
    """straight-segment steering oscillation (BRIEF_97_RULES_v2 item 3): straight s 2-13 (sim.py convention: centerline arc - .46),
    issued steering minus its 0.5 s moving average -> RMS, and sign changes per second of that residual; plus the old hp-savgol stats."""
    if len(L)<100:return {}
    L=np.array(L);xy=L[:,1:3];d=np.linalg.norm(_C[None]-xy[:,None],axis=2);s=(ARC[:-1][d.argmin(1)]-.46)%TL
    m=(s>=2)&(s<=13)&(L[:,0]>3);idx=np.where(m)[0];R=[];SC=[];T=0.
    if len(idx)<50:return {}
    for seg in np.split(idx,np.where(np.diff(idx)>1)[0]+1):
        if len(seg)<60:continue
        y=L[seg,7];k=20;ma=np.convolve(np.r_[np.full(k//2,y[0]),y,np.full(k-1-k//2,y[-1])],np.ones(k)/k,'valid');h=y-ma
        R.append(h);SC.append(int(np.sum(np.diff(np.sign(h[np.abs(h)>1e-4]))!=0)));T+=len(seg)*.025
    if not R:return {}
    return dict(osc_rms=round(float(np.sqrt(np.mean(np.concatenate(R)**2))),5),osc_flips_hz=round(sum(SC)/max(T,1e-6),2))


class TSPolicy:
    def __init__(self,path):
        import torch;torch.set_num_threads(1);self.torch=torch;self.m=torch.jit.load(str(path),map_location='cpu').eval()
    def __call__(self,obs):
        with self.torch.inference_mode():a=self.m(self.torch.from_numpy(np.asarray(obs,np.float32)[None])).numpy().reshape(-1)
        return a[0],a[1]


def rollout(policy,seed,laps=10,exact_clr=True,mode='cl_grid_static',max_steps=None):
    E=MainEnv();obs=E.reset(seed,laps=laps,exact_clr=exact_clr,train_term=False,mode=mode,max_steps=max_steps)
    try:
        while not E.done:
            st,sp=policy(obs);obs,*_=E.step(st,sp)
        res=E.result();res['seed']=seed;return res
    finally:E.close()


def _main_job(a):
    ts,seed,laps=a
    import utils.policy_evaluation as PE
    PE.initialize_policy(ts,None);args=main_args(laps)
    return PE.episode((args,MAP,'cl_grid_static',seed,None))


def _mine_job(a):
    ts,seed,laps=a;return rollout(TSPolicy(ts),seed,laps=laps,exact_clr=False)


if __name__=='__main__':
    if sys.argv[1]=='verify':
        from multiprocessing import get_context
        out,ts=sys.argv[2],sys.argv[3];seeds=[int(x) for x in sys.argv[4].split(',')];laps=int(sys.argv[5])
        J=[(ts,s,laps) for s in seeds]
        with get_context("spawn").Pool(int(os.environ.get("NW","2"))) as p:
            A=p.map_async(_main_job,J);B=p.map_async(_mine_job,J);A=A.get();B=B.get()
        R=[]
        for a,b in zip(A,B):
            same=dict(steps=a['steps']==b['steps'],elapsed=abs(a['elapsed_s']-b['elapsed_s'])<1e-9,progress=abs(a['forward_progress_m']-b['progress_m'])<.01,
                      outcome=a['outcome']==b['outcome'],lon=a['longitudinal_response']==b['lon'])
            R.append(dict(seed=a['seed'],same=same,main=dict(steps=a['steps'],elapsed=a['elapsed_s'],prog=a['forward_progress_m'],outcome=a['outcome'],lon=a['longitudinal_response'],err=a.get('error')),
                          mine=dict(steps=b['steps'],elapsed=b['elapsed_s'],prog=b['progress_m'],outcome=b['outcome'],laps=b['lap_times_s'],lon=b['lon'])))
        json.dump(R,open(out,'w'),indent=1,default=str)
        for r in R:print(json.dumps(r,default=str))


def _dev_job(a):
    ts,seed,laps,exact=a;return dict(rollout(TSPolicy(ts),seed,laps=laps,exact_clr=exact),ts=str(ts))


def dev(out,tss,seeds,laps=10,exact=True,nw=1):
    """D1-main (progress.log 20:50 rule): per TS, seeds, 10 laps, cl_grid_static; summary = done, lap median (laps 2-10, all seeds),
    min clearance (exact step) and swept approx (fast - 0.6 cm), intrusions, oscillation."""
    from multiprocessing import get_context
    J=[(t,s,laps,exact) for t in tss for s in seeds]
    with get_context('spawn').Pool(nw) as p:R=p.map(_dev_job,J)
    S=[]
    for t in tss:
        rr=[r for r in R if r['ts']==str(t)];comp=[r for r in rr if r['outcome']=='complete'];L=[x for r in comp for x in r['lap_times_s'][1:]]
        S.append(dict(ts=str(t),name=Path(t).stem,done=f'{len(comp)}/{len(rr)}',lap=round(float(np.median(L)),3) if L else None,
                      lap_max=round(float(np.max(L)),3) if L else None,
                      minclr=round(min((r['min_clearance_m'] if r['min_clearance_m'] is not None else 9.) for r in rr)*100,1),
                      swept=round(min(r['fast_min_clearance_m'] for r in rr)*100-.6,1),intr=sum(r['swept_intrusions'] for r in rr),
                      osc_rms=round(float(np.median([r.get('osc_rms',np.nan) for r in rr])),5),osc_flips_hz=round(float(np.median([r.get('osc_flips_hz',np.nan) for r in rr])),2),
                      fail=[(r['seed'],r['reason'],r['progress_m']) for r in rr if r['outcome']!='complete']))
    json.dump(dict(summary=S,results=R),open(out,'w'),indent=1,default=str)
    for x in S:print(json.dumps(x))
    return S


if __name__=='__main__' and sys.argv[1]=='dev':
    # python hj_mainenv97s.py dev OUT.json TS[,TS] SEEDS [LAPS] ; env NW workers
    dev(sys.argv[2],sys.argv[3].split(','),[int(x) for x in sys.argv[4].split(',')],int(sys.argv[5]) if len(sys.argv)>5 else 10,nw=int(os.environ.get('NW','1')))
