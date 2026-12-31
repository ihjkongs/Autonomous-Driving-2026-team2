"""HJ88 DAgger (simulation only; SOLO qualifying; brief .local/hj/261203/BRIEF_88.md sections 1.3-1.5).
Student = model 8 architecture TemporalLidarPolicy (4 x 1080 raw scans -> avgpool4 -> conv; LiDAR only, 4320 input), initialised from the
model 8 TorchScript actor (.local/hj/261202/qual_eval/model8.ts). Class definitions are verbatim copies of main
src/f1tenth/algorithm/imitation/lidar_policy.py (git show origin/main), so the exported TorchScript has the main agent_node contract:
raw chronological scans (N,4320) -> (N,2) [steer rad (+-0.48), speed m/s (1..6)].
Teacher = hj_teacher88.Teacher88 (privileged, knows the episode dynamics). Labels normalised as model 8: steer/0.48, speed 2(v-1)/5-1.
Domain randomisation per episode (brief 1.3): cap U(1,6) with 1.5/3/6 each 20%; nominal 40% (k 1, b 0, no actuator path);
DR 60%: k U[.95,1.20], Ku U[0,.07], b U[-.035,.015], steer delay 0..2 frames (0-50 ms), tau U[.04,.12], LiDAR delay 0..2 frames,
rejection until k/(1+2.25 Ku) in [.85,1.15]; actuator path 'real' (no second clip; hj_eval_qual88).
Start pose: cl_grid_static start + lateral U(-.12,.12) m, yaw U(-.08,.08) (model 8 recovery perturbation).
Mixing: per step the applied action is the teacher's with prob beta, else the student's. Stored: current scan float16 (history rebuilt
within the episode at sampling; first frame repeated, like the env stack), label, applied flag. Training as main
train_small_map_policy.train: AdamW, cosine lr, loss (6 e_steer^2 + e_speed^2)/2, left-right mirror, scan noise .005, sample weight
1+2|steer|+2[speed<-.2]. Real scans (12/1 leftassist bag, obs[:4320]) relabelled by T* with the sysid_real dynamics: 10% of each batch.
No protection layer (V2f/D/L) anywhere."""
import json,math,os,sys,time,hashlib,traceback
from pathlib import Path
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[_k]='1'
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SRC=Path(__file__).resolve().parent;REPO=SRC.parents[1]
M8=REPO/'.local/hj/261202/qual_eval/model8.ts'
REAL=REPO/'.local/hj/261202/real_relabel/data/fit/real1201_leftassist.npz'
MAXS=.48;VMIN=1.;VMAX=6.


class TemporalLidarPolicy(nn.Module):      # verbatim main
    def __init__(self, frames=4):
        super().__init__()
        self.frames = frames
        self.obs_dim = frames * 1080
        self.encoder = nn.Sequential(
            nn.Conv1d(2*frames-1, 32, 5, stride=2, padding=2), nn.SiLU(),
            nn.Conv1d(32, 64, 5, stride=2, padding=2), nn.SiLU(),
            nn.Conv1d(64, 64, 5, stride=2, padding=2), nn.SiLU(),
            nn.Flatten(), nn.Linear(64*34, 256), nn.SiLU(),
            nn.Linear(256, 128), nn.SiLU(), nn.Linear(128, 2))

    def action_mean(self, raw):
        single = raw.dim() == 1
        scans = raw.reshape(-1, self.frames, 1080).clamp(0., 30.)
        scans = F.avg_pool1d(scans, 4)
        distance = torch.log1p(scans) / math.log(31.)
        motion = ((distance[:, 1:] - distance[:, :-1])*10.).clamp(-1., 1.)
        mean = torch.tanh(self.encoder(torch.cat([distance, motion], dim=1)))
        return mean[0] if single else mean

    def forward(self, raw):
        mean = self.action_mean(raw)
        return torch.distributions.Normal(mean, torch.full_like(mean, .1))


class PhysicalLidarPolicy(nn.Module):      # verbatim main
    """Export raw chronological scans -> steering radians and target m/s."""
    def __init__(self, actor, max_steer=.48, min_speed=1., max_speed=6.):
        super().__init__()
        self.actor = actor
        self.max_steer = max_steer
        self.min_speed, self.max_speed = min_speed, max_speed

    def forward(self, scans):
        normalized = self.actor.action_mean(scans)
        steer = normalized[..., 0] * self.max_steer
        speed = self.min_speed + (normalized[..., 1]+1.)*.5*(self.max_speed-self.min_speed)
        return torch.stack([steer, speed], dim=-1)


class EnsembleActor(nn.Module):
    """brief 1.6: mean of the normalised actions of n TemporalLidarPolicy members (same 4320 input contract)."""
    def __init__(self,n=3):
        super().__init__();self.members=nn.ModuleList([TemporalLidarPolicy(4) for _ in range(n)]);self.frames=4;self.obs_dim=4320
    def action_mean(self,raw):
        out=[m.action_mean(raw) for m in self.members]
        return torch.stack(out,0).mean(0)
    def forward(self,raw):
        mean=self.action_mean(raw);return torch.distributions.Normal(mean,torch.full_like(mean,.1))


def build_actor(variant='a'):
    if variant.startswith('ens'):return EnsembleActor(int(variant[3:] or 3))
    if variant=='b':
        from hj_dagger88b import TemporalCmdLidarPolicy
        return TemporalCmdLidarPolicy()
    if variant!='a':raise ValueError(variant)
    return TemporalLidarPolicy(4)


def model8_actor():
    a=TemporalLidarPolicy(4);a.load_state_dict(torch.jit.load(str(M8),map_location='cpu').actor.state_dict());return a.eval()


def norm_label(steer,speed):
    return np.clip([steer/MAXS,2.*(speed-VMIN)/(VMAX-VMIN)-1.],-1.,1.).astype(np.float32)


class StudentRunner:
    def __init__(self,actor,variant='a'):self.actor=actor.eval()
    def raw(self,obs):
        with torch.inference_mode():n=self.actor.action_mean(torch.from_numpy(np.asarray(obs,np.float32)[None])).numpy().reshape(-1)
        return n
    def __call__(self,obs,v,raw,ctx):
        n=self.raw(obs);return float(n[0]*MAXS),float(VMIN+(n[1]+1.)*.5*(VMAX-VMIN))


def sample_episode(rng,ext=None):
    """brief 1.3 DR. ext (NOT in the brief; only for the labelled deviation variant): {'s':(lo,hi)} speed scale, {'ldmax':n} LiDAR
    delay 0..n frames, applied to DR episodes only."""
    ext=ext or {}
    c=_sample(rng)
    if c['kind']=='dr':
        if 's' in ext:c['s']=float(rng.uniform(*ext['s']))
        if 'ldmax' in ext:c['delay']=int(rng.randint(0,ext['ldmax']+1))
    return c


def _sample(rng):
    u=rng.rand()
    cap=1.5 if u<.2 else 3. if u<.4 else 6. if u<.6 else float(rng.uniform(1.,6.))
    if rng.rand()<.4:return dict(kind='nominal',cap=cap)
    while True:
        k=rng.uniform(.95,1.2);Ku=rng.uniform(0.,.07)
        if .85<=k/(1+2.25*Ku)<=1.15:break
    return dict(kind='dr',cap=cap,k=float(k),Ku=float(Ku),b=float(rng.uniform(-.035,.015)),steer_delay=int(rng.randint(0,3)),
                steer_tau=float(rng.uniform(.04,.12)),delay=int(rng.randint(0,3)),act='real')


def _episode(job):
    """job: (round, idx, seed, student_path or None, beta, outdir, teacher params, laps)"""
    rnd,idx,seed,student,beta,outdir,tparams,laps,ext=job
    import hj_eval_qual88 as E
    import hj_teacher88 as T
    torch.set_num_threads(1)
    rng=np.random.RandomState(seed);cond=sample_episode(rng,ext)
    lat=float(rng.uniform(-.12,.12));yaw=float(rng.uniform(-.08,.08))
    def sp(p):p[0]+=-lat*np.sin(p[2]);p[1]+=lat*np.cos(p[2]);p[2]+=yaw;return p
    var='a'
    if student=='model8':stu=StudentRunner(model8_actor())
    elif student=='model8b':
        import hj_dagger88b as B;stu=B.StudentRunnerB(B.from_model8(model8_actor()));var='b'
    elif student:
        a_,var=E.load_student(student)
        if var=='b':
            import hj_dagger88b as B;stu=B.StudentRunnerB(a_)
        else:stu=StudentRunner(a_)
    else:stu=None
    scans=[];labels=[];applied=[];cmds=[]
    class Mix:
        def bind(self,core,ctx):
            self.t=T.Teacher88(core.track,ctx,tparams)
            if stu is not None and hasattr(stu,'bind'):stu.bind(core,ctx)
        def __call__(self,obs,v,raw,ctx):
            ts,tv=self.t.act(raw)
            scans.append(np.asarray(obs[-1080:],np.float16));labels.append(norm_label(ts,tv))
            if var=='b':n=stu.raw(obs);ss,sv=float(n[0]*MAXS),float(VMIN+(n[1]+1.)*.5*(VMAX-VMIN))
            if stu is None or rng.rand()<beta:applied.append(True);out=(ts,tv)
            else:
                applied.append(False);out=(ss,sv) if var=='b' else stu(obs,v,raw,ctx)
            iss=(float(np.clip(out[0],-MAXS,MAXS)),float(np.clip(out[1],0.,ctx.get('cap',6.))))
            cmds.append(np.clip([iss[0]/MAXS,2.*(iss[1]-VMIN)/(VMAX-VMIN)-1.],-1.,1.).astype(np.float32))
            if var=='b':stu.h.push_cmd(*iss)
            return out
    kw={k:v for k,v in cond.items() if k!='kind'}
    try:
        r,_=E.drive(seed,Mix(),laps=laps,start_pose=sp,max_steps=int(laps*58/max(.8,min(cond['cap'],3.))/.025*1.6+400),**kw)
    except Exception:
        r=dict(outcome='error',progress_m=None,tb=traceback.format_exc()[-600:])
    if not scans:return dict(round=rnd,idx=idx,seed=seed,cond=cond,outcome='error',tb=r.get('tb'),rows=0)
    n=min(len(scans),len(labels),len(applied),len(cmds));del scans[n:],labels[n:],applied[n:],cmds[n:]
    f=Path(outdir)/f'ep{idx:04d}.npz'
    np.savez(f,scans=np.asarray(scans,np.float16),labels=np.asarray(labels,np.float32),applied=np.asarray(applied,bool),cmds=np.asarray(cmds,np.float32))
    return dict(round=rnd,idx=idx,seed=seed,cond=cond,outcome=r['outcome'],progress_m=r['progress_m'],rows=len(scans),file=str(f),tb=r.get('tb'),
                teacher_frac=float(np.mean(applied)) if applied else 0.)


def collect(rnd,n,seed0,student,beta,outdir,tparams,workers=22,laps=2,ext=None):
    from multiprocessing import get_context
    out=Path(outdir);out.mkdir(parents=True,exist_ok=False)
    jobs=[(rnd,i,seed0+i,student,beta,str(out),tparams,laps,ext) for i in range(n)];rows=[]
    with get_context('fork').Pool(workers,maxtasksperchild=4) as pool:
        for r in pool.imap_unordered(_episode,jobs):rows.append(r)
    rows.sort(key=lambda r:r['idx'])
    (out/'episodes.json').write_text(json.dumps(rows,indent=1,default=str))
    return rows


class Data:
    """all episodes of the given round dirs -> flat float16 scans, labels, episode starts, weights.
    frames 4 (variant a) or 8 + ncmd 4 previous issued commands (variant b; needs 'cmds' stored)."""
    def __init__(self,dirs,seed=0,frames=4,ncmd=0):
        self.frames=frames;self.ncmd=ncmd
        S=[];Y=[];St=[];Cm=[];pos=0
        for d in dirs:
            for r in json.loads((Path(d)/'episodes.json').read_text()):
                if r.get('rows',0)<5 or 'file' not in r:continue
                z=np.load(r['file']);n=len(z['labels'])
                S.append(z['scans']);Y.append(z['labels']);St.append(np.full(n,pos,np.int64));pos+=n
                if ncmd:Cm.append(z['cmds'])
        self.scans=np.concatenate(S);self.y=np.concatenate(Y);self.starts=np.concatenate(St)
        self.cmds=np.concatenate(Cm) if ncmd else None
        w=1+2*np.abs(self.y[:,0])+2*(self.y[:,1]<-.2);self.cdf=np.cumsum(w);self.rng=np.random.RandomState(seed)
    def batch(self,n):
        i=np.searchsorted(self.cdf,self.rng.rand(n)*self.cdf[-1])
        h=np.maximum(i[:,None]-np.arange(self.frames-1,-1,-1),self.starts[i,None])
        x=self.scans[h].reshape(n,self.frames*1080).astype(np.float32)
        if self.ncmd:
            j=i[:,None]-np.arange(self.ncmd,0,-1);c=self.cmds[np.maximum(j,0)].copy();c[j<self.starts[i,None]]=np.array([0.,-1.],np.float32)
            x=np.concatenate([x,c.reshape(n,2*self.ncmd)],1)
        return x,self.y[i]


def real_relabel(tparams,out):
    """12/1 real scans (obs[:4320]) + T* labels from the SLAM pose (meta_laser_xy_yaw is the laser pose; base pose = meta_base_xy with the
    laser yaw), true speed, sysid_real dynamics; sequential per episode (planner keeps its nearest index)."""
    import hj_eval_qual88 as E
    import hj_teacher88 as T
    from hj_collect_cnn_recovery_data import config_for
    from utils.env import F1Wrapper
    from utils.experiment import apply_experiment
    d=np.load(REAL,allow_pickle=True)
    config=config_for(1,10);apply_experiment(config,E.ENV);config.reset_config={'type':'cl_grid_static'};config.num_agents=1
    env=F1Wrapper(config,[E.MAP]);env.reset(seed=1,options={'map':E.MAP});track=env.unwrapped.track
    ctx={k:v for k,v in E.REAL.items()};ctx.update(steer_delay=0,steer_tau=0.)       # no yaw rate stored -> no delay prediction
    ep=d['episode_indices'];xy=d['meta_base_xy'];yaw=d['meta_laser_xy_yaw'][:,2];v=d['true_speed']
    lab=np.zeros((len(ep),2),np.float32);ok=np.ones(len(ep),bool)
    for e in np.unique(ep):
        t=T.Teacher88(track,ctx,tparams)
        for i in np.flatnonzero(ep==e):
            f32=lambda a:np.array([a],np.float32)      # simulator obs dtypes (numba typing in rule_based)
            raw=dict(poses_x=f32(xy[i,0]),poses_y=f32(xy[i,1]),poses_theta=f32(yaw[i]),linear_vels_x=f32(v[i]),linear_vels_y=f32(0.),ang_vels_z=f32(0.))
            try:s,sp=t.act(raw);lab[i]=norm_label(s,sp)
            except Exception:ok[i]=False
    env.close()
    obs=d['observations'][:,:4320].astype(np.float16)
    dp=d['meta_drive_physical'];cm=np.clip(np.column_stack([dp[:,0]/MAXS,2.*(dp[:,1]-VMIN)/(VMAX-VMIN)-1.]),-1.,1.).astype(np.float32)
    np.savez(out,obs=obs[ok],labels=lab[ok],old_steer=d['steer_label'][ok],kept=int(ok.sum()),cmds=cm[ok])      # cmds: bag drive command (variant b)
    return dict(rows=int(ok.sum()),dropped=int((~ok).sum()),steer_mae_vs_87label=float(np.mean(np.abs(lab[ok,0]*MAXS-d['steer_label'][ok]))))


def mirror(x,y,m,frames=4,ncmd=0):
    x=x.clone();y=y.clone();ns=frames*1080
    xm=x[m];sc=xm[:,:ns].reshape(-1,frames,1080).flip(-1).reshape(-1,ns)
    if ncmd:
        cm=xm[:,ns:].reshape(-1,ncmd,2).clone();cm[:,:,0]=-cm[:,:,0];xm=torch.cat([sc,cm.reshape(-1,2*ncmd)],1)
    else:xm=sc
    x[m]=xm;y[m,0]=-y[m,0];return x,y


def train(actor,data,real,updates,lr,device,log,bs=256,real_frac=.1,speed_q=None):
    """speed_q None: main loss (6 e_steer^2 + e_speed^2)/2. speed_q=tau in (0,.5): the speed term is a pinball (quantile) loss at tau
    (steer term unchanged), so where the T* speed label depends on hidden dynamics (hairpin entry) the student learns the
    LOWER tau-quantile instead of the mean; where labels agree (straights) the optimum is unchanged."""
    actor.train().to(device)
    opt=torch.optim.AdamW(actor.parameters(),lr=lr,weight_decay=1e-5)
    sch=torch.optim.lr_scheduler.CosineAnnealingLR(opt,updates,eta_min=lr*.15);L=[];t0=time.time()
    rr=np.random.RandomState(len(data.y))
    for st in range(1,updates+1):
        nr=int(bs*real_frac) if real is not None else 0
        x,y=data.batch(bs-nr)
        if nr:
            j=rr.randint(0,len(real[1]),nr);xr=real[0][j].astype(np.float32)
            if data.frames!=4 or data.ncmd:      # variant b: real 4-frame history -> oldest frame repeated to 8, commands from the bag drive
                xr=np.concatenate([np.repeat(xr[:,:1080],data.frames-4,axis=1).reshape(nr,-1),xr,np.repeat(real[2][j],data.ncmd,axis=0).reshape(nr,-1)],1)
            x=np.concatenate([x,xr]);y=np.concatenate([y,real[1][j]])
        xt=torch.from_numpy(x).to(device);yt=torch.from_numpy(y).to(device)
        xt,yt=mirror(xt,yt,torch.rand(len(xt),device=device)<.5,data.frames,data.ncmd)
        ns=data.frames*1080;xt=torch.cat([(xt[:,:ns]+.005*torch.randn_like(xt[:,:ns])).clamp(0.,30.),xt[:,ns:]],1)
        pr=actor.action_mean(xt);e=(pr-yt).square()
        if speed_q is None:loss=(6*e[:,0]+e[:,1]).mean()/2
        else:
            d=yt[:,1]-pr[:,1];pin=torch.maximum(speed_q*d,(speed_q-1)*d)
            loss=(6*e[:,0]).mean()/2+pin.mean()
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(actor.parameters(),1.);opt.step();sch.step();L.append(float(loss))
        if st%500==0 or st==updates:
            row=dict(update=st,loss=float(np.mean(L[-500:])),s=round(time.time()-t0,1));log.write(json.dumps(row)+'\n');log.flush()
    actor.eval().cpu();return float(np.mean(L[-500:]))


def export_ts(actor,path):
    """same procedure as main export_driving_policy.export: torch.jit.trace of PhysicalLidarPolicy on zeros(1,4320) and the
    metadata.json extra file copied from model8.ts (format f1tenth-physical-lidar-v1, 4 frames, min 1 / max 6 m/s)."""
    import copy
    m=PhysicalLidarPolicy(copy.deepcopy(actor).cpu().eval()).eval()
    extra={'metadata.json':''};torch.jit.load(str(M8),map_location='cpu',_extra_files=extra)
    meta=json.loads(extra['metadata.json']);meta['hj88_note']='HJ88 student (simulation only, not validated on the real car)'
    with torch.no_grad():tr=torch.jit.trace(m,torch.zeros(1,4320))
    Path(path).parent.mkdir(parents=True,exist_ok=True);torch.jit.save(tr,str(path),_extra_files={'metadata.json':json.dumps(meta)})
    x=torch.rand(5,4320)*30.
    with torch.no_grad():a=m(x);b=torch.jit.load(str(path))(x);a1=m(x[:1]);b1=torch.jit.load(str(path))(x[:1])
    return dict(sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),max_abs_diff=float((a-b).abs().max()),
                max_abs_diff_batch1=float((a1-b1).abs().max()),metadata=meta)


def save_student(actor,path,meta,variant='a'):
    torch.save(dict(state_dict=actor.state_dict(),variant=variant,meta=meta),path)
