"""Unprivileged detached supervisor; bounded retries and absolute deadline."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from common import ROOT, atomic_json

CHILD=None


def stop_child():
    if CHILD is not None and CHILD.poll() is None:
        CHILD.terminate()
        try:CHILD.wait(timeout=35)
        except subprocess.TimeoutExpired:
            CHILD.kill();CHILD.wait(timeout=5)


def signal_stop(signum,frame):
    stop_child()
    raise SystemExit(128+signum)


def supervise(run):
    global CHILD
    lock=(run/'supervisor.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    lock.write(str(os.getpid()));lock.flush()
    signal.signal(signal.SIGTERM,signal_stop);signal.signal(signal.SIGINT,signal_stop)
    cfg=json.loads((run/'config.json').read_text())
    for attempt in range(1,4):
        if time.time()>=cfg['deadline_unix']-120 or (run/'STOP').exists():break
        CHILD=subprocess.Popen([sys.executable,str(ROOT/'pipeline.py'),'--run',str(run)],cwd=str(ROOT.parent))
        while CHILD.poll() is None:
            atomic_json(run/'supervisor.json',dict(pid=os.getpid(),controller_pid=CHILD.pid,attempt=attempt,
                         updated_unix=time.time(),deadline_unix=cfg['deadline_unix']))
            if time.time()>=cfg['deadline_unix']-60 or (run/'STOP').exists():
                stop_child();return
            time.sleep(5)
        if CHILD.returncode==0:return
        print('Controller exited',CHILD.returncode,'attempt',attempt,flush=True)
        if (run/'STOP').exists() or time.time()>=cfg['deadline_unix']-180:return
        # Retry transient process errors at most twice. No automatic code, map or criterion changes.
        if attempt<3:time.sleep(20)


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--detach',action='store_true')
    a=p.parse_args();run=a.run.resolve()
    if a.detach:
        if (run/'supervisor.json').exists():
            old=json.loads((run/'supervisor.json').read_text())
            proc=Path('/proc')/str(old['pid'])/'cmdline'
            if proc.exists() and str(ROOT/'background.py').encode() in proc.read_bytes():
                raise RuntimeError('Supervisor is already running')
        command=['/usr/bin/systemd-inhibit','--what=sleep:idle','--mode=block',
                 '--why=Team2 authorized48h simulation training',sys.executable,str(ROOT/'background.py'),'--run',str(run)]
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMBA_NUM_THREADS='1',
                 PYTHONWARNINGS='ignore',PYTHONDONTWRITEBYTECODE='1',MPLBACKEND='Agg')
        with (run/'controller.log').open('ab',buffering=0) as log:
            proc=subprocess.Popen(command,cwd=str(ROOT.parent),env=env,stdin=subprocess.DEVNULL,
                                  stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
        atomic_json(run/'launcher.json',dict(pid=proc.pid,command=command,started_unix=time.time(),
                                            mode='detached supervisor with sleep/idle inhibitor'))
        print('Detached launcher PID:',proc.pid)
    else:supervise(run)


if __name__=='__main__':main()
