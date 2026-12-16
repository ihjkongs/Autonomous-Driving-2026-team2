"""Build review/closestop_startstraight.patch (2026-12-16, NOT applied): close-stop box straight at a standing start.

Field 12/16 B cap 2: after s then l the car did not move. B commanded ~0.36 rad at a standstill on a straight, the
steering-bent close-stop box reached a side wall 0.57 m left, v_prev ~ 0 <= vmax, so the stop engaged within 0.07 s and
never released (no motion). Fix: CloseStop option start_straight_v (default 0 = off, sim unchanged); deploy REAL_CAR 1.0.
Usage: python3 tools/make_startstraight_patch.py review/closestop_startstraight.patch   (prints self-tests; applies nothing)
"""
import os, subprocess, sys, tempfile, shutil, ast, importlib.util, json
import numpy as np
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
PATHS = ['final_k9map/deploy/closestop_assist.py', 'final_k9map/deploy/agent_closestop.py', 'final_k9map/deploy/tools/freeze_final.py',
         'final_k9map/deploy/tools/preflight_final.py', 'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py']
def export(dst):
    os.makedirs(dst); arc = subprocess.run(['git', '-C', REPO, 'archive', 'HEAD'] + PATHS, check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', dst], input=arc, check=True)
def sub1(path, old, new):
    s = open(path).read()
    if s.count(old) != 1: raise SystemExit('match %s %r' % (path, old[:80]))
    open(path, 'w').write(s.replace(old, new))
def edit(t):
    cs = os.path.join(t, 'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py')
    sub1(cs, "  engage = hit on FRAMES consecutive frames AND speed <= VMAX\n",
         "  engage = hit on FRAMES consecutive frames AND speed <= VMAX\n"
         "  standing start (START_STRAIGHT_V > 0, 2026-12-16 field fix): until the speed command first reaches START_STRAIGHT_V after the\n"
         "           rule is (re)created (the node recreates it on every l / s), the box is straight ahead (steering ignored). At a standstill\n"
         "           the policy can output a hard turn (B: 0.36 rad on a straight, field 12/16 cap 2) and the bent box then held a side wall\n"
         "           0.57 m away for ever (no motion -> no release). Default 0 = off (sim unchanged).\n")
    sub1(cs, "               wheelbase=0.33, steer_avg=4)", "               wheelbase=0.33, steer_avg=4, start_straight_v=0.)")
    sub1(cs, "        self.fov = np.abs(ANG) <= math.radians(self.p['fov_deg']); self.sh = []",
         "        self.fov = np.abs(ANG) <= math.radians(self.p['fov_deg']); self.sh = []; self.rolled = False")
    sub1(cs, "        hit = self.hits(scan, float(np.mean(self.sh))) >= p['min_beams']",
         "        if v_prev >= p['start_straight_v']: self.rolled = True\n"
         "        hit = self.hits(scan, float(np.mean(self.sh)) if self.rolled else 0.) >= p['min_beams']")
    ca = os.path.join(t, 'final_k9map/deploy/closestop_assist.py')
    sub1(ca, "REAL_CAR = dict(bumper=0.22)\n",
         "REAL_CAR = dict(bumper=0.22, start_straight_v=1.0)   # start_straight_v: straight box at a standing start (field 12/16 restart lock)\n")
    ff = os.path.join(t, 'final_k9map/deploy/tools/freeze_final.py')
    sub1(ff, "rel['closestop'] = dict(bumper=0.22, rule='final_k9map/overlay/files/src/f1tenth/mzK_closestop.py DEFAULT, bumper overridden')",
         "rel['closestop'] = dict(bumper=0.22, start_straight_v=1.0, rule='final_k9map/overlay/files/src/f1tenth/mzK_closestop.py DEFAULT, bumper and start_straight_v overridden (deploy/closestop_assist.REAL_CAR)')")
    pf = os.path.join(t, 'final_k9map/deploy/tools/preflight_final.py')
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
out = sys.argv[1]; tmp = tempfile.mkdtemp(prefix='ss_')
try:
    A, B, C = (os.path.join(tmp, x) for x in 'abc'); export(A); export(B); edit(B)
    d = subprocess.run(['diff', '-ruN', 'a', 'b'], cwd=tmp, capture_output=True, text=True); open(out, 'w').write(d.stdout)
    export(C); r = subprocess.run(['patch', '-p1', '-s', '-d', C, '-i', os.path.abspath(out)], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    res = selftest(C, A)
    p = res['patched'].pop('params') if isinstance(res['patched'], dict) else None
    print('PATCH', out, d.stdout.count('\n'), 'lines'); print('PARAMS', json.dumps(p, sort_keys=True))
    print('SELFTEST patched', res['patched']); print('SELFTEST head (expected FAIL on the standing-start side wall)', res['head'] if isinstance(res['head'], str) else 'passed (unexpected)')
finally:
    shutil.rmtree(tmp, ignore_errors=True)
