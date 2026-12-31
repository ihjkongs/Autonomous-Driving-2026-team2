"""F1 (12/15): straight smoothing of a bound line (hj_tline98a.straighten imported READ-ONLY) on a chosen map with the R8 vehicle of f1_bound.
Replaced: map (f1_bound.set_map), VEH (R8 steering + dmax + alat, vmax min(1.1 cap, 8), acc 4, dec 6.5, sv 2.65), straight_hp (Q-only info -> []).
CLI (cwd src/f1tenth): python f1_tline.py IN.npz OUT.npz MAPDIR CENTERLINE CAP ALAT [vfrac ext w_k lam_e]"""
import sys
import f1_bound as FB
import hj_tline98a as T
if __name__ == '__main__':
    inp, outp, mapdir, cl, cap, alat = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]), float(sys.argv[6])
    FB.set_map(mapdir, cl); R = FB.R8
    T.VEH = lambda: FB.VehR8(k=R['k'], b=R['b'], Ku=R['Ku'], vmax=min(R['s'] * cap, 8.), acc=4., dec=6.5, sv=2.65, alat=alat, dmax=R['dmax'])
    T.straight_hp = lambda *a, **k: []
    T.straighten(inp, .085, outp, *[float(x) for x in sys.argv[7:]])
