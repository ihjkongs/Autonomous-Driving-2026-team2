"""lead_track.py output -> the label file opp_replay.py reads (read only). usage: lead_labels.py LEAD.npz BAG T0 T1 OUT.npz"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
L = np.load(sys.argv[1])['L']; d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), sys.argv[2])); st = d['scan_t'] - d['scan_t'][0]; R = []; idx = []
for r in L[np.isfinite(L[:, 10]) & (L[:, 0] > float(sys.argv[3])) & (L[:, 0] < float(sys.argv[4]))]:
    c, s = np.cos(r[5]), np.sin(r[5]); dx, dy = r[10] - r[3], r[11] - r[4]; x = c * dx + s * dy; y = -s * dx + c * dy
    R.append([r[0], r[1], r[6], r[17], np.hypot(x, y), np.degrees(np.arctan2(y, x)), max(r[16], .13), 0, r[7]]); idx.append(int(np.argmin(abs(st - r[0]))))
np.savez(sys.argv[5], R=np.array(R), idx=np.array(idx)); print(len(R), 'frames')
