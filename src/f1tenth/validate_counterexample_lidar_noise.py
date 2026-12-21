"""Additional frozen-policy12lap robustness test with explicit LiDAR noise."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
import torch

from train_clearance_rl import ROOT,REPO,MAP,load_plants,sha,summary
from utils.response_learning import randomized_parameters
from utils.clearance_rl import ClearanceEnvironment
from utils.body_clearance import RasterBodyClearance
from evaluate_clearance_speed_caps import evaluate_episode
from search_clearance_policy import write


class NoisyEnvironment(ClearanceEnvironment):
    def reset(self,seed,parameters,laps=2,jitter=True,noise=0.):
        return super().reset(seed,parameters,laps,jitter,noise=.008)


def initialize():
    import evaluate_clearance_speed_caps as module
    torch.set_num_threads(1)
    module.ENV=NoisyEnvironment(RasterBodyClearance(MAP),max_steps=24000)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--model',type=int,default=17)
    parser.add_argument('--workers',type=int,default=4);parser.add_argument('--seed-start',type=int,required=True);cli=parser.parse_args()
    if cli.seed_start in [164000,172000]:raise ValueError('Training-exposed seeds cannot be a fresh test')
    policy=next((ROOT/'results/imitation').glob(f'{cli.model}_*/sim2real/driving_policy.ts'));digest=sha(policy)
    run=ROOT/f'results/model{cli.model}_lidar_noise12laps_20261205';run.mkdir(parents=True,exist_ok=True)
    families,names=load_plants();seeds=list(range(cli.seed_start,cli.seed_start+24))
    parameters=[randomized_parameters(families[i%3],s,1.25).tolist() for i,s in enumerate(seeds)]
    protocol=dict(model_number=cli.model,started_at=datetime.now().astimezone().isoformat(),policy_sha256=digest,
        source_sha256=sha(ROOT/'validate_counterexample_lidar_noise.py'),independent_test=True,used_for_selection=False,
        seeds=seeds,parameters=parameters,required_continuous_laps=12,command_speed_cap_mps=8.,
        additive_lidar_gaussian_sigma_m=.008,input_clipped_range_m=[0.,30.],
        response_variation_strength=1.25,known_response_families=names,
        physical_vehicle_validated=False)
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        if old['policy_sha256']!=digest or old['source_sha256']!=protocol['source_sha256'] or old['seeds']!=seeds:raise ValueError('Changed test')
        protocol=old
    else:write(path,protocol)
    rows={};pending=[]
    for seed,p in zip(seeds,parameters):
        path=run/f'episodes/{seed}.json'
        if path.exists():rows[seed]=json.loads(path.read_text())
        else:pending.append((seed,path,(str(policy),digest,seed,p,8.,12)))
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize) as pool:
        futures={pool.submit(evaluate_episode,item[-1]):item for item in pending}
        for future in as_completed(futures):
            seed,path,job=futures[future];row=future.result();write(path,row);rows[seed]=row
            print('[Noise]',len(rows),'/24',seed,row['outcome'],round(row['progress_laps'],3),flush=True)
    episodes=[rows[s] for s in seeds];score=summary(episodes)
    if sha(policy)!=digest:raise RuntimeError('Policy changed during noise validation')
    report=dict(protocol=protocol,summary=score,all_12lap_trials_passed=score['completed']==24,
        episodes=episodes,finished_at=datetime.now().astimezone().isoformat(),physical_vehicle_validated=False)
    output=REPO/f'reports/model{cli.model}_lidar_noise12laps_20261205.json';write(output,report)
    print('[Done]',output,json.dumps(score),flush=True)
