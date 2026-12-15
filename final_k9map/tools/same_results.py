#!/usr/bin/env python3
"""Bit-identity check of two K result files or folders (used by W001: original vs mzK redirect on Qualifying).

    python same_results.py A B [--ignore KEY[,KEY...]]   (A, B: two .npz / .json / .jsonl files, or two folders holding them)

.npz   : same keys, every array identical (np.array_equal, dtype and shape included)
.json  : equal after dropping volatile keys
.jsonl : rows compared as a multiset (order may differ with imap_unordered) after dropping volatile keys
Volatile keys (anywhere in the tree): wall, wall_s, created, bound_module_file, script, and any key containing 'sha256'.
--ignore adds keys (e.g. ts = absolute model path, which differs between two job folders holding the same file).
Exit 0 and print IDENTICAL, else print the differences and exit 1.
"""
import json, sys
from pathlib import Path
import numpy as np

VOLATILE = {'wall', 'wall_s', 'created', 'bound_module_file', 'script'}


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if k not in VOLATILE and 'sha256' not in k}
    if isinstance(x, list):
        return [clean(v) for v in x]
    return x


def diff_tree(a, b, path=''):
    out = []
    if type(a) != type(b):
        return [f'{path}: type {type(a).__name__} != {type(b).__name__}']
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f'{path}/{k}: only in {"B" if k not in a else "A"}')
            else:
                out += diff_tree(a[k], b[k], f'{path}/{k}')
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f'{path}: length {len(a)} != {len(b)}')
        for i, (u, v) in enumerate(zip(a, b)):
            out += diff_tree(u, v, f'{path}[{i}]')
    elif a != b and not (isinstance(a, float) and np.isnan(a) and np.isnan(b)):
        out.append(f'{path}: {a!r} != {b!r}')
    return out


def compare(a, b):
    if a.suffix == '.npz':
        x, y = np.load(a, allow_pickle=False), np.load(b, allow_pickle=False)
        if set(x.files) != set(y.files):
            return [f'{a.name}: keys {sorted(x.files)} != {sorted(y.files)}']
        return [f'{a.name}:{k}: arrays differ (max abs {float(np.nanmax(np.abs(x[k].astype(float) - y[k].astype(float)))) if x[k].shape == y[k].shape else "shape"})'
                for k in x.files if not np.array_equal(x[k], y[k], equal_nan=True)]
    if a.suffix == '.json':
        return [a.name + d for d in diff_tree(clean(json.loads(a.read_text())), clean(json.loads(b.read_text())))]
    if a.suffix == '.jsonl':
        ra = sorted(json.dumps(clean(json.loads(l)), sort_keys=True) for l in a.read_text().splitlines() if l.strip())
        rb = sorted(json.dumps(clean(json.loads(l)), sort_keys=True) for l in b.read_text().splitlines() if l.strip())
        if ra == rb:
            return []
        out = [f'{a.name}: {len(ra)} vs {len(rb)} rows']
        for u, v in zip(ra, rb):
            if u != v:
                out += [a.name + d for d in diff_tree(json.loads(u), json.loads(v))][:20]
                break
        return out
    return [f'{a.name}: unsupported type']


def main():
    args = sys.argv[1:]
    if '--ignore' in args:
        i = args.index('--ignore'); VOLATILE.update(k for k in args[i + 1].split(',') if k); args = args[:i] + args[i + 2:]
        print('ignored keys', sorted(VOLATILE))
    A, B = Path(args[0]), Path(args[1])
    if A.is_dir():
        names = sorted(p.name for p in A.iterdir() if p.suffix in ('.npz', '.json', '.jsonl'))
        other = sorted(p.name for p in B.iterdir() if p.suffix in ('.npz', '.json', '.jsonl'))
        diffs = [] if names == other else [f'file lists differ: {sorted(set(names) ^ set(other))}']
        pairs = [(A / n, B / n) for n in names if n in other]
    else:
        diffs, pairs = [], [(A, B)]
    for a, b in pairs:
        diffs += compare(a, b)
    print('compared', len(pairs), 'file(s)')
    if diffs:
        print('\n'.join(diffs[:60])); sys.exit(1)
    print('IDENTICAL')


if __name__ == '__main__':
    main()
