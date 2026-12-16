#!/usr/bin/env python3
"""Outer-route map with the walls as they were in given drives (laptop, no driving sim; bags and maps are read only). Same ray votes as make_sc_maps.py, starting from FinalIsland_20261216_out; frames whose place
disagrees with the driven distance are left out.   usage: make_drive_map.py OUT_MAPS_DIR SUFFIX NOTE TRACK.npz:BAG [TRACK.npz:BAG ...]"""
import sys, os, io, json, shutil, contextlib, numpy as np
from pathlib import Path
from PIL import Image
from scipy.ndimage import label, distance_transform_edt as edt
T = Path(__file__).resolve().parent; sys.path.insert(0, str(T)); sys.path.insert(0, str(T.parent / 'review/field_20261216/scripts')); import field_contact_check as F
DAY = 'FinalIsland_20261216_out'; MAPS = T.parent / 'overlay/files/src/f1tenth/installation/maps'; RES, OX, OY, f = .05, -19.275, -2.025, 4; r_ = RES / f
out, suf, note = sys.argv[1:4]; day = np.asarray(Image.open(MAPS / DAY / (DAY + '_map.png')).convert('L'))[::-1] > 128; H, W = day.shape; dayf = np.kron(day, np.ones((f, f), bool)); P = np.zeros(H * f * W * f, np.int32); Q = np.zeros_like(P); L = np.arange(.05, 5.3, r_); n = 0
a0 = sys.argv[4:]; sys.argv = ['zone_pass', a0[0].split(':')[0]]
with contextlib.redirect_stdout(io.StringIO()): import zone_pass as Z
for a in a0:
    tr, bag = a.split(':'); A = np.load(tr)['A']; s = Z.steady_s(A); k = (abs((A[:, 1] - s + Z.L / 2) % Z.L - Z.L / 2) < .6) & (A[:, 6] < .035) & (A[:, 10] > .5) & (A[:, 10] < 5.5); A = A[k]; d = F.load(os.path.expanduser('~/projects/' + bag)); th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); t = d['scan_t'] - d['scan_t'][0]; n += len(A)
    for q in A:
        r = d['scan'][int(np.argmin(abs(t - q[0])))].astype(float); m = np.isfinite(r) & (r > .08) & (r < 5.); an = q[5] + th[m]; r = r[m]; ii = ((q[4] + L[None] * np.sin(an)[:, None] - OY) / r_).astype(int); jj = ((q[3] + L[None] * np.cos(an)[:, None] - OX) / r_).astype(int)
        I = (ii >= 0) & (ii < H * f) & (jj >= 0) & (jj < W * f); G = I & (L[None] < r[:, None]); B = I & (L[None] >= r[:, None]) & (L[None] < r[:, None] + .25); j = ii * (W * f) + jj; P += np.bincount(j[G], minlength=len(P)).astype(np.int32); Q += np.bincount(j[B], minlength=len(Q)).astype(np.int32)
P, Q = P.reshape(H * f, W * f), Q.reshape(H * f, W * f); near = (edt(dayf) * r_ < .35) | (edt(~dayf) * r_ < .35); g = np.where((P + Q >= 12) & near, P > Q, dayf).reshape(H, f, W, f).mean((1, 3)) > .5; lb, k = label(g); c = np.bincount(lb[day & g], minlength=k + 1); c[0] = 0; m = lb == c.argmax()
N = DAY + suf; o = Path(out) / N; o.mkdir(parents=True, exist_ok=False); Image.fromarray(np.where(m, 255, 0).astype(np.uint8)[::-1]).save(o / (N + '_map.png')); [shutil.copyfile(MAPS / DAY / (DAY + x), o / (N + x)) for x in ('_centerline.csv', '_route.png')]; (o / (N + '_map.yaml')).write_text((MAPS / DAY / (DAY + '_map.yaml')).read_text().replace(DAY, N))
(o / 'provenance.json').write_text(json.dumps(dict(name=N, tool='final_k9map/tools/make_drive_map.py', walls=note, drives=[a.split(':')[1] for a in a0], frames=n, day=DAY), indent=1)); print(N, 'frames', n, 'wall->free', int((m & ~day).sum()), 'free->wall', int((~m & day).sum()))
for x in ('', '_e', suf):      # room to the right wall and to the left wall at the first bend, from the centre line
    q = (Path(out) if x == suf else MAPS) / (DAY + x) / (DAY + x + '_map.png'); g = np.kron(np.asarray(Image.open(q).convert('L'))[::-1] > 128, np.ones((4, 4), bool)); c = np.loadtxt(MAPS / DAY / (DAY + '_centerline.csv'), delimiter=',')[:, :2]; t = np.roll(c, -1, 0) - np.roll(c, 1, 0); t /= np.hypot(*t.T)[:, None]; arc = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; R = []
    for s0 in np.arange(2, 13.):
        i = int(np.argmin(abs(arc - s0))); w = [next((v for v in np.arange(0, 3, .0125) if not g[int((c[i, 1] + e * v * t[i, 0] - OY) / r_), int((c[i, 0] - e * v * t[i, 1] - OX) / r_)]), 3.) for e in (-1, 1)]; R.append('%.2f/%.2f' % tuple(w))
    print('%-4s right/left wall from the centre line at s 2..12: %s' % (x or 'day', ' '.join(R)))
