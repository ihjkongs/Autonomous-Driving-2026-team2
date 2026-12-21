"""Model20: teach the full neural network recovery actions, without a runtime guard."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path
import shutil

import numpy as np
import torch

from train_clearance_rl import ROOT,REPO,sha,load_plants
from train_trajectory_policy import FrameData
from train_robust_trajectory_policy import train
from collect_counterexample_queries import collect
from algorithm.imitation.multiscale_trajectory_policy import MultiscaleTrajectoryPolicy,export_multiscale
from search_counterexample_policy import development
from search_clearance_policy import write

NAME='20_bc_multiscale_counterexample_recovery_1080_270_8mps_4frames'


class SafeGlobalData(FrameData):
    def __init__(self,directories,seed):
        super().__init__(directories,seed);episodes=[];audit=[]
        for ep,row in zip(self.episodes,self.audit):
            with np.load(ROOT/row['path']) as z:clearance=z['clearance']
            ids=np.flatnonzero(ep['valid']&(clearance>.10))
            if len(ids)<20:continue
            ep['indices']=ids;ep['hard']=ids[abs(ep['targets'][ids,0])>.18]
            episodes.append(ep);audit.append(dict(row,retained_safe_frames=len(ids),minimum_training_clearance_m=.10))
        self.episodes=episodes;self.audit=audit
        if not episodes:raise ValueError('No safe global rehearsal data')


class MixedData:
    def __init__(self,global_data,recovery):
        self.global_data=global_data;self.recovery=recovery;self.shuffle=np.random.RandomState(20005);self.rng=self
    def get_state(self):
        return dict(global_rng=self.global_data.rng.get_state(),recovery_rng=self.recovery.rng.get_state(),shuffle=self.shuffle.get_state())
    def set_state(self,state):
        self.global_data.rng.set_state(state['global_rng']);self.recovery.rng.set_state(state['recovery_rng']);self.shuffle.set_state(state['shuffle'])
    def batch(self,count=128):
        a=self.global_data.batch(count//2);b=self.recovery.batch(count-count//2);ids=self.shuffle.permutation(count)
        return [np.concatenate([x,y])[ids] for x,y in zip(a,b)]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--updates',type=int,default=3000);cli=parser.parse_args()
    torch.set_num_threads(1);torch.manual_seed(20005)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    source_dir=next((ROOT/'results/imitation').glob('17_*'));source=source_dir/'sim2real/driving_policy.ts'
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    snapshot_manifest=ROOT/'results/response_counterexamples_model17_20261205/manifest.json'
    cases=json.loads(snapshot_manifest.read_text())['cases']
    teacher=dict(json.loads((source_dir/'protocol.json').read_text())['teacher'],planning_extra_margin=.03)
    files=['finetune_counterexample_network.py','collect_counterexample_queries.py','utils/robust_predictive_teacher.py',
        'algorithm/imitation/multiscale_trajectory_policy.py']
    protocol=dict(model_number=20,started_at=datetime.now().astimezone().isoformat(),source_model17_sha256=sha(source),
        method='Full-CNN counterexample DAgger recovery fine-tuning with safe global rehearsal',
        snapshot_manifest_sha256=sha(snapshot_manifest),old_model17_final_is_now_training_exposed=True,
        planning_teacher_extra_margin_m=.03,physical_map_or_response_changed=False,
        external_runtime_guard=False,all_cnn_parameters_trainable=True,updates=cli.updates,
        development_seeds=list(range(181000,181006)),development_laps=10,
        final_seeds_reserved=list(range(194000,194024)),noise_final_seeds_reserved=list(range(202000,202024)),
        source_sha256={f:sha(ROOT/f) for f in files},physical_vehicle_validated=False)
    manifest=run/'protocol.json'
    if manifest.exists():
        old=json.loads(manifest.read_text())
        for key in ['source_sha256','source_model17_sha256','snapshot_manifest_sha256','updates']:
            if old[key]!=protocol[key]:raise ValueError('Changed fine-tuning protocol')
    else:
        write(manifest,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    jobs=[]
    for index,row in enumerate(cases):
        for repeat,noise in enumerate([0.,.003,.006,.008,.01,.012]):
            jobs.append(dict(destination=str(run/f'data/recovery/episode{index}_{repeat}'),snapshot=str(REPO/row['path']),
                seed=20005000+index*31+repeat,input_noise=noise,policy=str(source),teacher=teacher))
    rows=[]
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn')) as pool:
        futures=[pool.submit(collect,j) for j in jobs]
        for future in as_completed(futures):
            row=future.result();rows.append(row);print('[Recovery]',len(rows),'/',len(jobs),row['outcome'],row['valid_expert_queries'],flush=True)
    write(run/'recovery_queries.json',rows)
    old=SafeGlobalData(sorted((source_dir/'data').glob('stage[0-9]')),20005)
    new=FrameData([run/'data/recovery'],20006);data=MixedData(old,new)
    write(run/'data/audit.json',dict(global_safe=old.audit,recovery=new.audit,mix_probability=.5))
    actor=MultiscaleTrajectoryPolicy();actor.load_state_dict(torch.jit.load(str(source)).state_dict())
    train(actor,data,run,1,cli.updates,device)
    target=run/'sim2real/driving_policy.ts'
    if not target.exists():
        metadata=export_multiscale(actor,target)
        metadata.update(model_number=20,counterexample_recovery_learned_in_cnn=True,external_clearance_guard=False,
            teacher_planning_extra_margin_m=.03,runtime_extra_margin_parameter=False)
        module=torch.jit.load(str(target));torch.jit.save(module,str(target),_extra_files={'metadata.json':json.dumps(metadata)})
    results=development(target,run/'development/selection.json',load_plants()[0],cli.workers)
    write(run/'selection.json',dict(model_number=20,development=results,policy_sha256=sha(target),
        final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat()))
    print('[Selected]',json.dumps(results),flush=True)


if __name__=='__main__':main()
