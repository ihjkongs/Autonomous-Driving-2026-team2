"""Slightly deformed copies of a track map for robustness tests: soft wall panels pushed in or out locally, as
happens on race day when cars hit the walls (the organizers rebuild the 12/01 layout, the shape stays, but panels
end up a few cm off). The map is upsampled (default x4, 1.25 cm) so cm-size shifts are representable, then the wall
edge moves along its normal by a smooth bump per dent: + into the track, - away from it.

  python tools/mapping/deform_walls.py QUAL1201 --dmax 0.05 0.10 0.20 --variants 4 --dents 12
writes installation/maps/<NAME>D<cm>v<k>/ (and <NAME>D0v0, upsampled only, as the control)."""
import argparse
import os
import shutil

import cv2
import numpy as np
import yaml
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def deform(occ, res, dmax, n_dents, rng, r_range=(0.4, 1.0)):
    """occ: bool wall mask. Returns the deformed mask and the dents [(row, col, radius m, shift m)]."""
    free = ~occ
    sd = ndimage.distance_transform_edt(free) * res - ndimage.distance_transform_edt(occ) * res  # + in free space
    # the drivable region: the largest free component; dents only on walls bordering it
    lab, n = ndimage.label(free)
    big = lab == (1 + int(np.argmax(ndimage.sum(free, lab, range(1, n + 1)))))
    edge = occ & ndimage.binary_dilation(big)
    er, ec = np.where(edge)
    disp = np.zeros(occ.shape, np.float32)
    rr, cc = np.mgrid[0:occ.shape[0], 0:occ.shape[1]]
    dents = []
    for _ in range(n_dents):
        k = rng.integers(len(er)); r = rng.uniform(*r_range); a = rng.choice([-1, 1]) * rng.uniform(0.5, 1.0) * dmax
        d2 = ((rr - er[k]) ** 2 + (cc - ec[k]) ** 2) * res ** 2
        bump = np.clip(1 - d2 / r ** 2, 0, None) ** 2  # smooth, zero at radius r
        disp = np.where(np.abs(a * bump) > np.abs(disp), a * bump, disp)
        dents.append((int(er[k]), int(ec[k]), float(r), float(a)))
    out = sd < disp          # wall where the signed distance to the original wall is below the local shift
    out |= occ & ~big & (sd < 0) & (disp >= 0)  # keep everything outside the track solid
    return out, dents


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('--dmax', type=float, nargs='+', default=[0.05, 0.10, 0.20])
    ap.add_argument('--variants', type=int, default=4)
    ap.add_argument('--dents', type=int, default=12)
    ap.add_argument('--up', type=int, default=4)
    ap.add_argument('--seed', type=int, default=0)
    a = ap.parse_args()
    src = os.path.join(ROOT, 'installation', 'maps', a.name)
    spec = yaml.safe_load(open(os.path.join(src, f'{a.name}_map.yaml')))
    im = cv2.imread(os.path.join(src, spec['image']), cv2.IMREAD_GRAYSCALE)
    occ = cv2.resize((im < 128).astype(np.uint8), None, fx=a.up, fy=a.up, interpolation=cv2.INTER_NEAREST).astype(bool)
    res = spec['resolution'] / a.up
    rng = np.random.default_rng(a.seed)
    jobs = [(0.0, 0)] + [(d, k) for d in a.dmax for k in range(a.variants)]
    for d, k in jobs:
        out, dents = deform(occ, res, d, a.dents, rng) if d > 0 else (occ, [])
        nm = f'{a.name}D{int(round(d * 100))}v{k}'
        dst = os.path.join(ROOT, 'installation', 'maps', nm)
        os.makedirs(dst, exist_ok=True)
        cv2.imwrite(os.path.join(dst, f'{nm}_map.png'), np.where(out, 0, 255).astype(np.uint8))
        s = dict(spec); s['image'] = f'{nm}_map.png'; s['resolution'] = res
        yaml.safe_dump(s, open(os.path.join(dst, f'{nm}_map.yaml'), 'w'))
        for f in os.listdir(src):
            if f.endswith('.csv'):
                shutil.copy(os.path.join(src, f), os.path.join(dst, f.replace(a.name, nm)))
        moved = np.mean(out != occ)
        print(f'{nm}: {len(dents)} dents, shift max {max([abs(x[3]) for x in dents], default=0):.3f} m, changed pixels {moved:.4f}')


if __name__ == '__main__':
    main()
