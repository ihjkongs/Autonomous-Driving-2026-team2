#!/usr/bin/env python3
"""Build K-format route tracks for a multi-route map (laptop tool; no simulation).

    python route_centerline.py SPEC.json PROJECTS_ROOT OUT_MAPS_DIR [--figure PNG]

For each route in SPEC it writes OUT_MAPS_DIR/<NAME>/:
  <NAME>_map.png        byte copy of the source map_sim.png (simulator/LiDAR map; every branch stays open)
  <NAME>_map.yaml       resolution/origin of the source + image name + median width (Qualifying format)
  <NAME>_centerline.csv x, y, w_right, w_left (same convention as Qualifying_20261201)
  <NAME>_route.png      route mask = free space minus this route's virtual walls (planning/route checks only)
  provenance.json       inputs, hashes, checks

The reference follows prepare_qualifying_track.py (median of real loops -> smoothing -> centering away
from walls within +-0.3 m -> normal-direction widths). Differences: the clearance used for centering and
widths is computed on the route mask, and the lap start is moved to the shared start gate.
"""
import argparse, hashlib, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d, map_coordinates, distance_transform_edt, label
from scipy.optimize import minimize


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_yaml(path):
    spec = {}
    lines = Path(path).read_text().splitlines()
    for line in lines:
        if ':' in line and not line.startswith(' '):
            k, v = line.split(':', 1); spec[k.strip()] = v.strip()
    origin = [float(x) for x in spec['origin'].strip('[]').split(',')]
    return dict(image=spec['image'], resolution=float(spec['resolution']), origin=origin,
                negate=int(spec.get('negate', 0)), occupied_thresh=float(spec.get('occupied_thresh', .65)),
                free_thresh=float(spec.get('free_thresh', .196)))


class Grid:
    def __init__(s, free, res, origin):
        s.free, s.res, s.ox, s.oy = free, res, origin[0], origin[1]   # free[row, col], row 0 = lowest y

    def cell(s, xy):
        xy = np.atleast_2d(xy)
        return np.floor((xy[:, 1] - s.oy) / s.res).astype(int), np.floor((xy[:, 0] - s.ox) / s.res).astype(int)

    def walls(s, segments, radius=0.05):
        blocked = np.zeros_like(s.free)
        H, W = blocked.shape
        for (a, b) in segments:
            a, b = np.array(a, float), np.array(b, float)
            n = int(np.ceil(np.linalg.norm(b - a) / 0.01)) + 1
            for p in a + np.linspace(0, 1, n)[:, None] * (b - a):
                r0, c0 = s.cell(p); r0, c0 = int(r0[0]), int(c0[0]); k = int(np.ceil(radius / s.res)) + 1
                for r in range(max(r0 - k, 0), min(r0 + k + 1, H)):
                    for c in range(max(c0 - k, 0), min(c0 + k + 1, W)):
                        cx, cy = s.ox + (c + .5) * s.res, s.oy + (r + .5) * s.res
                        if np.hypot(cx - p[0], cy - p[1]) <= radius + s.res * .5:
                            blocked[r, c] = True
        return blocked


def clearance_fn(mask, res, origin):
    dist = distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1] * res
    o = np.array(origin[:2])
    def clearance(p):
        uv = (np.atleast_2d(p) - o) / res - .5
        return map_coordinates(dist, [uv[:, 1], uv[:, 0]], order=1, mode='constant', cval=0.)
    return clearance


def resample_loop(pts, n):
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    phase = np.linspace(0, arc[-1], n, endpoint=False)
    return np.column_stack([np.interp(phase, arc, pts[:, j]) for j in range(2)])


def gate_crossings(xy, gate):
    x, y = xy[:, 0], xy[:, 1]
    return [i for i in range(1, len(xy)) if y[i] < gate['y_max'] and x[i - 1] < gate['x'] <= x[i]]


def build(name, route, spec, root, out_dir, traj):
    src = root / spec['source']['map_dir']
    ys = read_yaml(src / 'map_sim.yaml')
    res, origin = ys['resolution'], ys['origin']
    image = np.array(Image.open(src / 'map_sim.png').convert('L'))
    free = image[::-1] > 128
    g = Grid(free, res, origin)
    blocked = g.walls(route['virtual_walls_m'])
    mask = free & ~blocked
    lab, _ = label(mask)
    def comp(p):
        r, c = g.cell(p); return int(lab[r[0], c[0]])
    seeds = [comp(p) for p in route['must_reach']]
    if len(set(seeds)) != 1 or seeds[0] == 0:
        raise SystemExit(f'[STOP] {name}: must_reach points are not in one free component: {seeds}')
    road = lab == seeds[0]
    leaks = [p for p in route['must_not_reach'] if comp(p) == seeds[0]]
    if leaks:
        raise SystemExit(f'[STOP] {name}: virtual walls do not separate the other branch: {leaks}')
    clearance = clearance_fn(road, res, origin)
    ep = traj[traj[:, 0] == route['source']['episode']][:, 1:3]
    gate = spec['start_gate']; cfg = spec['centering']
    if route['source']['kind'] == 'gate_loops':
        idx = gate_crossings(ep, gate)
        if len(idx) < 3:
            raise SystemExit(f'[STOP] {name}: need >= 2 full gate loops, got crossings {idx}')
        loops = [resample_loop(ep[a:b + 1], cfg['resample']) for a, b in zip(idx[:-1], idx[1:])]
        points = gaussian_filter1d(np.median(np.array(loops), axis=0), 1.5, axis=0, mode='wrap')
        used = dict(loops=len(loops), index_ranges=[[int(a), int(b)] for a, b in zip(idx[:-1], idx[1:])])
    elif route['source']['kind'] == 'stitched_pass':
        s = route['source']; x0, x1 = s['channel_x']; yc = s['channel_y']
        up = [i for i in range(1, len(ep)) if x0 < ep[i, 0] < x1 and ep[i - 1, 1] < yc <= ep[i, 1]]
        idx = gate_crossings(ep, gate)
        if len(up) < 1 or not idx or idx[0] < up[0]:
            raise SystemExit(f'[STOP] {name}: need a northbound channel pass followed by a gate crossing (up={up}, gate={idx})')
        i0 = up[0]
        close = [i for i in range(idx[0], len(ep)) if ep[i, 1] < gate['y_max'] and ep[i - 1, 0] < s['close_x'] <= ep[i, 0]]
        if not close:
            raise SystemExit(f'[STOP] {name}: pass never reaches close_x={s["close_x"]} after the gate')
        i1 = close[0]
        part = ep[i0:i1 + 1]
        pe, ps = part[-1], part[0]
        te = part[-1] - part[-6]; te /= np.linalg.norm(te)
        ts = part[5] - part[0]; ts /= np.linalg.norm(ts)
        chord = np.linalg.norm(ps - pe); u = np.linspace(0, 1, max(int(chord / .05), 4) + 1)[1:-1, None]
        h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
        bridge = h00 * pe + h10 * chord * te + h01 * ps + h11 * chord * ts
        loop = np.vstack([part, bridge])
        points = gaussian_filter1d(resample_loop(loop, cfg['resample']), 3.0, axis=0, mode='wrap')
        loops = [points]
        used = dict(loops=1, index_range=[int(i0), int(i1)], bridge_points=int(len(bridge)), bridge_chord_m=float(chord),
                    note='single real pass + Hermite connector at the channel entry; smoothed more (sigma 3)')
    else:
        raise SystemExit(f'[STOP] unknown source kind {route["source"]["kind"]}')
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(np.vstack([points, points[0]]), axis=0), axis=1))]
    spline = CubicSpline(arc, np.vstack([points, points[0]]), bc_type='periodic')
    phase = np.arange(0, arc[-1], cfg['spacing_m']); points = spline(phase)
    tangent = spline(phase, 1); tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    normal = np.c_[-tangent[:, 1], tangent[:, 0]]
    reference = points.copy(); target, shift = cfg['target_clearance_m'], cfg['max_shift_m']
    def centering(offset):
        q = reference + normal * offset[:, None]
        unsafe = np.maximum(target - clearance(q), 0.)
        first = offset - np.roll(offset, 1); second = offset - 2 * np.roll(offset, 1) + np.roll(offset, 2)
        return 1000 * (unsafe ** 2).sum() + .1 * (offset ** 2).sum() + 20 * (first ** 2).sum() + 10 * (second ** 2).sum()
    opt = minimize(centering, np.zeros(len(points)), method='L-BFGS-B', bounds=[(-shift, shift)] * len(points),
                   options={'maxiter': 250, 'maxfun': 200000, 'ftol': 1e-11})
    points = reference + normal * opt.x[:, None]
    # move the lap start to the shared gate (eastbound crossing of x = gate.x on the lower straight)
    closed = np.vstack([points, points[:1]])
    cand = [i for i in range(len(points)) if closed[i, 1] < gate['y_max'] and closed[i, 0] < gate['x'] <= closed[i + 1, 0]]
    if len(cand) != 1:
        raise SystemExit(f'[STOP] {name}: start gate crossed {len(cand)} times eastbound')
    points = np.roll(points, -(cand[0] + 1), axis=0)
    tangent = np.roll(points, -1, axis=0) - np.roll(points, 1, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    normal = np.c_[-tangent[:, 1], tangent[:, 0]]; widths = []
    for sign in [-1., 1.]:          # CSV convention: first width = negative normal (right), second = positive (left)
        width = np.zeros(len(points)); active = np.ones(len(points), dtype=bool)
        for off in np.arange(.025, 4., .025):
            active &= clearance(points + normal * (sign * off)) > .025
            width[active] = off
        widths.append(width)
    cl = clearance(points)
    seg = np.linalg.norm(np.diff(np.vstack([points, points[:1]]), axis=0), axis=1)
    heading = np.unwrap(np.arctan2(tangent[:, 1], tangent[:, 0]))
    turns = (heading[-1] - heading[0] + np.arctan2(np.sin(heading[0] - heading[-1]), np.cos(heading[0] - heading[-1]))) / (2 * np.pi)
    checks = dict(min_clearance_m=float(cl.min()), min_width_m=float((widths[0] + widths[1]).min()),
                  widths_positive=bool((widths[0] > 0).all() and (widths[1] > 0).all()),
                  spacing_max_m=float(seg.max()), net_turns=float(round(turns, 3)), length_m=float(seg.sum()),
                  centering_success=bool(opt.success), max_shift_used_m=float(np.abs(opt.x).max()))
    if not (checks['min_clearance_m'] > .20 and checks['widths_positive'] and abs(checks['net_turns'] - 1) < .05):
        raise SystemExit(f'[STOP] {name}: checks failed {checks}')
    d = out_dir / name; d.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(src / 'map_sim.png', d / f'{name}_map.png')
    np.savetxt(d / f'{name}_centerline.csv', np.column_stack([points, *widths]), delimiter=',', fmt='%.8f')
    (d / f'{name}_map.yaml').write_text(
        f"image: {name}_map.png\nresolution: {res}\norigin:\n- {origin[0]}\n- {origin[1]}\n- {origin[2]}\n"
        f"negate: {ys['negate']}\noccupied_thresh: {ys['occupied_thresh']}\nfree_thresh: {ys['free_thresh']}\n"
        f"width: {float(np.median(widths[0] + widths[1]))}\n")
    Image.fromarray(((road[::-1]) * 255).astype(np.uint8)).save(d / f'{name}_route.png')
    prov = dict(name=name, label=route['label'], direction=spec['direction'], start_gate=gate,
                source_files={f: sha(src / f) for f in ['map_sim.png', 'map_sim.yaml', 'trajectory_segmented.csv']},
                source_zip_sha256=spec['source']['zip_sha256'], reference_source=route['source'], used=used,
                virtual_walls_m=route['virtual_walls_m'], route_mask_note=route['virtual_wall_note'],
                checks=checks, map_png_is_byte_copy_of_map_sim=True,
                outputs={p.name: sha(p) for p in sorted(d.glob(name + '*'))})
    (d / 'provenance.json').write_text(json.dumps(prov, indent=2, ensure_ascii=False) + '\n')
    return dict(name=name, points=points, widths=widths, road=road, checks=checks, grid=g)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('spec'); ap.add_argument('root'); ap.add_argument('out'); ap.add_argument('--figure')
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text()); root = Path(a.root); out = Path(a.out)
    rows = np.genfromtxt(root / spec['source']['map_dir'] / 'trajectory_segmented.csv', delimiter=',', names=True)
    traj = np.c_[rows['episode'], rows['base_x_m'], rows['base_y_m']]
    built = [build(n, r, spec, root, out, traj) for n, r in spec['routes'].items()]
    for b in built:
        print(json.dumps(dict(name=b['name'], **b['checks'])))
    if a.figure:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig, axs = plt.subplots(len(built), 1, figsize=(14, 7 * len(built)))
        for ax, b in zip(np.atleast_1d(axs), built):
            g = b['grid']; ext = [g.ox, g.ox + g.free.shape[1] * g.res, g.oy, g.oy + g.free.shape[0] * g.res]
            ax.imshow(np.where(b['road'], 1., np.where(g.free, .55, 0.)), cmap='gray', origin='lower', extent=ext, vmin=0, vmax=1)
            p, (wr, wl) = b['points'], b['widths']
            t = np.roll(p, -1, 0) - np.roll(p, 1, 0); t /= np.linalg.norm(t, axis=1, keepdims=True); nrm = np.c_[-t[:, 1], t[:, 0]]
            ax.plot(p[:, 0], p[:, 1], 'r-', lw=1); ax.plot(*(p - nrm * wr[:, None]).T, 'c-', lw=.6); ax.plot(*(p + nrm * wl[:, None]).T, 'm-', lw=.6)
            ax.plot(*p[0], 'go', ms=8); ax.annotate('start', p[0], color='g')
            ax.quiver(p[::40, 0], p[::40, 1], t[::40, 0], t[::40, 1], color='orange', scale=40)
            c = b['checks']
            ax.set_title(f"{b['name']}  L={c['length_m']:.1f} m  min clear={c['min_clearance_m']:.2f} m  min width={c['min_width_m']:.2f} m  (grey = blocked for this route)")
        plt.tight_layout(); plt.savefig(a.figure, dpi=90)


if __name__ == '__main__':
    main()
