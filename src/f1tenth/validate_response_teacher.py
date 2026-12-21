"""Screen response-aware teachers before producing any accepted model9 labels."""
import json
from pathlib import Path

from train_response_policy import jobs_run, REPO
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job


if __name__ == '__main__':
    report = json.loads((REPO/'reports/model9_response_identification_20261204.json').read_text())
    base = report['parameters']
    rows = []
    for distance, lateral, hs in [(.8, 4., 1.)]:
        teacher = dict(tlad=distance, lateral_acceleration=lateral, horizon_scale=hs,
                       steering_slew=3.5,mpc=True)
        jobs = [make_job(seed, randomized_parameters(base, seed), teacher, 2, jitter=True)
                for seed in range(9200, 9208)]
        output = REPO/f'reports/model9_teacher_mpc_d{distance}_lat{lateral}_hs{hs}_20261204.json'
        summary, _ = jobs_run(jobs, 4, output)
        rows.append(dict(teacher=teacher, summary=summary, trials=str(output.relative_to(REPO))))
    (REPO/'reports/model9_teacher_screen_mpc_20261204.json').write_text(json.dumps(rows, indent=2)+'\n')
