import json
import numpy as np
import pytest
import torch

from algorithm.imitation.trajectory_policy import TrajectoryPolicy,export_trajectory_policy
from train_clearance_rl import ROOT,MAP,load_plants,StandalonePolicy
from utils.trajectory_learning import QueryTeacher
from utils.response_learning import ResponseTeacher
from utils.clearance_rl import ClearanceEnvironment
from utils.body_clearance import RasterBodyClearance


def test_raw_query_teacher_preserves_existing_expert_actions():
    torch.set_num_threads(1)
    parameters=load_plants()[0][0]
    options=json.loads((ROOT/'results/response_speed_routes_20261204/frozen_teacher.json').read_text())['teacher']
    env=ClearanceEnvironment(RasterBodyClearance(MAP))
    try:
        env.reset(740000,parameters,2)
        original=ResponseTeacher(env.native.track,parameters,env.args,options)
        query=QueryTeacher(env.native.track,parameters,env.args,options)
        for _ in range(32):
            a=original.command(env.raw,env.car.state);b=query.command(env.raw,env.car.state)
            assert np.array_equal(a,b)
            assert np.isfinite(query.target).all() and abs(query.target[0])<=.48+1e-6
            env.step(a)
    finally:env.close()


def test_export_uses_only_scans_and_keeps_command_memory_after_cap(tmp_path):
    torch.set_num_threads(1);torch.manual_seed(14)
    actor=TrajectoryPolicy().eval()
    raw=torch.rand(1,4320)*10.;hidden=torch.zeros(1,1,1)
    previous=torch.tensor([[.1,.5]]);dt=torch.tensor([[.025]])
    before=actor(raw,hidden,previous,dt)[0]
    path=tmp_path/'policy.ts';export_trajectory_policy(actor,path)
    runner=StandalonePolicy(path)
    after=runner.module(raw,hidden,previous,dt)[0]
    assert torch.equal(before,after)
    runner.record_command(.1,6.)
    assert runner.previous_command[0,1].item()==pytest.approx(.5)
    desired,_=actor.targets(raw)
    # The learned target is not affected by a changing old actuator command.
    assert torch.equal(desired,actor.targets(raw)[0])
    assert abs(float(before[0,0])-.048)<=3.5*.025+1e-6
    assert abs(float(before[0,1])-6.)<=4.*.025+1e-6


def test_failed_student_prefix_kept_but_failed_teacher_not_called_verified(tmp_path,monkeypatch):
    import train_trajectory_policy as training
    monkeypatch.setattr(training,'ROOT',tmp_path)
    for index,kind in enumerate(['teacher','dagger_precontact_queries']):
        folder=tmp_path/f'episode{index}';folder.mkdir()
        np.savez(folder/'episode.npz',scans=np.ones((24,1080),np.float16),
            targets=np.zeros((24,2)),auxiliary=np.zeros((24,16)),valid=np.r_[np.ones(22,bool),False,False])
        (folder/'episode.json').write_text(json.dumps(dict(data_kind=kind,outcome='collision',verified_complete_expert_lap=False)))
    data=training.FrameData([tmp_path],14)
    assert len(data.episodes)==1 and data.frames==22
    assert data.audit[0]['kind']=='dagger_precontact_queries'
    x,y,a=data.batch(4)
    assert x.shape==(4,4320) and y.shape==(4,2) and a.shape==(4,16)
