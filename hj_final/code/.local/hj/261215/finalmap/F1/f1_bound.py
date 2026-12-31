"""F1 (12/15): time-optimal raceline / lap lower bound on a chosen map with the R8 vehicle model. Simulation physics only.
hj_bound97b imported READ-ONLY (as hj_bound98g does); this file only replaces
  * the map (load_road: map png / origin from yaml / centreline csv given on the command line; original names were Q-hardcoded),
  * the vehicle lateral limit: Veh with R8 steering (k 1.342, b -.036, Ku .0585, end stop dmax .543 on x = k*u+b) and a lateral-acceleration
    cap alat (curvature <= alat / v^2; R8 soft cap acap 10 -> planning value alat < acap because the tanh cap is soft),
  * the case list: node combo 8/4/7 (limiter accel 4, decel 7; R8 brake limit 6.5 -> dec = min(7, 6.5)), caps 5/6/7/8,
    vehicle vmax = min(s*cap, 8) (s 1.10; env drive cap 8 behind the node cap), body clearance >= 5 cm (ref margin .085, = 97b REF_M), B2 skipped.
CLI (cwd src/f1tenth): python f1_bound.py OUT_DIR WORKERS MAPDIR CENTERLINE_CSV [ALAT=8.0] [only,cases|all] [DMAX plan end stop]
       python f1_bound.py selftest     (Q: load_road / Veh(alat=None, dmax=None) bit-identical to hj_bound97b)"""
import json, sys, time, math
from pathlib import Path
import numpy as np, torch
import hj_bound97b as B
from PIL import Image
from scipy import ndimage

B.lag_profile = lambda d, V, **k: (float('nan'), d['v'], float('nan'))
B.lag_check = lambda d, v, V, **k: (float('nan'), float('nan'))
R8 = dict(k=1.342, b=-.036, Ku=.0585, s=1.10, dmax=.543)
_ORIG_VEH = B.Veh


class VehR8(_ORIG_VEH):
    """B.Veh + optional steering end stop dmax (|x| <= dmax) + lateral accel cap alat. alat=None, dmax=None -> identical to B.Veh."""
    def __init__(s, *a, alat=None, dmax=None, **kw):
        s.alat = alat; s.dmax = dmax
        super().__init__(*a, **kw)
        if alat is None and dmax is None: return
        vg = s.vg
        for side, x in (('L', s.k * s.umax + s.b), ('R', s.k * s.umax - s.b)):
            if dmax is not None: x = min(x, dmax)
            r = (1 + B.KU_GYM * vg ** 2) / (1 + s.Ku * vg ** 2)
            km = np.arctan(np.tan(x) * r) / (B.L_GYM * (1 + B.KU_GYM * vg ** 2))
            if alat is not None: km = np.minimum(km, alat / np.maximum(vg, 1e-3) ** 2)
            s.tabs[side] = (torch.tensor(km[::-1].copy(), dtype=B.DT), torch.tensor(vg[::-1].copy(), dtype=B.DT))
        s.kl = float(s.tabs['L'][0][-1]); s.kr = float(s.tabs['R'][0][-1])

    def d(s): return dict(super().d(), alat=s.alat, dmax=s.dmax)


def set_map(mapdir, clcsv):
    """point hj_bound97b at another map: png = <stem>_map.png, origin from <stem>_map.yaml, centreline csv."""
    mapdir = Path(mapdir); stem = mapdir.name
    y = (mapdir / f'{stem}_map.yaml').read_text().split('\n')
    vals = []
    for l in y:
        if l.strip().startswith('- '): vals.append(float(l.strip()[2:]))
    B.OX, B.OY = vals[0], vals[1]; B.RES = 0.05
    png = mapdir / f'{stem}_map.png'; cl_path = Path(clcsv)

    def load_road(remove_specks=False):     # == hj_bound97b.load_road with file names as arguments
        im = np.array(Image.open(png).transpose(Image.FLIP_TOP_BOTTOM))
        free = im > 128; occ = ~free
        lab, n = ndimage.label(occ, structure=np.ones((3, 3)))
        sizes = ndimage.sum(occ, lab, np.arange(1, n + 1))
        speck_ids = np.where(sizes <= 5)[0] + 1
        cents = ndimage.center_of_mass(occ, lab, speck_ids) if len(speck_ids) else []
        specks = [(round(B.OX + (c[1] + .5) * B.RES, 3), round(B.OY + (c[0] + .5) * B.RES, 3), int(sizes[i - 1])) for c, i in zip(cents, speck_ids)]
        if remove_specks: occ = occ & ~np.isin(lab, speck_ids)
        free = ~occ
        flab, _ = ndimage.label(free)
        cl = np.loadtxt(cl_path, delimiter=',')[:, :2]
        r0, c0 = int((cl[0, 1] - B.OY) / B.RES), int((cl[0, 0] - B.OX) / B.RES)
        road = flab == flab[r0, c0]
        edt = ndimage.distance_transform_edt(road) * B.RES - B.RES / 2
        return road, edt, specks, cl
    B.load_road = load_road; B._ROAD.clear()


def run_case(cs, out):
    """hj_bound97b.run_case with the R8 vehicle (alat / dmax from the case dict)."""
    B.Veh = lambda *a, **kw: VehR8(*a, alat=cs.get('alat'), dmax=cs.get('dmax'), **kw)
    try: return B.run_case(cs, out)
    finally: B.Veh = _ORIG_VEH


def _job(a):
    import traceback
    try: return run_case(*a)
    except Exception: return dict(a[0], error=traceback.format_exc())


def cases(alat, dmax=None, dec=6.5):
    dmax = R8['dmax'] if dmax is None else dmax
    out = []
    for cap in (8., 7., 6., 5.):
        vm = min(R8['s'] * cap, 8.)
        out.append(dict(name=f'r8_c{cap:g}_a4_d7_alat{alat:g}' + ('' if dmax == R8['dmax'] else f'_dm{dmax:g}') + ('' if dec == 6.5 else f'_dec{dec:g}'), cls='deployable', cap=cap, plant='R8', k=R8['k'], b=R8['b'], Ku=R8['Ku'], s=R8['s'],
                        acc=4., dec=dec, lat='gym', margin=.085, specks=True, vmax=round(vm, 4), alat=alat, dmax=dmax, umax=.48,
                        note=f'F1 R8 nominal steering + alat {alat:g}; node 8/4/7 cap {cap:g}; dec min(7, R8 6.5); vmax min(1.10*cap, 8)'))
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'selftest':
        SRC = Path(__file__).resolve().parents[5] / 'src/f1tenth'
        r0 = B.load_road(False)
        set_map(SRC / 'installation/maps/Qualifying_20261201', SRC / 'installation/maps/Qualifying_20261201/Qualifying_20261201_centerline.csv')
        r1 = B.load_road(False)
        ok = all(np.array_equal(a, b) for a, b in zip((r0[0], r0[1], r0[3]), (r1[0], r1[1], r1[3]))) and r0[2] == r1[2]
        v0 = _ORIG_VEH(k=1.3, b=-.025, Ku=.09, vmax=8., acc=4., dec=6.); v1 = VehR8(k=1.3, b=-.025, Ku=.09, vmax=8., acc=4., dec=6.)
        ok2 = all(torch.equal(v0.tabs[s][0], v1.tabs[s][0]) for s in 'LR')
        print('selftest load_road identical', ok, 'Veh identical', ok2, 'OX/OY', B.OX, B.OY); sys.exit(0 if ok and ok2 else 1)
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); t0 = time.time(); workers = int(sys.argv[2])
    set_map(sys.argv[3], sys.argv[4]); alat = float(sys.argv[5]) if len(sys.argv) > 5 else 8.
    only = sys.argv[6].split(',') if len(sys.argv) > 6 and sys.argv[6] != 'all' else None
    dmx = float(sys.argv[7]) if len(sys.argv) > 7 else None   # steering reserve for teacher lines (plan end stop below R8 .543)
    dec = float(sys.argv[8]) if len(sys.argv) > 8 else 6.5   # F1k: plant decel (K9-like 4)
    C = [c for c in cases(alat, dmx, dec) if only is None or c['name'] in only]
    from multiprocessing import get_context
    R = []
    with get_context('fork').Pool(workers) as pool:
        for r in pool.imap_unordered(_job, [(c, out) for c in C]):
            R.append(r)
            if 'error' in r: print(r['name'], 'ERROR', r['error'], flush=True)
            else: print(r['name'], 'B0', r['B0']['lap_s'], 'B1', r['B1']['lap_s'], 'path', r['B1']['path_m'], 'clr', r['B1']['body_clearance_min_m'], 'wall', r['wall_s'], flush=True)
    road, edt, specks, cl = B.load_road(False); s_ref, Cc, Nrm, kref, Ltot = B.reference(cl)
    lo, hi, bad = B.corridor(edt, Cc, Nrm, kref, B.HALF_W + B.REF_M)
    np.savez(out / 'corridor_main.npz', s=s_ref, C=Cc, Nrm=Nrm, lo=lo, hi=hi, kref=kref)
    json.dump(dict(created=time.strftime('%Y-%m-%d %H:%M:%S'), script='F1/f1_bound.py (hj_bound97b read-only)', mapdir=sys.argv[3], centerline=sys.argv[4],
                   alat=alat, OX=B.OX, OY=B.OY, track=dict(centerline_m=round(Ltot, 3), corridor_bad=int(bad), corridor_width_min_m=round(float((hi - lo).min()), 3),
                   corridor_width_median_m=round(float(np.median(hi - lo)), 3), specks_1to5px=len(specks)), cases=R, wall_s=round(time.time() - t0, 1)),
              open(out / (f'bound_raw_alat{alat:g}' + (f'_dm{dmx:g}' if dmx else '') + (f'_dec{dec:g}' if dec != 6.5 else '') + '.json'), 'w'), indent=1, default=float)
    print('done', round(time.time() - t0, 1), 's', flush=True)
