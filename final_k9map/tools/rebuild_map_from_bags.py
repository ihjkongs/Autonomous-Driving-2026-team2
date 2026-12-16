#!/usr/bin/env python3
"""Correct the final outer map with today's field LiDAR (laptop, no driving sim; bags and the original map are read only).
Scans of slow drives are placed with the map-matched poses (lap_profile.py OUT=), each 1.25 cm cell counts the beams that pass it and the beams that
ended at or up to 25 cm before it (blocked); it is free when more pass, so the wall surface is the median hit, not the farthest one;
only a band around the original walls may change. Output cells (same 5 cm grid, origin and size) are walls when at least half of the cell is.
usage: rebuild_map_from_bags.py OUT_DIR NAME TRACK.npz:BAG [TRACK.npz:BAG ...]"""
import sys, os, json, hashlib, shutil, numpy as np
from PIL import Image
from scipy.ndimage import label, distance_transform_edt as edt
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path[:0] = [R + '/review/field_20261216/scripts', R + '/tools']
import localize as Z
OLD = 'FinalIsland_20261215_out'; SRC = R + '/overlay/files/src/f1tenth/installation/maps/' + OLD + '/'
out, name = sys.argv[1:3]; os.makedirs(out, exist_ok=False); occ = np.asarray(Z.im) <= 128; H, W = occ.shape; f = 4; r_ = Z.RES / f; P = np.zeros((H * f, W * f), np.int32); N = np.zeros_like(P); used = {}
for a in sys.argv[3:]:
    npz, b = a.split(':'); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); n = 0
    g = A[:, 6] < .025; A = A[g & (A[:, 10] > .5) & (A[:, 10] < 3.2)]
    for q in A:
        r = d['scan'][np.argmin(abs(t - q[0]))].astype(float); m = np.isfinite(r) & (r > .08) & (r < 5.); an = q[5] + th[m]; r = r[m]; c, s = np.cos(an), np.sin(an)
        L = np.arange(.05, 5.3, r_); ii = ((q[4] + L[None] * s[:, None] - Z.OY) / r_).astype(int); jj = ((q[3] + L[None] * c[:, None] - Z.OX) / r_).astype(int); I = (ii >= 0) & (ii < H * f) & (jj >= 0) & (jj < W * f)
        G = I & (L[None] < r[:, None]); B = I & (L[None] >= r[:, None]) & (L[None] < r[:, None] + .25); np.add.at(P, (ii[G], jj[G]), 1); np.add.at(N, (ii[B], jj[B]), 1); n += 1
    used[b] = n; print(b[:34], 'frames used', n, flush=True)
fo = np.kron(occ, np.ones((f, f), bool)); tot = P + N; free = np.where(tot >= 20, P > N, ~fo)
band = (edt(~fo) * r_ < .20) | (edt(fo) * r_ < .20); free = np.where(band, free, ~fo)
# behind the first surface nothing is free: keep the part connected to the old free space of the track
lb, k = label(free); core = np.bincount(lb[(~fo) & free], minlength=k + 1); core[0] = 0; free = lb == core.argmax()
nw = (~free).reshape(H, f, W, f).mean((1, 3)) >= .5; lb, k = label(~nw); c = np.bincount(lb[(~occ) & ~nw], minlength=k + 1); c[0] = 0; nw = lb != c.argmax()
print('cells: old wall %d new wall %d; wall -> free %d, free -> wall %d' % (occ.sum(), nw.sum(), (occ & ~nw).sum(), (~occ & nw).sum()))
Image.fromarray(np.where(nw, 0, 255).astype(np.uint8)[::-1]).save(out + '/%s_map.png' % name); open(out + '/%s_map.yaml' % name, 'w').write(open(SRC + OLD + '_map.yaml').read().replace(OLD, name))
for x in ('centerline.csv', 'route.png'): shutil.copy2(SRC + OLD + '_' + x, out + '/%s_%s' % (name, x))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
json.dump(dict(name=name, base=OLD, base_map_sha256=sha(SRC + OLD + '_map.png'), map_sha256=sha(out + '/%s_map.png' % name), bags=used, wall_to_free=int((occ & ~nw).sum()), free_to_wall=int((~occ & nw).sum()), tool='final_k9map/tools/rebuild_map_from_bags.py', note='walls from 2026-12-16 field LiDAR; centreline (widths) and route mask copied from the base map'), open(out + '/provenance.json', 'w'), indent=1)
