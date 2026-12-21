"""Capture and parity-check Model17 failure continuations; old final becomes training data."""
from concurrent.futures import ProcessPoolExecutor,as_completed
import json
from multiprocessing import get_context
import pickle
import numpy as np
import torch

from train_clearance_rl import ROOT,REPO,MAP,StandalonePolicy,sha
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.response_counterexamples import snapshot,continue_episode,restore_runner
from search_clearance_policy import write


def capture(job):
    name,reference,noise=job;torch.set_num_threads(1)
    run=ROOT/'results/response_counterexamples_model17_20261205';run.mkdir(parents=True,exist_ok=True)
    path=run/(name+'.pkl')
    if path.exists():return json.loads(path.with_suffix('.json').read_text())
    file=next((ROOT/'results/imitation').glob('17_*/sim2real/driving_policy.ts'))
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)
    try:
        cap=reference['command_speed_cap_mps'];end=reference['steps'];warm=max(0,end-80)
        observation,_=env.reset(reference['seed'],reference['parameters'],12,noise=noise)
        runner=StandalonePolicy(file);tail_states=[];tail_commands=[];saved=None
        for i in range(end):
            if i==warm:saved=snapshot(env,runner,observation,i)
            action=np.asarray(runner.predict(observation[-1080:],i*.025),np.float32)
            action[1]=np.clip(action[1],0.,cap);runner.record_command(*action)
            (observation,_),_,done,row=env.step(action)
            if i>=warm:tail_states.append(env.car.state.copy());tail_commands.append(action.copy())
            if done:break
        if not reference.get('local_capture_only'):
            if row['outcome']!=reference['outcome'] or row['steps']!=end or not np.array_equal(row['trace'],reference['trace']):
                raise RuntimeError('Failure replay differs from frozen trial: '+name)
        elif done:raise RuntimeError('Nominal control snapshot ended unexpectedly')
        replay=continue_episode(env,restore_runner(file,saved),saved,len(tail_states),cap)
        if not np.array_equal(replay['states'],tail_states) or not np.array_equal(replay['commands'],tail_commands):
            raise RuntimeError('Continuation parity failed: '+name)
        saved.update(name=name,cap=cap,reference_policy_sha256=sha(file),
            reference_failure_steps=end,reference_progress_laps=reference['progress_laps'],
            exact_failure_trace_reproduced=not reference.get('local_capture_only',False),exact_continuation_parity=True,
            reference_kind='nominal_prefix' if reference.get('local_capture_only') else 'failure')
        with path.open('wb') as stream:pickle.dump(saved,stream,protocol=4)
        result={k:saved[k] for k in ['name','cap','seed','absolute_step','reference_failure_steps','reference_progress_laps','exact_continuation_parity']}
        result.update(snapshot_sha256=sha(path),path=str(path.relative_to(REPO)),noise_sigma_m=noise)
        write(path.with_suffix('.json'),result);print('[Capture]',json.dumps(result),flush=True);return result
    finally:env.close()


if __name__=='__main__':
    directory=ROOT/'results/fast_response_blind_model17_seed164000_20261205/episodes/stress/candidate'
    jobs=[]
    for path in sorted(directory.glob('cap*/*.json')):
        row=json.loads(path.read_text())
        if row['outcome']!='complete':jobs.append((f'{path.parent.name}_{row["seed"]}',row,0.))
    noise=REPO/'reports/model17_lidar_noise12laps_20261205.json'
    if noise.exists():
        for row in json.loads(noise.read_text())['episodes']:
            if row['outcome']!='complete':jobs.append((f'noise_{row["seed"]}',row,.008))
    nominal=directory.parents[1]/'primary/candidate/cap8'
    for seed in [164000,164001,164002]:
        # Prefix-only control states constrain the refinement away from regressions.
        path=ROOT/f'results/fast_response_blind_model17_seed164000_20261205/episodes/primary/candidate/cap8/{seed}.json'
        row=json.loads(path.read_text());row.update(steps=480,local_capture_only=True)
        jobs.append((f'nominal_{seed}',row,0.))
    if len(jobs)<6:raise RuntimeError('Wait for all frozen candidate tests to complete')
    with ProcessPoolExecutor(4,mp_context=get_context('spawn')) as pool:
        rows=list(pool.map(capture,jobs))
    write(ROOT/'results/response_counterexamples_model17_20261205/manifest.json',dict(
        cases=rows,old_trial_seeds_are_now_training_exposed=True,
        new_independent_final_seeds_reserved=list(range(184000,184024)),
        purpose='Local continuation TRAINING only. Final validation always starts fresh and runs12laps.'))
