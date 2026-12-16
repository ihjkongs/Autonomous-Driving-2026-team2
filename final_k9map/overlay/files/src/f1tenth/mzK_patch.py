"""mzK post-import patches (final_k9map). Used ONLY through sitecustomize.py when env MZK_MAP is set.

Some K evaluation code is written for the qualifying map Q and does not follow hj_eval_qual86.MAP:
  * straight-line oscillation windows: centreline arc s 2-13 m (Q top straight) in
      sim.metrics (panel m8comp sim.py), hj_sim99da.metrics, hj_sim97b.osc_metrics, hj_gate97j.wobble
  * hj_gate97j.Geo (G5 audit: swept clearance, specks, pockets, lap topology) opens the Q map files by name.
After the original module has been executed, the listed functions/classes are re-compiled from their own source with
ONLY the exact text replacements below (each pattern must occur exactly once, else the import fails loudly), inside the
module's own namespace. Windows per map are in WIN; on Q the window is (2, 13) and every patched function computes
exactly what the original computes (checked in W004 step 1 by re-running W001's Q dev and comparing results).

Out route (FinalIsland_20261215_out): the long bottom straight, sof >= 43.3 or sof <= 5.2 (about 12.8 m; Q window 11 m).
W004b (2026-12-15 23:55 KST) narrowed it from 42.2 / 6.8: the old ends held the hairpin exit (line curvature 0.48 -> 0.16 1/m
at sof 42.2-42.8) and the corner entry (0.18 -> 0.33 at sof 5.6-6.8), so the X9 baseline hp_rms was 0.066 (Q K9: 0.011).
A pass is one time-contiguous run across sof 0 (>= 60 samples: >= 64 at 8 m/s). sof = hj_eval_qual88 centreline arc - 0.46 m,
as in sim.sof.
"""
import inspect
import os
import textwrap

import numpy as np

MAP = os.environ.get('MZK_MAP') or 'Qualifying_20261201'

WIN = {
    'Qualifying_20261201': ((2., 13.),),
    'FinalIsland_20261215_out': ((43.3, 1e9), (-1e9, 5.2)),
    'FinalIsland_20261216_out': ((43.3, 1e9), (-1e9, 5.2)),      # W017: same centreline, walls corrected from the 12/16 field LiDAR
    'FinalIsland_20261215_sc': (),          # not used for training; no oscillation window
    'FinalIsland_20261216_sc': ((36.5, 1e9), (-1e9, 2.0)),          # W020 shortcut: bottom straight only, ends before the left turn into the channel
}


def win(s):
    """boolean mask of the straight-line oscillation window for MAP (Q: (s>=2)&(s<=13))."""
    s = np.asarray(s)
    if MAP not in WIN:
        raise KeyError('mzK_patch: no oscillation window for map %s' % MAP)
    m = np.zeros(s.shape, bool)
    for a, b in WIN[MAP]:
        m = m | ((s >= a) & (s <= b))
    return m


_W_SIM = ('m=(s>=2)&(s<=13)&(L[:,0]>3)', 'm=_mzk_win(s)&(L[:,0]>3)')
PATCHES = {
    'sim': [('metrics', [_W_SIM])],
    'hj_sim99da': [('metrics', [_W_SIM])],
    'hj_sim97b': [('osc_metrics', [('m = (s >= 2) & (s <= 13) & (L[:, 0] > 3)', 'm = _mzk_win(s) & (L[:, 0] > 3)')])],
    'hj_gate97j': [('wobble', [('m=(s>=2)&(s<=13)&(t>3)', 'm=_mzk_win(s)&(t>3)')]),
                   ('Geo', [("MAPD/'Qualifying_20261201_map.yaml'", "MAPD/(_MZK_MAPN+'_map.yaml')"),
                            ("MAPD/'Qualifying_20261201_map.png'", "MAPD/(_MZK_MAPN+'_map.png')")])],
}


def _recompile(mod, objname, reps):
    obj = getattr(mod, objname)
    src = textwrap.dedent(inspect.getsource(obj))
    for old, new in reps:
        n = src.count(old)
        if n != 1:
            raise RuntimeError('mzK_patch %s.%s: pattern found %d times (need 1): %r' % (mod.__name__, objname, n, old))
        src = src.replace(old, new)
    exec(compile(src, '%s [mzK_patch %s]' % (getattr(mod, '__file__', '?'), objname), 'exec'), mod.__dict__)


def apply(mod):
    name = mod.__name__
    if name not in PATCHES:
        return
    mod.__dict__['_mzk_win'] = win
    if name == 'hj_gate97j':
        mod.__dict__['_MZK_MAPN'] = MAP
        mod.MAPD = mod.SRC / 'installation/maps' / MAP
    done = []
    for objname, reps in PATCHES[name]:
        _recompile(mod, objname, reps)
        done.append(objname)
    mod.__dict__['_MZK_PATCHED'] = dict(map=MAP, objects=done, window=WIN.get(MAP))
