"""Independent geometry, causal-state and observation/physics separation checks."""
from pathlib import Path
import sys
import json
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src/f1tenth')]
from export_model24_exit import ExitPolicy,SOURCE


def module():
    torch.set_num_threads(1)
    return ExitPolicy(torch.jit.load(str(SOURCE)).eval(),1.,.12,1.,0.,1.,.2).eval()


def room_scan(x,y,yaw):
    angles=np.linspace(-2.35,2.35,1080)+yaw
    c=np.cos(angles);s=np.sin(angles)
    distances=np.stack([np.where(c>0,(5-x)/np.maximum(c,1e-9),(-5-x)/np.minimum(c,-1e-9)),
        np.where(s>0,(2-y)/np.maximum(s,1e-9),(-2-y)/np.minimum(s,-1e-9))])
    return distances.min(0).astype(np.float32)


def test_scan_alignment_known_rigid_motion_and_invalid_returns():
    m=module();old=room_scan(0,0,0);now=room_scan(.225,0,.0225)
    frames=np.stack([old,old,now,now])[None]
    frames[0,0,510:540]=30.;frames[0,-1,570:605]=30.
    with torch.inference_mode():
        rate,quality=m.motion(torch.from_numpy(frames.reshape(1,-1)),torch.tensor([3.]),torch.tensor([.2]),torch.tensor([.075]))
        assert abs(rate.item()-.3)<.10
        assert quality.item()>.5
        rate,quality=m.motion(torch.zeros(1,4320),torch.tensor([0.]),torch.tensor([0.]),torch.tensor([.075]))
        assert torch.isfinite(rate).all() and quality.item()==0.


def test_parallel_corridor_center_and_heading_are_recovered():
    m=module()
    angles=np.linspace(-2.35,2.35,1080);heading=.12
    # Infinite parallel walls in the LiDAR frame: y=tan(heading)*x +/- .7.
    denominator=np.sin(angles)-np.tan(heading)*np.cos(angles)
    ranges=np.minimum(np.where(denominator>0,.7/np.maximum(denominator,1e-8),30.),
        np.where(denominator<0,-.7/np.minimum(denominator,-1e-8),30.))
    with torch.inference_mode():
        a,b,q,w=m.geometry(torch.from_numpy(ranges.astype(np.float32))[None])
    assert abs(np.arctan(a.item())-heading)<.01
    assert abs(b.item()+.13*np.tan(heading))<.01
    assert q.item()>.8 and 1.3<w.item()<1.5


def test_sensor_stress_does_not_change_physics_for_identical_commands():
    from model24_exit_sensor import ObservationStressEnvironment
    from model24_exit_experiment import NEW
    from train_clearance_rl import MAP
    from utils.body_clearance import RasterBodyClearance
    from utils.clearance_rl import ClearanceEnvironment
    geometry=RasterBodyClearance(MAP)
    masks=ROOT.parent/'drive_model24_decel6_straight35_limit6_20261207_134354_analysis/observations.npz'
    plain=ClearanceEnvironment(geometry);sensor=ObservationStressEnvironment(geometry,masks)
    params=json.loads(NEW.read_text())['parameters'];trajectories=[]
    for env in [plain,sensor]:
        env.reset(407901,params,laps=1);states=[]
        for _ in range(30):
            _,_,done,_=env.step([.02,.8]);states.append(env.car.state.copy())
            if done:break
        trajectories.append(np.asarray(states));env.close()
    np.testing.assert_allclose(*trajectories,atol=1e-10,rtol=0)
