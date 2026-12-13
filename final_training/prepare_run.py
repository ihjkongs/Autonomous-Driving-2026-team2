"""Freeze geometry, seeds and qualification BEFORE unattended optimization."""
import json
from pathlib import Path
import subprocess
import time
from common import ROOT, MAPS, atomic_json, sha
from pipeline import eval_jobs


def main():
    run=ROOT/'runs/final_20261213_48h'
    cfg=json.loads((run/'config.json').read_text())
    if time.time()>=cfg['deadline_unix']:raise RuntimeError('Authorization has expired')
    if (run/'FROZEN_PROTOCOL.json').exists():
        old=json.loads((run/'FROZEN_PROTOCOL.json').read_text())
        assert old['maps_manifest_sha256']==sha(MAPS/'manifest.json')
        print('Existing frozen protocol preserved');return
    md=json.loads((MAPS/'manifest.json').read_text())
    names=[m['name'] for m in md['maps'] if m['split']=='test']
    jobs=eval_jobs(run,'heldout_final',names,'SELECTED_AFTER_DEVELOPMENT',laps=5,seeds=3,final=True)
    atomic_json(run/'jobs/heldout_template.json',jobs)
    atomic_json(run/'FROZEN_PROTOCOL.json',dict(frozen_at=time.time(),maps_manifest_sha256=sha(MAPS/'manifest.json'),
       heldout_jobs_sha256=sha(run/'jobs/heldout_template.json'),training_maps=50,dev_maps=10,test_maps=20,
       no_heldout_feedback=True,minimum_consecutive_laps=5,all_scored_runs_must_complete=True,
       require_zero_wall_and_car_contacts=True,require_native_collision_free=True,
       minimum_passing_opportunity_tests=10,passing_opportunity_success_rate=.8,
       rank_order=['completion','some_successful_passes','lap_time','additional_successful_passes'],
       actual_learning='Behavior cloning and DAgger; no SAC/RLPD claim',maximum_hours=48))
    atomic_json(run/'CODE_AT_LAUNCH.json',dict(commit=subprocess.check_output(
       ['git','-C',str(ROOT.parent),'rev-parse','HEAD'],text=True).strip(),
       code={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*.py') if 'upstream' not in p.parts and 'runs' not in p.parts},
       note='Optimizer changes weights only, never source code, split or qualification thresholds.'))
    print('Frozen test cases:',len(jobs))


if __name__=='__main__':main()
