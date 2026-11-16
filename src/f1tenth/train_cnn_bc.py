"""High-speed CNN BC over contiguous expert segments; episode-separated validation."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import random
import numpy as np
import torch
from algorithm.imitation.highspeed_lidar import HighSpeedLidarPolicy, history_indices


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--epochs', type=int, default=20)
    p.add_argument('--batch-size', type=int, default=256)
    p.add_argument('--speed-input', action='store_true')
    p.add_argument('--fusion', choices=['linear', 'nonlinear'], default='linear')
    p.add_argument('--seed', type=int, default=41)
    p.add_argument('--threads', type=int, default=4)
    p.add_argument('--device', choices=['cuda', 'cpu'], default='cuda',
                   help='Explicit training device; CUDA failure must not silently fall back to CPU')
    p.add_argument('--pilot-samples', type=int, default=0,
                   help='Limit both splits for integration only; not a final training run')
    args = p.parse_args()
    if min(args.epochs, args.batch_size, args.threads) < 1 or args.pilot_samples < 0:
        p.error('Invalid training limits')
    stamp = datetime.now().strftime('%Y%m%d')
    if not args.output.name.startswith(stamp + '_'):
        p.error('Output directory must begin with execution date YYYYMMDD_')
    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)
    if args.device == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable. Check host GPU access; CPU requires --device cpu.')
    device = torch.device(args.device)
    with np.load(args.dataset) as data:
        x, y = data['observations'], data['actions']
        split, episodes = data['is_validation'].astype(bool), data['episode_indices']
    if x.shape[1] not in (1080,1081) or y.shape != (len(x),2):
        raise ValueError('Expected scan or scan+speed and 2 action labels')
    if args.speed_input and x.shape[1] != 1081:
        raise ValueError('Speed feature missing')
    if not np.isfinite(x).all() or not np.isfinite(y).all() or np.abs(y).max() > 1.00001:
        raise ValueError('Invalid demonstrations')
    train, val = np.flatnonzero(~split), np.flatnonzero(split)
    if not len(train) or not len(val) or set(episodes[train]) & set(episodes[val]):
        raise ValueError('Need disjoint, nonempty training/validation episodes')
    history = history_indices(episodes)
    if args.pilot_samples:
        train, val = train[:args.pilot_samples], val[:args.pilot_samples]
    args.output.mkdir(parents=True, exist_ok=False)
    actor = HighSpeedLidarPolicy(speed_input=args.speed_input, fusion=args.fusion).to(device)
    optimizer = torch.optim.AdamW(actor.parameters(), lr=3e-4, weight_decay=1e-5)
    digest = hashlib.sha256()
    with args.dataset.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''): digest.update(block)
    manifest = dict(dataset=str(args.dataset.resolve()), dataset_sha256=digest.hexdigest(),
        device=str(device), device_name=torch.cuda.get_device_name(device) if device.type == 'cuda' else 'CPU',
        speed_input=args.speed_input, fusion=args.fusion, frames=4, max_speed=8.,
        samples_train=len(train), samples_validation=len(val), seed=args.seed,
        epochs=args.epochs, batch_size=args.batch_size, threads=args.threads,
        learning_rate=3e-4, steering_loss_weight=6.,
        pilot=bool(args.pilot_samples), parameters=sum(v.numel() for v in actor.parameters()),
        selection='lowest validation MSE; closed-loop selection still required',
        input='4 chronological scans at 25ms; optional current speed m/s',
        source_files=['train_cnn_bc.py','algorithm/imitation/highspeed_lidar.py',
                      'algorithm/imitation/lidar_policy.py'])
    import shutil
    backup = args.output / (stamp + '_sources')
    for name in manifest['source_files']:
        target = backup/name; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(name,target)
    (args.output/(stamp+'_manifest.json')).write_text(json.dumps(manifest,indent=2))
    def batch(indices):
        scans = x[history[indices],:1080].reshape(len(indices),4320)
        if args.speed_input: scans=np.concatenate([scans,x[indices,-1:]],axis=1)
        return torch.as_tensor(scans,device=device), torch.as_tensor(y[indices],device=device)
    best = float('inf'); records=[]
    for epoch in range(1,args.epochs+1):
        actor.train(); total=0.
        shuffled=np.random.permutation(train)
        for start in range(0,len(shuffled),args.batch_size):
            indices=shuffled[start:start+args.batch_size]
            inputs,labels=batch(indices)
            error=(actor(inputs).loc-labels).square()
            loss=(6.*error[:,0]+error[:,1]).mean()/2.
            optimizer.zero_grad(set_to_none=True); loss.backward()
            torch.nn.utils.clip_grad_norm_(actor.parameters(),1.); optimizer.step()
            total+=float(loss.detach())*len(indices)
        actor.eval(); validation=0.
        with torch.no_grad():
            for start in range(0,len(val),args.batch_size):
                inputs,labels=batch(val[start:start+args.batch_size])
                validation+=float((actor(inputs).loc-labels).square().sum())
        mse=validation/(2*len(val))
        if mse<best:
            best=mse
            torch.save(actor,args.output/(stamp+'_actor.pt'))
        record=dict(epoch=epoch,weighted_train_loss=total/len(train),validation_mse=mse,best_mse=best)
        records.append(record);print(json.dumps(record),flush=True)
        (args.output/(stamp+'_history.json')).write_text(json.dumps(records,indent=2))


if __name__ == '__main__': main()
