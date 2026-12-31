"""Sim: model 8 + teammate response compensation (same equations as response_compensation.py) as a policy wrapper.
run from src/f1tenth. python sim.py OUT.json WORKERS LAPS SEEDS(comma) JOBS.json   (JOBS: list of {label, plant:{...}, pol:{...}})"""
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
        self.k=0;self.h=None;self.lim=Lim();self.glim=Lim();self.d=0.;self.pv=None;self.out=None;self.lp=0.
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
        P=Pol(dict(pol,seed=seed));kw=dict(REAL);kw.update(plant);kw.setdefault('cap',6.)
        r,_=E88.drive(seed,P,laps=laps,max_steps=int(laps*3200+2000),**kw)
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
