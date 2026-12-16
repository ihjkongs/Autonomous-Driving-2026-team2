import pickle, numpy as np
for name in ('c3', 'c5', 'k838_1215'):
    d = pickle.load(open(name + '.pkl', 'rb')); C = pickle.load(open(name + '_clear.pkl', 'rb'))
    t = d['scan_t']; t0 = t[0]; vw = np.interp(t, d['odom_t'], d['odom_v'])
    st = np.interp(t, d['drive_t'], d['drive'][:, 0]); cmdv = np.interp(t, d['drive_t'], d['drive'][:, 1])
    m = (C['clear'] < 0.03) & (vw > 0.3)
    idx = np.flatnonzero(m); ev = []
    if len(idx):
        g = np.split(idx, np.flatnonzero(np.diff(idx) > 8) + 1)
        for e in g:
            a, b = e[0], e[-1]; j = e[np.argmin(C['clear'][e])]
            w = slice(max(0, a - 40), a + 1)
            ev.append((t[a] - t0, (t[b] - t[a]), C['clear'][j], 'L' if C['side'][j] > 0 else 'R', C['cx'][j], vw[a], vw[w].max(), st[w].min(), st[w].max(), cmdv[a]))
    print('==', name, 'events', len(ev))
    for e in ev:
        print('  t %6.2f dur %.2f clr %.3f side %s x %+.2f | wheel v %.2f (1s max %.2f) steer1s %+.2f..%+.2f cmd v %.2f' % e)
