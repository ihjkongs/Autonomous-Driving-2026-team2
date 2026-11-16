"""Evaluate high-speed CNN BC with explicit speed contract and persisted trajectories."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
from easydict import EasyDict
from ruamel.yaml import YAML
from utils.expert_config import MAPS
from utils.policy_evaluation import evaluate_policy


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--actor',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--maps',nargs='+',choices=MAPS,default=MAPS)
    p.add_argument('--seeds',nargs='+',type=int,default=[401])
    p.add_argument('--modes',nargs='+',default=['cl_random_static'],choices=['cl_grid_static','cl_random_static'])
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--max-steps',type=int,default=20000)
    p.add_argument('--laps',type=int,default=1)
    p.add_argument('--diagnostic-tail-steps',type=int,default=0,
                   help='Persist last N pre-action states, clean scans and exact policy inputs')
    p.add_argument('--experiment',type=Path)
    p.add_argument('--anomaly',choices=['none','spatial','temporal'],default='none')
    p.add_argument('--anomaly-beams',type=int,default=21)
    p.add_argument('--anomaly-frame',type=int,default=1000)
    p.add_argument('--anomaly-duration',type=int,default=1)
    p.add_argument('--anomaly-value',type=float,default=.1)
    cli=p.parse_args()
    if cli.diagnostic_tail_steps < 0:
        p.error('Diagnostic tail must be nonnegative')
    if min(cli.laps,cli.max_steps,cli.workers,cli.anomaly_duration) < 1 or not 1 <= cli.anomaly_beams <= 1080:
        p.error('Positive limits and anomaly beam count in [1,1080] required')
    import torch
    actor=torch.load(cli.actor,map_location='cpu',weights_only=False)
    from algorithm.imitation.highspeed_lidar import HighSpeedLidarPolicy
    if not isinstance(actor,HighSpeedLidarPolicy):
        p.error('This runner requires HighSpeedLidarPolicy and its fixed internal preprocessing')
    prefix=datetime.now().strftime('%Y%m%d')
    config=EasyDict()
    for name in ('f1tenth','dynamic'):
        config.update(YAML(typ='safe').load(Path('configs/task',name+'.yaml').read_text()))
    if cli.experiment:
        from utils.experiment import apply_experiment
        apply_experiment(config,cli.experiment)
    config.update(diagnostic_tail_steps=cli.diagnostic_tail_steps,
        evaluation_laps=cli.laps,lidar_anomaly=cli.anomaly,
        anomaly_beams=cli.anomaly_beams,anomaly_value=cli.anomaly_value,
        anomaly_frame=cli.anomaly_frame,anomaly_duration=cli.anomaly_duration)
    config.update(lidar_frames=actor.frames,obs_dim=actor.frames*1080,max_speed=actor.max_speed,
        policy_speed_input=actor.speed_input,max_episode_steps=cli.max_steps,
        trajectory_dir=str(cli.output/(prefix+'_trajectories')),artifact_prefix=prefix)
    summary,_=evaluate_policy(config,cli.actor,None,cli.maps,cli.seeds,cli.modes,cli.output,workers=cli.workers)
    manifest=dict(actor=str(cli.actor.resolve()),actor_sha256=hashlib.sha256(cli.actor.read_bytes()).hexdigest(),
        frames=actor.frames,speed_input=actor.speed_input,max_speed=actor.max_speed,
        seeds=cli.seeds,modes=cli.modes,maps=cli.maps,summary=summary,
        configuration=dict(config),
        purpose='Fixed checkpoint evaluation; training tracks, separate start seeds')
    (cli.output/(prefix+'_evaluation.json')).write_text(json.dumps(manifest,indent=2))
    print(json.dumps(summary),flush=True)


if __name__=='__main__':main()
