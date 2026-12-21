"""Geometry counterexamples for positive-only path acceleration permission."""
from pathlib import Path
import sys
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from model24_path_acceleration import PathAcceleration,SOURCE

def gate():
    torch.set_num_threads(1)
    return torch.jit.script(PathAcceleration(torch.jit.load(str(SOURCE)).eval()).eval())

def corridor(end=15.,half_width=.8):
    angles=np.linspace(-2.35,2.35,1080)
    c=np.cos(angles);s=np.sin(angles)
    ends=np.where(c>0,(end-.13)/np.maximum(c,1e-9),30.)
    sides=np.where(s>0,half_width/np.maximum(s,1e-9),-half_width/np.minimum(s,-1e-9))
    return torch.tensor(np.minimum(ends,sides).astype(np.float32))[None]

def points():return torch.tensor([[[.4,0.],[.8,0.],[1.2,0.],[1.8,0.],[2.5,0.],[3.5,0.],[5.,0.]]])

def evidence(m,scan,path=None,v=4.):
    return m.evidence(scan,points() if path is None else path,torch.tensor([v]),torch.tensor([v]),torch.tensor([0.]),torch.tensor([0.]))

def test_open_corridor_is_accepted_without_parallel_wall_fitting():
    m=gate()
    with torch.inference_mode():
        enter,keep,_,_,_,free=evidence(m,corridor())
    assert enter.item() and keep.item() and free.item()

def test_bend_narrow_gap_and_missing_returns_are_not_straight_evidence():
    m=gate();path=points();path[0,5:,1]=torch.tensor([.5,1.2])
    with torch.inference_mode():
        assert not evidence(m,corridor(),path)[0].item()
        assert not evidence(m,corridor(half_width=.25))[0].item()
        assert not evidence(m,torch.full((1,1080),30.))[0].item()

def test_visible_distance_must_cover_velocity_dependent_braking_reserve():
    m=gate()
    with torch.inference_mode():
        assert evidence(m,corridor(end=6.),v=3.)[0].item()
        assert not evidence(m,corridor(end=6.),v=8.)[0].item()

def test_unordered_path_is_rejected():
    m=gate();path=points();path[0,5,0]=2.
    with torch.inference_mode():assert not evidence(m,corridor(),path)[0].item()

def test_s_bend_cannot_cancel_in_an_averaged_far_tangent():
    m=gate();path=points();path[0,5,1]=.3
    # Near and averaged far tangents are both horizontal, but the two far
    # segments turn in opposite directions. This is not a straight path.
    with torch.inference_mode():assert not evidence(m,corridor(),path)[0].item()

def test_obstacle_beside_current_body_disables_additional_acceleration():
    m=gate();scan=corridor()
    # A side obstacle near the body must not be ignored by forward-only probes.
    angle=float(np.arctan2(.30,-.13));index=int(round((angle+2.35)*1079/4.7))
    scan[0,index]=float(np.hypot(.30,.13))
    with torch.inference_mode():assert not evidence(m,scan)[0].item()

def test_small_steering_is_not_straight_at_high_speed():
    m=gate();scan=corridor();path=points()
    with torch.inference_mode():
        def at_speed(v):return m.evidence(scan,path,torch.tensor([v]),torch.tensor([v]),torch.tensor([.02]),torch.tensor([.02]))[0].item()
        assert at_speed(2.)
        assert not at_speed(5.)

def test_stationary_start_does_not_get_new_straight_acceleration_permission():
    m=gate()
    with torch.inference_mode():assert not evidence(m,corridor(),v=0.)[0].item()

def test_disabled_permission_preserves_complete_baseline_action_bit_exactly():
    torch.set_num_threads(1)
    original=torch.jit.load(str(SOURCE)).eval()
    candidate=torch.jit.script(PathAcceleration(original,confirmation=1e6).eval())
    scans=np.load(SOURCE.parent/'preflight_exit_scans.npz')['scans'].astype(np.float32)
    history=[];state=torch.zeros(1,1,62);previous=torch.tensor([[0.,-1.]])
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for scan in scans:
            history=([scan]*4) if not history else (history+[scan])[-4:]
            x=torch.from_numpy(np.concatenate(history))[None];dt=torch.tensor([[.025]])
            expected,hidden=original(x,state[:,:,:59],previous,dt)
            actual,state=candidate(x,state,previous,dt)
            assert torch.equal(actual,expected)
            assert torch.equal(state[:,:,:59],hidden)
            previous=torch.stack([expected[:,0]/.48,expected[:,1]/4.-1.],1)
