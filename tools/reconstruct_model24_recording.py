"""Inspect frozen CNN targets on recorded accepted scans; no altered rollout."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis', type=Path, required=True)
    args = parser.parse_args()
    out = args.analysis
    with np.load(out/'extracted.npz') as f:
        z = {k:f[k] for k in ('stamp', '_agent_prediction', '_agent_prediction_headers',
                              '_drive', '_drive_headers')}
    with np.load(out/'observations.npz') as f:
        obs = f['obs']
    lookup = {int(h):i for i,h in enumerate(z['stamp'])}
    ids = np.array([lookup[int(h)] for h in z['_agent_prediction_headers']])
    pr = z['_agent_prediction']; headers = z['_agent_prediction_headers']
    histories = []
    reset = 0
    for k in range(len(pr)):
        if k and pr[k, 0]-pr[k-1, 0]>.2:
            reset = k
        histories.append([ids[max(reset, k-j)] for j in (3, 2, 1, 0)])
    histories = np.asarray(histories)
    policy = ROOT/('src/f1tenth/results/imitation/'
        '24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/'
        'driving_policy_decel6_straight35.ts')
    model = torch.jit.load(str(policy), map_location='cpu').eval()
    torch.set_num_threads(1)
    raw = []
    with torch.inference_mode(), torch.jit.optimized_execution(False):
        for k in range(0, len(pr), 128):
            x = torch.from_numpy(obs[histories[k:k+128]].reshape(-1,4320))
            y,_ = model.original.base.targets(x)
            raw.append(y.numpy())
    raw = np.concatenate(raw)
    desired = np.c_[np.clip(raw[:,0]*1.12,-.48,.48), np.clip(raw[:,1]*.97,0,8)]
    old = np.vstack([[0.,0.], pr[:-1,1:]])
    # Use actual selected/capped previous commands, not an offline rollout.
    dl = {int(h):i for i,h in enumerate(z['_drive_headers'])}
    for k in range(1,len(pr)):
        j = dl.get(int(headers[k-1]))
        if j is not None:
            old[k] = z['_drive'][j,1:]
        if pr[k,0]-pr[k-1,0]>.2:
            old[k] = 0.
    scan = obs[ids]
    gate = np.clip((.22-np.maximum(abs(desired[:,0]),abs(old[:,0])))/.1,0,1)
    gate *= np.clip((scan[:,500:580].min(1)-2.)/1.5,0,1)
    side = np.minimum(scan[:,160:300].min(1),scan[:,780:920].min(1))
    gate *= np.clip((side-.25)/.25,0,1)*np.clip(old[:,1]-1.5,0,1)
    dt = np.r_[.025,np.clip(np.diff(headers)/1e9,.001,.1)]
    filtered = old[:,0]+dt/(dt+.04*gate)*(desired[:,0]*(1-.35*gate)-old[:,0])
    s = np.clip(filtered, old[:,0]-3.5*dt, old[:,0]+3.5*dt)
    speed = np.clip(desired[:,1], old[:,1]-6*dt, old[:,1]+3*dt)
    parent = np.clip(desired[:,0],old[:,0]-3.5*dt,old[:,0]+3.5*dt)
    np.savez_compressed(out/'policy_reconstruction.npz', t=pr[:,0], scan_indices=ids,
                        raw=raw, desired=desired, old=old, gate=gate,
                        reconstructed=np.c_[s,speed], parent_same_state_steer=parent)
    error = abs(np.c_[s,speed]-pr[:,1:])
    report = dict(policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),
                  samples=len(pr), replay_mean_abs_error=error.mean(0).tolist(),
                  replay_p95_abs_error=np.quantile(error,.95,axis=0).tolist(),
                  note='CNN targets reconstructed from accepted scan histories; header dt approximates unrecorded monotonic inference clock. Fixed recorded inputs cannot show changed vehicle trajectories.')
    (out/'policy_reconstruction.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
