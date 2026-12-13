"""Per-episode atomic results, resumable process pool, strict parent deadline."""
import argparse
import json
import time
from pathlib import Path
from multiprocessing import get_context
from collections import Counter
from common import atomic_json, stop_requested


def execute(job):
    from simulation import episode
    return episode(job)


def main():
    p=argparse.ArgumentParser();p.add_argument('jobs');p.add_argument('output');p.add_argument('--workers',type=int,default=3)
    p.add_argument('--run',required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    jobs=json.loads(Path(a.jobs).read_text());cfg=json.loads((Path(a.run)/'config.json').read_text())
    pending=[];results=[]
    for job in jobs:
        existing=out/(job['id']+'.json')
        if existing.exists():results.append(json.loads(existing.read_text()))
        else:
            job=dict(job,wall_deadline=cfg['deadline_unix']-180)
            pending.append(job)
    tick=time.monotonic()
    # spawn avoids inherited CUDA/OpenMP state. Dataset paths are the only shared payloads.
    with get_context('spawn').Pool(max(1,min(a.workers,4)),maxtasksperchild=15) as pool:
        for row in pool.imap_unordered(execute,pending):
            atomic_json(out/(row['id']+'.json'),row);results.append(row)
            if row['outcome']=='error':print(row.get('traceback'),flush=True)
            if len(results)%10==0 or len(results)==len(jobs):
                print(len(results),'/',len(jobs),dict(Counter(r['outcome'] for r in results)),round(time.monotonic()-tick,1),flush=True)
                atomic_json(out/'summary.json',dict(results=results,completed=len(results),planned=len(jobs),
                                                   outcomes=dict(Counter(r['outcome'] for r in results))))
            if stop_requested(a.run):pool.terminate();break
    atomic_json(out/'summary.json',dict(results=results,completed=len(results),planned=len(jobs),
                                       outcomes=dict(Counter(r['outcome'] for r in results))))


if __name__=='__main__':main()
