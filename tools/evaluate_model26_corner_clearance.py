"""Paired closed-loop locality tests; truth pose used ONLY for scoring."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import sys
import time

import numpy as np

from model26_corner_clearance import ROOT,STATE
sys.path.insert(0,str(ROOT/'src/f1tenth'))
from model24_exit_experiment import initialize,NEW,metrics
from train_clearance_rl import load_plants
from utils.response_learning import randomized_parameters


def evaluate(job):
    import evaluate_clearance_speed_caps as e
    original=e.capped_command;telemetry=[]
    def command(runner,scan,now,cap):
        action=original(runner,scan,now,cap)
        if runner.metadata.get('experiment')=='model26_single_jturn_predictive_clearance':
            state=runner.hidden[0,0].numpy()
            h=e.ENV.car.state
            telemetry.append([now,float(h[0]),float(h[1]),float(state[309]),float(state[63]),float(state[312]),float(state[311]),float(state[313])])
        return action
    e.capped_command=command
    try:row=metrics(e.evaluate_episode(job))
    finally:e.capped_command=original
    a=np.asarray(row['trace'])
    target=(a[:,1]>15.)&(a[:,2]>-2.1)&(a[:,2]<1.4)
    row['jturn_minimum_body_gap_10hz_m']=float(a[target,7].min()) if target.any() else None
    row['non_jturn_minimum_body_gap_10hz_m']=float(a[~target,7].min()) if (~target).any() else None
    entry=(a[:,1]>13.)&(a[:,2]>-.5)&(a[:,2]<1.5)&(np.cos(a[:,3])<-.55)
    row['straight_entry_minimum_body_gap_10hz_m']=float(a[entry,7].min()) if entry.any() else None
    if telemetry:
        v=np.asarray(telemetry);inside=(v[:,1]>15.)&(v[:,2]>-2.1)&(v[:,2]<1.4)
        active=v[:,3]>.5;changed=abs(v[:,4])>1e-6
        row['locality']=dict(active_frames=int(active.sum()),changed_frames=int(changed.sum()),
            active_outside_true_target_envelope=int(np.sum(active&~inside)),
            changed_outside_true_target_envelope=int(np.sum(changed&~inside)),
            active_fraction_on_target=float(active[inside].mean()) if inside.any() else None,
            outside_true_envelope_changed_events=v[changed&~inside].tolist(),
            all_change_events=v[changed].tolist())
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--policies',nargs='+',required=True)
    p.add_argument('--seeds',type=int,default=2);p.add_argument('--seed-start',type=int,default=408800)
    p.add_argument('--laps',type=int,default=10);p.add_argument('--caps',nargs='+',type=int,default=[6,8])
    p.add_argument('--worlds',nargs='+',default=['current','current_stress','old','old_stress'])
    p.add_argument('--workers',type=int,default=6)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    current=json.loads(NEW.read_text())['parameters'];old=load_plants()[0];tasks=[];results={}
    for file in map(lambda f:Path(f).resolve(),a.policies):
        digest=hashlib.sha256(file.read_bytes()).hexdigest()
        for world in a.worlds:
            for cap in a.caps:
                for i in range(a.seeds):
                    seed=a.seed_start+i;base=current if world.startswith('current') else old[0 if world=='old' else i%3]
                    params=randomized_parameters(base,seed,1.25).tolist() if 'stress' in world else list(base)
                    key=f'{file.stem}/{world}/cap{cap}/{seed}';path=a.output/(key+'.json')
                    job=(str(file),digest,seed,params,float(cap),a.laps)
                    if path.exists():
                        row=json.loads(path.read_text());assert row['policy_sha256']==digest and row['parameters']==params and row['required_laps']==a.laps
                        results[key]=row
                    else:tasks.append((key,path,job))
    tic=time.monotonic()
    with ProcessPoolExecutor(a.workers,mp_context=get_context('spawn'),initializer=initialize,initargs=('original',)) as pool:
        pending={pool.submit(evaluate,job):(key,path) for key,path,job in tasks}
        for f in as_completed(pending):
            key,path=pending[f];r=f.result();path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(r))
            results[key]=r
            print(key,r['outcome'],round(r['progress_laps'],2),'Jgap',round(r.get('jturn_minimum_body_gap_10hz_m') or 0.,3),
                'outside changes',r.get('locality',{}).get('changed_outside_true_target_envelope',0),round(time.monotonic()-tic),flush=True)
    summary={}
    for policy in {k.split('/')[0] for k in results}:
        rows=[r for k,r in results.items() if k.startswith(policy+'/')]
        summary[policy]=dict(conditions=len(rows),completed=sum(r['outcome']=='complete' for r in rows),
            required_laps=a.laps,changed_outside_true_target_envelope=sum(r.get('locality',{}).get('changed_outside_true_target_envelope',0) for r in rows),
            failures=[dict(seed=r['seed'],cap=r['command_speed_cap_mps'],outcome=r['outcome'],laps=r['progress_laps']) for r in rows if r['outcome']!='complete'])
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
