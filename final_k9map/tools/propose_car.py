#!/usr/bin/env python3
"""Apply the proposal rule that was fixed before the W027 and W030 results (review/W025_REVIEW.md, 2026-12-17 04:5x KST).

Laptop tool, reads result files only.  It registers nothing and changes no deploy file.

Rule: among the models W030 marks CAR_OK (limits 8, 6, 5 pass on four walls at ramp 4/7, and with another car not worse
than R21) that ALSO completed all 12 runs of W025 condition A (limit 8, ramp 12/9), propose the fastest at limit 8.
If there is none, propose the CAR_OK model with the largest wall clearance at limit 8.  If nothing is CAR_OK, propose
no new model (keep R21 at limit 6).

usage: propose_car.py W030_files/car_table.txt W025_files/pick_A.txt
"""
import re, sys


def car_rows(path):
    rows = {}
    for ln in open(path, encoding='utf8'):
        if not ln.startswith('CAR '):
            continue
        parts = [p.strip() for p in ln.split('|')]
        name = parts[0].split()[1]
        lim = {}
        for p in parts[1:]:
            m = re.match(r'limit (\S+): (\w+) lap\s+(\S+) complete (\d+)/(\d+) clearance\s+(\S+) cm', p)
            if m:
                lim[m.group(1)] = dict(ok=m.group(2) == 'pass', lap=float(m.group(3)), done=int(m.group(4)), runs=int(m.group(5)), clr=float(m.group(6)))
        two = next((p for p in parts if p.startswith('with a car')), '')
        rows[name] = dict(lim=lim, two=two, verdict=parts[-1])
    return rows


def cond_a(path):
    out = {}
    for ln in open(path, encoding='utf8'):
        m = re.match(r'S (\S+)\s+(\w+) score .*complete (\d+)/(\d+) clearance\s+(\S+) cm', ln)
        if m:
            out[m.group(1)] = dict(ok=m.group(2) == 'pass', done=int(m.group(3)), runs=int(m.group(4)), clr=float(m.group(5)))
    return out


def main():
    rows, a = car_rows(sys.argv[1]), cond_a(sys.argv[2])
    ok = [k for k, r in rows.items() if r['verdict'] == 'CAR_OK' and '8' in r['lim']]
    for k, r in rows.items():
        ca = a.get(k)
        full = bool(ca) and ca['done'] == ca['runs']
        print('ROW %-8s %-10s limit 8 lap %5.2f clearance %4.1f cm | ramp 12/9 (W025 A): %s' % (
            k, r['verdict'], r['lim']['8']['lap'], r['lim']['8']['clr'],
            ('%d/%d %s %.1f cm' % (ca['done'], ca['runs'], 'pass' if ca['ok'] else 'fail', ca['clr'])) if ca else 'not measured') + (' | both ramps complete' if full and k in ok else ''))
    both = [k for k in ok if k in a and a[k]['done'] == a[k]['runs']]
    if both:
        k = min(both, key=lambda n: (rows[n]['lim']['8']['lap'], -rows[n]['lim']['8']['clr'], n))
        print('PROPOSE %s rule fastest_car_ok_complete_on_both_ramps' % k)
    elif ok:
        k = max(ok, key=lambda n: (rows[n]['lim']['8']['clr'], -rows[n]['lim']['8']['lap']))
        print('PROPOSE %s rule largest_clearance_car_ok' % k)
    else:
        print('PROPOSE none rule no_car_ok_keep_R21_limit_6')


if __name__ == '__main__':
    main()
