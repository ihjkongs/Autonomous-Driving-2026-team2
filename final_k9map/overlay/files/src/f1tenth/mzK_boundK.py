"""mzK: run SELECTED hj_bound98g cases (same case definitions, same hj_bound97b.run_case, same B2 skip) on the map
named by env MZK_MAP. Without MZK_MAP this runs the ORIGINAL hj_bound97b on Qualifying_20261201 (identity reference).

CLI (cwd src/f1tenth): python mzK_boundK.py OUT_DIR WORKERS CASE[,CASE...]
  cases: g_c{cap}_a{acc}_d{dec} from hj_bound98g.cases(), e.g. g_c8_a4_d4 (K9 training combo), g_c8_a3_d4 (K3, K9 teacher line),
         g_c6_a2_d3 (K0, identified plant only)
Outputs: OUT_DIR/path_<case>.npz (as hj_bound97b), corridor_main.npz, bound_raw.json. OUT_DIR must not exist.
"""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np
import hj_bound98g as G          # imports hj_bound97b (-> mzK_bound97b when MZK_MAP is set) and applies its B2 skip

B = G.B

if __name__ == '__main__':
    out = Path(sys.argv[1]); workers = int(sys.argv[2]); names = sys.argv[3].split(',')
    out.mkdir(parents=True, exist_ok=False); t0 = time.time()
    cs = [c for c in G.cases() if c['name'] in names]
    missing = sorted(set(names) - {c['name'] for c in cs})
    if missing:
        raise SystemExit(f'[STOP] unknown cases {missing}')
    from multiprocessing import get_context
    with get_context('fork').Pool(max(1, min(workers, len(cs)))) as pool:
        R = []
        for r in pool.imap_unordered(B._job, [(c, out) for c in cs]):
            R.append(r)
            if 'error' in r: print(r['name'], 'ERROR', r['error'], flush=True)
            else: print(r['name'], 'B1', r['B1']['lap_s'], 'path', r['B1']['path_m'], 'clr', r['B1']['body_clearance_min_m'], 'wall', r['wall_s'], flush=True)
    road, edt, specks, cl = B.load_road(False); s_ref, C, Nrm, kref, Ltot = B.reference(cl)
    lo, hi, bad = B.corridor(edt, C, Nrm, kref, B.HALF_W + B.REF_M)
    np.savez(out / 'corridor_main.npz', s=s_ref, C=C, Nrm=Nrm, lo=lo, hi=hi, kref=kref)
    info = dict(created=time.strftime('%Y-%m-%d %H:%M:%S'), script='mzK_boundK.py', map=getattr(B, 'MAP', 'Qualifying_20261201'),
                bound_module_file=Path(B.__file__).name, bound_module_sha256=hashlib.sha256(Path(B.__file__).read_bytes()).hexdigest(),
                track=dict(centerline_m=round(float(Ltot), 3), corridor_bad=int(bad), corridor_width_min_m=round(float((hi - lo).min()), 3),
                           corridor_width_median_m=round(float(np.median(hi - lo)), 3),
                           corridor_narrowest_xy=[round(float(v), 2) for v in C[int(np.argmin(hi - lo))]], specks_1to5px=len(specks)),
                cases=sorted(R, key=lambda r: r['name']), wall_s=round(time.time() - t0, 1))
    json.dump(info, open(out / 'bound_raw.json', 'w'), indent=1, default=float)
    print('done', info['map'], info['bound_module_file'], 'corridor_min', info['track']['corridor_width_min_m'], round(time.time() - t0, 1), 's', flush=True)
