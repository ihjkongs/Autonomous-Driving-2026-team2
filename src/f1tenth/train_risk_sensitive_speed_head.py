"""Risk-sensitive neural speed-head fitting with verified conservative expert laps.

The entire steering network remains BITWISE fixed. Only129 speed-output weights
are optimized. Asymmetric squared loss penalizes overestimating expert speed.
This is expectile-style supervised fitting, not EPOpt/CVaR policy-gradient RL.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
import shutil
import time
import numpy as np
import torch
from train_clearance_rl import ROOT,sha,load_plants,summary
from utils.response_learning import randomized_parameters
from utils.adversarial_trajectory_collection import collect_episode
from train_trajectory_policy import FrameData,save_torch
from finetune_counterexample_network import MixedData
from algorithm.imitation.multiscale_trajectory_policy import MultiscaleTrajectoryPolicy,export_multiscale
from search_counterexample_policy import development
from search_clearance_policy import write,atomic_copy

NAME='23_bc_risk_sensitive_speed_multiscale_1080_270_8mps_4frames'


def fit(actor,data,updates,weight,device,destination):
    checkpoint=destination/'checkpoint.pt';destination.mkdir(parents=True,exist_ok=True)
    if checkpoint.exists():
        saved=torch.load(checkpoint,map_location='cpu');actor.load_state_dict(saved['actor'])
        if saved['step']==updates:return
    actor.to(device).train()
    for p in actor.parameters():p.requires_grad_(False)
    head=actor.action[-1];head.weight.requires_grad_(True);head.bias.requires_grad_(True)
    steering_weight=head.weight[0].detach().clone();steering_bias=head.bias[0].detach().clone()
    optimizer=torch.optim.Adam([head.weight,head.bias],lr=5e-4)
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,updates,eta_min=2e-5)
    start=time.monotonic()
    for step in range(1,updates+1):
        x,y,_=[torch.from_numpy(a).to(device) for a in data.batch(256)]
        x=(x+.006*torch.randn_like(x)).clamp(0.,30.);pred,_=actor.targets(x);error=pred[:,1]-y[:,1]
        loss=(error.square()*torch.where(error>0,weight,1.)).mean()
        optimizer.zero_grad(set_to_none=True);loss.backward();head.weight.grad[0].zero_();head.bias.grad[0].zero_();optimizer.step();scheduler.step()
        if step%250==0 or step==updates:print('[Fit]',weight,step,float(loss.detach()),round(time.monotonic()-start,2),flush=True)
    if not torch.equal(head.weight[0],steering_weight) or not torch.equal(head.bias[0],steering_bias):raise RuntimeError('Steering weights changed')
    actor.cpu().eval();save_torch(checkpoint,dict(actor=actor.state_dict(),step=updates,overestimate_weight=weight))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8);parser.add_argument('--updates',type=int,default=1500);cli=parser.parse_args()
    torch.set_num_threads(1);torch.manual_seed(23005);device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    source_dir=next((ROOT/'results/imitation').glob('21_*'));source=source_dir/'sim2real/driving_policy.ts'
    if not (source_dir/'selection.json').exists():raise ValueError('Freeze Model21 before speed-head fitting')
    base=next((ROOT/'results/imitation').glob('17_*'));local=next((ROOT/'results/imitation').glob('20_*'))
    teacher=dict(json.loads((base/'protocol.json').read_text())['teacher'],planning_extra_margin=.03)
    families,_=load_plants();run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    files=['train_risk_sensitive_speed_head.py','utils/adversarial_trajectory_collection.py','algorithm/imitation/multiscale_trajectory_policy.py']
    weights=[2.,4.,8.];protocol=dict(model_number=23,started_at=datetime.now().astimezone().isoformat(),source_policy_sha256=sha(source),
        method='Asymmetric squared neural speed loss; steering network and encoder frozen exactly',
        overestimate_weights=weights,updates=cli.updates,trainable_neural_parameters=129,
        fresh_final_seeds_reserved=list(range(234000,234024)),fresh_noise_seeds_reserved=list(range(242000,242024)),
        teacher=teacher,physical_simulator_changed=False,external_runtime_guard=False,physical_vehicle_validated=False,
        source_sha256={f:sha(ROOT/f) for f in files})
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        for k in ['source_policy_sha256','source_sha256','updates','overestimate_weights']:
            if old[k]!=protocol[k]:raise ValueError('Changed fitting protocol')
    else:
        write(path,protocol)
        for f in files:
            d=run/'backup'/f;d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,d)
    jobs=[]
    for world in ['primary','stress']:
        for i,seed in enumerate(range(181000,181006)):
            p=families[0] if world=='primary' else randomized_parameters(families[i%3],seed,1.25).tolist()
            for noise in [0.,.008]:
                jobs.append(dict(seed=seed,parameters=list(p),noise_sigma_m=noise,teacher=teacher,laps=1,
                    policy=None,beta=0.,supervise_danger=False,perturb=False,
                    destination=str(run/f'data/verified_expert/episode{world}_{seed}_noise{noise:g}')))
    rows=[]
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn')) as pool:
        fs=[pool.submit(collect_episode,j) for j in jobs]
        for f in as_completed(fs):
            row=f.result();rows.append(row);print('[Expert]',len(rows),'/24',row['outcome'],flush=True)
    write(run/'expert_collection.json',dict(summary=summary(rows),episodes=rows))
    if sum(r['outcome']=='complete' for r in rows)<18:raise RuntimeError('Not enough verified conservative laps')
    original=torch.jit.load(str(source));frozen=original.state_dict();history=[];best=(-1,-1,-1e6);selected=None
    for weight in weights:
        actor=MultiscaleTrajectoryPolicy();actor.load_state_dict(frozen)
        rehearsal=FrameData(sorted((source_dir/'data').glob('stage[0-9]'))+[local/'data/recovery'],23005)
        expert=FrameData([run/'data/verified_expert'],23006);data=MixedData(rehearsal,expert)
        directory=run/f'candidates/overestimate{weight:g}'
        fit(actor,data,cli.updates,weight,device,directory)
        for key,value in actor.state_dict().items():
            if key not in ['action.2.weight','action.2.bias'] and not torch.equal(value,frozen[key]):raise RuntimeError('Frozen steering/encoder changed: '+key)
        file=directory/'driving_policy.ts'
        if not file.exists():
            metadata=export_multiscale(actor,file);metadata.update(model_number=23,neural_speed_weights_trained=129,steering_bitwise_frozen=True,asymmetric_speed_overestimate_weight=weight)
            module=torch.jit.load(str(file));torch.jit.save(module,str(file),_extra_files={'metadata.json':json.dumps(metadata)})
        result=development(file,run/f'development/overestimate{weight:g}.json',families,cli.workers)
        a,b=result['primary'],result['stress'];key=(min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
        history.append(dict(stage=weight,results=result));write(run/'history.json',history)
        if key>best:best=key;selected=weight;atomic_copy(file,run/'sim2real/driving_policy.ts')
        print('[Development]',weight,json.dumps(result),flush=True)
        if key[0]==6 and -key[2]<=15.5:break
    write(run/'selection.json',dict(model_number=23,selected_overestimate_weight=selected,history=history,development_key=best,
        policy_sha256=sha(run/'sim2real/driving_policy.ts'),final_validation_complete=False,deployment_ready=False,
        physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat()))
    print('[Selected]',selected,flush=True)


if __name__=='__main__':main()
