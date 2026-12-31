"""94a DAgger fine-tune of the teammate's model 8 (simulation only; brief .local/hj/261204/BRIEF_94a_main.md). NEW file.
Students: two TemporalLidarPolicy (model 8 architecture, 4 frames, unchanged) initialised from model 8 weights:
  OFF = deployed WITHOUT the teammate response compensation (learns the PF plant directly),
  ON  = deployed WITH the compensation (compensation wrapper in the rollout loop; labels = static inverse of the compensation applied to
        the teacher command, hj_sim94a.label_on: ((u*-O)/G, (v*-so)/sg); the lead term LD*d is not inverted).
Teacher: privileged hj_teacher89.Teacher89 (params in W/teacher_choice.json), knows the episode plant; u*, v* = command it wants into the
  plant input (after compensation).  Every step is labelled; per-step beta mixing (teacher applies with prob beta).
Episodes: half OFF (OFF student drives, no compensation), half ON (ON student drives through the compensation). Both students train on
  ALL rows (each with its own label form). PF-centred plant DR (85%): k U[1.22,1.38] Ku U[.06,.12] s U[1.02,1.12] steer_tau U[.03,.07]
  extra steer delay 0/1 frame (30% 1) b U[-.04,-.01] LON time_constant U[.14,.24] delay U[.05,.10] (acc 2 / dec 3);
  TM-like tail (15%): k U[1.06,1.20] Ku U[.015,.045] b U[-.03,-.01] steer_delay 1 tau U[.06,.10] s U[1.03,1.09] env-default LON.
  LiDAR delay 1 frame (= gate plants), no-return beam injection (rmax 9.5) always, speed limit {2.5,3,3.5,4,5,6} uniform,
  start pose lateral U(-.12,.12) m yaw U(-.08,.08). Model input = avgpool4(clamp(raw,0,10)) stored float16 (newest frame).
Training: AdamW, cosine, loss (6 e_s^2 + e_v^2)/2, no mirror (b offset and track are asymmetric), pooled-input noise .0025, sample weight
  1+2|steer|+2[speed<-.2]; anti-forgetting: all rounds aggregated (round 1 = model 8 driving) + 10% of each batch = model 8's own output
  (form-transformed: OFF target = static compensation of model 8, ON target = model 8) on stored states with |u*|<0.10 (straights /
  gentle curves).  Export: clamp(raw, max 10) -> main PhysicalLidarPolicy(actor) -> steer clamp +-0.48, speed clamp [1.1, 6].
Usage (cwd src/f1tenth): python hj_dagger94a.py rounds FIRST LAST"""
import json,os,sys,time,copy,hashlib,math,traceback
from pathlib import Path
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[_k]='1'
import numpy as np,torch
from torch import nn
from torch.nn import functional as F
import hj_sim94a as H
import hj_dagger88 as D88
SRC=Path(__file__).resolve().parent;REPO=SRC.parents[1]
W=REPO/'.local/hj/disposable/261204/94a';O=SRC/'results/hj/261204/94a_main'
M8=D88.M8
WORKERS=7;N_EP=70;LAPS=2
CFG=dict(upd1=8000,upd=6000,lr1=1e-4,lr=5e-5,bs=256,distill=.10,beta1='half',beta=0.,on_lp=True)


def log(msg):
    with open(W/'progress.log','a') as f:f.write(time.strftime('%Y-%m-%d %H:%M')+' [94a] '+msg+'\n')


def sample_cond(rng):
    if rng.rand()<1.-CFG.get('tm_share',.15):
        pl=dict(k=float(rng.uniform(1.22,1.38)),Ku=float(rng.uniform(.06,.12)),s=float(rng.uniform(1.02,1.12)),steer_tau=float(rng.uniform(.03,.07)),
                steer_delay=int(rng.rand()<.3),b=float(rng.uniform(-.04,-.01)))
        lon=dict(H.LON,time_constant=float(rng.uniform(.14,.24)),delay=float(rng.uniform(.05,.10)));fam='PF'
    else:
        tb=dict(dict(k=(1.06,1.20),Ku=(.015,.045),b=(-.03,-.01),tau=(.06,.10),s=(1.03,1.09)),**CFG.get('tm_box',{}))
        pl=dict(k=float(rng.uniform(*tb['k'])),Ku=float(rng.uniform(*tb['Ku'])),b=float(rng.uniform(*tb['b'])),steer_delay=1,
                steer_tau=float(rng.uniform(*tb['tau'])),s=float(rng.uniform(*tb['s'])));lon=None;fam='TM'
    LS=CFG.get('limits',[2.5,3.,3.5,4.,5.,6.]);L=float(LS[rng.randint(len(LS))])
    return dict(plant=pl,lon=lon,limit=L,fam=fam)


def _episode(job):
    rnd,idx,seed,form,ts,beta,outdir,tp,laps=job
    import hj_eval_qual88 as E88
    torch.set_num_threads(1)
    rng=np.random.RandomState(seed);cond=sample_cond(rng)
    lat=float(rng.uniform(-.12,.12));yaw=float(rng.uniform(-.08,.08))
    def sp(p):p[0]+=-lat*np.sin(p[2]);p[1]+=lat*np.cos(p[2]);p[2]+=yaw;return p
    pol=dict(model=ts,label=True,tp=tp,beta=beta,limit=cond['limit'],comp=dict(H.C) if form=='on' else None,drop=dict(rmax=9.5),seed=seed,
             on_lp=bool(CFG.get('on_lp')))
    if cond['lon']:pol['lon']=cond['lon']
    P=H.P94(pol);kw=dict(H.S.REAL);kw.update(cond['plant']);kw['cap']=6.
    try:
        r,_=E88.drive(seed,P,laps=laps,start_pose=sp,max_steps=int(laps*58/min(cond['limit'],3.)/.025*1.5+400),**kw)
    except Exception:r=dict(outcome='error',progress_m=None,tb=traceback.format_exc()[-800:],min_clearance_m=None)
    R=P.rec;n=len(R['u'])
    if n<5:return dict(round=rnd,idx=idx,seed=seed,form=form,cond=cond,outcome='error',tb=r.get('tb'),rows=0)
    f=Path(outdir)/f'ep{idx:04d}.npz'
    np.savez_compressed(f,scan=np.asarray(R['scan']),u=np.asarray(R['u'],np.float32),v=np.asarray(R['v'],np.float32),
                        applied=np.asarray(R['applied']),pose=np.asarray(R['pose'],np.float32),vel=np.asarray(R['vel'],np.float32),
                        out=np.asarray(R['out'],np.float32))
    return dict(round=rnd,idx=idx,seed=seed,form=form,cond=cond,outcome=r['outcome'],progress_m=r.get('progress_m'),
                minclr=r.get('min_clearance_m'),rows=n,file=str(f),tb=r.get('tb'),teacher_frac=float(np.mean(R['applied'])))


def collect(rnd,ts_off,ts_on,beta,tp,n=N_EP,laps=LAPS):
    from multiprocessing import get_context
    out=W/f'data/r{rnd}';out.mkdir(parents=True,exist_ok=False)
    seed0=9450000+1000*rnd
    # beta: per-EPISODE driver choice (per-step mixing of model 8 and the teacher crashed 50/70 episodes in the aborted r1):
    # beta=1 -> teacher drives the whole episode, else the student; round 1 uses 'half' = idx%4 in (0,1) teacher-driven.
    def b(i):return (1. if i%4 in (0,1) else 0.) if beta=='half' else float(beta)
    jobs=[(rnd,i,seed0+i,'off' if i%2==0 else 'on',ts_off if i%2==0 else ts_on,b(i),str(out),tp,laps) for i in range(n)]
    rows=[]
    with get_context('fork').Pool(WORKERS,maxtasksperchild=2) as pool:
        for r in pool.imap_unordered(_episode,jobs):rows.append(r)
    rows.sort(key=lambda r:r['idx']);(out/'episodes.json').write_text(json.dumps(rows,indent=1,default=str))
    return rows


class Data:
    def __init__(self,rounds,seed=0):
        S=[];U=[];V=[];St=[];ULP=[];WX=[];pos=0;self.n_ep=0
        for rnd in rounds:
            rw=CFG.get('recent_w',1.) if rnd>=CFG.get('recent_from',10**6) else 1.
            for r in json.loads((W/f'data/r{rnd}/episodes.json').read_text()):
                if r.get('rows',0)<5 or 'file' not in r:continue
                z=np.load(r['file']);n=len(z['u'])
                S.append(z['scan']);U.append(z['u']);V.append(z['v']);St.append(np.full(n,pos,np.int64));pos+=n;self.n_ep+=1
                ULP.append(H.lowpass_on(z['u']))          # per-episode time order (on_lp label)
                sa=H.S.sof(z['pose'][:,:2].astype(np.float64));hp=(sa>=44.)&(sa<=52.)
                WX.append(rw*np.where(hp,CFG.get('hp2_w',1.),1.))   # phase-2 weights: recent rounds, hairpin-2 zone
        self.scans=np.concatenate(S);u=np.concatenate(U).astype(np.float64);v=np.concatenate(V).astype(np.float64);self.starts=np.concatenate(St)
        self.u=u
        self.y={'off':np.stack([np.clip(u/H.MAXS,-1,1),np.clip(2*(v-H.VMIN)/(H.VMAX-H.VMIN)-1,-1,1)],1).astype(np.float32)}
        uo=np.concatenate(ULP) if CFG.get('on_lp') else np.clip((u-H.C['O'])/H.C['G'],-H.MAXS,H.MAXS);vo=(v-H.C['so'])/H.C['sg']
        self.y['on']=np.stack([np.clip(uo/H.MAXS,-1,1),np.clip(2*(vo-H.VMIN)/(H.VMAX-H.VMIN)-1,-1,1)],1).astype(np.float32)
        y=self.y['off'];w=(1+2*np.abs(y[:,0])+2*(y[:,1]<-.2))*np.concatenate(WX);self.cdf=np.cumsum(w)
        self.calm=np.flatnonzero(np.abs(u)<.10);self.rng=np.random.RandomState(seed)
    def hist(self,i):
        h=np.maximum(i[:,None]-np.arange(3,-1,-1),self.starts[i,None]);return self.scans[h].astype(np.float32)
    def batch(self,n,form):
        i=np.searchsorted(self.cdf,self.rng.rand(n)*self.cdf[-1]);return self.hist(i),self.y[form][i]
    def calm_batch(self,n):
        return self.hist(self.calm[self.rng.randint(0,len(self.calm),n)])


def pooled_mean(actor,P):
    distance=torch.log1p(P)/math.log(31.)
    motion=((distance[:,1:]-distance[:,:-1])*10.).clamp(-1.,1.)
    return torch.tanh(actor.encoder(torch.cat([distance,motion],dim=1)))


def m8_target(m8,P,form):
    """model 8's own normalised output on pooled states, in the given deployment form (OFF: static compensation applied)."""
    with torch.no_grad():
        n=pooled_mean(m8,P)
        if form=='on':return n
        st=n[:,0]*H.MAXS;sp=H.VMIN+(n[:,1]+1.)*.5*(H.VMAX-H.VMIN)
        st=(st*H.C['G']+H.C['O']).clamp(-H.MAXS,H.MAXS);sp=sp*H.C['sg']+H.C['so']
        return torch.stack([st/H.MAXS,(2*(sp-H.VMIN)/(H.VMAX-H.VMIN)-1).clamp(-1,1)],1)


def train(actor,data,form,updates,lr,device,logf,seed=0):
    actor.train().to(device);torch.manual_seed(seed);m8=D88.model8_actor().to(device).eval()
    opt=torch.optim.AdamW(actor.parameters(),lr=lr,weight_decay=1e-5)
    sch=torch.optim.lr_scheduler.CosineAnnealingLR(opt,updates,eta_min=lr*.15);L=[];t0=time.time()
    nd=int(CFG['bs']*CFG['distill']);nb=CFG['bs']-nd
    for st in range(1,updates+1):
        x,y=data.batch(nb,form);xt=torch.from_numpy(x).to(device);yt=torch.from_numpy(y).to(device)
        if nd:
            xd=torch.from_numpy(data.calm_batch(nd)).to(device);yd=m8_target(m8,xd,form)
            xt=torch.cat([xt,xd]);yt=torch.cat([yt,yd])
        xt=(xt+.0025*torch.randn_like(xt)).clamp(0.,H.CLIP)
        e=(pooled_mean(actor,xt)-yt).square();loss=(6*e[:,0]+e[:,1]).mean()/2
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(actor.parameters(),1.);opt.step();sch.step();L.append(float(loss))
        if st%1000==0 or st==updates:
            logf.write(json.dumps(dict(update=st,loss=float(np.mean(L[-500:])),s=round(time.time()-t0,1)))+'\n');logf.flush()
    actor.eval().cpu();return float(np.mean(L[-500:]))


class Export94(nn.Module):
    """main contract: raw chronological scans (N,4320) m -> [steer rad, speed m/s]; 10 m input clamp; speed floor 1.1."""
    def __init__(self,actor):
        super().__init__();self.policy=D88.PhysicalLidarPolicy(actor)
    def forward(self,scans):
        out=self.policy(torch.clamp(scans,max=10.))
        return torch.stack([out[...,0].clamp(-.48,.48),out[...,1].clamp(1.1,6.)],dim=-1)


def export_ts(actor,path,note=''):
    m=Export94(copy.deepcopy(actor).cpu().eval()).eval()
    extra={'metadata.json':''};torch.jit.load(str(M8),map_location='cpu',_extra_files=extra);meta=json.loads(extra['metadata.json'])
    meta.update(input_clamp_m=10.0,output_speed_floor_mps=1.1,base_sha256=hashlib.sha256(Path(M8).read_bytes()).hexdigest(),
                hj94a_note='94a DAgger fine-tune of model 8 (simulation only, not validated on the real car). '+note)
    with torch.no_grad():tr=torch.jit.trace(m,torch.zeros(1,4320))
    Path(path).parent.mkdir(parents=True,exist_ok=True);torch.jit.save(tr,str(path),_extra_files={'metadata.json':json.dumps(meta)})
    g=torch.Generator().manual_seed(0);x=torch.rand(64,4320,generator=g)*30.;Lm=torch.jit.load(str(path))
    with torch.no_grad():a=m(x);b=Lm(x);a1=m(x[:1]);b1=Lm(x[:1])
    return dict(sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),max_abs_diff=float((a-b).abs().max()),
                max_abs_diff_batch1=float((a1-b1).abs().max()),speed_min=float(b[:,1].min()))


def save(actor,path,info):
    Path(path).parent.mkdir(parents=True,exist_ok=True);torch.save(dict(state_dict=actor.state_dict(),info=info),str(path))


def load(path):
    a=D88.TemporalLidarPolicy(4)
    if path=='model8':return D88.model8_actor()
    a.load_state_dict(torch.load(str(path),map_location='cpu',weights_only=False)['state_dict']);return a.eval()


def dev_eval(ts,form,tag):
    import subprocess
    jf=W/f'dev/jobs_{tag}.json';of=W/f'dev/r_{tag}.json';jf.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([sys.executable,'hj_jobs94a.py','dev',str(jf),str(ts),form],check=True,cwd=str(SRC),stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable,str(H.REPO/'.local/hj/disposable/261204/panel/m8comp/sim.py'),str(of),str(WORKERS),'4','946001,946002',str(jf)],
                   check=True,cwd=str(SRC),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    S=json.loads(of.read_text())['summary']
    done=sum(int(r['done'].split('/')[0]) for r in S);tot=sum(int(r['done'].split('/')[1]) for r in S)
    c4=min(r['minclr'] for r in S if r['label'].endswith('L4.0'));pf4=[r['lap'] for r in S if r['label'].startswith('PF|') and r['label'].endswith('L4.0')][0]
    return dict(done=f'{done}/{tot}',minclr_L4=c4,minclr_all=min(r['minclr'] for r in S),pf_L4_lap=pf4,
                rows=[{k:r[k] for k in ('label','done','lap','minclr','st_early_psp','st_head','st_nst')} for r in S])


def rounds(first,last):
    dev=torch.device('cuda');torch.cuda.set_per_process_memory_fraction(3.3/12.)
    tp=json.loads((W/CFG.get('teacher_file','teacher_choice.json')).read_text())['tp']
    tab=W/'rounds.json';table=json.loads(tab.read_text()) if tab.exists() else []
    for r in range(first,last+1):
        t0=time.time()
        st=os.statvfs(str(REPO));free=st.f_bavail*st.f_frsize/1e9
        if free<60:log(f'STOP: disk free {free:.0f} GB < 60');return
        if r==1:ts={'off':H.M8C10,'on':H.M8C10};beta=CFG['beta1']
        else:ts={f:str(W/f'ts/S{f}_r{r-1}.ts') for f in ('off','on')};beta=CFG['beta']
        rows=collect(r,ts['off'],ts['on'],beta,tp,laps=int(CFG.get('laps',LAPS)))
        oc={}
        for x in rows:oc[x['form']+':'+x['outcome']]=oc.get(x['form']+':'+x['outcome'],0)+1
        nrows=sum(x['rows'] for x in rows)
        log(f'[r{r}] collected {len(rows)} eps rows {nrows} beta {beta} outcomes {oc} ({time.time()-t0:.0f}s)')
        data=Data(range(1,r+1),seed=100*r);rec=dict(round=r,beta=beta,eps=len(rows),rows=nrows,total_rows=int(len(data.u)),outcomes=oc)
        for f in ('off','on'):
            prev='model8' if r==1 else W/f'students/S{f}_r{r-1}.pt';a=load(prev)
            upd=CFG['upd1'] if r==1 else CFG['upd'];lr=CFG['lr1'] if r==1 else CFG['lr']
            with open(W/f'train_S{f}_r{r}.jsonl','w') as lf:loss=train(a,data,f,upd,lr,dev,lf,seed=1000*r+(f=='on'))
            save(a,W/f'students/S{f}_r{r}.pt',dict(round=r,form=f,loss=loss,cfg=CFG))
            ex=export_ts(a,W/f'ts/S{f}_r{r}.ts',note=f'round {r}, form {f}')
            rec[f]=dict(loss=loss,export=ex)
        log(f'[r{r}] trained off loss {rec["off"]["loss"]:.4f} on loss {rec["on"]["loss"]:.4f} ({time.time()-t0:.0f}s)')
        for f in ('off','on'):
            rec[f]['dev']=dev_eval(W/f'ts/S{f}_r{r}.ts',f,f'S{f}_r{r}')
            d=rec[f]['dev'];log(f'[r{r}] dev {f}: done {d["done"]} minclr L4 {d["minclr_L4"]} all {d["minclr_all"]} PF L4 lap {d["pf_L4_lap"]}')
        rec['wall']=round(time.time()-t0);table.append(rec);tab.write_text(json.dumps(table,indent=1,default=str))


if __name__=='__main__':
    if len(sys.argv)>4:CFG.update(json.loads(sys.argv[4]))       # phase-2 overrides, e.g. '{"tm_share":.25,"hp2_w":3}'
    if sys.argv[1]=='rounds':
        log(f'rounds {sys.argv[2]}-{sys.argv[3]} CFG {json.dumps(CFG)}');rounds(int(sys.argv[2]),int(sys.argv[3]))
    elif sys.argv[1]=='devbase':
        print(json.dumps(dev_eval(H.M8C10,'on' if sys.argv[2]=='on' else 'off','base_'+sys.argv[2]),indent=0))
