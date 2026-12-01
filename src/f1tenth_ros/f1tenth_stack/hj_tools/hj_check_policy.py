#!/usr/bin/env python3
"""Load a 4321-input driving_policy.ts, print its contract, the zero-input output and inference time.
Run with the torch venv python:  ~/venv/torch210/bin/python hj_check_policy.py <policy.ts>"""
import json, sys, time
import torch
e = {'metadata.json': ''}
m = torch.jit.load(sys.argv[1], map_location='cpu', _extra_files=e).eval()
md = json.loads(e['metadata.json'])
print('obs_dim', md['obs_dim'], 'max_speed', md['max_speed'], 'actor', md['actor_sha256'][:12])
print('zero-input output', m(torch.zeros(1, 4321)).tolist())
print('torch', torch.__version__, 'cuda available', torch.cuda.is_available())
for dev in (['cuda:0'] if torch.cuda.is_available() else []) + ['cpu']:
    mm = torch.jit.load(sys.argv[1], map_location=dev).eval(); x = torch.rand(1, 4321, device=dev) * 10
    with torch.no_grad():
        for _ in range(20): mm(x)
        t0 = time.perf_counter()
        for _ in range(100): mm(x).cpu()
    print('%s: %.2f ms per inference' % (dev, (time.perf_counter() - t0) * 10))
