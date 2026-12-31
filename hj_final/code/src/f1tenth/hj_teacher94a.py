"""94a teacher (simulation / labels only). Teacher89 (privileged: knows k, b, Ku, steer delay/tau, s of the episode) with a
POSITION-scheduled pure-pursuit lookahead: on the two straights (map arc s in [1.5,13] and [33.5,43.5], 1 m cosine ramps) the
steering is blended toward a long-lookahead planner ('work_long', less weaving at 4+ m/s); in the corners the short-lookahead
planner of the base params keeps the hairpin clearance. Speed = base planner speed (same speed profile params).
params: base Teacher89 params + 'work_long': {tlad, lookahead_time, max_lookahead} overrides."""
import numpy as np
from types import SimpleNamespace
import hj_teacher88 as T88
import hj_teacher89 as T89
ZONES=((1.5,13.),(33.5,43.5));RAMP=1.


def straight_w(s):
    w=0.
    for a,b in ZONES:
        if a-RAMP<s<b+RAMP:
            if s<a:x=.5-.5*np.cos(np.pi*(s-(a-RAMP))/RAMP)
            elif s>b:x=.5+.5*np.cos(np.pi*(s-b)/RAMP)
            else:x=1.
            w=max(w,x)
    return float(w)


def safe_plan(pl,r,work):
    """utils.rule_based reacquire path (car farther from the reference than the lookahead, e.g. at standstill after the start-pose
    perturbation) returns a float64 waypoint that numba's get_actuation rejects -> retry with a longer lookahead (normal path)."""
    try:return pl.plan(r,work)
    except Exception:
        return pl.plan(r,dict(work,tlad=work['tlad']+.6))


class Teacher94(T89.Teacher89):
    def __init__(self,track,ctx,params=None):
        params=dict(params or {})
        lm=params.get('lag_margin')
        if lm:
            # lag-aware hairpin margin (only when 'lag_margin' = [T0, gain] is given): margin += gain*max(0, T - T0),
            # T = steer_delay*0.025 + steer_tau of THIS episode (privileged); slows the hairpins only for laggy plants (e.g. TM).
            T=int(ctx.get('steer_delay',0))*T88.DT+float(ctx.get('steer_tau',0.))
            params['margin']=float(params.get('margin',1.1))+float(lm[1])*max(0.,T-float(lm[0]))
        super().__init__(track,ctx,params)
        wl=self.p.get('work_long')
        self.work_long=dict(self.work,**wl) if wl else None
        if wl:
            import copy
            self.pl2=copy.deepcopy(self.pl);self.pl2._speed_profile=None;self.pl2._speed_profile_parameters=None

    def act(self,raw):
        st,sp=self._act(raw)
        g2=self.p.get('gov2')
        if g2:
            # true-speed envelope (only when 'gov2' is given): if the TRUE speed is above sqrt(v_a^2 + 2 a d) within 'gov2_win' m before
            # the apex, command max(.5, v_allow - 1) (hj_teacher89 above_only rule) -> earlier/harder braking when the plant brakes weakly.
            v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
            sp=T89.governor(sp,T89.arc_pos(float(raw['poses_x'][0]),float(raw['poses_y'][0])),v,g2,self.p.get('gov2_a',2.),
                            self.p.get('gov2_win',8.),True)
        return st,float(sp)

    def _act(self,raw):
        if self.work_long is None:return self._base_act(raw)
        w=straight_w(T89.arc_pos(float(raw['poses_x'][0]),float(raw['poses_y'][0])))
        if w<=0.:
            safe_plan(self.pl2,raw,self.work_long)          # keep the second planner's nearest-index tracking current
            return self._base_act(raw)
        c=self.ctx;k=c.get('k',1.);b=c.get('b',0.)
        v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
        T=c.get('steer_delay',0)*T88.DT+c.get('steer_tau',0.);r=raw
        if self.p['predict'] and T>0:
            th=float(raw['poses_theta'][0]);om=float(raw['ang_vels_z'][0]);vx=float(raw['linear_vels_x'][0]);thm=th+.5*om*T
            X=np.array(raw['poses_x']).copy();Y=np.array(raw['poses_y']).copy();TH=np.array(raw['poses_theta']).copy()
            X[0]+=vx*np.cos(thm)*T;Y[0]+=vx*np.sin(thm)*T;TH[0]+=om*T
            r=dict(raw);r['poses_x']=X;r['poses_y']=Y;r['poses_theta']=TH
        sp,des=safe_plan(self.pl,r,self.work);sp2,des2=safe_plan(self.pl2,r,self.work_long)
        des=w*des2+(1-w)*des
        if self.p['comp']:
            Ke=T88.keff(c);kap=np.tan(des)/T88.WB;u=(np.arctan(T88.WB*kap*(1+Ke*v*v)/(1+T88.KSIM*v*v))-b)/k
        else:u=des
        st=float(np.clip(u,-.48,.48))
        g=self.p.get('gov')
        if g:sp=T89.governor(sp,T89.arc_pos(float(raw['poses_x'][0]),float(raw['poses_y'][0])),v,g,self.p.get('gov_a',2.),self.p.get('gov_win',6.),bool(self.p.get('above_only')))
        return st,float(sp)

    def _base_act(self,raw):
        """Teacher89.act with the planner call protected by safe_plan."""
        pl=self.pl
        class _P:
            def plan(_s,r,work):return safe_plan(pl,r,work)
        self.pl=_P()
        try:return super().act(raw)
        finally:self.pl=pl
