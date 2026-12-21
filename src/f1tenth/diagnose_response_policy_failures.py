"""Post-test teacher check of failed student conditions; no retraining."""
import argparse
import json
from pathlib import Path

from train_response_policy import jobs_run
from utils.response_rollouts import make_job


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path)
    p.add_argument('--workers',type=int,default=3);cli=p.parse_args();run=cli.run.resolve()
    final=json.loads((run/'independent_validation/evaluation_final.json').read_text())
    teacher=json.loads((run/'protocol.json').read_text())['teacher']
    failed=[r for r in final if r['outcome']!='complete']
    result={'student_failed_seeds':[r['seed'] for r in failed]}
    if failed:
        summary,rows=jobs_run([make_job(r['seed'],r['parameters'],teacher,5,jitter=True)
                              for r in failed],cli.workers,run/'failed_conditions_teacher.json')
        result.update(teacher=summary,conditions=[dict(seed=r['seed'],teacher_outcome=r['outcome'],
                      teacher_progress_laps=r['progress_laps']) for r in rows])
    result['scope']='Post-test diagnostic only. No gradient update or checkpoint selection. Teacher failure is not proof that the real car cannot drive this condition.'
    (run/'failure_diagnostic.json').write_text(json.dumps(result,indent=2)+'\n')
