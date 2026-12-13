"""Behavioral contracts that must hold before a long unattended run."""
import sys
from pathlib import Path
import json
import tempfile
import math
import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import ROOT, MAPS
from learning import FinalPolicy
from algorithm.imitation.lidar_policy import TemporalLidarPolicy
from pipeline import rank, summarize
from simulation import Limiter, Route, Teacher, PLANTS


def test_dataset_geometry_split_and_width():
    md=json.loads((MAPS/'manifest.json').read_text())
    assert md['counts']=={'train':50,'dev':10,'test':20}
    assert len({m['image_sha256'] for m in md['maps']})==80
    assert len({tuple(m['canvas_shape']) for m in md['maps']})==1
    for m in md['maps']:
        assert m['minimum_centerline_width_m']>=m['reference_minimum_width_m']
        assert m['single_road_component'] and m['single_infield_hole']
    assert sum(any(f.get('depth',0)>3.0 for f in m['features']) for m in md['maps'])>10


def test_command_acceleration_deceleration_and_stop():
    limit=Limiter()
    assert abs(limit.step(8.)-.1)<1e-9
    for _ in range(20):limit.step(8.)
    before=limit.v
    assert abs(limit.step(0.)-(before-.175))<1e-9
    for _ in range(100):limit.step(0.)
    assert limit.v==0.


def test_script_matches_training_network_and_physical_output_contract():
    torch.manual_seed(1)
    actor=TemporalLidarPolicy().eval()
    m=FinalPolicy(actor).eval();j=torch.jit.script(m)
    x=torch.rand(16,4320)*30.
    with torch.inference_mode():
        n=actor.action_mean(x.clamp(max=10.));y=m(x);z=j(x)
    assert float((y-z).abs().max())<1e-6
    assert float((y[:,0]-n[:,0]*.48).abs().max())<1e-6
    assert float((m(x)-m(x.clamp(max=10.))).abs().max())<1e-6
    assert y.shape==(16,2) and y[:,1].min()>=0. and y[:,1].max()<=8.
    # A learned stopping command can actually produce zero, unlike the K9 output floor.
    actor.encoder[-1].weight.data.zero_();actor.encoder[-1].bias.data[1]=-10.
    assert FinalPolicy(actor)(x)[:,1].eq(0.).all()


def test_route_wrap_and_stopped_front_car_teacher():
    route=Route('final_train_001',8.)
    s=route.length-.05;p,yaw,_=route.at(s)
    projected,_,_=route.project(p,s)
    assert abs((projected-s+route.length/2)%route.length-route.length/2)<.1
    state=np.array([*p,0.,0.,yaw,0.,0.])
    teacher=Teacher(route,PLANTS['PF'],8.)
    st,v=teacher.act(state,s,0.,dict(s=(s+.7)%route.length,v=0.,lateral=0.,cruise_speed=0.))
    assert v==0. and abs(st)<=.48


def test_incomplete_fast_run_cannot_win_or_qualify():
    good=dict(completion_rate=1.,completed=10,successful_pass_opportunities=1,mean_completed_lap_s=30.)
    bad=dict(completion_rate=.9,completed=9,successful_pass_opportunities=8,mean_completed_lap_s=5.)
    assert rank(good)>rank(bad)
    s=summarize([dict(id='failed',outcome='collision_native',laps=5,laps_done=4,
                     native_collision=True,car_contact=False,wall_contact=False,overtakes=0)])
    assert not s['all_tests_complete_without_contact']
    assert s['native_collision_stops']==1
