"""Ten-lap evaluation must outlive the old timeout and feed back capped actions."""
import numpy as np
import pytest
import torch

from evaluate_clearance_speed_caps import capped_command
from train_clearance_rl import MAP,load_plants
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment


def test_cap_is_fed_back_to_policy_memory():
    class Runner:
        def predict(self,scan,now):return .1,7.2
        def record_command(self,steering,speed):self.executed=(steering,speed)
    runner=Runner()
    result=capped_command(runner,np.ones(1080),0.,6.)
    assert result.tolist()==pytest.approx([.1,6.])
    assert runner.executed==pytest.approx([.1,6.])
    assert capped_command(runner,np.ones(1080),.025,8.).tolist()==pytest.approx([.1,7.2])


def test_ten_lap_budget_does_not_stop_at_old_120second_limit():
    torch.set_num_threads(1)
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)
    try:
        env.reset(68000,load_plants()[0][0],laps=10)
        assert env.native.max_episode_steps>=24000
        env.steps=4799
        _,_,done,row=env.step([0.,0.])
        assert not done and row is None
        env.steps=23999
        _,_,done,row=env.step([0.,0.])
        assert done and row['outcome']=='timeout'
        assert row['required_laps']==10
    finally:env.close()


@pytest.mark.parametrize('steps',[0,-1,1.5,True])
def test_invalid_evaluation_budgets_rejected(steps):
    with pytest.raises(ValueError):ClearanceEnvironment(None,max_steps=steps)
