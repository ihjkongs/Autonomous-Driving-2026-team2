"""Measure the already successful Model8+response controller on search starts."""
import json
from train_response_policy import ROOT,REPO,jobs_run
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job

if __name__=='__main__':
    base=json.loads((REPO/'reports/model9_response_identification_20261204.json').read_text())['parameters']
    model=ROOT/'results/imitation/8_bc_cnn_qualifying_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts'
    teacher=dict(tlad=.8,lateral_acceleration=4.,horizon_scale=1.,steering_slew=3.5,mpc=True)
    summary,rows=jobs_run([make_job(seed,randomized_parameters(base,seed),teacher,2,
        policy=model,baseline='corrected',jitter=True,speed_cap=6.) for seed in range(24000,24006)],
        3,ROOT/'results/response_speed_search_20261204/reference/model8_corrected.json')
