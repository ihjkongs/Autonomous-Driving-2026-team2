"""Resumable paired experiments for the December 7 Model24 exit problem.

Does not alter calibration, the baseline policy, or the shared simulator.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src/f1tenth'))
from evaluate_clearance_speed_caps import initialize_worker, evaluate_episode, aggregate
from train_clearance_rl import load_plants
from utils.response_learning import randomized_parameters

BASE = ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'
NEW = ROOT/'reports/model24_exit_response_20261207.json'


def initialize(mode,mask_file=None):
    import warnings
    warnings.filterwarnings('ignore', category=UserWarning)
    initialize_worker()
    if mode=='sensor':
        import evaluate_clearance_speed_caps as evaluation
        from model24_exit_sensor import ObservationStressEnvironment
        from utils.body_clearance import RasterBodyClearance
        from train_clearance_rl import MAP
        evaluation.ENV.close()
        masks=Path(mask_file) if mask_file else ROOT/'reports/fixtures/model24_clipped_returns_cap6_20261207.npz'
        evaluation.ENV=ObservationStressEnvironment(RasterBodyClearance(MAP),masks)


def metrics(row):
    import numpy as np
    a = np.asarray(row['trace'])
    # Fixed map region for evaluation only; never supplied to the policy.
    region = (a[:, 1] > 10) & (a[:, 1] < 16) & (a[:, 2] > 0) & (np.cos(a[:, 3]) < -.7)
    segments = np.split(np.flatnonzero(region), np.flatnonzero(np.diff(np.flatnonzero(region)) > 1)+1)
    entries = []
    for ii in segments:
        if len(ii) < 5: continue
        b = a[ii]
        s = b[:, 5]
        sig = np.sign(s[abs(s) > .04])
        entries.append(dict(start_s=float(b[0, 0]), end_s=float(b[-1, 0]),
            steering_reversals=int(np.count_nonzero(np.diff(sig))),
            mean_speed_mps=float(b[:, 4].mean()), max_speed_mps=float(b[:, 4].max()),
            steering_tv_rad=float(abs(np.diff(s)).sum()),
            minimum_body_clearance_m=float(b[:, 7].min())))
    row['straight_entries'] = entries
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--policies', nargs='+', default=[str(BASE/'driving_policy_decel6_straight35.ts')])
    p.add_argument('--seeds', type=int, default=2)
    p.add_argument('--seed-start', type=int, default=407100)
    p.add_argument('--laps', type=int, default=2)
    p.add_argument('--caps', nargs='+', type=int, default=[6,8])
    p.add_argument('--worlds', nargs='+', default=['old', 'current'])
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--observations', choices=['original','sensor'], default='original')
    p.add_argument('--sensor-mask',type=Path)
    p.add_argument('--moving-exits',action='store_true')
    p.add_argument('--fork-exits',action='store_true')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    old = load_plants()[0]
    current = json.loads(NEW.read_text())['parameters']
    specs=[]; results={}
    for policy in args.policies:
        file=Path(policy).resolve(); digest=hashlib.sha256(file.read_bytes()).hexdigest()
        for world in args.worlds:
            for cap in args.caps:
                for i in range(args.seeds):
                    seed=args.seed_start+i
                    base = current if world.startswith('current') else old[0 if world=='old' else i%3]
                    params = randomized_parameters(base,seed,1.25).tolist() if 'stress' in world else list(base)
                    key=f'{file.stem}/{world}/cap{cap}/{seed}'
                    path=args.output/(key+'.json')
                    job=(str(file),digest,seed,params,float(cap),args.laps)
                    if args.moving_exits:
                        # Paired recovery hypotheses, including residual turn in
                        # both directions. No map/pose is sent to the policy.
                        state=[15.7,.55+(i%2)*.02,np.pi+[-.16,.16,-.08,.08][i%4],
                               2.8+(i%2)*.5,[.15,-.15,.25,-.25][i%4]]
                        job=job+(state,)
                    if path.exists():
                        row=json.loads(path.read_text())
                        assert row['policy_sha256']==digest and row['parameters']==params and row['required_laps']==args.laps
                        results[key]=row
                    else: specs.append((key,path,job))
    start=time.monotonic()
    with ProcessPoolExecutor(args.workers,mp_context=get_context('spawn'),initializer=initialize,initargs=(args.observations,str(args.sensor_mask) if args.sensor_mask else None)) as pool:
        if args.fork_exits:
            from model24_exit_fork import evaluate as evaluate_job
        elif args.moving_exits:
            from model24_exit_snapshots import evaluate as evaluate_job
        else:evaluate_job=evaluate_episode
        fs={pool.submit(evaluate_job,job):(key,path) for key,path,job in specs}
        for f in as_completed(fs):
            key,path=fs[f];row=metrics(f.result());results[key]=row
            path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(row))
            print(key,row['outcome'],round(row['progress_laps'],2),round(row['elapsed_s']/max(row['progress_laps'],.01),2),'s/lap',round(time.monotonic()-start),'wall s',flush=True)
    groups={}
    for key,row in results.items():groups.setdefault(key.rsplit('/',1)[0],[]).append(row)
    report={key:dict(aggregate(rows),required_continuous_laps=args.laps,observations=args.observations) for key,rows in groups.items()}
    (args.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__': main()
