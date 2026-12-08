"""Causal fixed-record audit, with offline map alignment used ONLY for scoring.

This is a replay of changed commands on unchanged real scans, not a prediction
of the new vehicle trajectory. Dec8 alignment helped tune classifier parameters;
its activation score is development evidence, not held-out qualification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from model24_segment_acceleration import DESTINATION, REFERENCE, SECTIONS, STATE

DATA = ROOT/'reports/data/model24_segment_acceleration_20261208'
RECORD = ROOT.parent/'drive_model24_exit_limit8_20261208_145201_analysis'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--policy', type=Path, default=DESTINATION)
    args=p.parse_args(); args.policy=args.policy.resolve(); DATA.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    module=torch.jit.load(str(args.policy), map_location='cpu').eval()
    z=dict(np.load(ROOT/'reports/data/model24_path_acceleration_20261208/recorded_evidence.npz'))
    record=dict(np.load(RECORD/'video_control_limits.npz'))
    hidden=torch.zeros(1,1,311); rows=[]; timing=[]; maximum_steer_error=0.; maximum_state_error=0.
    with torch.inference_mode(), torch.jit.optimized_execution(False):
        for i, history in enumerate(z['history_indices']):
            dt=.025 if i==0 else (int(record['header_ns'][i])-int(record['header_ns'][i-1]))/1e9
            if i==0 or dt>.2:
                hidden.zero_(); previous=torch.tensor([[0.,-1.]]); dt=.025
            else:
                command=record['recorded_command'][i-1]
                previous=torch.tensor([[command[0]/.48, command[1]/4.-1.]],dtype=torch.float32)
            observation=torch.from_numpy(z['obs'][history].reshape(1,4320))
            seconds=torch.tensor([[dt]],dtype=torch.float32)
            started=time.perf_counter()
            action,state=module(observation,hidden,previous,seconds)
            timing.append(1000*(time.perf_counter()-started))
            reference,rs=module.original(observation,hidden[:,:,:59],previous,seconds)
            maximum_steer_error=max(maximum_steer_error,float(abs(action[:,0]-reference[:,0]).max()))
            maximum_state_error=max(maximum_state_error,float(abs(state[:,:,:59]-rs).max()))
            amax=float(state[0,0,STATE['acceleration_limit']])
            assert amax in (3.,6.)
            old_speed=float((previous[0,1]+1.)*4.)
            assert old_speed-6.*np.clip(dt,.001,.1)-2e-6 <= action[0,1] <= old_speed+amax*np.clip(dt,.001,.1)+2e-6
            rows.append([float(action[0,0]),float(action[0,1])]+state[0,0,303:].tolist())
            hidden=state
            if i%2000==0: print('Audited',i,'/',len(z['obs']),flush=True)
    rows=np.asarray(rows)
    assert maximum_steer_error==0. and maximum_state_error==0.
    np.savez_compressed(DATA/'policy_replay.npz', t=record['t'], rows=rows)
    # All scoring inputs below are OFFLINE ALIGNMENTS, never policy inputs.
    route=dict(np.load(RECORD/'lap_route_phase.npz'))
    reference=dict(np.load(REFERENCE)); length=float(reference['length'])
    phase=np.interp(record['t'],route['t'],route['progress_m'])%length
    regions={}; outside=np.ones(len(rows),bool)
    for name,start,end in SECTIONS:
        core=(phase>start+.5)&(phase<end-.5)
        outside &= ~((phase>start-1.)&(phase<end+1.))
        regions[name]=dict(core_frames=int(core.sum()),
                           acceleration_6_fraction=float(np.mean(rows[core,4]==6.)))
    report=dict(policy=str(args.policy.relative_to(ROOT)),
                policy_sha256=hashlib.sha256(args.policy.read_bytes()).hexdigest(),
                frames=len(rows),final_acceleration_values_mps2=np.unique(rows[:,4]).tolist(),
                normal_acceleration_mps2=3.,straight_acceleration_mps2=6.,deceleration_mps2=6.,speed_cap_mps=8.,
                sections=regions, far_outside_sections_acceleration_6_fraction=float(np.mean(rows[outside,4]==6.)),
                maximum_same_input_steering_difference_rad=maximum_steer_error,
                maximum_same_input_original_state_difference=maximum_state_error,
                timing_ms=dict(zip(['median','p95','p99'],np.quantile(timing[12:],[.5,.95,.99]).tolist())),
                input='Accepted current/past LiDAR scans, previous recorded selected command and scan-header dt proxy',
                reference='Independent Dec1 mapping-run descriptor templates; frozen embedded buffers',
                limitations=['Dec8 map alignment used to tune and score the classifier: development replay, not held-out validation',
                             'Header dt approximates unrecorded live inference clock',
                             'Fixed scans cannot show a changed trajectory; physical performance untested',
                             'Map coordinates below are offline estimates, with alignment uncertainty'],
                physical_vehicle_validated=False)
    make_figure(rows,record['t'],phase,reference)
    (ROOT/'reports/model24_segment_acceleration_20261208.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)


def make_figure(rows,t,phase,reference):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image
    fig=plt.figure(figsize=(15,9)); gs=fig.add_gridspec(3,1,height_ratios=[3,1,1])
    ax=fig.add_subplot(gs[0])
    grid=np.asarray(Image.open(ROOT/'maps/qualifying_20261201/map.pgm'))
    ax.imshow(grid,cmap='gray',vmin=0,vmax=255,extent=[-3.275,19.975,-6.675,2.975])
    for j,(name,start,end) in enumerate(SECTIONS,1):
        mask=(reference['s']>=start)&(reference['s']<end)
        points=reference['poses'][mask,:2]
        ax.plot(points[:,0],points[:,1],lw=7,alpha=.5,label='6 m/s²: '+name)
    poses=dict(np.load(RECORD/'video_map_poses_stable.npz'))
    clock=poses['t']; xy=poses['laser_poses'][:,:2]
    ids=np.searchsorted(t,clock).clip(0,len(t)-1)
    good=poses['display_state']==2
    for on,color in [(False,'#2457a7'),(True,'#ef7c14')]:
        mask=good&((rows[ids,4]==6.)==on)
        ax.scatter(xy[mask,0],xy[mask,1],s=3,c=color,label='Replay a_max='+('6' if on else '3'))
    ax.set_aspect('equal');ax.legend(fontsize=8,ncol=3,loc='lower left')
    ax.set_title('Qualifying track: fixed sections, binary command acceleration (offline replay)')
    ax.set_xlabel('Map x (m); offline alignment for display only');ax.set_ylabel('Map y (m)')
    a=fig.add_subplot(gs[1]); window=(t>75)&(t<112)
    a.step(t[window],rows[window,4],where='post',color='#ef7c14');a.set_ylim(2.5,6.5);a.set_yticks([3,6])
    a.set_ylabel('a_max (m/s²)');a.set_title('Actual bound from new controller state; speed is not forced to reach this acceleration')
    b=fig.add_subplot(gs[2],sharex=a)
    b.plot(t[window],phase[window],label='Offline aligned route phase',alpha=.8)
    b.plot(t[window],rows[window,8],label='Causal estimated phase',alpha=.8)
    b.set_ylabel('Route phase (m)');b.set_xlabel('Recorded bag time (s)');b.legend(fontsize=8)
    fig.tight_layout();target=ROOT/'reports/figures/model24_segment_acceleration_20261208.png'
    target.parent.mkdir(exist_ok=True,parents=True);fig.savefig(target,dpi=140);plt.close(fig)


if __name__=='__main__':main()
