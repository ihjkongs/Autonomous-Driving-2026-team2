"""HJ87 teacher (simulation / labels only). Centerline pure pursuit of 86 (hj_teacher86 / hj_run_qualdr86: hairpin-widened reference
f_m0.40_a0.6 + QSTEER preview on Qualifying_20261201) with an optional SECTION SPEED PLAN for the real-car dynamics (12/1 sysid):
  route speed v_route(i) = sqrt(lat_tight * R_i) where the reference radius R_i (curvature over the same 0.75 m window that
  utils.speed_profile uses) is below R_tight, 6 elsewhere. The existing anticipatory braking (utils.speed_profile backward pass with
  braking_deceleration, preview over reaction_time * v) then brakes BEFORE those sections, so the straight speed is unchanged and only
  curvature / hairpin sections get a lower lateral budget; reaction_time carries the actuator delay (>= 0.2).
Allowed levers only: lateral_acceleration (global and per section), braking_deceleration <= 2.8, planning_acceleration <= 2.0,
reaction_time >= 0.2, preview (tlad / lookahead_time / max_lookahead). Command limits / cap / steer clip untouched.
make_eval_policy(spec) -> f(obs, v, raw, ctx) for hj_eval_qual87; make_planner(spec) -> (planner, work) for the collector / relabel."""
import json
from types import SimpleNamespace
from pathlib import Path
import numpy as np

SRC=Path(__file__).resolve().parent
QREF=SRC/'results/hj/261202/86a_bc_qual_dr/teacher_reference/Qualifying_20261201_centerline_f_m0.40_a0.6.csv'
QSTEER=dict(tlad=.6,lookahead_time=.1,max_lookahead=1.2)
BASE_WORK={'reference':'centerline','tlad':0.8,'lookahead_time':0.15,'max_lookahead':1.7,'vgain':1.0,'speed_cap':8.0,'min_speed':1.0,'lateral_acceleration':3.0,
           'anticipatory_braking':True,'braking_deceleration':2.0,'planning_acceleration':1.5,'reaction_time':0.35,'curvature_window':0.75}   # hj_ppo_environment expert_parameters
WHEELBASE=.35        # config length_f + length_r (0.2 + 0.15), as in the 86 teacher
LEVELS={'T0':dict(lat=4.0,brake=2.0,accel=1.5,react=.35),'B3h':dict(lat=5.75,brake=2.4,accel=2.0,react=.5),
        'F65':dict(lat=6.5,brake=2.8,accel=2.0,react=.5),'F7':dict(lat=7.0,brake=2.8,accel=2.0,react=.5)}


def check(level):
    if level['brake']>2.8+1e-9 or level['accel']>2.0+1e-9 or level['react']<.2-1e-9:raise ValueError('teacher parameter outside the allowed range')


def route_speed(xy,section,window=.75):
    """per-waypoint route speed (6 = free) from the section plan {R_tight, lat_tight}; [] or None -> all 6."""
    v=np.full(len(xy),6.)
    if not section:return v
    from utils.speed_profile import speed_profile
    _,_,curv=speed_profile(xy,np.full(len(xy),6.),dict(braking_deceleration=2.,planning_acceleration=2.,vgain=1.,speed_cap=6.,lateral_acceleration=1e3,min_speed=0.,curvature_window=window))
    for sec in (section if isinstance(section,list) else [section]):
        R=1./np.maximum(curv,1e-6);m=R<sec['R_tight']
        v[m]=np.minimum(v[m],np.sqrt(sec['lat_tight']*R[m]))
    return v


def make_planner(spec):
    """spec: {ref (csv, default 86 QREF), level (name or dict lat/brake/accel/react), preview (default QSTEER), section ({R_tight, lat_tight} or list)}"""
    from utils.rule_based import PurePursuitPlanner
    lv=spec.get('level','B3h');lv=dict(LEVELS[lv]) if isinstance(lv,str) else dict(lv);check(lv)
    ref=np.loadtxt(spec.get('ref',str(QREF)),delimiter=',')[:,:2]
    vx=route_speed(ref,spec.get('section'))
    line=SimpleNamespace(xs=ref[:,0],ys=ref[:,1],vxs=vx)
    pl=PurePursuitPlanner(SimpleNamespace(raceline=line),WHEELBASE,'raceline')
    work=dict(BASE_WORK,speed_cap=6.,min_speed=0.,lateral_acceleration=float(lv['lat']),braking_deceleration=float(lv['brake']),
              planning_acceleration=float(lv['accel']),reaction_time=float(lv['react']),**spec.get('preview',QSTEER))
    return pl,work


def make_eval_policy(spec):
    pl,work=make_planner(spec)
    def f(obs,v,raw,ctx):
        sp,des=pl.plan(raw,work)
        return float(np.clip((des/ctx.get('ksc',1.)-ctx.get('b',0.))/ctx.get('k',1.),-.48,.48)),float(sp)
    return f


if __name__=='__main__':
    import sys
    sp=json.loads(sys.argv[1]) if len(sys.argv)>1 else {}
    ref=np.loadtxt(sp.get('ref',str(QREF)),delimiter=',')[:,:2];v=route_speed(ref,sp.get('section'))
    print('section points',int((v<6).sum()),'min route speed',round(float(v.min()),2))
