"""Independent model9 checkpoint selection and fresh frozen final comparison.

The first run's round2 seeds intersected its original development seeds. Those
scores are retired for selection. This script checks actual episode seeds and
uses entirely new, explicit selection and final seeds for every frozen stage.
No weight update is made here and no final score influences checkpoint choice.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import torch

from train_response_policy import jobs_run, REPO
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job


def assert_independent(training, selection, final):
    if set(training)&set(selection) or set(training)&set(final) or set(selection)&set(final):
        raise ValueError('Training, selection and final seeds must be disjoint')


def main(run, workers, preselect_only=False):
    protocol=json.loads((run/'protocol.json').read_text())
    fitted=json.loads((run/'backup/response_identification.json').read_text())
    base=fitted['parameters'];teacher=protocol['teacher']
    all_training=[]
    for ep in (run/'data').glob('*/episode*/episode.json'):
        all_training.append(json.loads(ep.read_text())['seed'])
    selection=list(range(12000,12012));final_seeds=list(range(13000,13024))
    assert_independent(all_training,selection,final_seeds)
    output=run/'independent_validation'
    if (output/'frozen_selection.json').exists():
        raise FileExistsError('Do not reuse a frozen final-validation directory')
    output.mkdir(exist_ok=True)
    rows=[];best=None;selected=None
    for stage in sorted((run/'stages').glob('*'),key=lambda p:int(p.name)):
        policy=stage/'driving_policy.ts'
        if not policy.exists() and preselect_only:continue
        extra={'metadata.json':''}
        module=torch.jit.load(str(policy),_extra_files=extra).eval()
        # This input was identically zero in every training sequence. Zeroing
        # its untrained column preserves nominal40Hz outputs and removes an
        # arbitrary dependence on callback-time jitter in real deployment.
        meta=json.loads(extra['metadata.json'])
        timing='nominal40Hz; untrained dt feature disabled; timeout still resets state'
        if torch.count_nonzero(module.memory.weight_ih_l0[:,-1]) or meta.get('timing')!=timing:
            with torch.no_grad():module.memory.weight_ih_l0[:,-1].zero_()
            meta['timing']=timing
            torch.jit.save(module,str(policy),_extra_files={'metadata.json':json.dumps(meta)})
        cache=output/f'selection_stage{stage.name}_summary.json'
        key_data=dict(policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),
            seeds=selection,parameters=base,teacher=teacher,
            source_sha256=hashlib.sha256(Path(__file__).with_name('utils').joinpath('response_rollouts.py').read_bytes()).hexdigest())
        cached=json.loads(cache.read_text()) if cache.exists() else None
        if cached and cached['key']==key_data:
            summary=cached['summary'];print('[Selection cache]',stage.name,flush=True)
        else:
            summary,_=jobs_run([make_job(seed,randomized_parameters(base,seed),teacher,3,
                policy=policy,jitter=True) for seed in selection],workers,output/f'selection_stage{stage.name}.json')
            cache.write_text(json.dumps(dict(key=key_data,summary=summary),indent=2)+'\n')
        key=(summary['completed'],-(summary['mean_lap_s'] or 1e6))
        rows.append(dict(stage=int(stage.name),summary=summary))
        if best is None or key>best:best=key;selected=stage
    if preselect_only:
        print('[Preselection]',json.dumps(rows),flush=True);return
    target=run/'sim2real/driving_policy.ts'
    shutil.copy2(target,output/'previous_selection_policy.ts')
    shutil.copy2(target.with_name('deployment.json'),output/'previous_summary.json')
    shutil.copy2(selected/'driving_policy.ts',target)
    frozen=dict(training_seeds=sorted(set(all_training)),selection_seeds=selection,final_seeds=final_seeds,
        selection=rows,selected_stage=int(selected.name),
        selection_rule='Complete 3 laps first, then mean lap time; fresh final scores not consulted',
        old_selection_overlap=sorted(set(all_training)&set(protocol['selection_seeds'])),
        correction='Original development scores are retired. Every frozen checkpoint is compared on fresh disjoint selection seeds. Final starts are also new.',
        artifact_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    frozen['untrained_dt_feature_disabled_before_selection']=True
    (output/'frozen_selection.json').write_text(json.dumps(frozen,indent=2)+'\n')
    final,_=jobs_run([make_job(seed,randomized_parameters(base,seed,1.25),teacher,5,
        policy=target,jitter=True) for seed in final_seeds],workers,output/'evaluation_final.json')
    warm=next(run.parent.glob('8_*/sim2real/driving_policy.ts'))
    baselines={}
    for mode in ['raw','corrected']:
        baselines[mode],_=jobs_run([make_job(seed,randomized_parameters(base,seed,1.25),teacher,5,
            policy=warm,jitter=True,baseline=mode) for seed in final_seeds],workers,
            output/f'evaluation_model8_{mode}.json')
    from train_response_policy import offline_replay
    replay=offline_replay(target,REPO.parent/'drive_model8_response_active_limit6_20261203_171510_analysis')
    result=json.loads((output/'previous_summary.json').read_text())
    result.update(selected_stage=int(selected.name),final=final,baselines=baselines,
        sha256=frozen['artifact_sha256'],heldout_real_action_replay=replay,
        independent_validation=frozen,closed_loop_simulation_passed=final['completed']==final['episodes'])
    for name in ['evaluation_final.json','evaluation_model8_raw.json','evaluation_model8_corrected.json']:
        shutil.copy2(output/name,run/name)
    target.with_name('deployment.json').write_text(json.dumps(result,indent=2)+'\n')
    (REPO/'reports/model9_response_training_20261204.json').write_text(json.dumps(result,indent=2)+'\n')
    print('[Independent final]',json.dumps(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--preselect-only',action='store_true')
    cli=p.parse_args()
    main(cli.run.resolve(),cli.workers,cli.preselect_only)
