"""F1 (12/15) COPY of .local/hj/261214/k9s/hj_sac_k9s.py (original untouched): residual SAC on the FINAL map (FinalIsland, outer path B)
on top of the F1 DAgger student (frozen base), R8 vehicle, node 8/4/7 with cap per episode from cfg caps (5-8). Changes (marked 'F1'):
 * env module f1_env with F1_BASEMAP=FinalIsland (off-route polygon = terminal + penalty; maps FinalIsland + FinalIsland_W1-6).
 * fresh residual allowed: without init_actor / init_critic the actor starts at ~0 residual (= base student), workers drive base + noise
   residual (demo_noise) until the first publish (after learn_start and critic_warm updates) -- the original 97s path.
 * starts: cfg p_s1 / p_s2 = standstill starts at S1 / S2 (small jitter), else the flying starts of the original (_start, p_grid -> S1 grid).
 * export metadata note F1.
 * teacher demos (K9 / 99d A-series recipe: demo_src 'teacher', demo_steps, rlpd, demo_buf) use f1_teacher.TeacherF1 (cfg teacher_json, teacher_over e.g. vmax 8).
--- K9s docstring ---
K9s COPY of 261209/narrow/k9r/hj_sac_k9r.py (12/14, originals untouched): continue the K9 residual SAC (99d A7 ck_0039m = TS 37fd9e5e)
on the R8 vehicle model. Same actor network / same deployed TorchScript structure (BaseX9 + ResActor + compose). Changes (all marked 'K9s'):
 * env module hj_env_k9s (R8 only, LiDAR yaw + artefact DR, body allowance); cfg 'r8' = {nom_w, dr_scale, scan_delay2_p}, 'yaw', 'art', 'art_off_p'.
 * node limits: cfg 'combo' = 'K9d7' (limiter accel 4 / decel 7); node cap per episode drawn uniformly from cfg 'caps' (e.g. [6, 7, 8]).
 * cfg 'stages' = [{name, until_min, maps, allow, near, yaw_max}, ...] (time-based staged start, active minutes; last stage until_min null).
   A worker reads the active time at episode start. Without 'stages' the top-level maps / yaw are used with allow 0.
 * no teacher demos (the 97b teacher is a PF raceline teacher): cfg demo_steps must be 0; the K9 actor drives from the first episode and the
   actor is frozen for the first cfg critic_warm critic updates (critic re-fit to R8). cfg 'lr_warm_a' = actor lr ramp counted from critic_warm.
 * critic: cfg 'priv_ext' true -> the privileged vector gets hj_env_k9s.PRIV_EXT_N extra entries; the K9 critic checkpoint is loaded with
   zero columns for them (identical function at start; Adam moments padded with zeros). The actor is loaded unchanged.
 * clock = active time: a learner-loop gap > cfg pause_gap_s (default 5 s; thermal guard SIGSTOP) is not counted towards hours / ck_s / stages.
 * checkpoint names use round(active minutes); export() writes K9s metadata (8/4/7, caps trained).
 * planC (12/14 08:50, after K9s collapsed when actor updates began; all optional, absent keys = behaviour above unchanged):
   cfg 'anchor' = {lam0, lam_end}: actor loss += lam * ||tanh(mu(s)) - a_Q1(s)||^2, a_Q1 = frozen copy of the initial (K9) actor, deterministic;
     lam goes linearly from lam0 (when actor updates begin) to lam_end (end of cfg hours, active time).
   cfg 'caps_rel' true: the CAPS smoothness terms act on the difference d(s) = tanh(mu(s)) - a_Q1(s) only (they no longer pull the residual itself).
   cfg 'explore' = {p_ep, sig_ep:[st, v], sig_st:[st, v]}: during the critic-only phase a share p_ep of episodes adds Gaussian noise to the residual
     action (per-episode offset + per-decision noise, normalised residual units: x 0.12 rad steer, x 2.0 / 1.5 m/s speed). The executed action is stored.
   out/anchor.jsonl: every 2000 updates for the first 60000 updates after the actor starts: mean |tanh(mu) - a_Q1| (steer, speed), lam.
CLI (cwd src/f1tenth):  python .local/hj/261214/k9s/hj_sac_k9s.py train CFG.json OUTDIR
                        python .local/hj/261214/k9s/hj_sac_k9s.py export CK.pt OUT.ts [NOTE]
--- k9r docstring ---
K9r COPY of k9w/hj_sac_k9w.py (12/11): env module hj_env_k9r (QualD maps, LiDAR yaw DR via cfg 'yaw'). Otherwise identical.
--- k9w docstring ---
K9w COPY of hj_sac99da.py (12/9 narrow, hj_sac99da.py untouched): continue the K9 SAC (99d A7 ck_0039m) with map-width
randomisation. Changes (all marked 'K9w'): env module = hj_env_k9w (this folder); each SAC episode drives on a map drawn from
cfg 'maps' = [[name, weight], ...]; teacher demo episodes (before the first actor publish) always use the original map (the 97b
teacher's raceline is for the original width); flying-start lateral offset uses the narrowed half-width; episode log has 'map'.
W4/K9w2 (12/10 09:00): cfg 'p_still' (+ still_d, still_dyaw) = share of non-grid starts that are standstill restarts at random s / offset / heading, no burn-in.
W3 (12/10 00:00): optional cfg 'combo_mix' = per-episode limit combo (limiter + LON), K9d7 = 8/4/7 added at import.
Export is unchanged: use  python hj_sac99da.py export CK OUT.ts NOTE  (same classes / checkpoint format).
CLI: python .local/hj/261209/narrow/k9w/hj_sac_k9w.py train CFG.json OUTDIR   (cwd src/f1tenth)
--- original docstring ---
99d COPY of hj_sac99a.py (99a file untouched): imports hj_sim99da / hj_env99da (K9 = 8/4/4 added), seeds 993xxx, work dir 261207/99d. 99a docstring:
99a COPY of hj_sac98a.py (98a file untouched): hj_sim99a / hj_env99a (K5-K8, cfg lon_wide_p -> hj_env99a.LONW), worker rng seed
cfg seed + 10*wid (stays in the 991xxx band), metadata keys hj99a_*. Otherwise identical.
--- original docstring ---
98a COPY of hj_sac97s.py (original untouched) for a limit combo (cfg combo; env = hj_env98a with set_combo):
  base speed decode [1, vb] (vb = cfg base_vmax: 8 for a 98a cap-8 student, 6 for a 97b/X9 base), final speed clamp [1.1, vc] (vc = combo cap),
  teacher demos with combo teacher params (cfg teacher_over), metadata max_speed = cap. Seeds 981xxx.
97s residual SAC on top of X9 (simulation only; brief .local/hj/261205/BRIEF_97s_sac.md). NEW file.

Policy (deployed, stateless, one TorchScript): scans(N,4320) -> clamp 10 m -> X9 (frozen, 95a driving_policy_m8dagger95a_x9_off.ts
weights in the main TemporalLidarPolicy class) -> base (st0, sp0) and features h256|h128 -> residual MLP -> a = tanh(mean) in [-1,1]^2
-> residual  d_st = 0.12 a0,  d_v = 2.0 a1 (a1>0) | 1.0 a1 (a1<0)  -> st = clamp(st0+d_st, +-0.48), sp = clamp(sp0+d_v, 1.1, 6.0).
Zero residual == X9 exactly. No previous-action input (the main loader calls the TS 3x with zeros at start-up and after timeouts;
a stateful TS would desync) -> X9's own output is the residual net's 'previous action' proxy.
Critic (training only, asymmetric): features + base action + privileged state (hj_env97s.Env97s.priv) + action; batched ensemble with
LayerNorm (RLPD style), min over 2 members for the target.
Actor-learner: W env worker processes (CPU, X9 + actor copy, weights from shared memory) -> transitions (n-step) via queue -> learner
(GPU) replay (CPU RAM) -> SAC updates. Optional demo buffer (RLPD: 50/50 sampling, BC term) filled with X9(+noise) transitions.
CLI: python hj_sac97s.py train CFG.json OUTDIR      (cwd src/f1tenth)
     python hj_sac97s.py export CKPT.pt OUT.ts [cap_note]"""
import json,os,sys,math,time,copy,traceback
os.environ['F1_BASEMAP']=os.environ.get('F1_SAC_BASEMAP','FinalIsland')   # 12/16 FSWA: F1_SAC_BASEMAP=FinalIslandAo_e1면 지름길 A                                  # F1
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[_k]='1'
from pathlib import Path
import numpy as np
import torch
from torch import nn
import hj_sim99da as S98C   # 99a
sys.path.insert(0,str(Path(__file__).resolve().parent))   # K9w: hj_env_k9w
S98C.COMBOS.setdefault('K9d7',(8.,4.,7.));S98C.COMBOS.setdefault('K9a3d7',(8.,3.,7.))   # F1   # K9w W3 (12/10 00:00): node combo 8/4/7 (limiter + LON) for cfg 'combo_mix'
from torch.nn import functional as F
REPO=Path('/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2');SRC=REPO/'src/f1tenth'   # K9w: copy lives outside src/f1tenth
X9TS=str(SRC/'results/hj/261205/95a_main/driving_policy_m8dagger95a_x9_off.ts')
R_ST=.12;R_VP=2.;R_VN=1.;MAXS=.48;VFLOOR=1.1;VMAX=6.;CLIP=10.
VB=6.;VC=6.     # 98a: base decode max / final speed clamp (set from cfg in worker / export)
FD=384


class BaseX9(nn.Module):
    """X9 = main TemporalLidarPolicy weights; returns features and normalised base action. Same ops as the X9 TS."""
    def __init__(self):
        super().__init__()
        self.encoder=nn.Sequential(
            nn.Conv1d(7,32,5,stride=2,padding=2),nn.SiLU(),
            nn.Conv1d(32,64,5,stride=2,padding=2),nn.SiLU(),
            nn.Conv1d(64,64,5,stride=2,padding=2),nn.SiLU(),
            nn.Flatten(),nn.Linear(64*34,256),nn.SiLU(),
            nn.Linear(256,128),nn.SiLU(),nn.Linear(128,2))
    @staticmethod
    def load_x9(path=X9TS):
        b=BaseX9();sd=torch.jit.load(path,map_location='cpu').policy.actor.state_dict()
        b.load_state_dict({k:v for k,v in sd.items()})
        e=b.encoder;b.trunk=nn.Sequential(*[e[i] for i in range(9)]);b.mid=nn.Sequential(e[9],e[10]);b.head=e[11];del b.encoder
        [p.requires_grad_(False) for p in b.parameters()];return b.eval()
    def forward(self,scans):
        raw=torch.clamp(scans,max=10.)                                    # == X9 TS outer clamp
        x=raw.reshape(-1,4,1080).clamp(0.,30.)
        x=F.avg_pool1d(x,4)
        dist=torch.log1p(x)/math.log(31.)
        motion=((dist[:,1:]-dist[:,:-1])*10.).clamp(-1.,1.)
        h=torch.cat([dist,motion],dim=1)
        h256=self.trunk(h);h128=self.mid(h256)
        bn=torch.tanh(self.head(h128))
        return torch.cat([h256,h128],1),bn


class BaseHyb(nn.Module):
    """12/16 접근 2: 바탕 행동 = 다른 TS(F46 세이프 자름판, (N,4320)->(N,2) 물리 단위), 특징 = F4 X9 인코더(고정). bn = 바탕 행동을 base_phys의 역으로 정규화(vb)."""
    def __init__(self,feat,act,vb:float=8.):
        super().__init__();self.feat=feat;self.act=act;self.vb=float(vb)
    def forward(self,scans):
        f,_bn=self.feat(scans);o=self.act(scans)
        b0=torch.clamp(o[:,0]/.48,-1.,1.);b1=torch.clamp(2.*(o[:,1]-1.)/(self.vb-1.)-1.,-1.,1.)
        return f,torch.stack([b0,b1],1)
    @staticmethod
    def load(feat_ts,act_ts,vb=8.):
        a=torch.jit.load(act_ts,map_location='cpu').eval()
        for p in a.parameters():p.requires_grad_(False)
        return BaseHyb(BaseX9.load_x9(feat_ts),a,vb).eval()


def load_base(c):
    """cfg base_kind 'hyb' -> BaseHyb(base_ts 특징, base_act_ts 행동); 기본 = BaseX9.load_x9(base_ts) (원래와 같음)."""
    if c.get('base_kind')=='hyb':return BaseHyb.load(c.get('base_ts',X9TS),c['base_act_ts'],float(c.get('base_vmax',8.)))
    return BaseX9.load_x9(c.get('base_ts',X9TS))


def base_phys(bn,vb:float=6.):
    st0=bn[:,0]*.48;sp0=1.+(bn[:,1]+1.)*.5*(vb-1.);return st0,sp0


def compose(bn,a,rs:float=.12,rvp:float=2.,rvn:float=1.,vb:float=6.,vc:float=6.,rs2:float=0.,rvn2:float=0.,pw:float=5.):
    """final TS output from normalised base action and residual a in [-1,1]^2 (torch). Residual bounds: steer +-rs, speed -rvn..+rvp.
    12/16 FKZ2: rs2 / rvn2 > 0 widen the ends only: steer a0*rs + (rs2-rs)*sign(a0)|a0|^pw, slowing a1*rvn - (rvn2-rvn)*|a1|^pw (a1<0)
    -> same output as before for small |a| (inherits the old actor), full +-rs2 / -rvn2 at |a| = 1. Defaults (0) = original formula."""
    st0,sp0=base_phys(bn,vb)
    a0=a[:,0];a1=a[:,1];dst=a0*rs;dvn=a1*rvn
    if rs2>0.:dst=dst+(rs2-rs)*torch.sign(a0)*torch.pow(a0.abs(),pw)
    if rvn2>0.:dvn=dvn-(rvn2-rvn)*torch.pow(torch.clamp(-a1,min=0.),pw)
    dv=torch.where(a1>0,a1*rvp,dvn)
    st=torch.clamp(st0+dst,-.48,.48);sp=torch.clamp(sp0+dv,1.1,vc)
    # X9 TS also clamps its own output; with a==0 this equals clamp(st0,+-.48), clamp(sp0,1.1,6)
    return st,sp


class ResActor(nn.Module):
    def __init__(self,hid=256,ls0=-1.5,ls_max=1.):
        super().__init__();self.ls_max=float(ls_max)
        self.net=nn.Sequential(nn.Linear(FD+2,hid),nn.LayerNorm(hid),nn.SiLU(),nn.Linear(hid,hid),nn.SiLU())
        self.mu=nn.Linear(hid,2);self.ls=nn.Linear(hid,2)
        nn.init.uniform_(self.mu.weight,-1e-3,1e-3);nn.init.zeros_(self.mu.bias)
        nn.init.uniform_(self.ls.weight,-1e-3,1e-3);nn.init.constant_(self.ls.bias,ls0)
    def forward(self,f,bn):
        h=self.net(torch.cat([f,bn],1));return self.mu(h),self.ls(h).clamp(-5.,self.ls_max)
    def det(self,f,bn):return torch.tanh(self.forward(f,bn)[0])
    def sample(self,f,bn):
        mu,ls=self.forward(f,bn);std=ls.exp();u=mu+std*torch.randn_like(mu);a=torch.tanh(u)
        logp=(-.5*((u-mu)/std)**2-ls-.5*math.log(2*math.pi)).sum(1)-(2*(math.log(2)-u-F.softplus(-2*u))).sum(1)
        return a,logp,mu


class BLinear(nn.Module):
    def __init__(self,E,i,o):
        super().__init__();self.w=nn.Parameter(torch.empty(E,i,o));self.b=nn.Parameter(torch.zeros(E,1,o))
        for e in range(E):nn.init.kaiming_uniform_(self.w.data[e].T,a=math.sqrt(5))
        bound=1/math.sqrt(i);nn.init.uniform_(self.b,-bound,bound)
    def forward(self,x):return torch.baddbmm(self.b,x,self.w)


class Critic(nn.Module):
    def __init__(self,P,E=2,hid=512):
        super().__init__();self.E=E;i=FD+2+P+2
        self.l1=BLinear(E,i,hid);self.n1=nn.LayerNorm(hid);self.l2=BLinear(E,hid,hid);self.n2=nn.LayerNorm(hid);self.l3=BLinear(E,hid,1)
    def forward(self,f,bn,pv,a):
        x=torch.cat([f,bn,pv,a],1).unsqueeze(0).expand(self.E,-1,-1)
        x=F.silu(self.n1(self.l1(x)));x=F.silu(self.n2(self.l2(x)));return self.l3(x).squeeze(-1)   # (E,B)


class MergedPolicy(nn.Module):
    """deployment module (TorchScript-able): raw scans (N,4320) -> (N,2) [steer rad, speed m/s]."""
    def __init__(self,base,actor,rs=.12,rvp=2.,rvn=1.,vb=6.,vc=6.,rs2=0.,rvn2=0.,pw=5.):
        super().__init__();self.base=base;self.actor=actor;self.rs=float(rs);self.rvp=float(rvp);self.rvn=float(rvn);self.vb=float(vb);self.vc=float(vc)
        self.rs2=float(rs2);self.rvn2=float(rvn2);self.pw=float(pw)
    def forward(self,scans):
        f,bn=self.base(scans);a=self.actor.det(f,bn);st,sp=compose(bn,a,self.rs,self.rvp,self.rvn,self.vb,self.vc,self.rs2,self.rvn2,self.pw)
        return torch.stack([st,sp],-1)


# ---------------------------------------------------------------------------------------------- workers
def envmod(cfg):
    """'pf' (default): hj_env97s (gate harness copy, PF plant DR); 'main': hj_mainenv97s (origin/main qualifying evaluator copy)."""
    if cfg.get('env','pf')=='main':
        import hj_mainenv97s as V
        V.Env97s=V.MainEnv
    else:
        import f1_env as V   # F1 (F1_BASEMAP=FinalIsland set at import of this file)
        if cfg.get('yaw'):V.YAW=dict(cfg['yaw'])
        if cfg.get('art'):V.ART=dict(cfg['art']);V.ART_OFF_P=float(cfg.get('art_off_p',.5))      # K9s
        V.PRIV_EXT=bool(cfg.get('priv_ext',False))                                                # K9s
        V.LONK=cfg.get('lonk')                                                                     # F1k: plant decel override
        V.OPP_PRIV=bool(cfg.get('opp_p'))                                                         # F1ko: opponent entries in priv
        if cfg.get('opp_rw'):V.OPP_RW=dict(V.OPP_RW,**cfg['opp_rw'])
        V.OPP_AHEAD=tuple(cfg['opp_ahead']) if cfg.get('opp_ahead') else None   # 04:25 따라가기판
        V.OPP_VR={k:tuple(v) for k,v in cfg['opp_vr'].items()} if cfg.get('opp_vr') else None   # 12/16 접근 1
        V.OPP_ZONE=dict(cfg['opp_zone']) if cfg.get('opp_zone') else None
        V.OPP_STOP_AHEAD=tuple(cfg['opp_stop_ahead']) if cfg.get('opp_stop_ahead') else None   # 12/16 스위치 2
        V.set_combo(cfg.get('combo','K0'))
    return V


def _stage(cfg,tmin):
    """K9s: stage dict for active time tmin (minutes). Keys: name, maps, allow (m), near (m), yaw_max (deg)."""
    d=dict(name='-',maps=cfg.get('maps') or [['FinalIsland',1.]],allow=0.,near=(cfg.get('rw') or {}).get('near',.015),yaw_max=(cfg.get('yaw') or {}).get('max_deg',0.))
    for st in cfg.get('stages') or []:
        if st.get('until_min') is None or tmin<float(st['until_min']):return dict(d,**st)
    return dict(d,**(cfg['stages'][-1] if cfg.get('stages') else {}))


def _pick_map(rng,cfg):
    """K9w: map for one SAC episode from cfg['maps'] = [[name, weight], ...]."""
    M=cfg.get('maps') or [['FinalIsland',1.]];w=np.array([float(x[1]) for x in M]);return M[int(rng.choice(len(M),p=w/w.sum()))][0]


def _start(rng,cfg,vp,mk=0):
    V=envmod(cfg)
    r_=rng.random()                                                           # F1: standstill starts at S1 / S2
    if r_<cfg.get('p_s1',0.)+cfg.get('p_s2',0.):
        s=0. if r_<cfg.get('p_s1',0.) else V.S2_S
        return dict(s=s,d=float(rng.uniform(-.05,.05)),dyaw=float(rng.uniform(-.04,.04)),v0=0.,still=True)
    if rng.random()<cfg.get('p_grid',.2):return None
    s=float(rng.uniform(0,V.TL));v0=float(np.interp(s,vp['s'],vp['v'],period=V.TL))*float(rng.uniform(*cfg.get('v0_f',(.7,1.))))
    w=min(float(np.interp(s,V.ARC[:-1],V.WR,period=V.TL)),float(np.interp(s,V.ARC[:-1],V.WL,period=V.TL)))-.05*mk;dm=float(np.clip(w-.25,0.,.12))   # K9w: -.05 mk
    if cfg.get('p_still') and rng.random()<cfg['p_still']:      # K9w2 W4: crash-restart = standstill at a random pose (d <= clip(w-.20, 0, still_d), heading +-still_dyaw)
        ds=float(np.clip(w-.20,0.,cfg.get('still_d',.10)))
        return dict(s=s,d=float(rng.uniform(-ds,ds)),dyaw=float(rng.uniform(-cfg.get('still_dyaw',.1745),cfg.get('still_dyaw',.1745))),v0=0.,still=True)
    return dict(s=s,d=float(rng.uniform(-dm,dm)),dyaw=float(rng.uniform(-.05,.05)),v0=max(0.,min(v0,cfg['cap']*1.07,cfg['cap'])))


def worker(wid,cfg,q,shared,ver,stop,tact=None,phase=None):
    try:
        V=envmod(cfg)
        torch.set_num_threads(1);rng=np.random.default_rng(cfg['seed']+10*wid)   # 99a: was +1000*wid (left the seed band)
        base=load_base(cfg);RB=(cfg.get('r_st',.12),cfg.get('r_vp',2.),cfg.get('r_vn',1.),float(cfg.get('base_vmax',6.)),float(S98C.COMBOS[cfg.get('combo','K0')][0]),float(cfg.get('r_st2',0.)),float(cfg.get('r_vn2',0.)),float(cfg.get('res_pw',5.)));actor=ResActor(cfg.get('ahid',256),cfg.get('ls0',-1.5),cfg.get('ls_max',1.));actor.load_state_dict(shared);myver=-1
        swc=cfg.get('switch');sw3=None;actor0w=None                   # 12/16 스위치 2: 감지 안 되면 고정된 처음 actor(FX844M)가 운전, 감지되면 학습 중 actor
        if swc:
            from f1_switch3 import Switch3
            sw3=torch.jit.script(Switch3(nn.Identity(),nn.Identity(),float(swc.get('rmax',6.)),float(swc.get('bwide',60.))).eval())
            actor0w=ResActor(cfg.get('ahid',256),cfg.get('ls0',-1.5),cfg.get('ls_max',1.));actor0w.load_state_dict(torch.load(cfg['init_actor'],map_location='cpu')['actor']);actor0w.eval()
        vp=dict(np.load(cfg['vprof']));E=V.Env97s();ep=0;n=cfg.get('nstep',3);g=cfg['gamma']
        buf=[];T={k:[] for k in ('f','bn','pv','a','r','d','g','f2','bn2','pv2','x')}
        def flush():
            if T['f']:
                q.put(('tr',{k:np.asarray(v) for k,v in T.items()}))
                for v in T.values():v.clear()
        while not stop.value:
            if ver.value!=myver:
                myver=ver.value;actor.load_state_dict(shared)
            cmx=cfg.get('combo_mix')                                   # K9w W3: per-episode combo (e.g. [['K9',.5],['K9d7',.5]])
            cb=cmx[int(rng.choice(len(cmx),p=np.array([float(x[1]) for x in cmx])/sum(float(x[1]) for x in cmx)))][0] if cmx else cfg.get('combo','K0')
            V.set_combo(cb)
            r8c=cfg.get('r8') or {}                                    # K9s: R8 plant (nominal / R8 DR), node cap from cfg 'caps', stage by active time
            nm,pl,lon=V.sample_plant(rng,float(r8c.get('nom_w',.3)),float(r8c.get('dr_scale',1.)),float(r8c.get('scan_delay2_p',.25)),under_p=float(r8c.get('under_p',0.)))   # 12/16: '덜 도는 차' 비율(기본 0 = 원래와 같음)
            cap=float(rng.choice(cfg['caps'])) if cfg.get('caps') else float(cfg['cap'])
            assert cap<=8.,'node cap above 8'
            stg=_stage(cfg,(tact.value if tact is not None else 0.)/60.)
            mname=_pick_map(rng,dict(cfg,maps=stg['maps']))
            seed=cfg['seed_lo']+int(rng.integers(0,cfg.get('seed_n',800)));start=_start(rng,dict(cfg,cap=cap,combo=cb),vp,V.MAPK[mname])
            dfk={'dfar':bool(rng.random()<cfg['p_dfar'])} if cfg.get('p_dfar') else {}
            if cfg.get('opp_p') and myver>=0:                         # F1ko: opponent scene (not during teacher demos)
                dfk['opp']=V.sample_opp(rng,cfg['opp_p'],float(start['s']) if start is not None else 0.,(np.asarray(vp['s']),np.asarray(vp['v'])))
            obs=E.reset(seed,pl,cap,lon=lon,laps=99,max_steps=cfg['ep_steps'],start=start,rw=dict(cfg.get('rw') or {},near=float(stg['near'])),train_term=True,map_name=mname,
                        dr=dict(allow=float(stg['allow']),yaw_max=float(stg['yaw_max'])),**dfk)      # K9s
            nb=int(rng.integers(*cfg.get('burn',(20,41)))) if start is not None else 0;bad=False
            if start is not None and start.get('still'):nb=0          # K9w2 W4: no X9 burn-in for a standstill restart (the policy itself starts)
            for _ in range(nb):                                   # X9 burn-in after a flying start (not recorded)
                with torch.inference_mode():
                    f,bn=base(torch.from_numpy(obs[None]));st,sp=compose(bn,torch.zeros(1,2),*RB)
                obs,*_=E.step(float(st),float(sp))
                if E.done:bad=True;break
            if bad:
                q.put(('ep',dict(w=wid,ep=ep,discard=True,reason=E.outcome,map=mname,stage=stg['name'],cap=cap)));ep+=1;continue
            E.cross=[];E.prog=0.
            pv=E.priv();R=0.;steps=0
            with torch.inference_mode():
                f,bn=base(torch.from_numpy(obs[None]))
            hist=[];teach=None;swd=0;swn=0
            exc=cfg.get('explore');exo=None                      # planC: exploration noise on the residual while the actor is frozen (critic-only phase)
            if exc and phase is not None and phase.value==0 and rng.random()<float(exc.get('p_ep',1.)):
                exo=(rng.normal(0.,1.,2)*np.array(exc['sig_ep'],float)).astype(np.float32)
            if myver<0 and cfg.get('demo_src')=='teacher':     # 97b raceline teacher drives (privileged); recorded in residual coordinates
                import f1_teacher as TT                                  # F1: R8 raceline teacher on the final map (K9 recipe: teacher demos, RLPD)
                ctx=dict(E.kw);tp_=dict(json.load(open(cfg['teacher_json']))['tp'],**cfg.get('teacher_over',{}));teach=TT.TeacherF1(E.core.track,ctx,tp_);teach.agent=E.core.sim.agents[0]
            while True:
                with torch.inference_mode():
                    if teach is not None:
                        u,vv=teach.act(E.raw);st0,sp0=base_phys(bn,RB[3]);dv=vv-float(sp0)
                        a=torch.tensor([[(u-float(st0))/RB[0],dv/RB[1] if dv>0 else dv/RB[2]]],dtype=torch.float32).clamp(-1,1)
                    elif cfg.get('mode','sac')=='x9noise' or myver<0:
                        a=torch.clamp(torch.randn(1,2)*cfg.get('demo_noise',.15),-1,1)
                    else:a,_,_=actor.sample(f,bn)
                    if sw3 is not None:
                        cnt=sw3.counts(torch.from_numpy(obs[None]))[0];swm=bool(cnt[0]>=2 or cnt[1]>=float(swc.get('hold_k',1)));swd+=1;swn+=int(swm)
                        if not swm:a=actor0w.det(f,bn)
                    if exo is not None and teach is None:        # planC
                        a=torch.clamp(a+torch.from_numpy(exo+(rng.normal(0.,1.,2)*np.array(exc['sig_st'],float)).astype(np.float32))[None],-1.,1.)
                rr=0.;bnj=bn
                for j in range(cfg.get('repeat',1)):              # residual held for `repeat` sim steps; X9 base recomputed every step
                    with torch.inference_mode():st,sp=compose(bnj,a,*RB)
                    if cfg.get('opp_zone',{}).get('res_rw'):E._res_a=a.numpy()[0]          # 12/16 접근 2: 잔차를 env 보상에 알림
                    if teach is not None:
                        u,vv=teach.act(E.raw) if j>0 else (u,vv);st,sp=u,vv
                    obs,r,term,trunc,info=E.step(float(st),float(sp));R+=r;steps+=1;rr+=r
                    with torch.inference_mode():f2,bn2=base(torch.from_numpy(obs[None]))
                    bnj=bn2
                    if term or trunc or stop.value:break
                pv2=E.priv();r=rr
                hist.append((f.numpy()[0].astype(np.float16),bn.numpy()[0],pv,a.numpy()[0],r,float(term)))
                done=term or trunc
                # n-step: emit transition for index len(hist)-n (or all remaining at episode end)
                def emit(i,f2_,bn2_,pv2_,terminal):
                    m=len(hist)-i;ret=0.;gg=1.
                    for j in range(m):ret+=gg*hist[i+j][4];gg*=g
                    h=hist[i];T['f'].append(h[0]);T['bn'].append(h[1]);T['pv'].append(h[2]);T['a'].append(h[3]);T['r'].append(ret)
                    T['d'].append(terminal);T['g'].append(gg);T['f2'].append(f2_);T['bn2'].append(bn2_);T['pv2'].append(pv2_);T['x'].append(float(myver<0 or cfg.get('mode')=='x9noise'))
                f2n=f2.numpy()[0].astype(np.float16);bn2n=bn2.numpy()[0]
                if done:
                    for i in range(max(0,len(hist)-n),len(hist)):emit(i,f2n,bn2n,pv2,float(term))
                elif len(hist)>=n:
                    emit(len(hist)-n,f2n,bn2n,pv2,0.)
                if len(hist)>n+1:hist.pop(0)
                if len(T['f'])>=256:flush()
                f,bn,pv=f2,bn2,pv2
                if done or stop.value:break
            flush()
            q.put(('ep',dict(w=wid,ep=ep,map=mname,combo=cb,plant=nm,cap=cap,grid=start is None,still=bool(start is not None and start.get('still')),yaw=round(E.yaw_deg,2),
                             stage=stg['name'],explore=exo is not None,allow=E.allow,acap=round(float(lon.get('acap',0.)),2),art=bool(E.art.c.get('on')),art_fl=E.art.n_floor,art_dr=E.art.n_drop,s_end=round(float(E.prev),1),   # K9s
                             R=round(R,2),prog=round(E.prog,1),steps=steps,reason=E.outcome,opp=(E.opp or {}).get('kind') if getattr(E,'opp',None) else None,opp_contact=getattr(E,'opp_contact',None),
                             laps=len(E.cross),lap=(round(E.cross[1]-E.cross[0],2) if len(E.cross)>=2 else None),v=round(E.prog/max(1,steps)/.025,3),
                             fminclr=round(E.fminclr,3),ver=myver,**({'swf':round(swn/max(1,swd),3)} if sw3 is not None else {}))))
            ep+=1
        E.close()
    except Exception:
        q.put(('err',traceback.format_exc()))


# ---------------------------------------------------------------------------------------------- learner
class Replay:
    def __init__(self,N,P):
        self.N=N;self.i=0;self.n=0
        self.f=np.zeros((N,FD),np.float16);self.f2=np.zeros((N,FD),np.float16)
        self.bn=np.zeros((N,2),np.float32);self.bn2=np.zeros((N,2),np.float32);self.pv=np.zeros((N,P),np.float32);self.pv2=np.zeros((N,P),np.float32)
        self.a=np.zeros((N,2),np.float32);self.r=np.zeros(N,np.float32);self.d=np.zeros(N,np.float32);self.g=np.zeros(N,np.float32);self.x=np.zeros(N,np.float32)
    def add(self,T):
        m=len(T['r'])
        idx=(self.i+np.arange(m))%self.N
        for k in ('f','f2','bn','bn2','pv','pv2','a','r','d','g','x'):getattr(self,k)[idx]=T[k]
        self.i=(self.i+m)%self.N;self.n=min(self.N,self.n+m)
    def sample(self,B,rng,dev):
        idx=rng.integers(0,self.n,B)
        out={k:torch.from_numpy(getattr(self,k)[idx]) for k in ('f','f2','bn','bn2','pv','pv2','a','r','d','g','x')}
        return {k:(v.float() if v.dtype==torch.float16 else v).to(dev,non_blocking=True) for k,v in out.items()}


def cat_batch(A,B):return {k:torch.cat([A[k],B[k]],0) for k in A}


def train(cfg,out):
    import torch.multiprocessing as mp
    V=envmod(cfg)
    if cfg.get('demo_steps',0) and cfg.get('demo_src')!='teacher':raise SystemExit('F1: demos only from the F1 teacher (demo_src teacher, teacher_json)')   # F1
    for cb_,_w in (cfg.get('combo_mix') or []):assert S98C.COMBOS[cb_][0]<=8. and S98C.COMBOS[cb_][1:]in((4.,7.),(3.,7.)),'F1 combo_mix: 8/4/7 or 8/3/7 only'   # F1: node accel {3,4} mix (12/15 22:50)
    _c=S98C.COMBOS[cfg['combo']];assert _c[0]<=8. and _c[1]<=4. and _c[2]<=7. and max(cfg.get('caps') or [cfg['cap']])<=8.,'F1 limits: cap <= 8, accel <= 4, decel <= 7'   # F1 (12/16 00:55): fixed K combos (8/4/4, 8/3/4, 8/4/5)
    out=Path(out);out.mkdir(parents=True,exist_ok=True);(out/'cfg.json').write_text(json.dumps(cfg,indent=1))
    import hashlib                                                                                 # K9s: provenance of the files loaded by path
    (out/'provenance.json').write_text(json.dumps({'plant_real':[str(V.R8_PATH),hashlib.sha256(Path(V.R8_PATH).read_bytes()).hexdigest()],
        'lidar_art':[str(V.ART_PATH),hashlib.sha256(Path(V.ART_PATH).read_bytes()).hexdigest()],'r8_nominal':V.R8.nominal(),'r8_dr':V.R8.DR,
        'init_actor_sha256':hashlib.sha256(Path(cfg['init_actor']).read_bytes()).hexdigest() if cfg.get('init_actor') else None,
        'base_ts_sha256':hashlib.sha256(Path(cfg.get('base_ts',X9TS)).read_bytes()).hexdigest()},indent=1,default=str))
    dev=torch.device('cuda');torch.manual_seed(cfg['seed']);rng=np.random.default_rng(cfg['seed'])
    if cfg.get('gpu_frac'):torch.cuda.set_per_process_memory_fraction(cfg['gpu_frac'])
    # privileged dim from a dummy env
    E=V.Env97s();E.reset(cfg['seed_lo'],V.R8.nominal(),cfg['cap'],laps=1,max_steps=10);P=len(E.priv());E.close()      # K9s: R8 dummy env
    actor=ResActor(cfg.get('ahid',256),cfg.get('ls0',-1.5),cfg.get('ls_max',1.)).to(dev)
    if cfg.get('init_actor'):actor.load_state_dict(torch.load(cfg['init_actor'],map_location=dev)['actor'])
    critic=Critic(P,cfg.get('ens',2),cfg.get('chid',512)).to(dev);targ=copy.deepcopy(critic)
    pad=0
    if cfg.get('init_critic'):
        ck=torch.load(cfg['init_critic'],map_location=dev)
        pad=critic.l1.w.shape[1]-ck['critic']['l1.w'].shape[1]                        # K9s: extra privileged entries -> zero columns before the 2 action columns
        assert pad in (0,V.PRIV_EXT_N if V.PRIV_EXT else 0,5 if V.OPP_PRIV else 0),('critic input mismatch',pad)   # F1 04:25: + 5 opponent entries (blind checkpoint -> fast)
        def _padw(w):return w if pad==0 else torch.cat([w[:,:-2],torch.zeros(w.shape[0],pad,w.shape[2],device=w.device,dtype=w.dtype),w[:,-2:]],1)
        critic.load_state_dict(dict(ck['critic'],**{'l1.w':_padw(ck['critic']['l1.w'])}));targ.load_state_dict(dict(ck['targ'],**{'l1.w':_padw(ck['targ']['l1.w'])}))
    log_alpha=torch.tensor(math.log(cfg.get('alpha0',.01)),device=dev,requires_grad=True)
    oa=torch.optim.Adam(actor.parameters(),lr=cfg.get('lr_a',1e-4),fused=True);oc=torch.optim.Adam(critic.parameters(),lr=cfg.get('lr_c',3e-4),fused=True)
    cpl=list(critic.parameters());tpl=list(targ.parameters())
    oal=torch.optim.Adam([log_alpha],lr=cfg.get('lr_al',3e-4));H=cfg.get('target_ent',-2.)
    if cfg.get('init_critic'):
        ck0=torch.load(cfg['init_critic'],map_location=dev)
        if 'oa' in ck0 and 'oc' in ck0:
            oa.load_state_dict(ck0['oa'])
            if pad:                                                                   # K9s: pad the Adam moments of l1.w (parameter 0 of the critic) the same way
                st0=ck0['oc']['state'][0]
                for kk in ('exp_avg','exp_avg_sq'):st0[kk]=_padw(st0[kk])
            oc.load_state_dict(ck0['oc'])
        if 'log_alpha' in ck0:log_alpha.data.fill_(ck0['log_alpha'])
    lr_a0=cfg.get('lr_a',1e-4);lr_c0=cfg.get('lr_c',3e-4);lrw=cfg.get('lr_warm',0);lrwa=cfg.get('lr_warm_a',0)
    for gq in oa.param_groups:gq['lr']=lr_a0                                          # K9s: cfg lr (not the checkpoint's)
    for gq in oc.param_groups:gq['lr']=lr_c0
    shared={k:v.detach().cpu().clone().share_memory_() for k,v in actor.state_dict().items()}
    ctx=mp.get_context('fork');q=ctx.Queue(maxsize=cfg.get('qmax',24));ver=ctx.Value('i',-1);stop=ctx.Value('i',0);tact=ctx.Value('d',0.)   # K9s: tact = active seconds
    phase=ctx.Value('i',0)                                                            # planC: 0 = critic-only phase, 1 = actor updates running
    anc=cfg.get('anchor');actor0=None;t_warm=None;fanc=None
    if anc:                                                                           # planC: frozen copy of the initial (K9 = Q1) actor
        actor0=copy.deepcopy(actor).eval();[p_.requires_grad_(False) for p_ in actor0.parameters()];fanc=open(out/'anchor.jsonl','a')
    if cfg.get('init_actor') and not cfg.get('demo_steps',0):ver.value=0
    procs=[ctx.Process(target=worker,args=(w,cfg,q,shared,ver,stop,tact,phase),daemon=True) for w in range(cfg['workers'])]
    for p in procs:p.start()
    (out/'pids.txt').write_text(' '.join(str(p.pid) for p in procs)+' '+str(os.getpid()))
    rb=Replay(cfg['buf'],P);demo=Replay(cfg.get('demo_buf',1),P) if cfg.get('rlpd') else None
    t0=time.time();last_dump=time.time();n_tr=0;n_up=0;n_disc=0;eps=[];last_log=0.;last_ck=0.;last_pub=0;stats=[];flog=open(out/'train_log.jsonl','a')
    el=0.;t_prev=time.time();paused=0.;gap_max=float(cfg.get('pause_gap_s',5.))        # K9s: active-time clock
    bc_w=cfg.get('bc_w',0.);l2=cfg.get('l2_res',0.);B=cfg.get('batch',512);utd=cfg.get('utd',.25);tau=cfg.get('tau',.005);ad=cfg.get('actor_every',2)
    demo_steps=cfg.get('demo_steps',0);warm=cfg.get('critic_warm',0)
    def publish():
        sd=actor.state_dict()
        for k in shared:shared[k].copy_(sd[k].detach().cpu())
        ver.value=max(0,ver.value)+1
    try:
        while True:
            now_=time.time();dt_=now_-t_prev;t_prev=now_                         # K9s: a long gap = paused (SIGSTOP by the thermal guard) -> not counted
            if dt_>gap_max:paused+=dt_
            else:el+=dt_
            tact.value=el
            if el>cfg['hours']*3600 or (out/'STOP').exists():break
            # drain queue
            got=0
            while n_tr<cfg.get('learn_start',20000) or int(n_tr*utd)-n_up<cfg.get('slack',2000):
                try:msg=q.get(timeout=.001 if got or n_tr>=cfg.get('learn_start',20000) else .5)
                except Exception:break
                kind,dat=msg
                if kind=='tr':
                    if demo is not None and n_tr<demo_steps:demo.add(dat)
                    rb.add(dat);n_tr+=len(dat['r']);got+=1
                elif kind=='ep':
                    flog.write(json.dumps(dict(t=round(el),ep=dat))+'\n')
                    if dat.get('discard'):n_disc+=1
                    else:eps.append(dat)
                elif kind=='err':print(dat,flush=True);raise RuntimeError('worker error')
                if got>=50:break
            if n_tr<cfg.get('learn_start',20000):continue
            if ver.value<0 and n_tr>=demo_steps and n_up>=warm:publish()
            # updates proportional to new data
            want=int(n_tr*utd)-n_up
            for _ in range(min(max(want,0),cfg.get('max_burst',200))):
                if demo is not None and demo.n>0:
                    b=cat_batch(rb.sample(B//2,rng,dev),demo.sample(B-B//2,rng,dev))
                else:b=rb.sample(B,rng,dev)
                if lrw and n_up<=lrw:
                    for gq in oc.param_groups:gq['lr']=lr_c0*max(n_up,1)/lrw
                    if not lrwa:
                        for gq in oa.param_groups:gq['lr']=lr_a0*max(n_up,1)/lrw
                if lrwa and warm<=n_up<=warm+lrwa:                                # K9s: actor lr ramp counted from the end of the critic-only phase
                    for gq in oa.param_groups:gq['lr']=lr_a0*max(n_up-warm,1)/lrwa
                alpha=log_alpha.exp().detach()
                with torch.no_grad():
                    a2,lp2,_=actor.sample(b['f2'],b['bn2'])
                    qt=targ(b['f2'],b['bn2'],b['pv2'],a2)
                    if critic.E>2:qt=qt[torch.randperm(critic.E,device=dev)[:2]]
                    qt=qt.min(0).values-alpha*lp2
                    y=b['r']+b['g']*(1-b['d'])*qt
                qs=critic(b['f'],b['bn'],b['pv'],b['a'])
                lc=((qs-y.unsqueeze(0))**2).mean(0).sum()
                oc.zero_grad(set_to_none=True);lc.backward();nn.utils.clip_grad_norm_(critic.parameters(),cfg.get('clip_c',10.));oc.step()
                with torch.no_grad():
                    torch._foreach_lerp_(tpl,cpl,tau)
                n_up+=1
                if n_up>=warm and phase.value==0:phase.value=1;t_warm=el          # planC: workers stop the critic-phase exploration noise
                if n_up>=warm and n_up%ad==0:
                    a,lp,mu=actor.sample(b['f'],b['bn'])
                    qn=critic(b['f'],b['bn'],b['pv'],a);qn=qn.mean(0) if cfg.get('actor_q','mean')=='mean' else qn.min(0).values
                    qsc=qn.abs().mean().detach().clamp(min=1.) if cfg.get('qnorm') else 1.
                    la=(alpha*lp-qn).mean()/qsc
                    if bc_w>0:
                        w=b['x'] if cfg.get('bc_on','demo')=='demo' else torch.ones_like(b['x'])
                        la=la+bc_w*((torch.tanh(mu)-b['a'])**2).sum(1).mul(w).sum()/w.sum().clamp(min=1.)
                    if l2>0:la=la+l2*(torch.tanh(mu)**2).sum(1).mean()
                    lam=0.;dlt=None
                    if actor0 is not None:                                  # planC: anchor to the frozen Q1 actor (same observation), lam linear in active time
                        with torch.no_grad():a0=actor0.det(b['f'],b['bn'])
                        dlt=torch.tanh(mu)-a0
                        lam=anc['lam0']+(anc['lam_end']-anc['lam0'])*min(1.,max(0.,(el-t_warm)/max(1.,cfg['hours']*3600-t_warm)))
                        if anc.get('no_opp'):                              # 12/16 접근 1: 상대가 없거나 8 m 밖인 상태에서만 F40 출력에 묶음(pv 끝 5칸 = 상대 있음, 앞 x/5, …)
                            wq=((b['pv'][:,-5]<.5)|(b['pv'][:,-4].abs()>=1.6)).float();la=la+lam*((dlt**2).sum(1)*wq).sum()/wq.sum().clamp(min=1.)
                        else:la=la+lam*(dlt**2).sum(1).mean()
                    if actor0 is not None and cfg.get('caps_rel'):          # planC: CAPS on the difference to Q1 only
                        if cfg.get('caps_t',0.)>0:
                            mu2,_=actor(b['f2'],b['bn2']);nd=(1-b['d']).unsqueeze(1)
                            with torch.no_grad():a02=actor0.det(b['f2'],b['bn2'])
                            la=la+cfg['caps_t']*(((dlt-(torch.tanh(mu2)-a02))**2)*nd).sum(1).mean()
                        if cfg.get('caps_s',0.)>0:
                            fn_=b['f']+cfg.get('caps_sig',.02)*torch.randn_like(b['f']);mun,_=actor(fn_,b['bn'])
                            with torch.no_grad():a0n=actor0.det(fn_,b['bn'])
                            la=la+cfg['caps_s']*((dlt-(torch.tanh(mun)-a0n))**2).sum(1).mean()
                    elif cfg.get('caps_t',0.)>0 or cfg.get('caps_s',0.)>0:   # CAPS smoothness (Mysore et al. 2021): temporal + spatial
                        m0=torch.tanh(mu)
                        if cfg.get('caps_t',0.)>0:
                            mu2,_=actor(b['f2'],b['bn2']);nd=(1-b['d']).unsqueeze(1)
                            la=la+cfg['caps_t']*(((m0-torch.tanh(mu2))**2)*nd).sum(1).mean()
                        if cfg.get('caps_s',0.)>0:
                            mun,_=actor(b['f']+cfg.get('caps_sig',.02)*torch.randn_like(b['f']),b['bn'])
                            la=la+cfg['caps_s']*((m0-torch.tanh(mun))**2).sum(1).mean()
                    oa.zero_grad(set_to_none=True);la.backward();nn.utils.clip_grad_norm_(actor.parameters(),cfg.get('clip_a',5.));oa.step()
                    if cfg.get('auto_alpha',True):
                        lal=-(log_alpha*(lp.detach()+H)).mean();oal.zero_grad(set_to_none=True);lal.backward();oal.step()
                    if n_up%200==0:stats.append(dict(lc=float(lc),la=float(la),q=float(qs.mean()),alpha=float(alpha),ent=float(-lp.mean()),
                                                      amu0=float(torch.tanh(mu[:,0]).abs().mean()),amu1=float(torch.tanh(mu[:,1]).mean()),
                                                      **(dict(dq1s=float(dlt[:,0].abs().mean()),dq1v=float(dlt[:,1].abs().mean()),lam=float(lam)) if dlt is not None else {})))
                    if fanc is not None and n_up%2000==0 and n_up-warm<=60000:      # planC: is the anchor holding right after the actor starts?
                        fanc.write(json.dumps(dict(t=round(el,1),since=round(el-t_warm,1),n_up=n_up,lam=round(float(lam),3),dq1_steer=round(float(dlt[:,0].abs().mean()),4),dq1_speed=round(float(dlt[:,1].abs().mean()),4),
                                                   dq1_speed_signed=round(float(dlt[:,1].mean()),4),lr_a=oa.param_groups[0]['lr'],q=round(float(qs.mean()),3)))+'\n');fanc.flush()
                if bc_w>0 and cfg.get('bc_decay'):bc_w=max(cfg.get('bc_min',0.),bc_w*cfg['bc_decay'])
                if l2>0 and n_up>=warm and cfg.get('l2_decay'):l2=max(cfg.get('l2_min',0.),l2*cfg['l2_decay'])
            if ver.value>=0 and n_up-last_pub>=cfg.get('pub_every',500):publish();last_pub=n_up
            if el-last_log>cfg.get('log_s',120):
                last_log=el;E_=eps[-200:]
                def m(k,f=lambda e:True):
                    x=[e[k] for e in E_ if f(e) and e[k] is not None];return round(float(np.mean(x)),3) if x else None
                rs=[e['reason'] for e in E_];S_=stats[-50:]
                surv=lambda f:(lambda x:[round(sum(e['reason']=='trunc' for e in x)/max(1,len(x)),2),len(x)])([e for e in E_ if f(e)])     # K9s: share of episodes that ran all ep_steps
                k9s=dict(stage=_stage(cfg,el/60.)['name'],paused=round(paused),steps=m('steps'),surv=surv(lambda e:True)[0],
                         surv_map={k:surv(lambda e,k=k:e['map']==k) for k in sorted(set(e['map'] for e in E_))},
                         surv_cap={str(k):surv(lambda e,k=k:e['cap']==k) for k in sorted(set(e['cap'] for e in E_))},
                         end67=round(sum((e['reason']!='trunc') and 47.5<=(e['s_end']-1.4)%V.TL<52. for e in E_)/max(1,len(E_)),3))
                line=dict(t=round(el),**k9s,n_tr=n_tr,n_up=n_up,ver=ver.value,wver=m('ver'),eps=len(eps),R=m('R'),v=m('v'),lap=m('lap'),
                          crash=round(sum(r in ('collision','intrusion','near','jump','stalled') for r in rs)/max(1,len(rs)),3),
                          reasons={r:rs.count(r) for r in set(rs)},**({k:round(float(np.mean([s[k] for s in S_])),4) for k in S_[0]} if S_ else {}),
                          gpu_mb=round(torch.cuda.max_memory_allocated()/2**20),bc_w=round(bc_w,4),disc=n_disc,l2=round(l2,4))
                print(json.dumps(line),flush=True);flog.write(json.dumps(dict(t=round(el),stat=line))+'\n');flog.flush()
            if (out/'DUMP').exists() and (out/'DUMP').stat().st_mtime>last_dump:
                last_dump=(out/'DUMP').stat().st_mtime;torch.save(dict(actor=actor.state_dict(),critic=critic.state_dict(),targ=targ.state_dict(),n_up=n_up,n_tr=n_tr,cfg=cfg,oa=oa.state_dict(),oc=oc.state_dict(),log_alpha=float(log_alpha)),out/f'ck_{int(el/60):04d}m.pt')
            if el-last_ck>=cfg.get('ck_s',1200):
                last_ck+=cfg.get('ck_s',1200);torch.save(dict(actor=actor.state_dict(),critic=critic.state_dict(),targ=targ.state_dict(),n_up=n_up,n_tr=n_tr,cfg=cfg,oa=oa.state_dict(),oc=oc.state_dict(),log_alpha=float(log_alpha)),
                                               out/f'ck_{int(round(last_ck/60)):04d}m.pt')
    finally:
        stop.value=1
        torch.save(dict(actor=actor.state_dict(),critic=critic.state_dict(),targ=targ.state_dict(),n_up=n_up,n_tr=n_tr,cfg=cfg,oa=oa.state_dict(),oc=oc.state_dict(),log_alpha=float(log_alpha)),out/'ck_last.pt')
        time.sleep(2)
        for p in procs:
            p.join(timeout=10)
            if p.is_alive():p.terminate()
        flog.close()


# ---------------------------------------------------------------------------------------------- export
META_KEYS_FROM=X9TS


def export(ckpt,out,note=''):
    ex={'metadata.json':''};torch.jit.load(META_KEYS_FROM,map_location='cpu',_extra_files=ex);meta=json.loads(ex['metadata.json'])
    actor=ResActor();sd=torch.load(ckpt,map_location='cpu');actor.load_state_dict(sd['actor']);actor.eval()
    c=sd.get('cfg',{});bts=c.get('base_ts',X9TS);rs,rvp,rvn=c.get('r_st',.12),c.get('r_vp',2.),c.get('r_vn',1.)
    cb=c.get('combo','K0');cap,ac,dc=S98C.COMBOS[cb];vb=float(c.get('base_vmax',6.))
    assert cap<=8. and ac<=4. and dc<=7.,'K9s limits'                                    # K9s
    m=MergedPolicy(load_base(c),actor,rs,rvp,rvn,vb,cap,float(c.get('r_st2',0.)),float(c.get('r_vn2',0.)),float(c.get('res_pw',5.))).eval()   # 12/16 FKZ2: 넓힌 끝(기본 0 = 원래)
    for p in m.parameters():p.requires_grad_(False)
    ts=torch.jit.script(m)
    import hashlib
    meta['base_sha256']=hashlib.sha256(Path(bts).read_bytes()).hexdigest();meta['hj97s_base_ts']=str(bts)
    meta.pop('hj95a_note',None);meta['max_speed']=float(cap)
    if c.get('base_kind')=='hyb':meta['base_act_ts']=str(c['base_act_ts']);meta['base_act_sha256']=hashlib.sha256(Path(c['base_act_ts']).read_bytes()).hexdigest()   # 12/16 접근 2
    meta['hj99d_combo']=dict(name='K9s' if cb=='K9d7' else cb,speed_cap_mps=cap,max_acceleration=ac,max_deceleration=dc,caps_trained=c.get('caps'))   # K9s
    meta['hj99d_note']=(f'F1 (12/15): residual SAC on the final map FinalIsland (outer path B) on top of the F1 DAgger student, R8 vehicle model; node speed_limit {c.get("caps") or cap} (trained), max_acceleration {ac:g}, max_deceleration {dc:g}. 97s-style residual SAC on top of a frozen model-8-structure base ({Path(bts).name}; bounded residual: steer +-{rs} rad, speed -{rvn}..+{rvp} m/s; '
                        'deploy WITHOUT response compensation; simulation only, not validated on the real car). '+note)
    meta['hj97s_ckpt']=str(ckpt)
    ts.save(str(out),_extra_files={'metadata.json':json.dumps(meta)})
    return out


if __name__=='__main__':
    if sys.argv[1]=='train':train(json.loads(Path(sys.argv[2]).read_text()),sys.argv[3])
    elif sys.argv[1]=='export':print(export(sys.argv[2],sys.argv[3],sys.argv[4] if len(sys.argv)>4 else ''))
