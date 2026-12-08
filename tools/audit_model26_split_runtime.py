"""Compare split execution against the full CPU artifact on accepted real scans.

This is a fixed-record arithmetic audit. Changed trajectories, contact safety
and real-time Jetson performance cannot be inferred from this replay.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

from model26_jturn_profile import ROOT,resolve
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scans',type=Path,default=ROOT/'reports/data/model24_path_acceleration_20261208/recorded_evidence.npz')
    parser.add_argument('--commands',type=Path,default=ROOT.parent/'drive_model24_exit_limit8_20261208_145201_analysis/video_control_limits.npz')
    parser.add_argument('--device',choices=['cpu','cuda:0'],default='cpu')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();torch.set_num_threads(1)
    manifest=resolve();path=ROOT/manifest['policy_relative']
    source=StandalonePolicy(path,'cpu');split=StandalonePolicy(path,args.device,backend='split')
    with np.load(args.scans,allow_pickle=False) as z:scans=z['obs'].astype(np.float32)
    with np.load(args.commands,allow_pickle=False) as z:
        stamps=z['header_ns'];commands=z['recorded_command']
    if len(scans)!=len(commands):raise ValueError('Scan/command alignment differs')
    output_error=np.zeros(2);state_error=0.;exact_outputs=True;exact_states=True
    reference_active=0;split_active=0;active_mismatch=0;changed_mismatch=0
    for i,scan in enumerate(scans):
        now=10.+float(int(stamps[i])-int(stamps[0]))/1e9
        a=np.asarray(source.predict(scan,now));b=np.asarray(split.predict(scan,now))
        output_error=np.maximum(output_error,abs(a-b))
        state_error=max(state_error,float(abs(source.hidden-split.hidden).max()))
        exact_outputs=exact_outputs and np.array_equal(a,b)
        exact_states=exact_states and torch.equal(source.hidden,split.hidden)
        left=source.corner_status();right=split.corner_status()
        reference_active+=left['correction_active']>.5;split_active+=right['correction_active']>.5
        active_mismatch+=(left['correction_active']>.5)!=(right['correction_active']>.5)
        changed_mismatch+=left['predictor_changed']!=right['predictor_changed']
        source.record_command(*commands[i]);split.record_command(*commands[i])
        if i and i%2000==0:print('accepted real frames:',i,'max command error:',output_error.tolist(),flush=True)
    passed=(bool(exact_outputs and exact_states) if args.device=='cpu' else bool(max(output_error)<=.001))
    report=dict(passed=passed,frames=len(scans),neural_device=args.device,controller_device='cpu',
                policy_sha256=manifest['policy_sha256'],parent_policy_sha256=manifest['parent_policy_sha256'],
                exact_outputs=bool(exact_outputs),exact_states=bool(exact_states),
                maximum_command_error=output_error.tolist(),maximum_state_error=state_error,
                reference_active_frames=int(reference_active),split_active_frames=int(split_active),
                active_state_mismatch_frames=int(active_mismatch),changed_state_mismatch_frames=int(changed_mismatch),
                input_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [args.scans,args.commands]},
                scope='Fixed accepted real scans with common recorded selected-command feedback; no changed vehicle trajectory',
                physical_vehicle_validated=False,jetson_timing_validated=False)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)
    if not passed:raise SystemExit(1)


if __name__=='__main__':main()
