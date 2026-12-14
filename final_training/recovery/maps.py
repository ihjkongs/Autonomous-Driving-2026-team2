"""Generate 20/5/5 maps with accessible, closed-ended false branches.

All maps share the qualifying raster bounds. Old maps and runs are never edited.
Mirroring or reversing alone is not counted as a new layout.
"""
import json
import math
from pathlib import Path

import cv2
import numpy as np
import yaml

from common import ROOT, SRC, atomic_json, sha
from preview_dead_end_maps import rounded_loop, pixels, draw_tube


def topology(image):
    components = cv2.connectedComponents((image > 0).astype(np.uint8), 8)[0] - 1
    _, hierarchy = cv2.findContours(image, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    holes = 0 if hierarchy is None else sum(h[3] >= 0 for h in hierarchy[0])
    return int(components), int(holes)


def freeze_assets(output):
    """Pin geometry, route, branch labels and split together before collection."""
    output = Path(output)
    files = [output/'manifest.json']
    for d in sorted(output.glob('recovery_*_*')):
        if d.is_dir():
            files.extend([d/'design.json', d/(d.name+'_map.yaml'),
                          d/(d.name+'_map.png'), d/(d.name+'_centerline.csv')])
    hashes = {str(p.relative_to(output)): sha(p) for p in files}
    path = output/'ASSET_HASHES.json'
    if path.exists():
        if json.loads(path.read_text()) != hashes:
            raise ValueError('Frozen recovery map/route/branch/split assets changed')
    else:
        atomic_json(path, hashes)
    return sha(path)


def generate(output, counts=(20, 5, 5), seed=261214):
    output = Path(output).resolve()
    if any(output == p or p in output.parents for p in (ROOT/'maps', ROOT/'runs')):
        raise ValueError('New maps must not overwrite the frozen experiment')
    manifest = output/'manifest.json'
    if manifest.exists():
        old = json.loads(manifest.read_text())
        if old['counts'] != dict(zip(('train', 'dev', 'test'), counts)) or old['seed'] != seed:
            raise ValueError('Existing manifest has a different protocol')
        for m in old['maps']:
            if sha(output/m['name']/(m['name']+'_map.png')) != m['image_sha256']:
                raise ValueError('Existing map image changed')
        return old
    if output.exists() and any(output.iterdir()):
        raise ValueError('Use an empty map directory; partial assets are not silently overwritten')
    output.mkdir(parents=True, exist_ok=True)
    source = SRC/'installation/maps/Qualifying_20261201'
    md = yaml.safe_load((source/'Qualifying_20261201_map.yaml').read_text())
    original = cv2.imread(str(source/md['image']), 0)
    c = np.loadtxt(source/'Qualifying_20261201_centerline.csv', delimiter=',')
    floor = float(c[:, 2:4].sum(1).min())
    rng = np.random.default_rng(seed)
    records, hashes = [], set()
    for split, count in zip(('train', 'dev', 'test'), counts):
        for index in range(count):
            for attempt in range(2000):
                x0, x1 = rng.uniform(.45, 1.0), rng.uniform(16.6, 17.2)
                bottom, top = rng.uniform(-5.25, -4.95), rng.uniform(.9, 1.3)
                right, left = rng.uniform(11.0, 12.9), rng.uniform(6.7, 8.6)
                ceiling = rng.uniform(-2.45, -1.85)
                radius = rng.uniform(.72, .94)
                vertices = [(x0, top), (x1, top), (x1, bottom), (right, bottom),
                            (right, ceiling), (left, ceiling), (left, bottom), (x0, bottom)]
                route, corners = rounded_loop(vertices, radius)
                reverse = bool(rng.integers(2))
                base = np.zeros_like(original)
                width = rng.uniform(.98, 1.14)
                draw_tube(base, np.r_[route, route[:1]], width, md)
                image = base.copy()
                branches = []
                desired_count = int(rng.integers(2, 6))
                for corner_id in rng.permutation(len(corners)):
                    corner = corners[corner_id]
                    mouth = np.asarray(corner['exit'] if reverse else corner['entry'])
                    direction = -np.asarray(corner['outgoing']) if reverse else np.asarray(corner['incoming'])
                    for _ in range(15):
                        length = rng.uniform(1.45, 2.8)
                        tip = mouth + direction*length
                        pts = np.linspace(mouth, tip, int(math.ceil(length/.04))+1)
                        p = pixels(pts, md, len(image))
                        # After the mouth, no second connection to the original road.
                        # The branch mouth intentionally overlaps the rounded turn.
                        far = p[np.linalg.norm(pts-mouth, axis=1) > radius+.70]
                        if not len(far):
                            continue
                        h, w = image.shape
                        if ((p[:, 0] < 13) | (p[:, 0] >= w-13) |
                            (p[:, 1] < 13) | (p[:, 1] >= h-13)).any():
                            continue
                        if base[far[:, 1], far[:, 0]].any():
                            continue
                        candidate = image.copy()
                        branch_width = rng.uniform(.96, 1.10)
                        draw_tube(candidate, pts, branch_width, md)
                        if topology(candidate) != (1, 1):
                            continue
                        beyond = pixels([tip+.72*direction], md, h)[0]
                        if not (0 <= beyond[0] < w and 0 <= beyond[1] < h):
                            continue
                        if candidate[beyond[1], beyond[0]]:
                            continue
                        image = candidate
                        branches.append(dict(id='D%d' % (len(branches)+1), mouth=mouth.tolist(),
                            tip=tip.tolist(), direction=direction.tolist(), length_m=length,
                            nominal_width_m=branch_width, terminal_wall_checked=True,
                            correct_exit=corner['entry'] if reverse else corner['exit']))
                        break
                    if len(branches) >= desired_count:
                        break
                if len(branches) < 2 or topology(image) != (1, 1):
                    continue
                if reverse:
                    route = route[::-1].copy()
                distance = cv2.distanceTransform(image, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)*md['resolution']
                p = pixels(route, md, len(image))
                widths = distance[p[:, 1], p[:, 0]]
                if 2*widths.min() < floor:
                    continue
                import hashlib
                digest = hashlib.sha256(image.tobytes()).hexdigest()
                if digest in hashes:
                    continue
                hashes.add(digest)
                break
            else:
                raise RuntimeError('Could not construct valid map %s %s' % (split, index))
            name = 'recovery_%s_%02d' % (split, index+1)
            dest = output/name
            dest.mkdir()
            cv2.imwrite(str(dest/(name+'_map.png')), image)
            (dest/(name+'_map.yaml')).write_text(yaml.safe_dump(dict(md, image=name+'_map.png'), sort_keys=False))
            np.savetxt(dest/(name+'_centerline.csv'), np.c_[route, widths, widths], delimiter=',', fmt='%.6f')
            meta = dict(name=name, split=split, branches=branches, canvas_shape=list(image.shape),
                minimum_width_m=float(2*widths.min()), reference_width_m=floor,
                reverse_route=reverse, unique_geometry_sha256=digest,
                image_sha256=sha(dest/(name+'_map.png')), free_components=1, infield_holes=1,
                physical_vehicle_validated=False, expert_validated=False)
            atomic_json(dest/'design.json', meta)
            records.append(meta)
    result = dict(seed=seed, counts=dict(zip(('train', 'dev', 'test'), counts)), maps=records,
        source_map='Qualifying_20261201', scope='Geometry only; driving qualification is separate')
    atomic_json(manifest, result)
    gallery(output, result)
    return result


def gallery(output, manifest):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    output = Path(output)
    for split in ('train', 'dev', 'test'):
        rows = [r for r in manifest['maps'] if r['split'] == split]
        fig, axes = plt.subplots(math.ceil(len(rows)/2), 2, figsize=(15, 2.8*math.ceil(len(rows)/2)), squeeze=False)
        for ax in axes.flat:
            ax.axis('off')
        for ax, row in zip(axes.flat, rows):
            name = row['name']
            md = yaml.safe_load((output/name/(name+'_map.yaml')).read_text())
            im = cv2.imread(str(output/name/md['image']), 0)
            x, y = md['origin'][:2]; r = md['resolution']
            ax.imshow(im, cmap='gray', origin='upper', extent=(x, x+im.shape[1]*r, y, y+im.shape[0]*r))
            line = np.loadtxt(output/name/(name+'_centerline.csv'), delimiter=',')
            ax.plot(line[:, 0], line[:, 1], color='#39a874', lw=1)
            for b in row['branches']:
                q = np.asarray([b['mouth'], b['tip']])
                ax.plot(q[:, 0], q[:, 1], color='#ff8c42', lw=2)
                ax.text(*q[-1], b['id'], color='red', fontsize=8)
            ax.set_title('%s / %d dead ends' % (name, len(row['branches'])), fontsize=10)
        fig.tight_layout()
        fig.savefig(output/('gallery_%s.png' % split), dpi=110)
        plt.close(fig)
