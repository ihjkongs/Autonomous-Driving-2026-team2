import sys, pickle, numpy as np
from collections import Counter
R = pickle.load(open(sys.argv[1], 'rb'))
by = {}
for r in R: by.setdefault(r['name'], {})[r['seed']] = r
def last(r, k=40): return r['T'][-k:]
def cause(r):
    T = r['T']; L = T[-40:]
    bad = [x for x in L if x['mode'] != 'track']
    return ('loc:' + bad[-1]['mode']) if bad else ('perr>0.3' if max(x['perr'] for x in L) > 0.3 else 'clean')
for n in by:
    cr = [r for r in by[n].values() if r['crash']]
    print('%-6s crashes %d  causes %s  wrong_start %d  kind %s  delay %s' % (n, len(cr), dict(Counter(cause(r) for r in cr)),
          sum(r['wrong_start'] for r in cr), dict(Counter(r['kind'] for r in cr)), dict(Counter(r['delay'] for r in cr))))
seeds = sorted(by['BC'])
for n in ('P1300', 'P1464'):
    only = [s for s in seeds if by[n][s]['crash'] and not by['BC'][s]['crash']]
    both = [s for s in seeds if by[n][s]['crash'] and by['BC'][s]['crash']]
    bconly = [s for s in seeds if by['BC'][s]['crash'] and not by[n][s]['crash']]
    print(n, 'only PPO', len(only), 'both', len(both), 'only BC', len(bconly))
print()
print('PPO it1300 crashes, detail (last 1 s):')
for s in seeds:
    r = by['P1300'][s]
    if not r['crash']: continue
    T = r['T']; L = T[-40:]
    modes = Counter(x['mode'] for x in L)
    res = np.array([x['res'] for x in L]); w = np.array([x['wobs'] for x in L])
    print(' seed %d BCcrash %d t %4d s %5.1f v %.2f vline %.2f perr max %.2f q min %.2f modes %s ws %d delay %d | res |steer| %.3f speed %+.3f | wobs max %.1f true w max %.1f' % (
        s, by['BC'][s]['crash'], T[-1]['t'], T[-1]['s'], T[-1]['v'], T[-1]['vline'], max(x['perr'] for x in L), min(x['q'] for x in L), dict(modes),
        r['wrong_start'], r['delay'], np.abs(res[:, 0]).mean(), res[:, 1].mean(), np.abs(w).max(), max(abs(x['w']) for x in L)))
# residual behaviour by loc mode, over all steps
print()
for n in ('P1300', 'P1464'):
    allT = [x for r in by[n].values() for x in r['T']]
    for m in ('track', 'glitch', 'stale', 'lost'):
        X = [x for x in allT if x['mode'] == m]
        if not X: continue
        res = np.array([x['res'] for x in X])
        print('%-6s mode %-6s steps %6d  res |steer| %.3f  speed mean %+.3f  |speed| %.3f   speed v %.2f' % (n, m, len(X), np.abs(res[:, 0]).mean(), res[:, 1].mean(), np.abs(res[:, 1]).mean(), np.mean([x['v'] for x in X])))
for n in by:
    allT = [x for r in by[n].values() for x in r['T']]
    for m in ('track', 'lost'):
        X = [x for x in allT if x['mode'] == m]
        print('%-6s mode %-6s mean speed %.2f  speed-vline %+.2f' % (n, m, np.mean([x['v'] for x in X]), np.mean([x['v'] - x['vline'] for x in X])))
