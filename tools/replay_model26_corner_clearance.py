"""Fixed-record locality audit. Offline map alignment is scoring only."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from model26_corner_clearance import ROOT,STATE

DATA=ROOT/'reports/data/model26_corner_clearance_20261208'
RECORD=ROOT.parent/'drive_model24_exit_limit8_20261208_145201_analysis'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--policy',type=Path,required=True)
    a=p.parse_args();torch.set_num_threads(1)
    m=torch.jit.load(str(a.policy)).eval()
    z=dict(np.load(ROOT/'reports/data/model24_path_acceleration_20261208/recorded_evidence.npz'))
    u=dict(np.load(RECORD/'video_control_limits.npz'));f=dict(np.load(RECORD/'straight_gate_factors.npz'))
    memory=torch.zeros(1,250);rows=[];clock=[]
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for i in range(len(z['obs'])):
            dt=.025 if i==0 else (int(u['header_ns'][i])-int(u['header_ns'][i-1]))/1e9
            if i==0 or dt>.2:
                memory.zero_();previous=torch.tensor([[0.,-1.]]);dt=.025
            else:
                c=u['recorded_command'][i-1]
                previous=torch.tensor([[c[0]/.48,c[1]/4.-1.]],dtype=torch.float32)
            command=torch.from_numpy(u['replayed_command'][i:i+1]).float()
            now=time.perf_counter()
            out,diag,memory=m.select(torch.from_numpy(z['obs'][i:i+1]),torch.from_numpy(u['hidden'][i:i+1]),
                command,previous,torch.tensor([[dt]]),memory)
            clock.append(1000*(time.perf_counter()-now))
            inactive=float(memory[0,244])==0.
            if inactive:assert torch.equal(out,command),'Outside-region output must be bit exact'
            assert torch.equal(out[:,1],command[:,1]),'Never change speed command'
            rows.append(out[0].tolist()+diag[0].tolist()+memory[0,244:].tolist())
    rows=np.array(rows);active=rows[:,8]>.5;changed=abs(rows[:,6])>1e-6
    # Conservative spatial envelope for offline scoring only: all of the J
    # bend plus its short approach/exit. Other corners are far outside it.
    target=(f['map_x']>15.)&(f['map_y']>-2.1)&(f['map_y']<1.4)
    core=(f['map_x']>16.)&(f['map_y']>-1.8)&(f['map_y']<1.)
    report=dict(policy=str(a.policy),policy_sha256=hashlib.sha256(a.policy.read_bytes()).hexdigest(),
        scope='Fixed real scans/commands/state estimates; no altered vehicle trajectory.',
        frames=len(rows),active_frames=int(active.sum()),changed_steering_frames=int(changed.sum()),
        outside_estimated_region_bit_exact=True,all_speed_commands_bit_exact=True,
        core_active_fraction=float(active[core].mean()),
        active_outside_offline_target_envelope=int(np.sum(active&~target)),
        changed_outside_offline_target_envelope=int(np.sum(changed&~target)),
        offline_target_envelope=dict(x_min_m=15.,y_m=[-2.1,1.4]),
        maximum_correction_rad=float(abs(rows[:,6]).max()),
        additional_cpu_compute_ms=dict(median=float(np.median(clock[12:])),p95=float(np.percentile(clock[12:],95))),
        physical_vehicle_validated=False,
        limitations=['Offline map alignment is approximate, not independent position ground truth.',
            'Estimated-region passthrough is a software contract; physical place recognition can still be wrong.',
            'Includes only place matching and correction timing, not neural inference or Jetson latency.'])
    DATA.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(DATA/'fixed_record.npz',t=u['t'],rows=rows,map_x=f['map_x'],map_y=f['map_y'],target=target)
    (DATA/'fixed_record.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
