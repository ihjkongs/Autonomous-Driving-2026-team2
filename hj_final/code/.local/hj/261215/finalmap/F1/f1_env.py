"""F1 (12/15) COPY of .local/hj/261214/k9s/hj_env_k9s.py (original untouched). Changes (all marked 'F1'):
 (1) base map selectable: env F1_BASEMAP (default 'Qualifying_20261201' = original behaviour, used for the bit-identity check) or 'FinalIsland'.
     The base map gives MAP, the centreline CL/WR/WL (progress, laps, flying starts) from .local/hj/261215/finalmap/maps/<MAP>/.
 (2) find_track_dir: names 'FinalIsland*' load from finalmap/maps/<name> or finalmap/F1/maps/<name> (wall-perturbation variants, same centreline).
 (3) off-route polygon (sections.json shortcut_A.offroute_polygon_xy): car centre inside -> terminal 'offroute' (training: penalty; evaluation: failure).
     Active only when the base map is FinalIsland.
 (4) wobble straight window: s 2-13 (Q) / s 22-32 (FinalIsland straight2) — info only.
--- K9s docstring ---
K9s COPY of 261209/narrow/k9r/hj_env_k9r.py (12/14, originals untouched). Simulation only. Changes (all marked 'K9s'):
 (1) vehicle model = R8 only (261212/plantA/plant_real.py loaded by path, install() at import): sample_plant() returns R8.nominal() / R8.sample(rng);
     reset() refuses a longitudinal dict without r8=True. The steering chain k*u+b -> lag -> understeer is this file's own (unchanged); dmax / acap /
     asymmetric speed response come from the R8 gym patches (they read agent.response_parameters).
 (2) node limits: limiter Lim(4, 7) = combo 'K9d7' (8/4/7, added here); the per-episode node cap (6 / 7 / 8) is the `limit` argument (trainer cfg 'caps').
 (3) sensor DR on the POLICY observation only: LiDAR yaw (beam shift, K9r code; reset(dr={'yaw_max': deg}) -> U(-yaw_max, +yaw_max) every episode),
     braking floor points + acceleration dropouts (261212/finalN/code/lidar_art.py loaded by path = K9p code path; module ART / ART_OFF_P).
     Order: yaw shift -> artefacts -> far no-return injection (rmax 9.5) -> 4-frame history (same order as the judge harness narrow_sim.ArtPolK).
 (4) staged start support: reset(dr={'allow': A}) = body allowance A m per side: gym collision body AND the training terminations
     ('intrusion' / 'near') use the body shrunk by A; the wall-proximity reward and fminclr keep the standard body 0.57 x 0.29.
 (5) priv(): optional extra privileged entries for the critic only (PRIV_EXT; R8 parameters, yaw, artefact flag, allowance, near threshold).
 (6) priv() entry 'lc' (longitudinal command state): R8Lon has no slewed command -> the speed target last sent to the plant (same slot, same scale).
--- k9r docstring ---
K9r COPY of k9w/hj_env_k9w.py (12/11, original untouched): + QualD maps + per-episode LiDAR yaw DR on the POLICY observation
(beam shift k = round(delta/0.2496 deg), same definition as .local/hj/261210/lidar_rot/sim_rot.py; module YAW = dict(p, max_deg) or None).
--- k9w docstring ---
K9w COPY of hj_env99da.py (12/9 narrow, hj_env99da.py untouched): map-width randomisation for the K9 continuation.
Changes (all marked 'K9w'): (1) f1tenth_gym find_track_dir patched at import so 'QualN..' names load .local/hj/261209/narrow/maps/<name>/
(nothing is put into installation/maps); (2) Env97s.reset(..., map_name=None) drives on that map (default = original MAP);
(3) the critic's privileged half-widths wr/wl are reduced by k x 0.05 m on a QualNxx map (k = MAPK[name]); (4) a flying start's
lateral offset is clamped to the narrowed width (same rule as the trainer's _start: |d| <= clip(w - .25, 0, .12)).
Centreline x, y of the narrowed maps equal the original -> progress / laps unchanged. Everything else is identical.
--- original docstring ---
99d COPY of hj_env99a.py (99a file untouched): imports hj_sim99da / hj_env99da (K9 = 8/4/4 added), seeds 993xxx, work dir 261207/99d. 99a docstring:
99a COPY of hj_env98a.py (98a file untouched): imports hj_sim99a (K5-K8); adds LONW (cfg lon_wide_p, = 98c hj_env98c lon_wide_p):
share of non-TM DR episodes whose LON is a TM-like wide random draw scaled x a/2, d/3 (command a / d). LONW = 0 -> identical to hj_env98a.
--- original docstring ---
98a COPY of hj_env97s.py (original untouched) for a limit combo (module COMBO, set_combo(c); default K0 = original):
  speed limiter Lim(a, d), cap guard 8, PF / DR LON = combo LON (hj_sim98a.lon_combo), TM env-default random LON scaled
  (hj_sim98a.tm_scale) -- the same definitions as hj_sim98a (checked: step-wise == hj_sim98a judged form, progress.log).
97s SAC environment (simulation only; brief .local/hj/261205/BRIEF_97s_sac.md + BRIEF_97_COMMON.md). NEW file, nothing existing modified.

Step-wise copy of the gate harness path  panel/m8comp/sim.py  job() -> hj_eval_qual88.drive(act='real') with sim.Pol (no compensation):
  obs (4 x 1080 raw, ScanObservation delay frames from the plant dict / REAL) -> drop injection (rmax 9.5, sim.Pol rng = seed)
  -> policy(TS-equivalent) -> (st, sp) -> Lim(a2,d3).up(min(sp, limit)) -> drive(): clip, k*u+b, s*v, steer delay queue, lag tau,
  understeer curvature map -> core.step -> collision / laps / stall exactly as drive().
Only the policy is outside (agent gives the TS output (st, sp) each step). With start=None, exact_clr=True this reproduces sim.py
bit-for-bit (verified in progress.log); training uses a fast EDT body clearance (approximate) + a swept-body raster intrusion check
(stricter than the evaluator: consecutive poses interpolated, any body sample on an occupied cell -> terminal 'intrusion').
Reward (BRIEF_97_COMMON recommendation): progress (m, centerline projection) - c_dst*|d steer| - wall proximity (clearance < 6 cm)
- terminal penalty (collision / intrusion / near contact / stall).  Privileged state is returned for the critic only.
Plants: the 8 gate2 plants (gen_jobs.py / hj_sim94a constants copied), DR sampler `sample_plant`."""
import json,os,sys,math,time,copy,importlib.util
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):os.environ[_k]='1'
from pathlib import Path
from collections import deque
import numpy as np
REPO=Path('/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2');SRC=REPO/'src/f1tenth'   # K9w: copy lives outside src/f1tenth
sys.path.insert(0,str(REPO/'.local/hj/disposable/261204/panel/m8comp'))
import sim as S              # gate harness (read only): Lim, metrics, sof
import hj_eval_qual88 as E88
import hj_sim99da as S98   # 99a
COMBO='K0'
YAW=None             # K9r: dict(p=.8, max_deg=2.5) -> per-episode LiDAR yaw (set by the trainer from cfg 'yaw')
# ---- K9s ----
HJ=REPO/'.local/hj'
def _load_by_path(name,path):
    sp=importlib.util.spec_from_file_location(name,str(path));m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
R8_PATH=HJ/'261212/plantA/plant_real.py';ART_PATH=HJ/'261212/finalN/code/lidar_art.py'
R8=_load_by_path('plant_real_k9s',R8_PATH);R8.install()      # K9s: R8 gym patches (act only for agents whose lon dict has r8=True)
LA=_load_by_path('lidar_art_k9s',ART_PATH)                   # K9s: braking floor points / acceleration dropouts (read only, not copied)
S98.COMBOS.setdefault('K9d7',(8.,4.,7.));S98.COMBOS.setdefault('K9a3d7',(8.,3.,7.))   # F1: + node accel 3 / decel 7 (12/15 22:50 info condition, SAC mix)                     # K9s: node limits accel 4 / decel 7 (cap comes per episode as `limit`)
ART=None;ART_OFF_P=.5      # K9s: artefact cfg (lidar_art dict) or None; share of episodes with artefacts off
PRIV_EXT=False             # K9s: append PRIV_EXT_N extra privileged entries (critic only)
PRIV_EXT_N=10
BODY_L,BODY_W=.57,.29
YAW_INC=4.7/1079*180/math.pi
LONW=0.         # 99a: share of non-TM episodes with wide random LON (cfg lon_wide_p); 0 = 98a behaviour
WIDE=0.         # 98a: share of DR episodes drawn from the wide (G3-like) plant range (cfg dr_wide); 0 = original DR
def set_combo(c):
    global COMBO;assert c in S98.COMBOS;COMBO=c

MAP=E88.MAP;REAL=dict(E88.REAL)
BASEMAP=os.environ.get('F1_BASEMAP','Qualifying_20261201')                        # F1
FINALD=HJ/'261215/finalmap/maps';F1MAPS=HJ/'261215/finalmap/F1/maps'               # F1
AMAPS=HJ/'261215/finalmap/Aroute/maps'                                            # 12/16 FSWA: 지름길 A 지도(읽기 전용)
AROUTE=BASEMAP.startswith('FinalIslandAo')
if BASEMAP!=E88.MAP:MAP=BASEMAP;_CLRAW=np.loadtxt((AMAPS if AROUTE else FINALD)/MAP/(MAP+'_centerline.csv'),delimiter=',')     # F1 (+ A)
else:_CLRAW=E88._cl                                                                # F1
OFFPOLY=None                                                                       # F1: shortcut polygon (FinalIsland only)
if AROUTE:                                                                          # 12/16 FSWA: 바깥길 B = 이탈(지름길 A 작업자 a_sections.json, 읽기 전용)
    OFFPOLY=np.array(json.loads((HJ/'261215/finalmap/Aroute/a_sections.json').read_text())['B_fail_polygon_xy'],float)
elif MAP.startswith('FinalIsland'):
    OFFPOLY=np.array(json.loads((HJ/'261215/finalmap/sections.json').read_text())['shortcut_A']['offroute_polygon_xy'],float)
def in_offpoly(x,y):
    """F1: ray-casting point-in-polygon for the shortcut polygon."""
    if OFFPOLY is None:return False
    P=OFFPOLY;n=len(P);c=False;j=n-1
    for i in range(n):
        xi,yi=P[i];xj,yj=P[j]
        if ((yi>y)!=(yj>y)) and (x<(xj-xi)*(y-yi)/(yj-yi+1e-12)+xi):c=not c
        j=i
    return c
# K9w: narrowed maps (QualN05/10/15 = walls k x 5 cm thicker per side; QualN00 = specks removed only)
NARROW=REPO/'.local/hj/261209/narrow/maps'
class _MapK(dict):       # K9w2 (12/10): QualR<seed> local-perturbation maps -> k of their base (provenance.json k_px)
    def __missing__(self,k):
        if str(k).startswith('FinalIsland'):self[k]=0;return 0          # F1: variants keep the centreline / width
        v=int(json.loads((NARROW/k/'provenance.json').read_text()).get('k_px',0));self[k]=v;return v
MAPK=_MapK({MAP:0,'QualN00':0,'QualN05':1,'QualN10':2,'QualN15':3,'QualK05':1,'QualK10':2,'QualK15':3})   # QualK = specks kept (22:12)
import f1tenth_gym.envs.track.track as _TT
if not getattr(_TT,'_f1_patched',False):
    _orig_find=_TT.find_track_dir
    def _find(name):
        d=NARROW/str(name)
        if str(name).startswith(('QualN','QualK','QualR','QualD')) and d.is_dir():return d
        if str(name).startswith('FinalIsland'):                                     # F1
            for base in ((AMAPS,F1MAPS,FINALD) if AROUTE else (F1MAPS,FINALD)):                                   # F1: own copy first (yaml + width key)
                if (base/str(name)).is_dir():return base/str(name)
        return _orig_find(name)
    _TT.find_track_dir=_find;_TT._k9w_patched=True;_TT._f1_patched=True
LON=dict(acceleration=2.,deceleration=3.,time_constant=.18,delay=.075,command_acceleration=2.,command_deceleration=3.)
PF=dict(k=1.30,b=-.025,Ku=.09,steer_delay=0,steer_tau=.04,s=1.07)
PC=dict(PF,steer_delay=1)
TM=dict(Ku=.025,k=1.12,steer_delay=1,b=-.02,s=1.06)
GATE={'PF':PF,'Ku.08':dict(PF,Ku=.08),'s1.08':dict(PF,s=1.08),'s1.04':dict(PF,s=1.04),'PC':PC,'PCtau.06':dict(PC,steer_tau=.06),
      'k1.35':dict(PF,k=1.35),'TM':TM}
WORST=dict(PC,steer_tau=.06,s=1.08,Ku=.10,k=1.25)
DROP=dict(rmax=9.5)
X9=str(SRC/'results/hj/261205/95a_main/driving_policy_m8dagger95a_x9_off.ts')
CL=_CLRAW[:,:2];CLOSED=np.vstack([CL,CL[:1]])
ARC=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(CLOSED,axis=0),axis=1))];TL=float(ARC[-1])
WR=_CLRAW[:,2];WL=_CLRAW[:,3]


def lon_for(pn):return None if pn=='TM' else S98.lon_combo(COMBO)


def _curv():
    """signed centerline curvature per vertex (smoothed), for the critic's look-ahead."""
    p=CL;n=len(p);k=np.zeros(n)
    for i in range(n):
        a,b,c=p[i-2],p[i],p[(i+2)%n]
        ab=b-a;bc=c-b;cr=ab[0]*bc[1]-ab[1]*bc[0]
        k[i]=2*cr/(np.linalg.norm(ab)*np.linalg.norm(bc)*np.linalg.norm(c-a)+1e-9)
    ker=np.ones(5)/5;k=np.convolve(np.r_[k[-2:],k,k[:2]],ker,'valid');return k
KAPPA=_curv()
LOOK=np.array([.5,1.,1.5,2.,3.,4.,5.,6.,8.,10.])


LONK=None      # F1k (12/15 23:05): dict(nom=4., lo=2.5, hi=5.) -> plant (R8Lon) deceleration limit override: nominal plant nom, DR plant U(lo, hi)
def sample_plant(rng,nom_w=.3,scale=1.,delay2_p=.25,under_p=0.):
    """K9s: R8 only. 'R8' = plant_real.nominal() with probability nom_w, else 'R8dr' = plant_real.sample(rng, scale) (R8's own DR ranges).
    Scan delay +1 frame (25 ms) with probability delay2_p (as the K9 / K9w DR). returns (name, plant dict without 'lon', lon dict with r8=True)."""
    if rng.random()<nom_w:nm='R8';p=R8.nominal()
    else:nm='R8dr';p=R8.sample(rng,scale)
    lon=dict(p.pop('lon'))
    if under_p>0 and nm=='R8dr' and rng.random()<under_p/max(1e-9,1.-nom_w):   # 12/16 B갈래: '덜 도는 차' = R8 DR 위에 acap U(8,9.5)·Ku U(.06,.09)·조향 끝 U(.51,.54) (전체의 under_p). under_p=0이면 난수도 안 뽑음(원래와 같음)
        nm='R8us';ku=float(rng.uniform(.06,.09));p['Ku']=ku;lon['r8_Ku']=ku;lon['acap']=float(rng.uniform(8.,9.5));lon['dmax']=float(rng.uniform(.51,.54))
    if rng.random()<delay2_p:p['delay']=2
    if LONK:                                                                  # F1k: extra draw AFTER the original ones (other values unchanged)
        dk=float(LONK['nom']) if nm=='R8' else float(rng.uniform(LONK['lo'],LONK['hi']));lon['r8_deceleration']=dk;lon['deceleration']=dk
    return nm,p,lon


class FastClear:
    """approximate body (0.57 x 0.29) clearance from an EDT of the free raster (same raster as RasterBodyClearance)."""
    def __init__(self,bitmap,origin,res,length=.57,width=.29,ds=.02):
        from scipy.ndimage import distance_transform_edt
        free=np.asarray(bitmap)>128;self.free=free;self.ox,self.oy=float(origin[0]),float(origin[1]);self.r=float(res)
        self.edt=distance_transform_edt(free).astype(np.float32)*self.r
        H,W=free.shape;self.H,self.W=H,W
        L2,W2=length/2,width/2;pts=[]
        for (x0,y0),(x1,y1) in (((-L2,-W2),(L2,-W2)),((L2,-W2),(L2,W2)),((L2,W2),(-L2,W2)),((-L2,W2),(-L2,-W2))):
            n=max(2,int(math.ceil(math.hypot(x1-x0,y1-y0)/ds)))
            for t in np.arange(n)/n:pts.append((x0+t*(x1-x0),y0+t*(y1-y0)))
        self.loc=np.array(pts)
    def with_body(self,length,width,ds=.02):
        """K9s: shallow copy (same raster / EDT) with another body rectangle."""
        o=copy.copy(self);L2,W2=length/2,width/2;pts=[]
        for (x0,y0),(x1,y1) in (((-L2,-W2),(L2,-W2)),((L2,-W2),(L2,W2)),((L2,W2),(-L2,W2)),((-L2,W2),(-L2,-W2))):
            n=max(2,int(math.ceil(math.hypot(x1-x0,y1-y0)/ds)))
            for t in np.arange(n)/n:pts.append((x0+t*(x1-x0),y0+t*(y1-y0)))
        o.loc=np.array(pts);return o
    def body(self,x,y,yaw):
        c,s=math.cos(yaw),math.sin(yaw);L=self.loc
        return np.c_[x+c*L[:,0]-s*L[:,1],y+s*L[:,0]+c*L[:,1]]
    def clear_pts(self,P):
        px=(P[:,0]-self.ox)/self.r;py=(P[:,1]-self.oy)/self.r
        ci=np.floor(px).astype(int);ri=np.floor(py).astype(int)
        ok=(ci>=0)&(ci<self.W)&(ri>=0)&(ri<self.H)
        if not ok.all():return 0.,True
        if not self.free[ri,ci].all():return 0.,True
        u=px-.5;v=py-.5;c0=np.clip(np.floor(u).astype(int),0,self.W-2);r0=np.clip(np.floor(v).astype(int),0,self.H-2)
        fu=np.clip(u-c0,0,1);fv=np.clip(v-r0,0,1);E=self.edt
        d=(E[r0,c0]*(1-fu)*(1-fv)+E[r0,c0+1]*fu*(1-fv)+E[r0+1,c0]*(1-fu)*fv+E[r0+1,c0+1]*fu*fv)-.5*self.r
        return float(max(0.,d.min())),False
    def swept(self,p0,p1,n=3):
        """min clearance over the body at n interpolated poses (0,1] between p0 and p1; intrusion flag if any sample hits a wall cell."""
        best=9.;hit=False
        dyaw=(p1[2]-p0[2]+math.pi)%(2*math.pi)-math.pi
        for j in range(1,n+1):
            f=j/n;c,h=self.clear_pts(self.body(p0[0]+f*(p1[0]-p0[0]),p0[1]+f*(p1[1]-p0[1]),p0[2]+f*dyaw))
            best=min(best,c);hit=hit or h
        return best,hit


# measured real-sensor no-return model (96r sensor_model.json / hj_dfar96r.FPol, copied): raw 1081 beams, P(no-return | range),
# persistence .8, effect after main policy_input linear resampling to 1080 beams. Training DR option only ('dfar' in reset).
RAW_A0=-2.356194496154785;RAW_INC=0.004363323096185923;RAW_ANG=RAW_A0+np.arange(1081)*RAW_INC
_pos=(np.linspace(-2.35,2.35,1080)-RAW_A0)/RAW_INC;J0=np.floor(_pos).astype(int);FR=(_pos-J0).astype(np.float32)
DF_EDGES=np.array([3.,6.,8.,10.,15.]);DF_PV=np.array([.0005,.008,.12,.23,.87,.94]);LIN1080=np.linspace(-2.35,2.35,1080)


# ---------------------------------------------------------------- F1ko (12/15 23:20): virtual opponent (optional; default off = unchanged)
OPP_PRIV=False      # append 5 opponent entries to priv() (critic only)
OPP_RW=dict(car_d=.3,car_w=1.5,pen_car=50.)
OL,OW=.57,.29       # gym draws other cars with the ego body size (RaceCar.ray_cast_agents uses self.params length/width)
def _rect(x,y,th,L=OL,W=OW):
    c,s=math.cos(th),math.sin(th);h=np.array([[L/2,W/2],[L/2,-W/2],[-L/2,-W/2],[-L/2,W/2]])
    return np.c_[x+c*h[:,0]-s*h[:,1],y+s*h[:,0]+c*h[:,1]]
def _seg_pt(p,a,b):
    ab=b-a;t=np.clip(((p-a)@ab)/max(1e-12,ab@ab),0.,1.);return float(np.linalg.norm(p-(a+t*ab)))
def rect_gap(A,B):
    """0 if the convex quads overlap (SAT), else min corner-edge distance."""
    sep=False
    for P in (A,B):
        for i in range(4):
            e=P[(i+1)%4]-P[i];ax=np.array([-e[1],e[0]]);pa=A@ax;pb=B@ax
            if pa.max()<pb.min() or pb.max()<pa.min():sep=True;break
        if sep:break
    if not sep:return 0.
    d=9.
    for P,Q in ((A,B),(B,A)):
        for p in P:
            for i in range(4):d=min(d,_seg_pt(p,Q[i],Q[(i+1)%4]))
    return d
def cl_pose(s,d=0.):
    s=s%TL;i=int(np.searchsorted(ARC,s,side='right')-1);i=min(i,len(CL)-1)
    a=CLOSED[i];b=CLOSED[i+1];f=(s-ARC[i])/max(1e-9,ARC[i+1]-ARC[i]);p=a+f*(b-a);t=(b-a)/np.linalg.norm(b-a)
    return float(p[0]-d*t[1]),float(p[1]+d*t[0]),math.atan2(t[1],t[0])
def side_gaps(s,d=0.):
    wr=float(np.interp(s%TL,ARC[:-1],WR,period=TL));wl=float(np.interp(s%TL,ARC[:-1],WL,period=TL));return wl-d-OW/2,wr+d-OW/2
HP12=(33.39,39.59)   # 12/16: 헤어핀1 시작 ~ 헤어핀2 끝(sections.json) — 이 구간 최소 벽 여유를 따로 기록
S2_S=26.49
if AROUTE:_AS=json.loads((HJ/'261215/finalmap/Aroute/a_sections.json').read_text());HP12=(_AS['boundaries_s_m']['hairpin1_start'],_AS['boundaries_s_m']['hairpin3_start']);S2_S=_AS['start_points']['S2']['s_m']
OPP_STOP_AHEAD=None  # 12/16 스위치 2: 멈춘·기는 차 앞 거리 (lo, hi) m; None = 원래 (3, 22)
OPP_VR=None        # 12/16 접근 1: 상대 속도 범위 덮어쓰기 dict(slow=(lo,hi), mid=(lo,hi)); None = 원래 값
OPP_ZONE=None      # 12/16 접근 1 "직선에서만 추월, 코너에서는 따라가기": dict(follow=[(lo,hi)..], w_follow, f_lo, f_hi, w_side, side_gap, pass_bonus, w_dev, dev_tol, refd, extend_steps). None = 원래 보상
_REFD=None
def refd(s):
    """기준선(F40이 실제로 다니는 선)의 중심선 기준 부호 있는 옆 거리 d_ref(s) (OPP_ZONE['refd'] npz: s, d)."""
    global _REFD
    if _REFD is None:z=np.load(OPP_ZONE['refd']);_REFD=(np.asarray(z['s'],float),np.asarray(z['d'],float))
    return float(np.interp(s%TL,_REFD[0],_REFD[1],period=TL))
OPP_AHEAD=None     # 04:25 따라가기판: (lo, hi) m — slow/mid/brake 상대를 이만큼 앞에(기본 = 원래 값)
def sample_opp(rng,probs,s_ego,vprof=None):
    """F1ko scene per episode (F2 ratios as reference). kinds: none, stopC, stopWall, slow, brake, halfSame. Stopped cars only where the larger
    side gap >= .40 m (as the rules). vprof = (s, v) centreline speed profile for the profile-following kinds."""
    ks=list(probs);w=np.array([float(probs[k]) for k in ks]);k=ks[int(rng.choice(len(ks),p=w/w.sum()))]
    if k=='none':return None
    for _ in range(20):
        if k in ('stopC','stopWall'):
            s=s_ego+float(rng.uniform(*(OPP_STOP_AHEAD or (3.,22.))))
            if k=='stopC':d=float(rng.uniform(-.05,.05))
            else:
                sg=1. if rng.random()<.5 else -1.;wr=float(np.interp(s%TL,ARC[:-1],WR,period=TL));wl=float(np.interp(s%TL,ARC[:-1],WL,period=TL))
                d=sg*((wl if sg>0 else wr)-OW/2-float(rng.uniform(.03,.10)))
            if max(side_gaps(s,d))>=.40:return dict(kind=k,s=s,d=d,v=0.)
        elif k=='creep':                                                              # 12/16 스위치 2: 기는 차(f1_hyb_eval creep과 같은 방식) — 벽에서 차 중심 .32 m, 안쪽 .45 rad, 3.5 m 안에 오면 .75 m/s로 1.8 s
            s=s_ego+float(rng.uniform(*(OPP_STOP_AHEAD or (3.,22.))));sg=1. if rng.random()<.5 else -1.
            wl,wr=side_gaps(s,0.);w=(wl if sg>0 else wr)+OW/2
            return dict(kind='creep',s=s,d=sg*(w-.32),dyaw=.45,v=.75,trig=3.5,dur=1.8)
        elif k=='stopS':                                                              # 12/16 접근 1: 멈춘 차는 직선(직선2·직선1)에만
            s=s_ego+float(rng.uniform(3.,22.));sm=s%TL
            if any(lo<=sm<hi for lo,hi in ((21.6,32.8),(44.3,TL),(0.,6.6))):
                d=float(rng.uniform(-.05,.05))
                if max(side_gaps(s,d))>=.40:return dict(kind='stopC',s=s,d=d,v=0.)
        elif k=='slow':return dict(kind=k,s=s_ego+float(rng.uniform(*(OPP_AHEAD or (2.5,6.)))),d=float(rng.uniform(-.08,.08)),v=float(rng.uniform(*((OPP_VR or {}).get('slow',(1.2,2.5))))))
        elif k=='mid':return dict(kind=k,s=s_ego+float(rng.uniform(*(OPP_AHEAD or (3.,6.)))),d=float(rng.uniform(-.08,.08)),v=float(rng.uniform(*((OPP_VR or {}).get('mid',(2.5,4.5))))),vprof=vprof)
        elif k=='brake':return dict(kind=k,s=s_ego+float(rng.uniform(*(OPP_AHEAD or (3.,6.)))),d=float(rng.uniform(-.08,.08)),fac=float(rng.uniform(.75,.9)),tb=float(rng.uniform(2.,6.)),vprof=vprof)
        elif k=='halfSame':return dict(kind=k,s=s_ego+TL/2,d=float(rng.uniform(-.08,.08)),fac=float(rng.uniform(.85,.95)),vprof=vprof)
    return None


RW=dict(c_dst=.1,w_wall=.2,wall=.06,near=.015,pen=20.,c_rev=1.)


class Env97s:
    """reset(seed, plant, limit, lon, ...) -> obs ; step(st, sp) -> obs, reward, terminal, truncated, info.
    obs = 4320 float32 (drop-injected history, BEFORE the TS's own 10 m clamp) — exactly what sim.Pol feeds the TS."""
    def __init__(self):
        self.env=None
    def close(self):
        if self.env is not None:self.env.close();self.env=None
    def reset(self,seed,plant,limit,lon='combo',drop=DROP,laps=10,max_steps=None,start=None,exact_clr=False,rw=None,cap=None,train_term=True,dfar=False,map_name=None,dr=None,opp=None):
        if cap is None:cap=S98.COMBOS[COMBO][0]          # 98a: default = combo cap (K0: 6 as the original)
        mapn=map_name or MAP;self.mapn=mapn;self.mk=MAPK[mapn]          # K9w
        if start is not None and self.mk:                               # K9w: clamp a flying start's lateral offset to the narrowed width
            ss=float(start['s'])%TL;w=min(float(np.interp(ss,ARC[:-1],WR,period=TL)),float(np.interp(ss,ARC[:-1],WL,period=TL)))-.05*self.mk
            dm=float(np.clip(w-.25,0.,.12));start=dict(start,d=float(np.clip(start.get('d',0.),-dm,dm)))
        from hj_collect_cnn_recovery_data import config_for
        from utils.env import F1Wrapper
        from utils.experiment import apply_experiment
        from utils.policy_evaluation import ScanObservation
        self.close()
        kw=dict(REAL);kw.update(plant);kw.setdefault('cap',cap);lon_in=kw.pop('lon',None)      # K9s: a plant_real dict may carry its own 'lon'
        if kw['cap']>8.:raise ValueError('cap above 8')
        if float(limit)>8.:raise ValueError('node cap above 8')                                # K9s
        if isinstance(lon,str) and lon=='combo':lon=lon_in
        if not (isinstance(lon,dict) and lon.get('r8')):raise ValueError('K9s env is R8 only: pass a plant_real plant (lon dict with r8=True)')   # K9s
        if abs(float(lon.get('r8_Ku',kw['Ku']))-float(kw['Ku']))>1e-9:raise ValueError('plant Ku != lon r8_Ku (build the plant with plant_real.nominal/sample)')
        dr=dict(dr or {});self.lon=dict(lon);self.allow=float(dr.get('allow',0.))               # K9s
        if not 0.<=self.allow<=.10:raise ValueError('allow out of range')
        self.kw=kw;self.limit=float(limit);self.laps=laps;self.rw=dict(RW,**(rw or {}));self.train_term=train_term
        self.max_steps=int(max_steps or laps*3200+2000)
        config=config_for(seed,self.max_steps);apply_experiment(config,E88.ENV)
        config.min_speed=0.;config.max_speed=8.;config.reset_config={'type':'cl_grid_static'};config.num_agents=1
        delay=kw.get('delay',0)
        if delay:config.update(dict(lidar_anomaly='none',scan_delay_frames=int(delay)))
        env=F1Wrapper(config,[mapn]);self.env=env          # K9w: mapn
        obs,info=env.reset(seed=seed,options={'map':mapn})
        core=env.unwrapped;self.core=core
        if start is not None:
            poses=core.sim.agent_poses.copy();poses[0,:3]=self._start_pose(start)
            obs,info=env.reset(seed=seed,options={'map':mapn,'poses':poses})
        if self.allow>0.:                                       # K9s: body allowance (as plantA/build_r8/run_k9.py BODY_SHRINK): gym collision body only
            a=core.sim.agents[0];a.params=dict(a.params)
            a.params['length']=a.params['length']-2*self.allow;a.params['width']=a.params['width']-2*self.allow;a._update_body_distances()
        self.sensor=None
        if delay:self.sensor=ScanObservation(config);obs=env.getObs(self.sensor.observe(info['obs_dict'],0),reset=True)
        # == sim.Pol.bind
        if lon:
            from f1tenth_gym.envs.longitudinal import LongitudinalResponse
            a=core.sim.agents[0];a.response_parameters=dict(lon);a.longitudinal_response=LongitudinalResponse(dict(lon),a.time_step)
        elif S98.tm_scale(COMBO):          # == hj_sim98a.Pol tm_lon_scale
            from f1tenth_gym.envs.longitudinal import LongitudinalResponse
            a=core.sim.agents[0];rp=dict(a.response_parameters);fa,fd,ca,cd=S98.tm_scale(COMBO)
            rp.update(acceleration=rp['acceleration']*fa,deceleration=rp['deceleration']*fd,command_acceleration=float(ca),command_deceleration=float(cd))
            a.response_parameters=rp;a.longitudinal_response=LongitudinalResponse(dict(rp),a.time_step)
        self.pk=0;self.h=None;self.lim=S.Lim(*S98.COMBOS[COMBO][1:]);self.rng=np.random.default_rng(seed);self.drop=None if dfar else drop;self.log=[]
        self.dfar=dfar;self.fm=None;self.frng=np.random.default_rng(int(seed)*7+97)
        if start is not None and start.get('v0',0.)>0:self._flying(float(start['v0']))
        track=core.track
        self.fc=FastClear(track.occupancy_map,track.spec.origin,track.spec.resolution)
        self.fca=self.fc.with_body(BODY_L-2*self.allow,BODY_W-2*self.allow) if self.allow>0. else self.fc      # K9s: body for the training terminations
        st0=self.core.sim.agents[0].state;self.fclr=self.fc.clear_pts(self.fc.body(st0[0],st0[1],st0[4]))[0]
        self.guard=None
        if exact_clr:
            from utils.racing_clearance import RasterBodyClearance
            self.guard=RasterBodyClearance(track.occupancy_map,track.spec.origin,track.spec.resolution)
        self.raw=info['obs_dict'];self.prev=self._pos(self.raw)[0];self.prog=0.;self.t0=float(core.current_time)
        self.cross=[];self.outcome=None;self.minclr=np.inf;self.minclr_h12=np.inf;self.minat=None;self.fminclr=np.inf;self.slow=0;self.step_i=0;self.n_intr=0
        sd=int(kw.get('steer_delay',0));self.sq=deque([0.]*(sd+1),maxlen=sd+1);self.lag=[0.]
        self.pst=0.;self.psp=0.;self.ppst=0.;self.done=False
        self.last_tgt=float(self.core.sim.agents[0].state[3])                       # K9s: see priv()
        self.obs_env=obs
        yr=np.random.default_rng(int(seed)*13+5);self.yaw_deg=0.                    # K9r
        ymax=dr.get('yaw_max',YAW.get('max_deg',2.5) if YAW else 0.)                # K9s: stage value overrides the module default
        if YAW and ymax>0. and yr.random()<YAW.get('p',.8):self.yaw_deg=float(yr.uniform(-ymax,ymax))
        if dr.get('yaw_deg') is not None:self.yaw_deg=float(dr['yaw_deg'])          # K9s: fixed value (tests)
        self.yaw_k=int(round(self.yaw_deg/YAW_INC))
        arng=np.random.default_rng(int(seed)*7+7777)                                # K9s (= K9p): artefacts on the newest frame, some episodes off
        acfg=dr.get('art',ART);aoff=float(dr.get('art_off_p',ART_OFF_P))
        self.art=LA.Art(acfg if (acfg and arng.random()>=aoff) else LA.OFF,arng);self.alon=LA.ALon()
        self._opp_setup(opp)                                                         # F1ko
        return self._pol_obs(obs)
    def _opp_setup(self,opp):
        self.opp=dict(opp) if opp else None;self.opp_passed=False;self._pass_rw=False;self.pass_step=None;self.clr_ap=9.;self.wall_ap=False;self.t_pw=None;self.opp_rel=None;self.opp_gap=9.;self.opp_v=0.;self.opp_t=0.;self.opp_contact=None
        if not self.opp:return
        ag=self.core.sim.agents[0];self.opp_s=float(self.opp['s']);self.opp_pose=np.array(cl_pose(self.opp_s,self.opp['d']))
        if self.opp['kind']=='creep':self.opp['_go']=None;self.opp_pose[2]+=(-1. if self.opp['d']>0 else 1.)*self.opp['dyaw']   # F1ko 01:00: car entering from the wall side
        def upd(_p,ag=ag,E=self):ag.opp_poses=np.array([E.opp_pose])
        ag.update_opp_poses=upd
    def _opp_advance(self,dt=.025):
        o=self.opp;self.opp_t+=dt;k=o['kind']
        if k=='creep':                                                            # waits near the wall heading inward; starts when we are within trig m, moves v for dur s, then stops
            a_=self.core.sim.agents[0].state;sg=-1. if o['d']>0 else 1.
            if o['_go'] is None and math.hypot(a_[0]-self.opp_pose[0],a_[1]-self.opp_pose[1])<o['trig']:o['_go']=self.opp_t
            v=o['v'] if (o['_go'] is not None and self.opp_t-o['_go']<o['dur']) else 0.
            self.opp_v=v;self.opp_s+=v*math.cos(o['dyaw'])*dt;o['d']+=sg*v*math.sin(o['dyaw'])*dt
            x_,y_,th_=cl_pose(self.opp_s,o['d']);self.opp_pose=np.array([x_,y_,th_+sg*o['dyaw']]);return
        if k in ('stopC','stopWall'):v=0.
        elif k=='slow':v=o['v']
        elif k=='mid':v=min(o['v'],float(np.interp(self.opp_s%TL,o['vprof'][0],o['vprof'][1],period=TL)))   # 01:10: medium-speed car (<= raceline speed in corners)
        else:
            vp=o['vprof'];v=float(np.interp(self.opp_s%TL,vp[0],vp[1],period=TL))*o['fac']
            if k=='brake' and self.opp_t>=o['tb']:v=max(0.,self.opp_v-4.*dt)
        self.opp_v=min(v,self.limit*1.1);self.opp_s+=self.opp_v*dt;self.opp_pose=np.array(cl_pose(self.opp_s,o['d']))
    # --- start helpers (training only)
    def _start_pose(self,start):
        s=float(start['s'])%TL;i=int(np.searchsorted(ARC,s,side='right')-1);i=min(i,len(CL)-1)
        a=CLOSED[i];b=CLOSED[i+1];f=(s-ARC[i])/max(1e-9,ARC[i+1]-ARC[i]);p=a+f*(b-a);t=b-a;t=t/np.linalg.norm(t)
        nrm=np.array([-t[1],t[0]]);p=p+float(start.get('d',0.))*nrm;yaw=math.atan2(t[1],t[0])+float(start.get('dyaw',0.))
        return np.array([p[0],p[1],yaw])
    def _flying(self,v0):
        a=self.core.sim.agents[0];a.state[3]=v0
        lr=a.longitudinal_response
        if lr is not None:
            lr.command=v0;lr.first=False;lr.queue=deque([v0]*lr.delay_steps)
        self.lim.v=v0/float(self.kw.get('s',1.))
    def _pos(self,raw):
        from utils.rule_based import nearest_point_on_trajectory
        p=np.array([raw['poses_x'][0],raw['poses_y'][0]])
        q,d,fr,i=nearest_point_on_trajectory(p,CLOSED)
        return float(ARC[i]+fr*(ARC[i+1]-ARC[i])),i,q,p
    def _sd(self,raw):
        """12/16: 중심선 기준 부호 있는 옆 거리(왼쪽 +)와 s."""
        s_,i,q,p=self._pos(raw);t=CLOSED[i+1]-CLOSED[i];n=float(np.hypot(t[0],t[1])) or 1.
        return s_,float((t[0]*(p[1]-q[1])-t[1]*(p[0]-q[0]))/n)
    # --- == sim.Pol drop / history
    def _pol_obs(self,obs):
        obs=np.asarray(obs,np.float32);dr=self.drop
        k=getattr(self,'yaw_k',0)
        if k:                                                   # K9r: LiDAR yaw = beam shift of the newest frame (+ = CCW: new[i] = old[i+k], ends repeated)
            x=obs[-1080:];x=np.concatenate([x[k:],np.repeat(x[-1:],k)]) if k>0 else np.concatenate([np.repeat(x[:1],-k),x[:k]])
            obs=obs.copy();obs[-1080:]=x
        if getattr(self,'art',None) is not None and self.art.c.get('on'):        # K9s (= K9p): artefacts on the newest frame (policy input only)
            v=float(np.hypot(self.raw['linear_vels_x'][0],self.raw['linear_vels_y'][0]));a=self.alon.update(v)
            obs=obs.copy();obs[-1080:]=self.art.frame(obs[-1080:],v,a)
        if self.dfar:
            x=obs[-1080:].copy();r=np.interp(RAW_ANG,LIN1080,x);p=DF_PV[np.searchsorted(DF_EDGES,r,side='right')]
            new=self.frng.random(1081)<p
            if self.fm is not None:keep=self.frng.random(1081)<.8;new=np.where(keep,self.fm,new)
            self.fm=new;w=new[J0]*(1-FR)+new[J0+1]*FR;k=w>0;x[k]=x[k]+w[k]*(30.-x[k])
            if self.h is None:self.h=deque([x]*4,maxlen=4)
            else:self.h.append(x)
            return np.concatenate(list(self.h))
        if dr:
            new=obs[-1080:].copy()
            rm=dr['rmax']+self.rng.uniform(-dr.get('jit',.7),dr.get('jit',.7))
            far=(new>rm)&(self.rng.random(1080)<dr.get('p',.85))
            new[far]=dr.get('fill',30.)
            if self.h is None:self.h=deque([new]*4,maxlen=4)
            else:self.h.append(new)
            obs=np.concatenate(list(self.h))
        return obs
    def priv(self):
        """privileged critic state (never a policy input)."""
        a=self.core.sim.agents[0];st=np.asarray(a.state,float);raw=self.raw
        s,i,q,p=self._pos(raw);t=CLOSED[i+1]-CLOSED[i];t=t/np.linalg.norm(t);dvec=p-q
        lat=float(t[0]*dvec[1]-t[1]*dvec[0]);hd=(st[4]-math.atan2(t[1],t[0])+math.pi)%(2*math.pi)-math.pi
        ks=np.interp((s+LOOK)%TL,ARC[:-1],KAPPA,period=TL)
        wr=float(np.interp(s,ARC[:-1],WR,period=TL))-.05*self.mk;wl=float(np.interp(s,ARC[:-1],WL,period=TL))-.05*self.mk   # K9w
        kw=self.kw;lc=self.last_tgt      # K9s: R8Lon has no slewed 'command' state (no command slew in the R8 plant) -> the speed target last sent to the plant (s*cs, clipped)
        sq=list(self.sq)+[0.]*(2-len(self.sq))
        clr=self.fclr
        v=[st[3]/6.,st[5]/5.,st[6],st[2]/.6,self.lim.v/6.,lc/6.,lat,hd,wr/2.,wl/2.,math.cos(2*math.pi*s/TL),math.sin(2*math.pi*s/TL),
           (st[0]-10.)/10.,(st[1]-5.)/10.,math.cos(st[4]),math.sin(st[4]),self.lag[0]/.6,sq[0]/.6,sq[-1]/.6,self.pst/.48,self.psp/6.,
           min(clr,.3)/.3,kw['k']-1.3,kw['b']*10,kw['Ku']*10-.9,(kw['s']-1.06)*10,kw['steer_delay'],kw.get('steer_tau',.08)*10,kw.get('delay',0)-1.,
           self.limit/6.]
        base=np.r_[np.array(v,np.float32),(ks*.5).astype(np.float32)]
        if not PRIV_EXT:return base
        L=self.lon                                                  # K9s: extra privileged entries (appended; critic input only)
        e=[(L.get('acap',10.)-10.)/2.,(L.get('dmax',.543)-.543)*10.,(L['r8_time_constant']-.36)*5.,(L['r8_time_constant_down']-.18)*10.,
           (L['r8_deceleration']-6.5)/2.,L['r8_delay']/.025,self.yaw_deg/2.,float(bool(self.art.c.get('on'))),self.allow/.08,self.rw['near']/.045]
        assert len(e)==PRIV_EXT_N
        out=np.r_[base,np.array(e,np.float32)]
        if OPP_PRIV:                                                                 # F1ko: opponent relative state (critic only)
            if self.opp:
                c_,s_=math.cos(st[4]),math.sin(st[4]);dx=self.opp_pose[0]-st[0];dy=self.opp_pose[1]-st[1]
                o=[1.,np.clip((c_*dx+s_*dy)/5.,-2,2),np.clip((-s_*dx+c_*dy)/5.,-2,2),self.opp_v/5.,min(self.opp_gap,2.)/2.]
            else:o=[0.,0.,0.,0.,1.]
            out=np.r_[out,np.array(o,np.float32)]
        return out
    def step(self,st_pol,sp_pol):
        core=self.core;kw=self.kw;raw=self.raw;rw=self.rw
        now=self.pk*.025;self.pk+=1
        cs=self.lim.up(min(float(sp_pol),self.limit),now)     # == sim.Pol (comp None): returns (st, cs)
        steer,pspeed=float(st_pol),cs
        v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
        cap=kw['cap'];k=kw.get('k',1.);b=kw.get('b',0.);s=kw.get('s',1.);Ku=kw.get('Ku',0.);tau=kw.get('steer_tau',0.)
        self.log.append((now,float(raw['poses_x'][0]),float(raw['poses_y'][0]),float(raw['poses_theta'][0]),float(raw['ang_vels_z'][0]),v,steer,steer,float(sp_pol),cs))
        cmd=np.clip([steer,pspeed],[-.48,0.],[.48,cap])
        issued=(float(cmd[0]),float(cmd[1]))
        cmd[0]=cmd[0]*k+b
        cmd[1]=float(np.clip(s*cmd[1],0.,cap))
        if kw.get('act','87')=='real':
            self.sq.append(float(cmd[0]));x=self.sq[0]
            if tau:self.lag[0]+=min(1.,.025/tau)*(x-self.lag[0]);x=self.lag[0]
            cmd[0]=float(np.arctan(np.tan(x)*(1+.008*v*v)/(1+Ku*v*v)))
        else:raise ValueError('97s env supports act=real only')
        tb=float(core.current_time);pb=self.prog
        a0=core.sim.agents[0];p0=(float(a0.state[0]),float(a0.state[1]),float(a0.state[4]))
        if self.opp:self._opp_advance()                                              # F1ko: opponent pose for this step (drawn into the scan by gym ray_cast)
        raw,_,_,trunc,_=core.step(cmd);self.raw=raw;self.last_tgt=float(cmd[1])      # K9s
        st=np.asarray(core.sim.agents[0].state,float)
        if self.guard is not None:
            d,inside=self.guard.measure([[st[0],st[1],st[4]]]);c=float(d[0]) if inside[0] else 0.0
            if HP12[0]<=self.prev%TL<HP12[1] and c<self.minclr_h12:self.minclr_h12=c   # 12/16 사용자: 헤어핀1–2 사이 벽 여유 따로
            if c<self.minclr:self.minclr=c;self.minat=(round(st[0],2),round(st[1],2),round(self.prog%TL,1))
        if self.train_term:ns=3
        else:ns=max(3,int(math.ceil((math.hypot(st[0]-p0[0],st[1]-p0[1])+abs((st[4]-p0[2]+math.pi)%(2*math.pi)-math.pi)*.33)/.01)))
        fclr,hit=self.fc.swept(p0,(st[0],st[1],st[4]),ns);self.fclr=fclr;self.fminclr=min(self.fminclr,fclr)
        tclr,thit=(fclr,hit) if self.fca is self.fc else self.fca.swept(p0,(st[0],st[1],st[4]),ns)      # K9s: terminations use the allowance body
        if thit:self.n_intr+=1
        obs=self.env.getObs(self.sensor.observe(raw,self.step_i+1)) if self.sensor is not None else self.env.getObs(raw)
        cur=self._pos(raw)[0];dl=(cur-self.prev+TL/2)%TL-TL/2;self.prev=cur;self.prog+=dl
        lap=len(self.cross)+1
        if lap<=self.laps and pb<lap*TL<=self.prog:self.cross.append(tb-self.t0)
        term=False;reason=None
        if self.opp:                                                                 # F1ko: body gap to the opponent (SAT), contact = terminal 'car'
            self.opp_gap=rect_gap(_rect(st[0],st[1],st[4]),_rect(*self.opp_pose))
            c_,s_=math.cos(st[4]),math.sin(st[4]);dx_=self.opp_pose[0]-st[0];dy_=self.opp_pose[1]-st[1];self.opp_rel=(round(c_*dx_+s_*dy_,3),round(-s_*dx_+c_*dy_,3))   # opponent in ego frame (x fwd, y left)
            if not getattr(self,'opp_passed',False) and self.opp_rel[0]<-.7 and self.opp_gap>0.:self.opp_passed=True   # opponent behind us = passed
        if np.asarray(raw['collisions']).any():term=True;reason='collision'
        elif self.opp and self.opp_gap<=0.:term=True;reason='car';self.opp_contact=(round(self.opp_t,2),round(float(st[3]),2))
        elif OFFPOLY is not None and in_offpoly(float(st[0]),float(st[1])):term=True;reason='offroute'     # F1
        elif len(self.cross)==self.laps:reason='complete'
        self.slow=self.slow+1 if st[3]<.05 else 0
        if reason is None and self.slow>=80 and self.step_i>100:term=True;reason='stalled'
        if reason is None and trunc:reason='trunc'
        # training-only terminations (stricter than the evaluator)
        tr_term=False
        if reason is None and self.train_term:
            if thit:tr_term=True;reason='intrusion'              # K9s: thit / tclr (allowance body); reward below keeps fclr (standard body)
            elif tclr<rw['near']:tr_term=True;reason='near'
            elif abs(dl)>.6:tr_term=True;reason='jump'
        self.step_i+=1
        if self.opp is not None and getattr(self,'opp_passed',False):                 # 12/16 13:35 실차 F21g: 피한 뒤 2 s(80스텝) 안 벽 여유·벽 충돌 따로 기록
            if self.pass_step is None:self.pass_step=self.step_i
            if reason=='collision':self.t_pw=round((self.step_i-self.pass_step)*.025,3)
            if self.step_i-self.pass_step<=80:
                self.clr_ap=min(self.clr_ap,float(fclr))
                if reason=='collision':self.wall_ap=True
        if reason is None and self.step_i>=self.max_steps:reason='maxsteps'
        # reward
        r=dl if dl>=0 else rw['c_rev']*dl
        r-=rw['c_dst']*abs(issued[0]-self.pst)
        if rw.get('c_dd',0.):r-=rw['c_dd']*abs(issued[0]-2*self.pst+self.ppst)   # steering 2nd difference: oscillation, not ramps
        if fclr<rw['wall']:r-=rw['w_wall']*(rw['wall']-fclr)/rw['wall']
        if self.opp and self.opp_gap<OPP_RW['car_d']:r-=OPP_RW['car_w']*(OPP_RW['car_d']-self.opp_gap)/OPP_RW['car_d']   # F1ko
        if OPP_ZONE is not None:                                                     # 12/16 접근 1 (OPP_ZONE None이면 아무것도 안 함)
            Z=OPP_ZONE;sm,dsd=self._sd(raw);sm%=TL;infol=any(lo<=sm<hi for lo,hi in Z['follow'])
            if self.opp and self.opp_rel is not None:
                dx_,dy_=self.opp_rel
                if infol and Z['f_lo']<=dx_<=Z['f_hi'] and abs(dy_)<.5:r+=Z['w_follow']          # 코너·좁은 곳: 앞차 뒤 1.0–2.5 m 유지
                if infol and abs(dx_)<.6 and self.opp_gap<Z['side_gap']:r-=Z['w_side']            # 코너에서 나란히(옆 간격 < 0.4 m) 벌점
                if Z.get('w_stopgap') and self.opp.get('kind') in ('stopC','stopWall') and abs(dx_)<.6 and self.opp_gap<Z.get('stop_gap',.5):   # FSA: 멈춘 차는 옆 간격 ≥ 0.5 m로 비켜 가기
                    r-=Z['w_stopgap']*(Z.get('stop_gap',.5)-self.opp_gap)/Z.get('stop_gap',.5)
                if Z.get('w_close') and 0.<dx_<Z.get('close_d',8.) and abs(dy_)<.6:          # FKZ2: 앞차 8 m 안 접근 속도(우리 − 앞차) > 1.5 m/s 벌점
                    cv=float(st[3])-float(self.opp_v)
                    if cv>Z.get('close_v',1.5):r-=Z['w_close']*(cv-Z.get('close_v',1.5))
                if self.opp_passed and not self._pass_rw:
                    self._pass_rw=True;self.max_steps=max(self.max_steps,self.step_i+int(Z['extend_steps']))   # 추월 뒤 최소 1랩 더
                    if not infol:r+=Z['pass_bonus']                                       # 직선에서만 추월 보상
            if Z.get('res_rw') and getattr(self,'_res_a',None) is not None:            # 12/16 접근 2(FSR): 잔차 속도 벌점(학습 워커가 E._res_a를 넣음)
                ra1=float(self._res_a[1]);dvr=ra1*Z['rvp'] if ra1>0 else 0.
                if dvr>0 and self.opp and self.opp_rel is not None and 0.<self.opp_rel[0]<Z.get('close_d',8.):r-=Z['w_opp_res']*dvr   # 앞차 8 m 안이면 잔차 속도 > 0 벌점
                r-=(Z['l2_hp'] if Z['hp'][0]<=sm<Z['hp'][1] else Z.get('l2_st',0.))*ra1*ra1                                          # 헤어핀1–3 잔차 속도 l2
            if Z.get('w_dev'):
                dd=abs(dsd-refd(sm))
                if dd>Z['dev_tol']:r-=Z['w_dev']*(dd-Z['dev_tol'])*float(st[3])          # 기준선에서 0.3 m 넘게 벗어난 상태의 속도 벌점
        if OPP_ZONE is not None and OPP_ZONE.get('pen_post') and reason=='collision' and getattr(self,'pass_step',None) is not None and self.step_i-self.pass_step<=OPP_ZONE.get('post_steps',500):
            r-=OPP_ZONE['pen_post']                                                   # FSA: 지나간 뒤 1랩 안 벽 충돌 추가 벌점(F21g 실차 실패)
        if term or tr_term:r-=(OPP_RW['pen_car'] if reason=='car' else rw['pen'])
        self.ppst=self.pst;self.pst,self.psp=issued
        done=reason is not None
        self.done=done;self.outcome=reason
        info=dict(reason=reason,prog=self.prog,v=float(st[3]),clr=fclr,laps=len(self.cross),dl=dl,issued=issued)
        return self._pol_obs(obs),float(r),bool(term or tr_term),bool(done and not (term or tr_term)),info
    def result(self):
        lp=np.diff(np.r_[0.,self.cross]).tolist()
        oc={'complete':'complete','collision':'collision','stalled':'stalled','offroute':'offroute','car':'car'}.get(self.outcome,'timeout')
        r=dict(outcome=oc,reason=self.outcome,laps_done=len(self.cross),lap_times_s=[round(x,2) for x in lp],progress_m=round(self.prog,1),
               min_clearance_m=float(self.minclr) if self.guard is not None else None,min_clr_h12=(float(self.minclr_h12) if self.minclr_h12<9. else None) if self.guard is not None else None,clr_after_pass2s=(round(self.clr_ap,4) if getattr(self,'pass_step',None) is not None else None),wall_after_pass2s=bool(getattr(self,'wall_ap',False)),t_pass_to_wall_s=getattr(self,'t_pw',None),min_clearance_at=self.minat,fast_min_clearance_m=float(self.fminclr),swept_intrusions=int(self.n_intr),
               steps=self.step_i)
        try:r.update(S.metrics(self.log))
        except Exception:pass
        r.update(wobble(self.log))
        return r


def wobble(L):
    """straight oscillation (BRIEF_97_RULES_v2 item 3; same code as hj_mainenv97s.wobble): straight s 2-13 (sim.py convention),
    issued TS steering minus its 0.5 s (20-step) moving average -> RMS, and sign changes per second."""
    if len(L)<100:return {}
    L=np.array(L);xy=L[:,1:3];d=np.linalg.norm(CL[None]-xy[:,None],axis=2);s=(ARC[:-1][d.argmin(1)]-.46)%TL
    m=((s>=2)&(s<=13) if OFFPOLY is None else (s>=22)&(s<=32))&(L[:,0]>3);idx=np.where(m)[0];R=[];SC=[];T=0.
    if len(idx)<50:return {}
    for seg in np.split(idx,np.where(np.diff(idx)>1)[0]+1):
        if len(seg)<60:continue
        y=L[seg,7];k=20;ma=np.convolve(np.r_[np.full(k//2,y[0]),y,np.full(k-1-k//2,y[-1])],np.ones(k)/k,'valid');h=y-ma
        R.append(h);SC.append(int(np.sum(np.diff(np.sign(h[np.abs(h)>1e-4]))!=0)));T+=len(seg)*.025
    if not R:return {}
    return dict(osc_rms=round(float(np.sqrt(np.mean(np.concatenate(R)**2))),5),osc_flips_hz=round(sum(SC)/max(T,1e-6),2))


def rollout(policy,seed,plant,limit,lon='combo',laps=10,exact_clr=True,drop=DROP,start=None,max_steps=None,rw=None,dr=None,map_name=None):
    """closed loop in evaluation form (no training-only terminations): policy(obs4320)->(st,sp) TS output."""
    E=Env97s();obs=E.reset(seed,plant,limit,lon=lon,drop=drop,laps=laps,exact_clr=exact_clr,start=start,max_steps=max_steps,rw=rw,train_term=False,dr=dr,map_name=map_name)
    R=0.
    try:
        while not E.done:
            st,sp=policy(obs);obs,r,term,trunc,info=E.step(st,sp);R+=r
        res=E.result();res['return']=R;return res
    finally:E.close()


class TSPolicy:
    def __init__(self,path):
        import torch;torch.set_num_threads(1);self.torch=torch
        self.m=torch.jit.load(path,map_location='cpu').eval()
    def __call__(self,obs):
        with self.torch.inference_mode():a=self.m(self.torch.from_numpy(obs[None])).numpy().reshape(-1)
        return float(a[0]),float(a[1])
