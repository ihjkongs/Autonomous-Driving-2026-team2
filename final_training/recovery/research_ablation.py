"""Matched first-round data ablation, tied to the same lab run and STOP."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from common import atomic_json
from recovery.location import require_lab
from recovery.research_report import rows_for
from recovery.supervise import BASES, PROJECT, WORK, head, policy, stamp

BASE_COLLECTIONS = ['lab_expert_01','lab_train_aug_02','lab_train_guided_02','lab_train_offset_guided_06']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('session')
    a = p.parse_args()
    require_lab()
    if not a.session or a.session != Path(a.session).name or a.session in ('.','..'):
        p.error('Use a single supervised research directory')
    root = WORK/a.session
    state = json.loads((root/'STATUS.json').read_text())
    cutoff = datetime.fromisoformat(state['work_until']).timestamp()
    marker = root/'STOP'
    results = root/'dagger_ablation.json'
    if results.exists():
        raise ValueError('Ablation already registered')
    status = dict(pid=os.getpid(), started=stamp(), stages=[], state='waiting for matched GPU fit')
    atomic_json(results,status)

    def alive():
        return not marker.exists() and time.time()<cutoff-40

    def stage(suffix, action, *args, limit):
        name = a.session+'_ablation_'+suffix
        dest = WORK/name
        dest.mkdir()
        log = root/(name+'.log')
        argv = ['bash','final_training/lab.sh',action,'--name',name,
                '--max-wall-seconds',str(min(limit,max(30,int(cutoff-time.time()-30)))),*map(str,args)]
        rec = dict(name=name, action=action, commit=head(), started=stamp(), log=str(log), argv=argv)
        status['stages'].append(rec)
        status['state']='running '+action
        with log.open('w') as fh:
            child = subprocess.Popen(argv, cwd=PROJECT, stdin=subprocess.DEVNULL, stdout=fh,
                stderr=subprocess.STDOUT, start_new_session=True,
                env={**os.environ,'LAB_PYTHON':str(Path.home()/'venv/final/bin/python')})
            rec['pid']=child.pid
            atomic_json(results,status)
            expires = min(cutoff,time.time()+limit+55)
            stopped = None
            while child.poll() is None:
                if not alive() or time.time()>expires:
                    if stopped is None:
                        (dest/'STOP').touch()
                        stopped=time.monotonic()
                    elif time.monotonic()-stopped>25:
                        os.killpg(child.pid,signal.SIGKILL)
                time.sleep(2)
        rec.update(ended=stamp(), exit=child.returncode)
        atomic_json(results,status)
        return name if child.returncode == 0 else None

    original = a.session+'_r01_fit'
    while alive() and not (WORK/original/'candidate/result.json').is_file():
        time.sleep(5)
    if not alive():
        status['state']='stopped'
        atomic_json(results,status)
        return
    fitted = stage('fit','train','--device','cuda:0','--updates',8500,'--seed',60001,
                   '--initialization',WORK/'lab_fit_feedback_03/candidate/checkpoint.pt',
                   '--focus-transitions','--stabilize-feedback','--reverse-focus',
                   *(item for n in BASE_COLLECTIONS for item in ('--collection',n)),limit=510)
    if fitted and alive():
        exported=stage('steering','pace','--policy',policy(BASES['0.80']),'--forward-scale',.8,
                       '--adaptation-policy',policy(fitted),'--adaptation-mode','steering',limit=90)
        if exported and alive():
            evaluation=stage('dev','evaluate','--split','dev','--maps-per-split',5,'--branches-per-map',5,
                '--include-normal','--evaluate-cap',6,'--evaluate-cap',8,'--seconds',85,'--trace-controls',
                '--policy',policy(exported),limit=300)
            if evaluation:
                rows=rows_for(evaluation)
                status['outcomes']={s:{'passed':sum(r['scenario']==s and r['outcome'] in ('recovered','complete') for r in rows),
                    'total':sum(r['scenario']==s for r in rows)} for s in ('normal','recovery')}
                status['reference']=a.session+'_r01_quick0'
    status['state']='finished' if 'outcomes' in status else 'stopped or incomplete'
    status['ended']=stamp()
    atomic_json(results,status)


if __name__ == '__main__':
    main()
