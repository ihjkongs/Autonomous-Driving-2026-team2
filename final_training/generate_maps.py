"""50/10/20 closed, nonbranching tracks inside the measured qualifying-map canvas."""
import argparse
import json
import math
from pathlib import Path
import importlib.util

from common import ROOT, SRC, UPSTREAM, MAPS, atomic_json, sha
import numpy as np
import cv2
import yaml
from scipy.spatial import cKDTree

spec = importlib.util.spec_from_file_location('upstream_mapgen', UPSTREAM / '.local/hj/disposable/261204/final2/mapgen.py')
MG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MG)


def source_geometry():
    d = SRC / 'installation/maps/Qualifying_20261201'
    md = yaml.safe_load((d / 'Qualifying_20261201_map.yaml').read_text())
    image = cv2.imread(str(d / md['image']), 0)
    c = np.loadtxt(d / 'Qualifying_20261201_centerline.csv', delimiter=',')
    return md, image, c


def build(rng, index):
    # New combinations of inward peninsulas, adjacent lanes and chicanes; no intersections.
    W, H = rng.uniform(16.8, 18.2), rng.uniform(5.4, 6.5)
    radii = rng.uniform(.68, 1.05, 4)
    primitives = []
    features = []
    for side, span in enumerate((W, H, W, H)):
        available = span - radii[side-1] - radii[side]
        pieces = []
        if side in (0, 2):
            n = int(rng.integers(1, 4))
            for _ in range(n):
                if rng.random() < .78:
                    rh, r1 = rng.uniform(.61, .90), rng.uniform(.62, .88)
                    deep = index % 5 in (1, 2, 4)
                    depth = rng.uniform(1.8 if deep else .65, min(4.0 if deep else 2.35, H-1.8))
                    narrow=index%5 in (0,3)
                    low,high=(.78,.96) if narrow else (.94,1.18)
                    f, length = MG.finger(1, depth, rh, r1, rng.uniform(low, high), rng.uniform(low, high))
                    tag = dict(kind='inward_hairpin', side=side, depth=depth)
                else:
                    f, length = MG.chicane(rng.uniform(.3, .75), rng.uniform(.95, 1.6), rng.uniform(.95, 1.25))
                    tag = dict(kind='chicane', side=side)
                if sum(p[1] for p in pieces) + length < available-1.5:
                    pieces.append((f, length, tag))
        elif rng.random() < .45 and available > 3.8:
            f, length = MG.chicane(rng.uniform(.2, .45), rng.uniform(.85, 1.15), 1.1)
            if length < available-1.:
                pieces.append((f, length, dict(kind='end_chicane', side=side)))
        gap = available - sum(p[1] for p in pieces)
        gaps = rng.dirichlet(np.full(len(pieces)+1, 2.0))*gap
        for j, (f, _, tag) in enumerate(pieces):
            primitives.append(('S', gaps[j], rng.uniform(1.05, 1.5)))
            primitives.extend(f)
            features.append(tag)
        primitives.extend([('S', gaps[-1], rng.uniform(1.05, 1.5)), ('A', radii[side], 90, rng.uniform(1.15, 1.5))])
    P, w, _, end = MG.turtle(primitives)
    if np.hypot(*end[:2]) > .06:
        return None
    w = MG.smooth_w(w)
    md, image, original = source_geometry()
    target_span = np.ptp(original[:, :2], axis=0)
    scale = target_span / np.ptp(P, axis=0)
    if min(scale) < .85 or max(scale) > 1.35:
        return None
    P *= scale
    P += original[:, :2].min(0) - P.min(0)
    # Physical rotation/mirroring augmentation does not count as a separate map.
    if index % 2:
        P[:, 1] = original[:, 1].min()+original[:, 1].max()-P[:, 1]
        P = P[::-1].copy(); w = w[::-1].copy()
    if index % 3 == 0:
        P = P[::-1].copy(); w = w[::-1].copy()
    p = P[::7]; ww = w[::7]
    ds = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    length = ds[-1]+np.linalg.norm(p[-1]-p[0])
    # Road tubes must not join nonlocal branches, including centerline-adjacent false gaps.
    pairs = cKDTree(p).query_pairs(1.75)
    for i, j in pairs:
        sep = min(abs(ds[j]-ds[i]), length-abs(ds[j]-ds[i]))
        if sep > 3.0 and np.linalg.norm(p[i]-p[j]) < (ww[i]+ww[j])/2+.16:
            return None
    if not 55 < length < 110 or len(features) < 2:
        return None
    return P, w, features, scale


def render(name, P, w, features, scale, split, seed):
    md, source, c = source_geometry()
    image = np.zeros_like(source)
    r = md['resolution']; origin = np.array(md['origin'][:2]); h = image.shape[0]
    pix = np.rint((P-origin)/r).astype(int)
    pix[:, 1] = h-1-pix[:, 1]
    for p, width in zip(pix, w):
        cv2.circle(image, tuple(p), max(1, int(math.ceil(width/2/r))), 255, -1)
    contours, hierarchy = cv2.findContours(image, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None or len(contours) != 2:
        return None  # One connected road annulus, no shortcuts/intersections/tiny holes.
    distance = cv2.distanceTransform(image, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)*r
    min_width = 2*distance[pix[:, 1], pix[:, 0]].min()
    original_min_width = float((c[:, 2]+c[:, 3]).min())
    if min_width < original_min_width-.001:
        return None
    if image[0].any() or image[-1].any() or image[:, 0].any() or image[:, -1].any():
        return None
    d = MAPS/name; d.mkdir(parents=True, exist_ok=False)
    cv2.imwrite(str(d/(name+'_map.png')), image)
    config = {k: md[k] for k in ('resolution', 'origin', 'negate', 'occupied_thresh', 'free_thresh', 'width')}
    config['image'] = name+'_map.png'
    (d/(name+'_map.yaml')).write_text(yaml.safe_dump(config, sort_keys=False))
    # Widths are measured from the raster, rather than nominal drawing radii.
    ids = np.arange(0, len(P), 7)
    widths = distance[pix[ids, 1], pix[ids, 0]]
    np.savetxt(d/(name+'_centerline.csv'), np.c_[P[ids], widths, widths], delimiter=',', fmt='%.6f')
    length = float(np.linalg.norm(np.roll(P, -1, axis=0)-P, axis=1).sum())
    meta = dict(name=name, split=split, seed=seed, features=features,
                length_m=length, minimum_centerline_width_m=float(min_width),
                reference_minimum_width_m=original_min_width, canvas_shape=list(image.shape),
                resolution_m=r, origin=md['origin'], affine_scale=scale.tolist(),
                single_road_component=True, single_infield_hole=True,
                image_sha256=sha(d/(name+'_map.png')))
    atomic_json(d/'provenance.json', meta)
    return meta


def generate():
    MAPS.mkdir(exist_ok=True)
    result = []
    for split, count, seed in [('train', 50, 26121301), ('dev', 10, 26121302), ('test', 20, 26121303)]:
        rng = np.random.default_rng(seed)
        existing = sorted(MAPS.glob('final_'+split+'_*'))
        for d in existing:
            result.append(json.loads((d/'provenance.json').read_text()))
        k = len(existing); attempts = 0
        while k < count and attempts < 50000:
            attempts += 1
            sample = build(rng, k)
            if sample is None:
                continue
            name = 'final_%s_%03d' % (split, k+1)
            meta = render(name, *sample, split, seed)
            if meta is None:
                continue
            # Reject identical raster geometry across ALL splits.
            if meta['image_sha256'] in {p['image_sha256'] for p in result}:
                raise RuntimeError('Duplicate geometry found; refusing split contamination')
            result.append(meta); k += 1
            atomic_json(MAPS/'manifest.partial.json', result)
            print(split, k, 'attempts', attempts, 'length', round(meta['length_m'], 1), flush=True)
        if k != count:
            raise RuntimeError('Could only generate %d/%d maps for %s' % (k, count, split))
    manifest = dict(maps=result, counts={s: sum(p['split']==s for p in result) for s in ('train', 'dev', 'test')},
                    source='Qualifying_20261201', training_count=50,
                    split_rule='Independent fixed generator seeds; no test results used for candidate selection.',
                    caveat='Raster geometry tests; neither physical-course measurement nor arbitrary-map guarantee.')
    atomic_json(MAPS/'manifest.json', manifest)
    import matplotlib.pyplot as plt
    for split in ('train', 'dev', 'test'):
        selected = [p for p in result if p['split']==split]
        cols=5; rows=math.ceil(len(selected)/cols)
        fig, axes=plt.subplots(rows, cols, figsize=(16, rows*1.75), squeeze=False)
        for ax, p in zip(axes.flat, selected):
            a=cv2.imread(str(MAPS/p['name']/(p['name']+'_map.png')), 0)
            ax.imshow(a, cmap='gray'); ax.set_title(p['name']+' / %.0fm'%p['length_m'], fontsize=8);ax.axis('off')
        for ax in list(axes.flat)[len(selected):]:ax.axis('off')
        fig.tight_layout();fig.savefig(MAPS/('gallery_'+split+'.png'), dpi=130);plt.close(fig)
    return manifest


if __name__ == '__main__':
    generate()
