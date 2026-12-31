"""HJ88 privileged teacher T* (simulation / labels only; SOLO qualifying, brief .local/hj/261203/BRIEF_88.md section 1.2).
Base = the model 8 teacher (main reports/model8_qualifying_training_20261201.json expert_parameters: centerline PP, tlad 0.9,
lookahead_time 0.05, max_lookahead 1.2, lat 6.0, brake 2.0, accel 2.0, reaction 0.15, min_speed 1.0, curvature_window 0.75,
anticipatory braking) on the simulator track centerline (env track.centerline, 0.1 m spline), wheelbase 0.35.
Dynamics-aware additions (the teacher KNOWS the episode dynamics ctx = k, b, Ku, steer_delay, steer_tau, s):
  * steering compensation, exact inverse of the hj_eval_qual88 'real' actuator (curvature form):
        plant  kappa = tan(k*u + b) / L / (1 + Ke v^2)     (Ke = Ku if Ku>0 else the simulator's own 0.008, see hj_eval_qual88)
        so     u = (atan(L*kappa_des*(1+Ke v^2)/(1+0.008 v^2)) - b) / k     (brief: u = atan(L kappa)(1+K v^2)/k - b, same to 1st order)
    then clipped to the command limit +-0.48 (safety clip untouched).
  * steering delay: the pose is predicted forward by T = steer_delay*0.025 + steer_tau with the current speed and yaw rate
    before pure pursuit plans (constant-twist prediction).
  * HAIRPIN ONLY: waypoints whose reference radius R (0.75 m curvature window, as utils.speed_profile) is < R_hp (0.9) get a route
    speed cap v_max(R) = feasible entry speed in THIS episode's dynamics:
        steer-feasible:  tan(k*0.48-|b|)/L/(1+Ke v^2) >= margin/(R+dR)   ->  v_true <= sqrt((tan(.)*(R+dR)/(L*margin)-1)/Ke)
        (dR = path widening available inside the track; calibrated in the teacher qualification, NOT tuned on student results)
        floor v_floor when infeasible; commanded speed = v_true/s (the teacher also knows the speed scale s).
    Everywhere else the route speed stays free (8) -> the straight/curve speeds are exactly the model 8 teacher's (87 mistake avoided).
    The existing anticipatory braking (speed_profile backward pass) brakes before the hairpin.
Safety: command clip steer +-0.48 / speed 0..cap applied by the evaluator; nothing here raises a limit."""
import numpy as np
from types import SimpleNamespace

WB=.35;DT=.025;KSIM=.008
M8_WORK={'reference':'centerline','tlad':0.9,'lookahead_time':0.05,'max_lookahead':1.2,'vgain':1.0,'speed_cap':6.0,'min_speed':1.0,
         'lateral_acceleration':6.0,'anticipatory_braking':True,'braking_deceleration':2.0,'planning_acceleration':2.0,'reaction_time':0.15,
         'curvature_window':0.75}
DEFAULT=dict(R_hp=.9,dR=.2,margin=1.1,v_floor=.9,predict=True,comp=True,hairpin=True)


def ref_radius(xy,window=.75):
    from utils.speed_profile import speed_profile
    _,_,curv=speed_profile(xy,np.full(len(xy),6.),dict(braking_deceleration=2.,planning_acceleration=2.,vgain=1.,speed_cap=6.,
        lateral_acceleration=1e3,min_speed=0.,curvature_window=window))
    return 1./np.maximum(np.abs(curv),1e-6)


def keff(ctx):
    """total understeer gradient of the episode: when the sysid actuator path is engaged (hj_eval_qual88: act 'real', or the 87 path
    with any of delay/tau/Ku) the total is Ku (0 = neutral), otherwise the simulator's own ~0.008."""
    eng=ctx.get('act')=='real' or ctx.get('steer_delay',0) or ctx.get('steer_tau',0.) or ctx.get('Ku',0.)
    return float(ctx.get('Ku',0.)) if eng else KSIM


def hairpin_vmax(R,ctx,p):
    k=ctx.get('k',1.);b=ctx.get('b',0.);Ku=ctx.get('Ku',0.);s=max(ctx.get('s',1.),p.get('s_floor',0.))   # s_floor: hairpin speed assumes speed scale >= s_floor (04:25 variant T2s)
    Ke=keff(ctx)
    da=k*.48-abs(b)
    if p.get('mode','abs')=='rel':
        # relative to the nominal car (k 1, b 0, simulator understeer 0.008), which passes every hairpin at the lat-limited speed
        # v_n = sqrt(lat R): require the episode's max path curvature at v to be >= margin x the nominal max curvature at v_n.
        vn2=p.get('lat',6.)*R
        ratio=np.tan(da)/np.tan(.48)
        m=1. if (ratio>=1. and Ke<=KSIM) else p['margin']      # margin only for dynamics weaker than nominal (nominal teacher unchanged)
        g=ratio*(1+KSIM*vn2)/m
    else:
        g=np.tan(da)*(R+p['dR'])/(WB*p['margin'])
    v=np.where(g>1.,np.sqrt(np.maximum(g-1.,0.)/max(Ke,1e-6)),p['v_floor'])
    return np.maximum(v,p['v_floor'])/s


class Teacher88:
    def __init__(self,track,ctx,params=None):
        from utils.rule_based import PurePursuitPlanner
        self.p=dict(DEFAULT,**(params or {}));self.ctx=dict(ctx)
        xy=np.column_stack([track.centerline.xs,track.centerline.ys]).astype(float)
        if self.p.get('ref'):xy=np.loadtxt(self.p['ref'],delimiter=',')[:,:2].astype(float)     # optional alternative reference (read only)
        vx=np.full(len(xy),8.)
        self.R=ref_radius(xy)
        if self.p.get('hp_offset',0.):
            # hairpin-only outward shift of the PP reference (pure pursuit cuts the inner wall at low speed; s~49.8, clearance 4.4 cm):
            # points with R < R_hp move away from the turn centre by hp_offset * w, w = mask smoothed over +-1 m (cosine ramp).
            t=np.gradient(xy,axis=0);t/=np.linalg.norm(t,axis=1,keepdims=True)+1e-9
            turn=np.sign(np.cross(np.roll(t,1,0),np.roll(t,-1,0)))           # +1 left turn
            nl=np.column_stack([-t[:,1],t[:,0]])                               # left normal
            m=(self.R<self.p['R_hp']).astype(float);ker=np.hanning(21);ker/=ker.max()
            w=np.clip(np.convolve(np.r_[m[-10:],m,m[:10]],ker,'same')[10:-10],0,1)
            sg=np.convolve(np.r_[turn[-10:]*m[-10:],turn*m,turn[:10]*m[:10]],np.ones(21),'same')[10:-10]
            xy=xy-(self.p['hp_offset']*w*np.sign(sg))[:,None]*nl
        if self.p['hairpin']:
            m=self.R<self.p['R_hp'];vx[m]=np.minimum(vx[m],hairpin_vmax(self.R[m],self.ctx,self.p))
            if self.p.get('hp_ref'):
                # observation-consistent variant (DEVIATION from brief 1.2, labelled 'T2c'): the hairpin speed is also capped by the speed
                # feasible under a fixed reference dynamics (hp_ref, e.g. sysid_real incl. s), so the label does not depend on hidden dynamics
                # weaker than nominal only through the episode; steering compensation still uses the true episode dynamics.
                vx[m]=np.minimum(vx[m],hairpin_vmax(self.R[m],dict(self.p['hp_ref']),self.p))
        self.vx=vx
        self.pl=PurePursuitPlanner(SimpleNamespace(raceline=SimpleNamespace(xs=xy[:,0],ys=xy[:,1],vxs=vx)),WB,'raceline')
        self.work=dict(M8_WORK,**self.p.get('work',{}))

    def act(self,raw):
        c=self.ctx;k=c.get('k',1.);b=c.get('b',0.);Ku=c.get('Ku',0.)
        v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
        T=c.get('steer_delay',0)*DT+c.get('steer_tau',0.)
        r=raw
        if self.p['predict'] and T>0:
            th=float(raw['poses_theta'][0]);w=float(raw['ang_vels_z'][0]);vx=float(raw['linear_vels_x'][0])
            thm=th+.5*w*T
            X=np.array(raw['poses_x']).copy();Y=np.array(raw['poses_y']).copy();TH=np.array(raw['poses_theta']).copy()   # keep dtypes (numba)
            X[0]+=vx*np.cos(thm)*T;Y[0]+=vx*np.sin(thm)*T;TH[0]+=w*T
            r=dict(raw);r['poses_x']=X;r['poses_y']=Y;r['poses_theta']=TH
        sp,des=self.pl.plan(r,self.work)
        if self.p['comp']:
            Ke=keff(c)
            kap=np.tan(des)/WB
            u=(np.arctan(WB*kap*(1+Ke*v*v)/(1+KSIM*v*v))-b)/k
        else:u=des
        return float(np.clip(u,-.48,.48)),float(sp)
