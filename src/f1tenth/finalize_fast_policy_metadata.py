"""Correct generic exporter descriptions before freezing a final benchmark."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import torch
from train_clearance_rl import ROOT,sha
from search_clearance_policy import write

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--model',type=int,required=True);cli=parser.parse_args()
    if cli.model!=24:raise ValueError('Only Model24 structured search metadata is described here')
    run=next((ROOT/'results/imitation').glob('24_*'));file=run/'sim2real/driving_policy.ts';sel=run/'selection.json'
    if (run/'final_metadata_freeze.json').exists():
        record=json.loads((run/'final_metadata_freeze.json').read_text())
        if sha(file)!=record['after_sha256']:raise ValueError('Frozen artifact changed')
        print(record['after_sha256']);raise SystemExit()
    before=sha(file);extra={'metadata.json':''};module=torch.jit.load(str(file),_extra_files=extra)
    original={k:v.clone() for k,v in module.state_dict().items()};metadata=json.loads(extra['metadata.json'])
    metadata.update(optimization='Structured grid search of64 gain/lead/speed/heading candidates, then full10lap development selection',
        base_network='Model21 full-CNN multiscale1080/270, trained with raw-target BC and DAgger',
        selected_constant_steering_multiplier=1.12,selected_constant_speed_multiplier=.97,
        selected_nonzero_coefficients={'steering_gain':.12,'speed_gain':-.03},
        active_clearance_distance_feature_coefficients=False,
        learned_response_compensation_network=False,external_response_compensation=False,
        full_cnn_retrained_in_model21=True,full_cnn_retrained_in_this_refinement=False,
        runtime_map=False,runtime_privileged_state=False,model_number=24)
    backup=run/'backup/pre_metadata_freeze';backup.mkdir(parents=True,exist_ok=True)
    shutil.copy2(file,backup/'driving_policy.ts');shutil.copy2(sel,backup/'selection.json')
    temp=file.with_suffix('.partial');torch.jit.save(module,str(temp),_extra_files={'metadata.json':json.dumps(metadata)})
    check=torch.jit.load(str(temp))
    if any(not torch.equal(v,check.state_dict()[k]) for k,v in original.items()):raise RuntimeError('Metadata edit changed weights')
    os.replace(temp,file);after=sha(file);selected=json.loads(sel.read_text());selected.update(policy_sha256=after,metadata_corrected_before_final_validation=True);write(sel,selected)
    record=dict(before_sha256=before,after_sha256=after,weights_bitwise_unchanged=True,created_at=datetime.now().astimezone().isoformat(),source_sha256=sha(Path(__file__)))
    write(run/'final_metadata_freeze.json',record);print(after)
