"""Distinguish central fitted response from uncertain randomized responses.

Diagnostic only, after checkpoint selection. Never changes model weights or the
frozen selection. These results must be reported alongside the stress results.
"""
import argparse
import json
from pathlib import Path

from train_response_policy import jobs_run
from utils.response_rollouts import make_job


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path)
    p.add_argument('--workers',type=int,default=4);cli=p.parse_args();run=cli.run.resolve()
    if not (run/'independent_validation/frozen_selection.json').exists():
        raise RuntimeError('Freeze checkpoint selection before this diagnostic')
    parameters=json.loads((run/'backup/response_identification.json').read_text())['parameters']
    teacher=json.loads((run/'protocol.json').read_text())['teacher']
    selected=run/'sim2real/driving_policy.ts'
    old=next(run.parent.glob('8_*/sim2real/driving_policy.ts'))
    result={}
    for name,policy,baseline in [('model9',selected,None),('model8_corrected',old,'corrected')]:
        summary,_=jobs_run([make_job(seed,parameters,teacher,5,policy=policy,jitter=True,baseline=baseline)
            for seed in range(14000,14012)],cli.workers,run/f'evaluation_central_{name}.json')
        result[name]=summary
    result['scope']='Central fitted effective response only; independent starts, no checkpoint selection or parameter fit. Randomized-response failures remain valid and must also be reported.'
    (run/'central_response_diagnostic.json').write_text(json.dumps(result,indent=2)+'\n')
