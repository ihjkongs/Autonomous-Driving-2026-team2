import numpy as np
import pytest
import torch
from algorithm.imitation.highspeed_lidar import HighSpeedLidarPolicy, history_indices


def test_histories_replicate_reset_and_never_mix_episodes():
    rows=history_indices([3,3,3,4,4])
    assert np.array_equal(rows,[[0,0,0,0],[0,0,0,1],[0,0,1,2],[3,3,3,3],[3,3,3,4]])
    with pytest.raises(ValueError): history_indices([0,1,0])


@pytest.mark.parametrize('speed',[False,True])
def test_batch_and_single_frame_contract(speed):
    torch.set_num_threads(1)
    actor=HighSpeedLidarPolicy(speed_input=speed)
    x=torch.rand(2,actor.obs_dim)*8
    assert torch.allclose(actor(x).loc[0],actor(x[0]).loc,atol=1e-6)
    actor(x).loc.square().mean().backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in actor.parameters())


def test_speed_evaluation_records_post_step_state_and_command(tmp_path, monkeypatch):
    from easydict import EasyDict
    from ruamel.yaml import YAML
    from utils.expert_config import ROOT
    import utils.policy_evaluation as evaluation
    path=tmp_path/'policy.pt'
    torch.save(HighSpeedLidarPolicy(speed_input=True),path)
    evaluation.initialize_policy(path,None)
    args=EasyDict()
    for name in ('f1tenth','dynamic'):
        args.update(YAML(typ='safe').load((ROOT/'configs/task'/(name+'.yaml')).read_text()))
    args.update(lidar_frames=4,obs_dim=4320,max_speed=8.,max_episode_steps=3,
        policy_speed_input=True,trajectory_dir=str(tmp_path),artifact_prefix='20261116')
    observed=[]
    original=evaluation.policy_action
    def capture(scan):
        observed.append(np.asarray(scan).copy())
        return original(scan)
    monkeypatch.setattr(evaluation,'policy_action',capture)
    record=evaluation.episode((args,'IMS','cl_grid_static',401,None))
    assert record['outcome']=='timeout', record.get('error')
    assert len(observed)==record['steps'] and len(observed)>=2
    assert observed[0].shape==(4321,)
    assert observed[0][-1] == pytest.approx(0.)
    with np.load(record['trajectory']) as data:
        samples=data['samples']
    assert samples.shape==(record['steps'],6) and np.isfinite(samples).all()
    assert observed[1][-1] == pytest.approx(samples[0,3])
    assert np.all((samples[:,5]>=1.) & (samples[:,5]<=8.))


def test_sensor_anomaly_does_not_change_physics_and_has_bounded_duration():
    from utils.policy_evaluation import perturb_scan
    raw={'scans':np.ones((1,1080)), 'collisions':np.array([False])}
    config=dict(lidar_anomaly='temporal',anomaly_frame=10,anomaly_duration=2,
                anomaly_beams=21,anomaly_value=30.)
    assert perturb_scan(raw,config,9) is raw
    assert np.count_nonzero(perturb_scan(raw,config,10)['scans']==30.)==21
    assert np.count_nonzero(perturb_scan(raw,config,11)['scans']==30.)==21
    assert perturb_scan(raw,config,12) is raw
    assert np.all(raw['scans']==1.) and not raw['collisions'][0]
