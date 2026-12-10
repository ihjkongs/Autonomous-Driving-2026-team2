"""Slightly deformed copies of a track map for robustness tests: soft wall panels pushed in or out locally, as
happens on race day when cars hit the walls (the organizers rebuild the 12/01 layout, the shape stays, but panels
end up a few cm off). The map is upsampled (default x4, 1.25 cm) so cm-size shifts are representable, then the wall
edge moves along its normal by a smooth bump per dent: + into the track, - away from it.

  python tools/mapping/deform_walls.py QUAL1201 --dmax 0.05 0.10 0.20 --variants 4 --dents 12
writes installation/maps/<NAME>D<cm>v<k>/ (and <NAME>D0v0, upsampled only, as the control).

  python tools/mapping/deform_walls.py QUAL1201 --pool 16 --up 2 --raceline <csv>
training pool (v9): <NAME>S<k> small (12 dents +-10 cm) and <NAME>L<k> large (12 dents +-20 cm plus 1-2 panels
pushed 0.15-0.7 m into the track so that the panel face ends 0.15 m short of to 0.30 m past the line, half of them where the line is slow, like the 12/07 start hairpin; a panel may cover
the line), each keeping a free interval of at least min(width before the panels, --min_gap) at every line point."""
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


def deform_pool(occ, res, origin, line, rng, dmax, n_dents, n_panels, depth_rng, min_gap, slow_v=4.0):
    """deform() plus panels; a panel shrinks (x0.8, up to 8 times, else dropped) until the corridor across every line
    point is >= min(its width before the panels, min_gap)."""
    out, dents = deform(occ, res, dmax, n_dents, rng) if n_dents else (occ.copy(), [])
    H, W = out.shape
    def to_rc(x, y):
        return np.clip((H - 1 - (y - origin[1]) / res).astype(int), 0, H - 1), np.clip(((x - origin[0]) / res).astype(int), 0, W - 1)
    import sys; sys.path.insert(0, ROOT)
    from racing.mpc_expert import wall_bounds
    def corridor(m):  # free width at every line point (the MPC teacher's interval; a wall over the line is allowed)
        hi, lo = wall_bounds(line, occ=m, res=res, origin=origin)
        return hi - lo, hi, -lo
    panels = []
    base = corridor(out)[0]  # panels may narrow the corridor only down to min(this, min_gap)
    for _ in range(n_panels):
        slow = np.where(line.v < slow_v)[0]
        j = int(rng.choice(slow)) if (len(slow) and rng.random() < 0.5) else int(rng.integers(line.n))
        sgn = float(rng.choice([-1.0, 1.0]))
        _, hl, hr = corridor(out)
        side = max(hl[j] if sgn > 0 else hr[j], 0.0)
        cx = line.x[j] - np.sin(line.psi[j]) * sgn * (side + 0.02); cy = line.y[j] + np.cos(line.psi[j]) * sgn * (side + 0.02)
        cr, cc = to_rc(np.array([cx]), np.array([cy]))
        # depth_rng: where the panel's face ends relative to the line (- short of it, + past it), like the 12/07
        # start hairpin whose wall end reached ~0.3 m over the 12/01 line; 0.15-0.7 m of push
        rf = rng.uniform(*r_flat_default); depth = float(np.clip(side + rng.uniform(*depth_rng), 0.15, 0.7))
        free = ~out
        _, (ir, ic) = ndimage.distance_transform_edt(free, return_indices=True)
        dw = np.hypot(ir - cr[0], ic - cc[0]) * res            # nearest wall pixel's distance to the panel centre
        prof = np.where(dw < rf, 1.0, np.clip(1 - ((dw - rf) / 0.15) ** 2, 0, None) ** 2)
        sd = ndimage.distance_transform_edt(free) * res
        for _try in range(8):
            cand = out | (free & (sd < depth * prof))
            if np.all(corridor(cand)[0] >= np.minimum(base, min_gap) - 1e-6):
                out = cand; panels.append((float(line.s[j]), sgn, round(rf, 2), round(depth, 3))); break
            depth *= 0.8
    return out, dents, panels


r_flat_default = (0.25, 0.45)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('--dmax', type=float, nargs='+', default=[0.05, 0.10, 0.20])
    ap.add_argument('--variants', type=int, default=4)
    ap.add_argument('--dents', type=int, default=12)
    ap.add_argument('--up', type=int, default=4)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--pool', type=int, default=0, help='training pool: this many small and this many large maps')
    ap.add_argument('--raceline', default=None, help='line for the pool panels and the corridor check')
    ap.add_argument('--min_gap', type=float, default=0.8)
    a = ap.parse_args()
    src = os.path.join(ROOT, 'installation', 'maps', a.name)
    spec = yaml.safe_load(open(os.path.join(src, f'{a.name}_map.yaml')))
    im = cv2.imread(os.path.join(src, spec['image']), cv2.IMREAD_GRAYSCALE)
    occ = cv2.resize((im < 128).astype(np.uint8), None, fx=a.up, fy=a.up, interpolation=cv2.INTER_NEAREST).astype(bool)
    res = spec['resolution'] / a.up
    rng = np.random.default_rng(a.seed)
    if a.pool:
        import sys; sys.path.insert(0, ROOT)
        from racing.obs import Raceline
        line = Raceline(a.raceline)
        for kind, k in [(t, k) for t in 'SL' for k in range(a.pool)]:
            if kind == 'S':
                out, dents, panels = deform_pool(occ, res, spec['origin'], line, rng, 0.10, a.dents, 0, None, a.min_gap)
            else:
                out, dents, panels = deform_pool(occ, res, spec['origin'], line, rng, 0.20, a.dents, int(rng.integers(1, 3)), (-0.15, 0.30), a.min_gap)
            nm = f'{a.name}{kind}{k}'
            dst = os.path.join(ROOT, 'installation', 'maps', nm); os.makedirs(dst, exist_ok=True)
            cv2.imwrite(os.path.join(dst, f'{nm}_map.png'), np.where(out, 0, 255).astype(np.uint8))
            s = dict(spec); s['image'] = f'{nm}_map.png'; s['resolution'] = res
            yaml.safe_dump(s, open(os.path.join(dst, f'{nm}_map.yaml'), 'w'))
            for f in os.listdir(src):
                if f.endswith('.csv'):
                    shutil.copy(os.path.join(src, f), os.path.join(dst, f.replace(a.name, nm)))
            print(f'{nm}: dents {len(dents)}, panels (s, side, r, depth) {panels}', flush=True)
        return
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
