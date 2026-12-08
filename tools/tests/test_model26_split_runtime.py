"""Split neural/control execution must preserve the original Model26 equations."""
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from model26_jturn_profile import resolve
from f1tenth_stack.standalone_policy import StandalonePolicy
from f1tenth_stack.split_policy import Model26Controller


@pytest.fixture(scope='module')
def artifact():
    torch.set_num_threads(1)
    manifest=resolve()
    scans=np.load(ROOT/manifest['preflight_fixture_relative'])['scans'].astype(np.float32)
    return ROOT/manifest['policy_relative'],scans


@pytest.mark.parametrize('device',['cpu']+(['cuda:0'] if torch.cuda.is_available() else []))
def test_same_chronological_inputs_and_selected_feedback(artifact,device):
    path,scans=artifact
    flags=(torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,
           torch.backends.cudnn.enabled,torch.backends.cudnn.benchmark,torch.backends.cudnn.deterministic)
    original=StandalonePolicy(path,'cpu')
    split=StandalonePolicy(path,device,backend='split')
    now=10.
    assert split.hidden.device.type=='cpu'
    assert split.previous_command.device.type=='cpu'
    assert split.split_runtime.neural_device==torch.device(device)
    assert split.module.locator.templates.device.type=='cpu'
    assert split.split_runtime.controller.core.cosines.device.type=='cpu'
    assert not split.hidden.any()  # warmup must not retain place/controller state
    for i,scan in enumerate(scans):
        now += [.025,.02,.03][i%3]
        before=np.asarray(original.predict(scan,now))
        after=np.asarray(split.predict(scan,now))
        if device=='cpu':
            assert np.array_equal(before,after)
            assert torch.equal(original.hidden,split.hidden)
        else:assert np.allclose(before,after,atol=.001,rtol=0)
        # Both see one common selected command, including downstream speed caps.
        selected=before.copy();selected[1]=min(selected[1],4. if i<80 else 8.)
        original.record_command(*selected);split.record_command(*selected)
    status=split.corner_status()
    assert np.isfinite(list(split.split_runtime.last_stage_ms.values())).all()
    assert status['deceleration_limit_mps2']==6.
    split.predict(scans[0],100.)
    first=split.predict(scans[0],101.)
    with pytest.raises(ValueError):split.predict(np.full(1080,np.nan),101.025)
    assert not split.hidden.any()
    assert split.predict(scans[0],102.)==pytest.approx(first,abs=1e-6)
    assert flags==(torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,
                   torch.backends.cudnn.enabled,torch.backends.cudnn.benchmark,torch.backends.cudnn.deterministic)


def test_controller_specialization_rejects_a_different_control_setting(artifact):
    path,_=artifact
    model=torch.jit.load(str(path)).eval()
    model.guard.original.preview=.1
    with pytest.raises(ValueError,match='preview'):
        Model26Controller(model.guard.original)


@pytest.mark.parametrize('bin_id',[80,161,210])
def test_locality_and_parent_state_are_identical_with_nonzero_memory(artifact,bin_id):
    path,_=artifact
    original=StandalonePolicy(path,'cpu')
    split=StandalonePolicy(path,'cpu',backend='split')
    profile=torch.expm1(original.module.locator.templates[bin_id,0]).numpy()
    scan=np.interp(np.linspace(0,135,1080),np.arange(136),profile).astype(np.float32)
    hidden=torch.zeros(1,1,315)
    hidden[0,0,65+bin_id]=1.;hidden[0,0,310]=.2
    hidden[0,0,48]=.15;hidden[0,0,49]=3.5;hidden[0,0,50]=.8
    for runner in [original,split]:
        runner.hidden=hidden.clone()
        runner.record_command(.1,3.)
    assert original.predict(scan,10.)==split.predict(scan,10.)
    assert torch.equal(original.hidden,split.hidden)
    if bin_id in [80,210]:assert split.corner_status()['correction_active']==0.
