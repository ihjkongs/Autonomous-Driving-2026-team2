"""Early straight: model target and wheel speed by place for each lap, and the close-range stop state (read only). usage: straight_dip.py NAME=BAG=TRACK.npz [...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import start_laps as SL, localize as Z, lap_times as LT, field_contact_check as F
for a in sys.argv[1:]:
    n, b, npz = a.split('='); A = np.load(npz)['A']; d = F.load(os.path.expanduser('~/projects/') + b); z = d['scan_t'][0]; ot, ov = d['odom_t'] - z, d['odom_v']; st = d['scan_t'] - z; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); c = F.GB.connect(d['db'])
    P = F.GB.rows(c, '/agent/prediction'); pt = np.array([x[0] for x in P]) * 1e-9 - z; pv = np.array([F.FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)[:, 1]; stx = {}
    for t, x in F.GB.rows(c, '/agent/assist_status'): s = bytes(x)[8:].split(b'\0')[0].decode(errors='replace'); stx[s] = stx.get(s, 0) + 1
    print('==', n, '| close-range stop states (messages):', stx); G = [43.5, 44.5, 45.5, 46.5, 47.5, 48.5, 49.5, 50.5, 51.9, 52.9, 53.9]; print('   place s         ', ' '.join('%5.1f' % (g % Z.L) for g in G))
    for l, s in LT.segs(b):
        s = min(s, A[-1, 0]); sr = float(np.median([Z.loc(d['scan'][np.argmin(abs(st - (l - x)))].astype(float), th)[0] for x in (.05, .5, 1.)])); g, p, s0, *_ = SL.progress(A, l, s, ot, ov, sr)
        for k in range(int(p[-1] / Z.L) + 1):
            q = [x + k * Z.L for x in G]
            if q[0] < s0 + 3 or q[-1] > p[-1]: continue
            T = [g[np.argmax(p >= x)] for x in q]; print('   t %5.1f target' % T[0], ' '.join('%5.1f' % np.interp(t, pt, pv) for t in T), '| wheel', ' '.join('%4.1f' % np.interp(t, ot, ov) for t in T))
