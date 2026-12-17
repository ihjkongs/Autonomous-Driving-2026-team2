#!/usr/bin/env python3
"""Step conditions of review/R24_TEST_PLAN.md from the files drive_check.sh wrote (read only, no simulation).
usage: r24_gate.py NAME [BASE]     NAME = the short label given to drive_check.sh, BASE = the reference drive (default r21_2331)
Reads NAME_zones.txt, NAME_contacts.txt, NAME_bagcheck.txt, NAME_lap_times.txt next to the field notes.
GATE10 = no wall contact and every pass of the first bend and of the hairpin exit has >= 10 cm (go on to the next step)
GATE15 = GATE10 and every pass of the first bend has >= 15 cm (the condition for trying the faster model)"""
import re, statistics, sys
from pathlib import Path

D = Path(__file__).resolve().parent.parent
ZONES = ('straight', 'bend', 'c15', 'S', 'hairpins', 'hairpin_exit')


def zones(name):
    out, cur = {}, None
    for line in (D/(name + '_zones.txt')).read_text().splitlines():
        m = re.match(r'^([A-Za-z0-9_]+) \(s ', line)
        if m:
            cur = m.group(1); out[cur] = []; continue
        m = re.match(r'^\s+t\s+([\d.]+)\s+clr\s+(-?[\d.]+) cm (\S) .* at s\s+([\d.]+) wheel\s+([\d.]+)', line)
        if m and cur:
            out[cur].append(dict(t=float(m.group(1)), clr=float(m.group(2)), side=m.group(3), s=float(m.group(4)), wheel=float(m.group(5))))
    return out


def first(name, suffix, pattern, cast=float):
    p = D/(name + suffix)
    if not p.is_file():
        return None
    m = re.search(pattern, p.read_text())
    return cast(m.group(1)) if m else None


def laps(name):
    p = D/(name + '_lap_times.txt')
    if not p.is_file():
        return []
    out = []
    for line in p.read_text().splitlines():
        if 'gate s=20.0' in line:
            out += [float(x) for x in re.findall(r'[\d.]+', line.split('laps')[-1])]
    return out


def main():
    name = sys.argv[1]; base = sys.argv[2] if len(sys.argv) > 2 else 'r21_2331'
    z, b = zones(name), zones(base)
    print('%s against %s (clearance in cm, wall side and place of the smallest pass)' % (name, base))
    print('%-13s %6s %8s %8s %-16s | %8s %8s | %7s' % ('zone', 'passes', 'min', 'median', 'smallest at', 'base min', 'base med', 'min diff'))
    for k in ZONES:
        if not z.get(k):
            print('%-13s %6d   (no pass)' % (k, 0)); continue
        c = [r['clr'] for r in z[k]]; w = min(z[k], key=lambda r: r['clr']); bc = [r['clr'] for r in b.get(k, [])]
        print('%-13s %6d %8.1f %8.1f %-16s | %8s %8s | %7s' % (
            k, len(c), min(c), statistics.median(c), '%s s %.1f t %.1f' % (w['side'], w['s'], w['t']),
            '%.1f' % min(bc) if bc else '-', '%.1f' % statistics.median(bc) if bc else '-', '%+.1f' % (min(c) - min(bc)) if bc else '-'))
    contacts = first(name, '_contacts.txt', r'contact events \(body box, < 3 cm\): (\d+)', int)
    stops = first(name, '_bagcheck.txt', r'근접 정지 작동: (\d+)회', int)
    L, BL = laps(name), laps(base)
    print('wall contacts (body box under 3 cm): %s | close-range stops: %s' % (contacts, stops))
    if L:
        print('laps at the s = 20 gate: %s | median %.2f s%s' % (' '.join('%.2f' % x for x in L), statistics.median(L),
              ' | base median %.2f s, diff %+.2f s' % (statistics.median(BL), statistics.median(L) - statistics.median(BL)) if BL else ''))
    else:
        print('laps at the s = 20 gate: none')
    why = []
    if contacts is None:
        why.append('contact count not found')
    elif contacts > 0:
        why.append('%d wall contacts' % contacts)
    for k in ('bend', 'hairpin_exit'):
        c = [r['clr'] for r in z.get(k, [])]
        if not c:
            why.append('no pass of ' + k)
        elif min(c) < 10:
            why.append('%s min %.1f cm < 10' % (k, min(c)))
    g10 = not why; bend = [r['clr'] for r in z.get('bend', [])]
    print('GATE10 %s%s' % ('YES' if g10 else 'NO', '' if g10 else ' (' + '; '.join(why) + ')'))
    g15 = g10 and bool(bend) and min(bend) >= 15
    print('GATE15 %s%s' % ('YES' if g15 else 'NO', '' if g15 or not bend else ' (bend min %.1f cm, passes under 15 cm: %d of %d)' % (min(bend), sum(x < 15 for x in bend), len(bend))))


if __name__ == '__main__':
    main()
