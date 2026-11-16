"""Run controlled CUDA BC fusion comparisons and targeted closed-loop diagnostics.

Run from src/f1tenth. Outputs never overwrite earlier models. Each subprocess
logs to its experiment directory; status.json explains the active/failed stage.
"""
from datetime import date
import json
from pathlib import Path
import subprocess
import sys

stamp = date.today().strftime('%Y%m%d')
root = Path('results/imitation') / f'7_{stamp}_bc_fusion_comparison' / 'sim2real'
root.mkdir(parents=True, exist_ok=False)
status = root / f'{stamp}_status.json'

def run(label, stage, cmd):
    status.write_text(json.dumps(dict(model=label, stage=stage, state='running', command=cmd), indent=2))
    with (root / f'{stamp}_{label}_{stage}.log').open('w') as log:
        result = subprocess.run([sys.executable, *cmd], stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        status.write_text(json.dumps(dict(model=label, stage=stage, state='failed', returncode=result.returncode), indent=2))
        raise SystemExit(result.returncode)

for label, fusion, speed in [('linear_speed','linear',True),
                              ('nonlinear_speed','nonlinear',True),
                              ('nonlinear_lidar','nonlinear',False)]:
    output = root / f'{stamp}_{label}'
    cmd = ['train_cnn_bc.py', '--dataset', 'results/bc_centerline_curve_v8_lta08_speedinput_20261113/expert_data.npz',
           '--output', str(output), '--device','cuda','--fusion',fusion,'--epochs','20','--seed','41','--threads','2']
    if speed:
        cmd.append('--speed-input')
    run(label, 'train', cmd)
    for scenario, extra in [('clean',['--seeds','124','125','126']),
                            ('spatial',['--seeds','124','125','126','--anomaly','spatial']),
                            ('three_laps',['--seeds','18419','--laps','3','--modes','cl_grid_static','cl_random_static'])]:
        run(label, scenario, ['evaluate_cnn_bc.py', '--actor',str(output/f'{stamp}_actor.pt'),
            '--output',str(output/f'{stamp}_{scenario}'),'--maps','Shanghai','--workers','3',
            '--diagnostic-tail-steps','400', *extra])
status.write_text(json.dumps(dict(state='complete', note='Targeted development evaluations only; not final 23-track validation'),indent=2))
