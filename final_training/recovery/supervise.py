"""Detached, bounded lab research supervisor. All rollouts go through lab.sh."""
import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import traceback
from zoneinfo import ZoneInfo

from common import ROOT, atomic_json, sha
from recovery.location import require_lab

PROJECT = ROOT.parent
WORK = ROOT/'recovery_work'
BRANCH = 'research/final-recovery-lab-20261214'
KST = ZoneInfo('Asia/Seoul')
BASES = {
    '0.80': 'lab_reverse_robust_05',
    '0.85': 'lab_normal_pace_85_06',
    '0.90': 'lab_normal_pace_90_06',
}


def stamp(epoch=None):
    return datetime.fromtimestamp(time.time() if epoch is None else epoch, KST).isoformat(timespec='seconds')


def policy(name):
    return WORK/name/'candidate/policy.ts'


def head():
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=PROJECT, text=True).strip()


class Halt(Exception):
    pass


class Research:
    def __init__(self, name, hours):
        self.name = name
        self.root = WORK/name
        self.root.mkdir(exist_ok=True)
        if (self.root/'STATUS.json').exists() or (self.root/'STOP').exists():
            raise ValueError('Use a new research name')
        self.state = 'starting'
        self.started = time.time()
        self.deadline = self.started+hours*3600
        self.work_end = self.deadline-1800
        self.records = []
        self.active = None
        self.best = None
        self.test_policy = None
        self.initial_commit = head()
        self.baselines = {k: sha(policy(v)) for k, v in BASES.items()}
        self.last_status = 0.
        self.halt_reason = None
        self.status()

    def status(self):
        self.last_status = time.monotonic()
        status = dict(name=self.name, state=self.state, pid=os.getpid(), started=stamp(self.started),
                      updated=stamp(), work_until=stamp(self.work_end), deadline=stamp(self.deadline),
                      active=self.active, completed_stages=len(self.records), best=self.best,
                      test_policy=self.test_policy, initial_commit=self.initial_commit,
                      baseline_sha256=self.baselines, halt_reason=self.halt_reason)
        atomic_json(self.root/'STATUS.json', status)
        tmp = self.root/'STATUS.md.tmp'
        text = [f'# 연구실 자동 연구 {self.name}', '', f'- 상태 {self.state} / PID {os.getpid()}',
                f'- 시작 {status["started"]} / 실험 종료 {status["work_until"]} / 절대 종료 {status["deadline"]}',
                f'- 갱신 {status["updated"]} / 기록한 단계 {len(self.records)}']
        if self.active:
            text.append(f'- 현재 단계 {self.active["label"]} / PID {self.active["pid"]} / 로그 {self.active["log"]}')
        if self.halt_reason:
            text.append(f'- 종료 사유 {self.halt_reason}')
        text += ['', f'`tail -F {self.root}/supervisor.log`',
                 f'`bash final_training/lab.sh stop {self.name}`', '']
        tmp.write_text('\n'.join(text))
        tmp.replace(self.root/'STATUS.md')

    def check(self):
        if (self.root/'STOP').exists():
            raise Halt('STOP requested')
        if time.time() >= self.work_end:
            raise Halt('experiment cutoff reached; reporting time reserved')
        if self.halt_reason:
            raise Halt(self.halt_reason)

    def stage(self, label, action, *args, limit=420, expected=None):
        root = self.root
        for retry in range(2):
            self.check()
            name = f'{self.name}_{label}' + (f'_retry{retry}' if retry else '')
            dest = WORK/name
            if dest.exists():
                raise RuntimeError(f'Output already exists: {dest}')
            dest.mkdir()
            limit_s = int(min(limit, self.work_end-time.time()-20, 1800))
            if limit_s < 30:
                raise Halt('insufficient time for a new stage')
            argv = ['bash', 'final_training/lab.sh', action, '--name', name,
                    '--max-wall-seconds', str(limit_s), *map(str, args)]
            log = root/(name+'.log')
            started = time.time()
            code = head()
            with log.open('w') as fh:
                child = subprocess.Popen(argv, cwd=PROJECT, stdin=subprocess.DEVNULL, stdout=fh,
                                         stderr=subprocess.STDOUT, start_new_session=True,
                                         env={**os.environ, 'LAB_PYTHON': str(Path.home()/'venv/final/bin/python')})
                self.active = dict(label=label, name=name, pid=child.pid, log=str(log), started=stamp(started))
                print(stamp(), 'START', label, child.pid, flush=True)
                self.status()
                stopping = None
                while child.poll() is None:
                    try:
                        self.check()
                        if time.time() > started+limit_s+55:
                            raise Halt('stage watchdog expired')
                    except Halt as exc:
                        if stopping is None:
                            stopping = (time.monotonic(), str(exc))
                            (dest/'STOP').touch()
                        elif time.monotonic()-stopping[0] > 25:
                            os.killpg(child.pid, signal.SIGKILL)
                    if time.monotonic()-self.last_status >= 15:
                        self.status()
                    time.sleep(1.)
            result = dest/(expected or {'collect': 'collection/summary.json', 'train': 'candidate/result.json',
                'pace': 'candidate/result.json', 'diagnose': 'expert_diagnosis/summary.json',
                'evaluate': 'evaluation_dev/summary.json'}[action])
            payload = json.loads(result.read_text()) if result.is_file() else {}
            valid = child.returncode == 0 and bool(payload)
            if action in ('collect', 'evaluate', 'diagnose') and valid:
                valid = payload['planned'] == payload['measured'] and 'error' not in payload['outcomes']
            findings = {k: payload[k] for k in ('planned', 'measured', 'outcomes', 'policy_sha256',
                'updates_completed', 'device', 'reverse_steering_used_frames') if k in payload}
            record = dict(label=label, name=name, action=action, commit=code, started=stamp(started),
                          ended=stamp(), argv=argv, exit=child.returncode, valid=valid,
                          log=str(log), result=str(result), findings=findings)
            self.records.append(record)
            with (root/'stages.jsonl').open('a') as fh:
                fh.write(json.dumps(record, ensure_ascii=False)+'\n')
            self.active = None
            self.status()
            print(stamp(), 'END', label, child.returncode, findings, flush=True)
            if stopping and stopping[1] != 'stage watchdog expired':
                raise Halt(stopping[1])
            if valid:
                return name, payload
            tail = log.read_text(errors='replace')[-12000:]
            if any(token in tail for token in ('reached40GB', 'less than20GB', 'storage limit reached',
                                                  'less than2GB free', 'no silent CPU fallback')):
                raise Halt('storage or CUDA guard stopped a stage; see '+str(log))
            if retry or action == 'evaluate' and 'evaluation_test' == result.parent.name:
                return None, payload
        return None, {}

    def evaluate(self, label, source, laps=0, cap=True, **kwargs):
        args = ['--split', 'dev', '--maps-per-split', 5, '--branches-per-map', 5, '--include-normal',
                '--laps', laps, '--seconds', 300 if laps else 85, '--trace-controls', '--policy', source]
        if cap:
            args += ['--evaluate-cap', 6, '--evaluate-cap', 8]
        return self.stage(label, 'evaluate', *args, **kwargs)

    def bootstrap(self):
        self.state = 'running'
        data, _ = self.stage('initial_dagger', 'collect', '--split', 'train', '--maps-per-split', 20,
            '--branches-per-map', 5, '--augmented', '--offset-recovery-starts', '--seconds', 55,
            '--policy', policy(BASES['0.80']), limit=480)
        bases = {}
        for pace in ('0.85', '0.90'):
            name, _ = self.evaluate('base'+pace[-2:]+'_recovery', policy(BASES[pace]), laps=5, limit=660)
            if name:
                bases[pace] = name
        return data, bases

    def finish(self):
        self.state = 'reporting'
        self.status()
        try:
            from recovery.research_report import report
            report(self)
        except Exception:
            traceback.print_exc()
        self.state = 'finished'
        self.status()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--hours', type=float, default=6.)
    args = p.parse_args()
    require_lab()
    if not args.name or Path(args.name).name != args.name or args.name in ('.', '..'):
        p.error('Use a new simple research directory name')
    if not .5 < args.hours <= 6:
        p.error('Research duration must be over 30 minutes and at most six hours')
    if subprocess.check_output(['git','branch','--show-current'], cwd=PROJECT, text=True).strip() != BRANCH:
        p.error('Run from the lab research branch')
    WORK.mkdir(exist_ok=True)
    with (WORK/'.research.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        research = Research(args.name, args.hours)
        signal.signal(signal.SIGTERM, lambda *_: setattr(research, 'halt_reason', 'SIGTERM received'))
        try:
            data, bases = research.bootstrap()
            from recovery.research_plan import run_plan
            run_plan(research, data, bases)
            research.halt_reason = 'research queue completed'
        except Halt as exc:
            research.halt_reason = str(exc)
        except Exception as exc:
            research.halt_reason = f'{type(exc).__name__}: {exc}'
            traceback.print_exc()
        finally:
            research.finish()


if __name__ == '__main__':
    main()
