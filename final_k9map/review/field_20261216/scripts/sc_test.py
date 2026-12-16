import sys, pickle, numpy as np
sys.path.insert(0, '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/overlay/files/src/f1tenth')
import mzK_steercap as SC
g = SC.SteerCap()
assert g.raw(0.0) == float('inf') and g.raw(0.30) == float('inf') and g.raw(0.42) == 1.8 and g.raw(-0.48) == 1.8
assert abs(g.raw(0.36) - 2.4) < 1e-9, g.raw(0.36)
assert g.raw(float('nan')) == 1.8
c = [g.update(u, t) for u, t in ((0.0, 0), (0.45, 0.1), (0.0, 0.5), (0.0, 0.71), (0.0, 0.8))]
assert c[0] == float('inf') and c[1] == 1.8 and c[2] == 1.8 and c[3] == float('inf'), c
assert g.n_engage == 1
try: SC.SteerCap(u0=0.5); raise SystemExit('no error')
except ValueError: pass
class FakeLim: v = 3.0
class FakeP:
    lim = FakeLim()
    def __call__(self, obs, vin, raw, ctx): return 0.46, 2.9
    def bind(self, core, ctx): pass
W = SC.CapWrap(FakeP(), None)
s, v = W(None, 2.5, None, {})
assert (s, v) == (0.46, 1.8) and FakeP.lim.v == 1.8 and W.n_cap == 1
print('unit OK')
# bag replay on field bags: cap applied vs commanded speed, at contacts
for name in ('c3', 'c5', 'k838_1215', 'k9q1214', 'survey1215'):
    d = pickle.load(open(name + '.pkl', 'rb')); t = d['drive_t']; st = d['drive'][:, 0]; sp = d['drive'][:, 1]
    for tag in ('sc18', 'sc16', 'sc20', 'sc18w'):
        g = SC.SteerCap(**SC.VARIANTS[tag]); cap = np.array([g.update(u, tt - t[0]) for u, tt in zip(st, t)])
        mv = sp > 0.3; dtt = np.r_[np.diff(t), 0.02]
        lowered = mv & (cap < sp)
        print('%-11s %-6s engage %3d  time capped %.1f s of %.1f s moving (%.0f%%)  mean drop when capped %.2f m/s' % (
            name, tag, g.n_engage, dtt[lowered].sum(), dtt[mv].sum(), 100 * dtt[lowered].sum() / max(dtt[mv].sum(), 1e-9), np.mean((sp - cap)[lowered]) if lowered.any() else 0))
