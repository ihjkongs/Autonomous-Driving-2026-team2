import pickle, numpy as np
d = pickle.load(open('c3.pkl', 'rb')); C = pickle.load(open('c3_clear.pkl', 'rb'))
t = d['scan_t']; t0 = t[0]; dt_ = d['drive_t']; st = d['drive'][:, 0]; cv = d['drive'][:, 1]
vw_d = np.interp(dt_, d['odom_t'], d['odom_v'])
ev = [48.75, 63.97, 65.78, 80.70, 81.90, 98.20, 112.07, 113.20, 114.98, 129.78, 131.18, 146.00, 147.93]
for e in ev:
    te = t0 + e
    w = (dt_ > te - 3) & (dt_ <= te)
    hi = np.flatnonzero(w & (abs(st) > 0.40))
    first = dt_[hi[0]] if len(hi) else np.nan
    # last time before contact where |st|<0.25 (start of this hard-steer episode)
    lo = np.flatnonzero(w & (abs(st) < 0.25) & (dt_ < te))
    seg_start = dt_[lo[-1]] if len(lo) else np.nan
    hi2 = np.flatnonzero((dt_ > seg_start) & (dt_ <= te) & (abs(st) > 0.40))
    f2 = dt_[hi2[0]] if len(hi2) else np.nan
    print('contact %6.2f | first |u|>0.40 in prev 3s: %.2fs before (v %.2f) | this episode |u|>0.40 started %.2fs before, v then %.2f' % (
        e, te - first, np.interp(first, dt_, vw_d) if np.isfinite(first) else np.nan, te - f2, np.interp(f2, dt_, vw_d) if np.isfinite(f2) else np.nan))
