"""Model12: PPO learns observation-dependent steering/speed clearance correction.

Actor: LiDAR history + internal previous command only. Critic/rewards may see
simulator pose and wall distance during training, never during deployment.
All failed rollouts contribute to RL; no failed action is called expert data.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import random
import shutil
import sys
import time

import numpy as np
import torch
from torch import nn
from torch.distributions import Normal

from algorithm.imitation.clearance_policy import ClearancePolicy,export_clearance_policy
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.expert_config import ROOT
from utils.response_learning import randomized_parameters,ResponseTeacher

REPO=ROOT.parents[1]
sys.path.insert(0,str(ROOT.parent/'f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy

NAME='12_rl_ppo_qualifying_clearance_8mps_avgpool4_270pts_4frames'
MAP=ROOT/'installation/maps/Qualifying_20261201/Qualifying_20261201_map.yaml'


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2)+'\n')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def load_plants():
    # Three previously inspected hypotheses are explicitly training families.
    names=['reports/data/model9_independent_raw8_erpm_response_20261204/plant.json',
           'reports/model9_response_identification_20261204.json',
           'reports/data/model9_independent_raw8_response_20261204/plant.json']
    return [json.loads((REPO/n).read_text())['parameters'] for n in names],names


def evaluate_job(job):
    torch.set_num_threads(1)
    file,seed,p,laps,teacher_options=job
    geometry=RasterBodyClearance(MAP);env=ClearanceEnvironment(geometry)
    try:
        obs,previous=env.reset(seed,p,laps)
        runner=StandalonePolicy(file) if file else None
        teacher=ResponseTeacher(env.native.track,p,env.args,teacher_options) if not file else None
        for i in range(12000):
            if runner:
                action=runner.predict(obs[-1080:],i*.025)
            else:action=teacher.command(env.raw,env.car.state)
            (obs,previous),reward,done,row=env.step(action)
            if teacher:teacher.steer,teacher.speed=map(float,action)
            if done:
                row['policy']=str(file);row['expert']=not bool(file)
                return row
        raise RuntimeError('Environment must terminate within12000steps')
    finally:env.close()


def summary(rows):
    good=[r for r in rows if r['outcome']=='complete']
    return dict(episodes=len(rows),completed=len(good),collisions=sum(r['outcome']=='collision' for r in rows),
        mean_lap_s=float(np.mean([r['elapsed_s']/r['required_laps'] for r in good])) if good else None,
        mean_progress_laps=float(np.mean([r['progress_laps'] for r in rows])),
        minimum_body_clearance_40hz_m=min(r['minimum_body_clearance_40hz_m'] for r in rows),
        max_speed_mps=max(r['max_speed_mps'] for r in rows),
        mean_speed_mps=float(np.mean([r['mean_speed_mps'] for r in good])) if good else None)


def evaluate(file,seeds,parameters,laps,workers,output,teacher=None):
    jobs=[(str(file) if file else None,s,p,laps,teacher) for s,p in zip(seeds,parameters)]
    with ProcessPoolExecutor(workers,mp_context=get_context('spawn')) as pool:
        rows=list(pool.map(evaluate_job,jobs))
    result=summary(rows);write(output,dict(summary=result,episodes=rows))
    print('[Evaluation]',output.name,json.dumps(result),flush=True)
    return result,rows


def checkpoint_key(result):
    # Collision freedom first. Lap-time optimization cannot hide failures.
    return (result['completed'],-(result['mean_lap_s'] or 1e6),result['mean_progress_laps'])


def gae(rewards,dones,values,last,gamma=.995,lam=.95):
    advantage=np.zeros_like(rewards);carry=np.zeros_like(last)
    for t in reversed(range(len(rewards))):
        next_value=last if t==len(rewards)-1 else values[t+1]
        active=1.-dones[t]
        delta=rewards[t]+gamma*next_value*active-values[t]
        carry=delta+gamma*lam*active*carry;advantage[t]=carry
    return advantage,advantage+values


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'results/imitation'/NAME)
    parser.add_argument('--updates',type=int,default=200)
    parser.add_argument('--environments',type=int,default=8)
    parser.add_argument('--horizon',type=int,default=256)
    parser.add_argument('--evaluate-every',type=int,default=20)
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--probe-only',action='store_true')
    cli=parser.parse_args();run=cli.output.resolve();run.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1);torch.manual_seed(12004);np.random.seed(12004);random.seed(12004)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    families,names=load_plants()
    actor=ClearancePolicy()
    original=next((ROOT/'results/imitation').glob('8_*/sim2real/driving_policy.ts'))
    actor.initialize(torch.jit.load(str(original),map_location='cpu'))
    files=['train_clearance_rl.py','algorithm/imitation/clearance_policy.py','utils/clearance_rl.py',
        'utils/body_clearance.py','utils/response_learning.py','utils/env.py']
    originals={str(p.relative_to(REPO)):sha(p) for n in [8,9,10,11]
        for p in (ROOT/'results/imitation').glob(str(n)+'_*/sim2real/driving_policy.ts')}
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),algorithm='clipped PPO, Gaussian latent residual action',
        model_number=12,teacher_used_for_training=False,initial_policy=str(original.relative_to(REPO)),
        frozen_pretrained_encoder=True,learned_correction_inputs='4LiDAR frames + previously selected command only',
        critic_privileged=True,privileged_actor_inputs=False,learned_clearance_rule=True,
        online_weight_updates_on_vehicle=False,physical_vehicle_validated=False,
        source_sha256={f:sha(ROOT/f) for f in files},original_sha256=originals,
        training_families=names,training_family_parameters=families,
        selection_rule='Most complete3lap trials, then lowest completed-trial lap time, then partial progress.',
        command_rates=dict(steering_radps=3.5,acceleration_mps2=3.,deceleration_mps2=4.),
        reward=dict(progress_per_m=2.,time_per_s=-.3,clearance_soft_target_m=.15,
            clearance_quadratic_per_s=-3.,collision=-40.,complete=20.,steering_change_per_0p1_rad_squared=-.02),
        ppo=dict(gamma=.995,gae_lambda=.95,clip=.15,epochs=6,minibatch=256,actor_lr=.0001,critic_lr=.0003,
            target_kl=.02,initial_latent_std=[float(np.exp(-2.5)),float(np.exp(-2.))]),
        selection_seeds=list(range(63000,63012)),final_seeds=list(range(64000,64024)),
        training_seed_schedule='610000+reset_count, never selection/final seeds',cli=vars(cli).copy())
    protocol['cli']={k:str(v) if isinstance(v,Path) else v for k,v in protocol['cli'].items()}
    for f in files:
        dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    for i,n in enumerate(names):shutil.copy2(REPO/n,run/'backup'/f'response_family{i}.json')
    write(run/'protocol.json',protocol)
    target=run/'sim2real/driving_policy.ts';export_clearance_policy(actor,target)
    shutil.copy2(target,run/'initial_policy.ts')
    dev=protocol['selection_seeds'];dev_p=[randomized_parameters(families[i%3],s,.6) for i,s in enumerate(dev)]
    best,baseline=evaluate(target,dev,dev_p,3,cli.workers,run/'development/step0.json')
    best_key=checkpoint_key(best);selected=0
    torch.save(actor.state_dict(),run/'best_weights.pt')
    if cli.probe_only:return
    actor.to(device).train()
    critic=nn.Sequential(nn.Linear(219,256),nn.Tanh(),nn.Linear(256,128),nn.Tanh(),nn.Linear(128,1)).to(device)
    logstd=nn.Parameter(torch.tensor([-2.5,-2.],device=device))
    optimizer=torch.optim.Adam([dict(params=list(actor.correction.parameters())+[logstd],lr=1e-4),
                                dict(params=critic.parameters(),lr=3e-4)],eps=1e-5)
    geometry=RasterBodyClearance(MAP)
    environments=[ClearanceEnvironment(geometry) for _ in range(cli.environments)]
    observations=[];previous=[];reset_count=0
    def reset_one(env):
        nonlocal reset_count
        seed=610000+reset_count;family=reset_count%3;reset_count+=1
        return env.reset(seed,randomized_parameters(families[family],seed,.6),2,noise=.008)
    for env in environments:
        obs,pv=reset_one(env);observations.append(obs);previous.append(pv)
    n=cli.environments;horizon=cli.horizon;episodes=[];history=[dict(update=0,development=best)]
    start=time.monotonic()
    try:
        with (run/'training.jsonl').open('w') as log:
            for update in range(1,cli.updates+1):
                features=[];privileged=[];latents=[];old_logps=[];rewards=[];dones=[];values=[]
                for tick in range(horizon):
                    xt=torch.as_tensor(np.array(observations),device=device)
                    pv=torch.as_tensor(np.array(previous),device=device)
                    with torch.no_grad():
                        feature,base=actor.encode(xt,pv)
                        extra=torch.as_tensor(np.array([e.privileged() for e in environments]),device=device)
                        distribution=Normal(actor.correction(feature),logstd.clamp(-4.,-1.).exp())
                        latent=distribution.sample();lp=distribution.log_prob(latent).sum(-1)
                        value=critic(torch.cat([feature,extra],1)).squeeze(-1)
                        actions=actor.apply_action(base,latent,pv,torch.full((n,1),.025,device=device))
                    features.append(feature.cpu().numpy());privileged.append(extra.cpu().numpy())
                    latents.append(latent.cpu().numpy());old_logps.append(lp.cpu().numpy());values.append(value.cpu().numpy())
                    rr=[];dd=[]
                    for i,(env,action) in enumerate(zip(environments,actions.cpu().numpy())):
                        (obs,pv),reward,done,row=env.step(action);rr.append(reward);dd.append(float(done))
                        if done:
                            episodes.append({k:v for k,v in row.items() if k!='trace'})
                            obs,pv=reset_one(env)
                        observations[i]=obs;previous[i]=pv
                    rewards.append(rr);dones.append(dd)
                with torch.no_grad():
                    f,_=actor.encode(torch.as_tensor(np.array(observations),device=device),torch.as_tensor(np.array(previous),device=device))
                    extra=torch.as_tensor(np.array([e.privileged() for e in environments]),device=device)
                    last=critic(torch.cat([f,extra],1)).squeeze(-1).cpu().numpy()
                advantages,returns=gae(np.array(rewards,np.float32),np.array(dones,np.float32),np.array(values),last)
                tensor=lambda a:torch.as_tensor(np.asarray(a).reshape(-1,*np.asarray(a).shape[2:]),device=device)
                ff,pp,aa,lp,adv,ret=map(tensor,[features,privileged,latents,old_logps,advantages,returns])
                adv=(adv-adv.mean())/(adv.std()+1e-8)
                losses=[];kls=[]
                for epoch in range(6):
                    indices=torch.randperm(len(ff),device=device)
                    for ids in indices.split(256):
                        mean=actor.correction(ff[ids]);dist=Normal(mean,logstd.clamp(-4.,-1.).exp())
                        new_lp=dist.log_prob(aa[ids]).sum(-1);ratio=(new_lp-lp[ids]).exp()
                        policy_loss=-torch.minimum(ratio*adv[ids],ratio.clamp(.85,1.15)*adv[ids]).mean()
                        prediction=critic(torch.cat([ff[ids],pp[ids]],1)).squeeze(-1)
                        value_loss=.5*(prediction-ret[ids]).square().mean()
                        loss=policy_loss+.5*value_loss+.001*torch.tanh(mean).square().mean()
                        optimizer.zero_grad(set_to_none=True);loss.backward()
                        nn.utils.clip_grad_norm_(list(actor.correction.parameters())+[logstd],.5)
                        nn.utils.clip_grad_norm_(critic.parameters(),.5)
                        optimizer.step()
                        with torch.no_grad():kl=((ratio-1.)-(new_lp-lp[ids])).mean().item()
                        losses.append(float(policy_loss.detach()));kls.append(kl)
                    if np.mean(kls[-max(1,len(ff)//256):])>.02:break
                recent=episodes[-40:]
                record=dict(update=update,environment_steps=update*n*horizon,elapsed_s=time.monotonic()-start,
                    episodes=len(episodes),recent_complete=sum(e['outcome']=='complete' for e in recent),
                    recent_total=len(recent),mean_rollout_reward=float(np.mean(rewards)),
                    policy_loss=float(np.mean(losses)),approx_kl=float(np.mean(kls)),
                    latent_std=logstd.detach().clamp(-4.,-1.).exp().cpu().tolist())
                log.write(json.dumps(record)+'\n');log.flush()
                if update%5==0:print('[PPO]',json.dumps(record),flush=True)
                if update%cli.evaluate_every==0 or update==cli.updates:
                    stage=run/f'checkpoints/step{update}';stage.mkdir(parents=True)
                    torch.save(actor.state_dict(),stage/'weights.pt')
                    export_clearance_policy(actor,stage/'driving_policy.ts');actor.to(device).train()
                    score,_=evaluate(stage/'driving_policy.ts',dev,dev_p,3,cli.workers,run/f'development/step{update}.json')
                    if checkpoint_key(score)>best_key:
                        best_key=checkpoint_key(score);best=score;selected=update
                        shutil.copy2(stage/'driving_policy.ts',target);shutil.copy2(stage/'weights.pt',run/'best_weights.pt')
                    history.append(dict(update=update,development=score,selected_update=selected))
                    write(run/'development_history.json',history);write(run/'training_episodes.json',episodes)
    finally:
        for env in environments:env.close()
    write(run/'training_episodes.json',episodes)
    selection=dict(selected_update=selected,policy_sha256=sha(target),frozen_at=datetime.now().astimezone().isoformat(),
        final_scores_used_for_selection=False)
    write(run/'frozen_selection.json',selection)
    final=protocol['final_seeds'];teacher=json.loads((ROOT/'results/response_speed_routes_20261204/frozen_teacher.json').read_text())['teacher']
    results={};all_rows={}
    for world,parameters in [('primary_erpm',[families[0]]*len(final)),
        ('response_family_stress',[randomized_parameters(families[i%3],s,1.25) for i,s in enumerate(final)])]:
        for name,file in [('initial',run/'initial_policy.ts'),('model12',target),('expert',None)]:
            key=f'{world}/{name}'
            score,rows=evaluate(file,final,parameters,5,cli.workers,run/f'evaluation/{key}.json',teacher)
            results[key]=score;all_rows[key]=rows
        reference=all_rows[f'{world}/initial']
        for case in ['model12','expert']:
            for a,b in zip(reference,all_rows[f'{world}/{case}']):
                if a['seed']!=b['seed'] or a['initial_pose']!=b['initial_pose'] or a['parameters']!=b['parameters']:
                    raise RuntimeError('Mismatched final comparison')
    for name,value in originals.items():
        if sha(REPO/name)!=value:raise RuntimeError('Changed original policy')
    for name,value in protocol['source_sha256'].items():
        if sha(ROOT/name)!=value:raise RuntimeError('Changed training source during execution')
    result=dict(name=NAME,model_number=12,artifact=str(target.relative_to(REPO)),sha256=sha(target),
        protocol=protocol,selection=selection,development_history=history,results=results,
        final_evaluation_uses_training_response_families=True,physical_vehicle_validated=False,
        deployment_ready=False,simulation_passed=all(v['completed']==v['episodes'] for k,v in results.items() if k.endswith('/model12')),
        finished_at=datetime.now().astimezone().isoformat(),
        limitations=['Known response families, fresh starts and wider perturbations, not independent real-world validation.',
            'Fitted kinematic response has no identified tyre saturation, current faults, battery or thermal effects.',
            '40Hz sampled full rectangular body vs5cm raster is not a continuous physical clearance guarantee.',
            'Actor sees only four LiDAR frames and previous command; map and state are critic/reward signals only.',
            'A neural clearance preference is not a formal collision-prevention guarantee.'])
    write(run/'sim2real/deployment.json',result);write(REPO/'reports/model12_clearance_rl_20261204.json',result)
    print('[FINAL]',json.dumps(results),flush=True)


if __name__=='__main__':main()
