from pathlib import Path
import sys
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from export_model24_temporal_repair import TemporalRepair
from export_model24_exit import SOURCE,ExitPolicy


def build():
    torch.set_num_threads(1)
    return TemporalRepair(ExitPolicy(torch.jit.load(str(SOURCE)),0.,.07,1.,0.,0.,.08),12,.25).eval()


def test_stationary_consensus_restores_holes_without_changing_finite_returns():
    m=build();angle=torch.linspace(-2.35,2.35,1080)
    scan=(.7/angle.sin().abs().clamp_min(.001)).clamp_max(30.)
    scans=scan[None,None,:].repeat(1,12,1)
    scans[:,-1,650:675]=30.
    scans[:,-1,700]=.40  # a new closer object must remain visible
    ages=torch.arange(11,-1,-1)[None]*.025
    with torch.inference_mode():out=m.repair(scans,torch.zeros(1),torch.zeros(1),ages)
    assert torch.all(out[0,-1,650:675]<2.)
    finite=scans[0,-1]<29.9
    torch.testing.assert_close(out[0,-1,finite],scans[0,-1,finite],rtol=0.,atol=0.)
    assert out[0,-1,700].item()==scans[0,-1,700].item()


def test_no_agreement_never_invents_a_wall():
    m=build();scans=torch.full((1,12,1080),30.);scans[:,0,680:700]=1.
    with torch.inference_mode():out=m.repair(scans,torch.zeros(1),torch.zeros(1),torch.arange(11,-1,-1)[None]*.025)
    assert torch.all(out==30.)


def test_lateral_wall_survives_constant_translation_reprojection():
    m=build();angle=torch.linspace(-2.35,2.35,1080)
    scan=(.7/angle.sin().abs().clamp_min(.001)).clamp_max(30.)
    scans=scan[None,None,:].repeat(1,12,1);scans[:,-1,670:700]=30.
    ages=torch.arange(11,-1,-1)[None]*.025
    with torch.inference_mode():out=m.repair(scans,torch.tensor([3.]),torch.zeros(1),ages)
    assert torch.max(abs(out[0,-1,672:698]-scan[672:698]))<.025
