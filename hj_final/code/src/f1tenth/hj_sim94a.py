"""94a sim tools (simulation only; brief .local/hj/261204/BRIEF_94a_main.md). NEW file; nothing existing is modified.
Policy wrapper P94 = the gate harness .local/hj/disposable/261204/panel/m8comp/sim.py Pol (imported read-only as module `sim`) with the
same drop injection / clip / speed limiter (Lim a2 d3) / teammate response compensation equations, plus:
  * driver 'teacher' (privileged hj_teacher89.Teacher89, knows the plant ctx) or a TorchScript file (judged form),
  * teacher labelling of every step for DAgger (raw teacher command u*, v* = what the teacher wants AFTER compensation, i.e. into the
    plant's command input) and per-step beta mixing; recording of the model-input newest frame (after drop + 10 m clamp, avgpool4).
Label forms: OFF (no compensation): y = (u*, v*).   ON (compensation in the loop): static inverse of the compensation
  fst = G*st + O (+ lead LD*d, ignored in the label), tgt = sg*cs + so  ->  y = ((u*-O)/G, (v*-so)/sg).
Plants: the 12/4 unified plant PF and the gen_jobs.py gate2 set (copied constants, gen_jobs.py is a CLI script).
CLI (cwd src/f1tenth): python hj_sim94a.py OUT.json WORKERS LAPS SEEDS JOBS.json   (JOBS like sim.py, pol may have driver='teacher', tp=...)"""
import json,os,sys,math,time,traceback
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[_k]='1'
from pathlib import Path
from collections import deque
import numpy as np,torch
SRC=Path(__file__).resolve().parent;REPO=SRC.parents[1]
sys.path.insert(0,str(REPO/'.local/hj/disposable/261204/panel/m8comp'))
import sim as S          # gate harness module (read only)
import hj_eval_qual88 as E88
torch.set_num_threads(1)

C=dict(S.COMP)           # == gen_jobs.py C
LON=dict(acceleration=2.,deceleration=3.,time_constant=.18,delay=.075,command_acceleration=2.,command_deceleration=3.)
PF=dict(k=1.30,b=-.025,Ku=.09,steer_delay=0,steer_tau=.04,s=1.07)
PC=dict(PF,steer_delay=1)
TM=dict(Ku=.025,k=1.12,steer_delay=1,b=-.02,s=1.06)
GATE={'PF':PF,'Ku.08':dict(PF,Ku=.08),'s1.08':dict(PF,s=1.08),'s1.04':dict(PF,s=1.04),'PC':PC,'PCtau.06':dict(PC,steer_tau=.06),
      'k1.35':dict(PF,k=1.35),'TM':TM}
WORST=dict(PC,steer_tau=.06,s=1.08,Ku=.10,k=1.25)
M8C10=str(SRC/'results/hj/261204/92_m8clip/driving_policy_m8_clip10.ts')
CLIP=10.;FLOOR=1.1;MAXS=.48;VMIN=1.;VMAX=6.


def lon_for(pn):return None if pn=='TM' else dict(LON)


def label_on(u,v):
    """static inverse of the compensation (label for the compensation-in-the-loop student)."""
    return float(np.clip((u-C['O'])/C['G'],-MAXS,MAXS)),float((v-C['so'])/C['sg'])


A_LP=1.-math.exp(-.025/(C['LD']/C['G']))     # 'on_lp': the lead LD*d of the compensation is cancelled by a first-order low-pass
                                              # tau = LD/G (G y + LD y' = u*-O  =>  y = lowpass((u*-O)/G, LD/G))
def lowpass_on(u):
    """label sequence (one episode, time order) for the 'on_lp' form: low-pass of the static inverse."""
    x=(np.asarray(u,np.float64)-C['O'])/C['G'];y=np.empty_like(x);yl=x[0]
    for i,xi in enumerate(x):yl=yl+A_LP*(xi-yl);y[i]=yl
    return np.clip(y,-MAXS,MAXS)


def norm(st,sp):
    return np.clip([st/MAXS,2.*(sp-VMIN)/(VMAX-VMIN)-1.],-1.,1.).astype(np.float32)


def pool_new(frame):
    """newest raw frame (1080) -> model input after the 10 m clamp: avgpool4(clamp(x,0,10)) (270,) float16."""
    return np.minimum(np.maximum(np.asarray(frame,np.float32),0.),CLIP).reshape(270,4).mean(1).astype(np.float16)


class P94:
    """pol keys: model (TS path) | driver='teacher'; tp (teacher params dict, for driver teacher or labelling); label (bool);
    beta (prob teacher applies per step); limit; comp; drop; lon; clipr; pred_extra (teacher prediction frames added)."""
    def __init__(self,pol):
        self.p=dict(pol);self.log=[];self.rec=None
        self.m=None if self.p.get('driver')=='teacher' else torch.jit.load(self.p.get('model') or M8C10,map_location='cpu').eval()
    def bind(self,core,ctx):
        lon=self.p.get('lon')
        if lon:
            from f1tenth_gym.envs.longitudinal import LongitudinalResponse
            a=core.sim.agents[0];a.response_parameters=dict(lon);a.longitudinal_response=LongitudinalResponse(dict(lon),a.time_step)
        self.k=0;self.h=None;self.lim=S.Lim();self.glim=S.Lim();self.d=0.;self.pv=None;self.out=None;self.lp=0.
        self.rng=np.random.default_rng(self.p.get('seed',0));self.mix=np.random.default_rng(self.p.get('seed',0)+7)
        self.t=None;self.ylp=None
        if self.p.get('driver')=='teacher' or self.p.get('label'):
            import hj_teacher94a as T
            tctx=dict(ctx);tctx['steer_delay']=int(tctx.get('steer_delay',0))+int(self.p.get('pred_extra',0))
            self.t=T.Teacher94(core.track,tctx,self.p['tp'])          # == Teacher89 when tp has no 'work_long'
        if self.p.get('label'):self.rec={k:[] for k in ('scan','u','v','applied','pose','vel','out')}
    def __call__(self,obs,vin,raw,ctx):
        p=self.p;now=self.k*.025;self.k+=1
        obs=np.asarray(obs,np.float32)
        dr=p.get('drop')
        if dr:
            new=obs[-1080:].copy()
            rm=dr['rmax']+self.rng.uniform(-dr.get('jit',.7),dr.get('jit',.7))
            far=(new>rm)&(self.rng.random(1080)<dr.get('p',.85))
            new[far]=dr.get('fill',30.)
            if self.h is None:self.h=deque([new]*4,maxlen=4)
            else:self.h.append(new)
            obs=np.concatenate(list(self.h))
        if p.get('clipr'):obs=np.minimum(obs,p['clipr'])
        comp=p.get('comp')
        tu=tv=None
        if self.t is not None:
            tu,tv=self.t.act(raw)
            x=(tu-C['O'])/C['G'];self.ylp=x if self.ylp is None else self.ylp+A_LP*(x-self.ylp)   # tracked every step (on_lp label)
        applied=False
        if p.get('driver')=='teacher' or (p.get('label') and self.mix.random()<p.get('beta',0.)):
            st,sp=(label_on(tu,tv) if comp else (tu,tv));applied=True
            if comp and p.get('on_lp'):st=float(np.clip(self.ylp,-MAXS,MAXS))
        else:
            with torch.inference_mode():a=self.m(torch.from_numpy(obs[None])).numpy().reshape(-1)
            st,sp=float(a[0]),float(a[1])
        if self.rec is not None:
            R=self.rec;R['scan'].append(pool_new(obs[-1080:]));R['u'].append(tu);R['v'].append(tv);R['applied'].append(applied)
            R['pose'].append((float(raw['poses_x'][0]),float(raw['poses_y'][0]),float(raw['poses_theta'][0])))
            R['vel'].append(float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0])));R['out'].append((st,sp))
        limit=p.get('limit',3.)
        cs=self.lim.up(min(sp,limit),now);nst=st;fst=st
        c=comp
        if c:
            if self.pv is not None:
                rawd=min(4.,max(-4.,(st-self.pv)/.025));self.d+=(1-math.exp(-.025/c['TAU']))*(rawd-self.d)
            self.pv=st
            lead=c['LD']*self.d;gain=(c['G']-1)*st
            corr=min(c['MC'],max(-c['MC'],gain+c['O']+lead))
            fst=min(.48,max(-.48,st+corr))
            self.out=fst
            tgt=min(limit,max(0.,c['sg']*cs+c['so'])) if cs>0 else 0.
            cs=self.glim.up(tgt,now) if cs>0 else 0.
        self.log.append((now,float(raw['poses_x'][0]),float(raw['poses_y'][0]),float(raw['poses_theta'][0]),float(raw['ang_vels_z'][0]),
                         float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0])),nst,fst,sp,cs))
        return fst,cs


def job(a):
    label,plant,pol,seed,laps=a
    try:
        P=P94(dict(pol,seed=seed));kw=dict(S.REAL);kw.update(plant);kw.setdefault('cap',6.)
        r,_=E88.drive(seed,P,laps=laps,max_steps=int(laps*3200+2000),**kw)
        r.update(label=label,plant=plant,pol={k:v for k,v in pol.items() if k!='tp'},**S.metrics(P.log));return r
    except Exception:return dict(label=label,seed=seed,outcome='error',tb=traceback.format_exc())


def run(jobs,workers,laps,seeds):
    from multiprocessing import get_context
    J=[(j['label'],j.get('plant',{}),j.get('pol',{}),s,laps) for j in jobs for s in seeds]
    with get_context('fork').Pool(workers,maxtasksperchild=4) as pool:res=list(pool.imap_unordered(job,J))
    Sm=S.summarize(res);order=[j['label'] for j in jobs];Sm.sort(key=lambda r:order.index(r['label']))
    return res,Sm


if __name__=='__main__':
    out,workers,laps=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);seeds=[int(x) for x in sys.argv[4].split(',')]
    jobs=json.loads(Path(sys.argv[5]).read_text());t0=time.time()
    res,Sm=run(jobs,workers,laps,seeds)
    for r in res:
        if r['outcome']=='error':print(r['tb'])
    Path(out).write_text(json.dumps(dict(summary=Sm,results=res,wall=time.time()-t0),indent=1,default=str))
    for r in Sm:print(json.dumps({k:r[k] for k in ('label','done','lap','minclr','fail','st_early_psp','st_head','st_nst')},ensure_ascii=False))
    print('wall',round(time.time()-t0))
