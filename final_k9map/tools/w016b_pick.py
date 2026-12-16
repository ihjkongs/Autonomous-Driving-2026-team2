#!/usr/bin/env python3
"""W016b rule (written 2026-12-16 13:5x KST, before any W016 student result): which W016 candidate may be proposed for the real car?

  python w016b_pick.py OUT.txt RES_E.json(W016: C3, C4) RES_H.json(W016b: C1, C2)

Why: the field cap-5 run touched first at s 10 / 15.8 at 4.4-4.6 m/s. C3/C4 (Ku .12) pass there, C1/C2 (Ku .148) do not. C1/C2 are
too pessimistic at the low-speed hairpin (B at cap 2 was clean on the car, fails there on C1/C2). Per (candidate, limit), 5 laps x 3 seeds:
  FULL     every run on C1, C2, C3, C4 complete and min clearance >= 3 cm
  HAIRPIN  C3 and C4 as above; every failure on C1/C2 is a collision at s 31-45 (hairpin) and no completed run is below 3 cm
  RISK     everything else (a C3/C4 failure, or a C1/C2 failure outside the hairpin, or missing / error runs)
Order: FULL before HAIRPIN, then the slower per-plant median lap (laps 2..; HAIRPIN uses C3/C4 only). RISK is never proposed.
FIELD_CAND = the first; none -> FIELD_CAND none. Report only: registering or driving needs the user's approval."""
import json, sys
from statistics import median
PESS, OPT, HP, MIN = ('C1', 'C2'), ('C3', 'C4'), (31.0, 45.0), 0.03
def main(out, *files):
    D = {}
    for f in files:
        for r in json.load(open(f))['results']:
            pn, dn, _ = r['label'].split('|'); D.setdefault(dn, {}).setdefault(pn, []).append(r)
    rows = []
    for dn, P in D.items():
        if any(len(P.get(p, [])) < 3 for p in PESS + OPT): rows.append((2, 1e9, dn, 'RISK', 'missing runs')); continue
        good = lambda r: r['outcome'] == 'complete' and float(r.get('min_clearance_m') or 0.) >= MIN
        bad = [(p, r) for p in PESS + OPT for r in P[p] if not good(r)]
        hp = all(p in PESS and r['outcome'] == 'collision' and HP[0] <= float((r.get('cloc') or {}).get('s', -1)) <= HP[1] for p, r in bad)
        cls = 'FULL' if not bad else 'HAIRPIN' if hp else 'RISK'; use = PESS + OPT if cls == 'FULL' else OPT
        laps = [median([x for r in P[p] for x in (r.get('lap_times_s') or [])[1:]] or [1e9]) for p in use]
        mc = '/'.join('%.1f' % (100 * min(float(r.get('min_clearance_m') or 0.) for r in P[p])) for p in PESS + OPT)
        fs = ' '.join('%s:%s@%s' % (p, r['outcome'], (r.get('cloc') or {}).get('s')) for p, r in bad)
        rows.append(({'FULL': 0, 'HAIRPIN': 1, 'RISK': 2}[cls], max(laps), dn, cls, 'lap %s minclr C1-C4 %s cm  %s' % ('%.2f' % max(laps) if max(laps) < 1e8 else '-', mc, fs)))
    rows.sort(); L = ['%-8s %-24s %s' % (c, dn, t) for _, _, dn, c, t in rows]; ok = [r for r in rows if r[0] < 2]
    L.append('FIELD_CAND %s' % ('%s %s %.2f' % (ok[0][2], ok[0][3], ok[0][1]) if ok else 'none'))
    open(out, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
if __name__ == '__main__':
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    main(*sys.argv[1:])
