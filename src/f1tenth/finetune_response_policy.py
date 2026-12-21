"""Additional corner-balanced training, before independent checkpoint selection."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import torch

from algorithm.imitation.response_policy import ResponsePolicy
from train_response_policy import SequenceData, train, export


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path)
    p.add_argument('--updates',type=int,default=6000);cli=p.parse_args()
    run=cli.run.resolve();torch.set_num_threads(1);torch.manual_seed(9404)
    stage=run/'stages/3';stage.mkdir(exist_ok=False)
    actor=ResponsePolicy();actor.load_state_dict(torch.load(run/'best_weights.pt',map_location='cpu'))
    data=SequenceData(sorted(p for p in (run/'data').glob('*') if p.is_dir()),
                      run/'data/real_train.npz',seed=9404)
    protocol=dict(seed=9404,updates=cli.updates,
        initial_weights_sha256=hashlib.sha256((run/'best_weights.pt').read_bytes()).hexdigest(),
        sampling='20% startup;35% sharp-turn-centered;45% uniform; never cross episodes',
        loss='Steering weight6 times(1+2*abs(target normalized steering)); speed and temporal losses retained',
        source_sha256=hashlib.sha256(Path(__file__).with_name('train_response_policy.py').read_bytes()).hexdigest(),
        selection_data_used_for_gradient=False)
    (stage/'training_protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
    with (stage/'training.jsonl').open('w') as stream:
        train(actor,data,torch.device('cuda' if torch.cuda.is_available() else 'cpu'),cli.updates,3e-5,stream,3)
    torch.save(actor.to('cpu').state_dict(),stage/'weights.pt')
    export(actor,stage/'driving_policy.ts')
