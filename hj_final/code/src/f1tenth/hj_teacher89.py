"""HJ89 teacher (simulation / labels only; brief .local/hj/261203/BRIEF_89.md section 2.1).
T3 = 88 T2 (hj_run88.T2: rel hairpin speed margin 1.05, hybrid reference h_s48.csv, tlad .5, lookahead_time .18) + lateral_acceleration 7.0
     + planning_acceleration 2.5 (panel2 learning/teacher_lat2.json 'lat7acc2.5').
T4 = T3 + hairpin governor using only OBSERVABLE quantities (track position from the pose, TRUE speed; never k, Ku, s):
     for each hairpin apex s_a in {29.5 m: v_a 1.6, 48.5 m: v_a 2.2} (arc length on the map centerline, as panel2 dynamics/vgov.py),
     if 0 <= d = s_a - s < 6 m:  v_allow = sqrt(v_a^2 + 2*2.0*d)
         true v > v_allow -> command = min(T3, max(0.5, v_allow - 1))
         else             -> command = min(T3, v_allow)            (brief wording: 'otherwise min with the T3 command')
     Fixed before any result; steering (incl. dynamics compensation) is T3 unchanged.
Safety clip (steer +-0.48, speed 0..cap) is applied by the evaluator; nothing raises a limit."""
import numpy as np
import hj_teacher88 as T88
from hj_eval_qual88 import _cl

REF='/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/src/f1tenth/results/hj/261203/88_solo/teacher/refs/h_s48.csv'
T3={"mode":"rel","margin":1.05,"ref":REF,"work":{"tlad":0.5,"lookahead_time":0.18,"lateral_acceleration":7.0,"planning_acceleration":2.5}}
T4=dict(T3,gov=[[29.5,1.6],[48.5,2.2]],gov_a=2.0,gov_win=6.0)
# T4b = the one recorded adjustment (05:13): T4 failed only cap6 lap 18.27>18.2 -> governor acts only when true v > v_allow (vgov.py rule).
# Qualified with hj_teacher89b.Teacher89b (identical rule): teacher/teacher_qual_T4b.json.
T4b=dict(T4,above_only=True)
CL=_cl[:,:2];ARC=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(np.vstack([CL,CL[:1]]),axis=0),axis=1))];LL=float(ARC[-1])


def arc_pos(x,y):
    i=int(np.argmin((CL[:,0]-x)**2+(CL[:,1]-y)**2));return float(ARC[i])


def governor(sp,s,v,gov,a=2.0,win=6.0,above_only=False):
    for sa,va in gov:
        d=(sa-s)%LL
        if d<win:
            vall=float(np.sqrt(va*va+2*a*d))
            if v>vall:sp=min(sp,max(.5,vall-1.))
            elif not above_only:sp=min(sp,vall)
    return sp


class Teacher89(T88.Teacher88):
    def act(self,raw):
        st,sp=super().act(raw)
        g=self.p.get('gov')
        if g:
            v=float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0]))
            sp=governor(sp,arc_pos(float(raw['poses_x'][0]),float(raw['poses_y'][0])),v,g,self.p.get('gov_a',2.),self.p.get('gov_win',6.),bool(self.p.get('above_only')))
        return st,float(sp)
