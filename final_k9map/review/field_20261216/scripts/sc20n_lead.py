"""Open-loop replay of steer cap sc20n on the recorded B bags (read only): when would it have lowered the speed before each contact?
The recorded steering is kept, so this shows timing only, not whether the contact would have been avoided (that is the W015b sim)."""
import os, sys, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
sys.path[:0] = [R + '/tools', R + '/overlay/files/src/f1tenth']
import field_contact_check as F, mzK_steercap as M
P = os.path.expanduser('~/projects/')
for b in sys.argv[1:]:
    d = F.load(P + b); ev, cs = F.contacts(d); t0 = d['scan_t'][0]; t = d['drive_t']; st = d['drive'][:, 0]; sp = d['drive'][:, 1]
    g = M.SteerCap(**M.VARIANTS['sc20n']); cap = np.array([g.update(a, c) for a, c in zip(st, t)]); mv = sp > .3
    print(b, 'contacts', len(ev), 'moving frames lowered %.0f%%' % (100 * ((cap < sp - .05) & mv).sum() / max(1, mv.sum())))
    for e in ev:
        te = e['t'] + t0; i = np.flatnonzero((t > te - 3) & (t <= te) & (cap <= 2.001) & (sp > 2.05)); w = (t > te - 1) & (t <= te)
        print('  t %.2f wheel %.2f m/s max command last 1 s %.2f  cap 2.0 first %s s before' % (e['t'], e['wheel_v'], sp[w].max() if w.any() else float('nan'), round(te - t[i[0]], 2) if len(i) else None))
