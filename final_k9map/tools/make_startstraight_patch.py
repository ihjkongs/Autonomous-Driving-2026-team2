"""Build review/closestop_startstraight.patch (2026-12-16, NOT applied): close-stop box straight at a standing start.

Field 12/16 B cap 2: after s then l the car did not move. B commanded ~0.36 rad at a standstill on a straight, the
steering-bent close-stop box reached a side wall 0.57 m left, v_prev ~ 0 <= vmax, so the stop engaged within 0.07 s and
never released (no motion). Fix: CloseStop option start_straight_v (default 0 = off, sim unchanged); deploy REAL_CAR 1.0.
Usage: python3 tools/make_startstraight_patch.py OUT.patch [VARIANT]   (prints self-tests; applies nothing)
  VARIANT (as mzK_calib.RESTART_VARIANTS, W015b part C): ssv10 (default: speed command 1.0 m/s), ssm05 / ssm10 (0.5 / 1.0 m of
  commanded travel, sum of v_prev * 0.025 s). The rule code is the same as the sim's mzK_calib.CloseStopS for every variant.
       python3 tools/make_startstraight_patch.py OUT.patch VARIANT --base OTHER.patch
  (11:4x KST) one combined patch against HEAD = OTHER.patch (e.g. review/steercap_deploy_<variant>.patch from
  tools/make_steercap_patch.py; both touch closestop_assist.py, freeze_final.py and preflight_final.py, so the two separate patches
  do not stack) + this rule. Self-tests: patched close-stop tests (HEAD + OTHER must fail the standing-start side-wall test); if
  OTHER is the steer-cap patch, also make_steercap_patch.selftest (close-stop + steer cap + STEERCAP_OFF) and its fake-node start.
"""
import os, subprocess, sys, tempfile, shutil, ast, importlib.util, json, math
import numpy as np
VARIANTS = {'ssv10': dict(start_straight_v=1.0), 'ssm05': dict(start_straight_m=0.5), 'ssm10': dict(start_straight_m=1.0)}
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
PATHS = ['final_k9map/deploy/closestop_assist.py', 'final_k9map/deploy/agent_closestop.py', 'final_k9map/deploy/tools/freeze_final.py',
         'final_k9map/deploy/tools/preflight_final.py', 'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py',
         'final_k9map/deploy/tools/final_profile.py', 'final_k9map/overlay/files/src/f1tenth/mzK_steercap.py']   # last two: --base steer cap
BASE = None
if '--base' in sys.argv:
    i = sys.argv.index('--base'); BASE = os.path.abspath(sys.argv[i + 1]); del sys.argv[i:i + 2]
def apply(tree, patch):
    r = subprocess.run(['patch', '-p1', '-s', '--no-backup-if-mismatch', '-d', tree, '-i', patch], capture_output=True, text=True)
    if r.returncode: raise SystemExit('patch failed: %s\n%s%s' % (patch, r.stdout, r.stderr))
def export(dst):
    os.makedirs(dst); arc = subprocess.run(['git', '-C', REPO, 'archive', 'HEAD'] + PATHS, check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', dst], input=arc, check=True)
def sub1(path, old, new):
    s = open(path).read()
    if s.count(old) != 1: raise SystemExit('match %s %r' % (path, old[:80]))
    open(path, 'w').write(s.replace(old, new))
def edit(t, var):
    vv = VARIANTS[var]; kv = ', '.join('%s=%s' % kv for kv in vv.items())
    cs = os.path.join(t, 'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py')
    sub1(cs, "  engage = hit on FRAMES consecutive frames AND speed <= VMAX\n",
         "  engage = hit on FRAMES consecutive frames AND speed <= VMAX\n"
         "  standing start (2026-12-16 field fix; both 0 = off, sim unchanged): after the rule is (re)created (the node recreates it on every\n"
         "           l / s) the box is straight ahead (steering ignored) until the speed passed in first reaches START_STRAIGHT_V, or while the\n"
         "           travel seen by the rule (sum of speed * FRAME_DT) is below START_STRAIGHT_M. At a standstill the policy can output a hard\n"
         "           turn (B: 0.37 rad on a straight, field 12/16 cap 2) and the bent box then held a side wall 0.57 m away for ever (no motion\n"
         "           -> no release). Same code as the sim's mzK_calib.CloseStopS (W015b restart test).\n")
    sub1(cs, "               wheelbase=0.33, steer_avg=4)", "               wheelbase=0.33, steer_avg=4, start_straight_v=0., start_straight_m=0., frame_dt=0.025)")
    sub1(cs, "        self.fov = np.abs(ANG) <= math.radians(self.p['fov_deg']); self.sh = []",
         "        self.fov = np.abs(ANG) <= math.radians(self.p['fov_deg']); self.sh = []; self.rolled = False; self.dist = 0.")
    sub1(cs, "        hit = self.hits(scan, float(np.mean(self.sh))) >= p['min_beams']",
         "        if p['start_straight_v'] > 0 and v_prev >= p['start_straight_v']: self.rolled = True\n"
         "        self.dist += max(0., float(v_prev)) * p['frame_dt']\n"
         "        straight = (p['start_straight_v'] > 0 and not self.rolled) or (p['start_straight_m'] > 0 and self.dist < p['start_straight_m'])\n"
         "        hit = self.hits(scan, 0. if straight else float(np.mean(self.sh))) >= p['min_beams']")
    ca = os.path.join(t, 'final_k9map/deploy/closestop_assist.py')
    sub1(ca, "REAL_CAR = dict(bumper=0.22, fov_deg=50.)   # 60 -> 50 deg: hairpin side wall at 51-60 deg (review/field_20261216/FALSE_STOP.md)\n",      # 12/16 15:5x: anchors follow the fov 50 change (5df10f7)
         "REAL_CAR = dict(bumper=0.22, fov_deg=50., %s)   # fov 60 -> 50 deg (FALSE_STOP.md); straight box at a standing start (field 12/16 restart lock, W015b restart test %s)\n" % (kv, var))
    ff = os.path.join(t, 'final_k9map/deploy/tools/freeze_final.py')
    sub1(ff, "rel['closestop'] = dict(bumper=0.22, fov_deg=50., rule='final_k9map/overlay/files/src/f1tenth/mzK_closestop.py DEFAULT, bumper and fov_deg overridden (deploy/closestop_assist.REAL_CAR)')",
         "rel['closestop'] = dict(bumper=0.22, fov_deg=50., %s, rule='final_k9map/overlay/files/src/f1tenth/mzK_closestop.py DEFAULT, bumper, fov_deg and the standing-start option overridden (deploy/closestop_assist.REAL_CAR)')" % kv)
    pf = os.path.join(t, 'final_k9map/deploy/tools/preflight_final.py')
    if 'start_straight_m' in vv:      # distance variants: the box is straight for the first metres after (re)creation, so the old
        n_pre = int(math.ceil(vv['start_straight_m'] / 0.025)) + 1     # turning-wall test is run after that phase, and the phase is tested
        sub1(pf, "    turn = [step(C, wall, .45, 1.0) for _ in range(4)]\n",
             "    [step(C, np.full(1080, 8., np.float32), .45, 1.0) for _ in range(%d)]   # past start_straight_m (%s m at 1 m/s)\n"
             "    turn = [step(C, wall, .45, 1.0) for _ in range(4)]\n"
             "    F = CloseStopAssist(lambda: 1.0); fresh = [step(F, wall, .45, 1.0) for _ in range(4)]\n"
             "    out['fresh_rule_wall_0.48m_steer_0.45_straight_phase'] = fresh\n"
             "    if fresh != [False, False, True, True]: raise ValueError('close-stop self-test: straight phase after start did not stop for a wall ahead: %%s' %% fresh)\n" % (n_pre, vv['start_straight_m']))
    sub1(pf, "    out['params'] = A.params\n",
         "    side = np.full(1080, 8., np.float32); ms = (ang > .15) & (ang < 2.9); side[ms] = np.minimum(8., .57 / np.sin(ang[ms]))   # wall 0.57 m left\n"
         "    D = CloseStopAssist(lambda: 0.0); stand = [step(D, side, .36, 0.0) for _ in range(5)]\n"
         "    out['standing_start_wall_0.57m_left_steer_0.36'] = stand\n"
         "    if any(stand): raise ValueError('close-stop self-test: standing start blocked by a side wall (start_straight_v)')\n"
         "    E = CloseStopAssist(lambda: 0.0); stand_car = [step(E, car, .36, 0.0) for _ in range(4)]\n"
         "    out['standing_start_car_0.40m_ahead_steer_0.36'] = stand_car\n"
         "    if stand_car != [False, False, True, True]: raise ValueError('close-stop self-test: standing start did not stop for a car ahead: %s' % stand_car)\n"
         "    out['params'] = A.params\n")
def selftest(t, old_tree):
    res = {}
    for tag, tree in (('patched', t), ('head', old_tree)):
        dep = os.path.join(tree, 'final_k9map/deploy'); sys.path.insert(0, dep); sys.modules.pop('closestop_assist', None)
        import closestop_assist as CA
        src = open(os.path.join(t, 'final_k9map/deploy/tools/preflight_final.py')).read()   # patched test against both trees
        fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'closestop_selftest']
        ns = dict(np=np, CloseStopAssist=CA.CloseStopAssist); exec(compile(ast.Module(body=fn, type_ignores=[]), 'pf', 'exec'), ns)
        try: res[tag] = ns['closestop_selftest']()
        except ValueError as e: res[tag] = 'FAIL: %s' % e
        sys.path.remove(dep); sys.modules.pop('closestop_assist', None)
    return res
out = sys.argv[1]; VAR = sys.argv[2] if len(sys.argv) > 2 else 'ssv10'; tmp = tempfile.mkdtemp(prefix='ss_')
try:
    A, B, C, H = (os.path.join(tmp, x) for x in 'abch'); export(A); export(B)
    if BASE: apply(B, BASE); export(H); apply(H, BASE)
    edit(B, VAR)
    d = subprocess.run(['diff', '-ruN', 'a', 'b'], cwd=tmp, capture_output=True, text=True)
    if d.returncode != 1: raise SystemExit('diff failed %s' % d.stderr)
    open(out, 'w').write(d.stdout)
    export(C); apply(C, os.path.abspath(out))
    res = selftest(C, H if BASE else A)
    p = res['patched'].pop('params') if isinstance(res['patched'], dict) else None
    print('VARIANT', VAR, VARIANTS[VAR], 'BASE', BASE); print('PATCH', out, d.stdout.count('\n'), 'lines'); print('PARAMS', json.dumps(p, sort_keys=True))
    print('SELFTEST patched', res['patched']); print('SELFTEST head%s (expected FAIL on the standing-start side wall)' % (' + base' if BASE else ''), res['head'] if isinstance(res['head'], str) else 'passed (unexpected)')
    if isinstance(res['patched'], str) or not isinstance(res['head'], str): raise SystemExit('SELFTEST_BAD')
    if BASE and 'STEERCAP_REAL_CAR' in open(os.path.join(C, 'final_k9map/deploy/closestop_assist.py')).read():
        spec = importlib.util.spec_from_file_location('make_steercap_patch', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'make_steercap_patch.py'))
        MS = importlib.util.module_from_spec(spec); spec.loader.exec_module(MS)
        r2 = MS.selftest(C); nm = MS.node_mock(C)
        print('COMBINED steercap', r2['steercap'].get('params'), {k: v for k, v in r2['steercap'].items() if k != 'params'})
        print('COMBINED closestop', {k: v for k, v in r2['closestop'].items() if k != 'params'})
        print('COMBINED steercap_with_off_file', r2['steercap_with_off_file'])
        for k in ('on', 'off'): print('COMBINED NODE_MOCK', k, 'cap', nm[k]['sc'], 'v', nm[k]['v'], nm[k]['state'])
    print('SELFTEST_OK')
finally:
    shutil.rmtree(tmp, ignore_errors=True)
