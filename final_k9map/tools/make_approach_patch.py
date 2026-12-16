#!/usr/bin/env python3
"""Build the real-car approach slow-down deploy patch for a W014b variant. Laptop only: the repository, deploy/ and the Jetson are not
changed; the result is a new patch file for the user to approve.

    python make_approach_patch.py OUT.patch LABEL 'JSON_OVERRIDES' [--gap10]

    e.g. python make_approach_patch.py ../review/approach_slow_deploy_ab3.patch ab3 \
         '{"arcs_extra": [0.0], "corr_k": 0.06, "reach": 6.0, "wmax": 0.6, "v_floor": 1.0}'

Steps (written 2026-12-16 08:4x KST after W014 showed the DEFAULT rule did not reduce standing-car contacts):
  1. export HEAD's deploy files and overlay rule files into two scratch trees (git archive; the worktree is not touched)
  2. apply review/approach_slow_deploy.patch to the second tree (with --gap10: review/closestop_gap10.patch then
     review/approach_slow_deploy_after_gap10.patch)
  3. set APPROACH_REAL_CAR and the freeze note to bumper 0.22 + the variant; make preflight's approach self-test derive its expected
     cap and the side-car offset from the variant (the DEFAULT test hard-codes 3.77 m/s and a car 0.45 m to the side, which a corridor
     widened with distance (corr_k) is meant to catch)
  3b. field switch (09:1x KST): if the file final_k9map/deploy/APPROACH_OFF exists when the node starts, the approach slow-down is off
     and only the close-range stop runs (warn log at start; preflight reports approach_node off). touch it and restart to disable,
     delete it and restart to enable. final.sh starts the node with env -i, so an environment variable would not reach it.
  4. diff the trees into OUT.patch, re-apply it to a fresh export, and run the patched approach self-test there (CloseStopAssist on
     synthetic scans; no torch, ROS or simulator), plus the node start with a fake f1tenth_stack.agent_node with and without APPROACH_OFF
"""
import ast, json, os, shutil, subprocess, sys, tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.check_output(['git', '-C', HERE, 'rev-parse', '--show-toplevel'], text=True).strip()
REVIEW = os.path.join(REPO, 'final_k9map', 'review')
PATHS = ['final_k9map/deploy/agent_closestop.py', 'final_k9map/deploy/closestop_assist.py', 'final_k9map/deploy/tools/final_profile.py',
         'final_k9map/deploy/tools/freeze_final.py', 'final_k9map/deploy/tools/preflight_final.py', 'final_k9map/tools/final_bag_check.py',
         'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py', 'final_k9map/overlay/files/src/f1tenth/mzK_approach.py']
ALLOWED = {'arcs_extra', 'corr_k', 'reach', 'wmax', 'wmin', 'v_floor', 'a_dec', 'd_stop', 'iso_sides', 'corridor', 'min_beams', 'frames'}


def export(dst):
    os.makedirs(dst)
    arc = subprocess.run(['git', '-C', REPO, 'archive', 'HEAD'] + PATHS, check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', dst], input=arc, check=True)


def apply(tree, patch):
    r = subprocess.run(['patch', '-p1', '-s', '--no-backup-if-mismatch', '-d', tree, '-i', patch], capture_output=True, text=True)
    if r.returncode: raise SystemExit('patch failed: %s\n%s%s' % (patch, r.stdout, r.stderr))


def sub1(path, old, new):
    s = open(path, encoding='utf-8').read()
    if s.count(old) != 1: raise SystemExit('expected exactly one match in %s: %r' % (path, old[:90]))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))


def pylit(over):
    return ''.join(', %s=%r' % (k, tuple(v) if isinstance(v, list) else v) for k, v in over.items())


def edit(tree, label, over, gap10):
    ca = os.path.join(tree, 'final_k9map/deploy/closestop_assist.py')
    sub1(ca, "APPROACH_REAL_CAR = dict(bumper=0.22)   # v_floor, a_dec, d_stop: W014 SLOW_BEST variant (DEFAULT = v_floor 1.5, a_dec 3.0, d_stop 1.0)",
         "APPROACH_REAL_CAR = dict(bumper=0.22%s)   # W014b variant %s (tools/make_approach_patch.py); DEFAULT v_floor 1.5, a_dec 3.0, d_stop 1.0"
         % (pylit(over), label))
    ff = os.path.join(tree, 'final_k9map/deploy/tools/freeze_final.py')
    s = open(ff, encoding='utf-8').read(); i = s.index("rel['approach'] = dict(bumper=0.22, rule="); j = s.index('\n', i)
    line = s[i:j]
    new = ("rel['approach'] = dict(bumper=0.22%s, variant=%r, rule='final_k9map/overlay/files/src/f1tenth/mzK_approach.py DEFAULT "
           "overridden by deploy/closestop_assist.APPROACH_REAL_CAR (W014b %s); runs inside the close-stop assist')" % (pylit(over), label, label))
    open(ff, 'w', encoding='utf-8').write(s.replace(line, new))
    ac = os.path.join(tree, 'final_k9map/deploy/agent_closestop.py')
    sub1(ac, "sys.path.insert(0, str(Path(__file__).resolve().parent))\n",
         "sys.path.insert(0, str(Path(__file__).resolve().parent))\n"
         "APPROACH_OFF = Path(__file__).resolve().parent / 'APPROACH_OFF'   # field switch: touch + restart = approach slow-down off\n")
    sub1(ac, "    self.left_assist = CloseStopAssist(lambda: self.speed_limiter.speed, limiter=self.speed_limiter)\n",
         "    off = APPROACH_OFF.exists()\n"
         "    self.left_assist = CloseStopAssist(lambda: self.speed_limiter.speed, limiter=self.speed_limiter, approach=not off)\n")
    sub1(ac, "    self.get_logger().info('Approach slow-down enabled (final_k9map W014): %s rule=%s' % (\n"
             "        json.dumps(self.left_assist.approach_params, sort_keys=True), self.left_assist.AP.__file__))\n",
         "    if off:\n"
         "        self.get_logger().warn('Approach slow-down DISABLED: %s exists (close-range stop only; delete it and restart to enable)' % APPROACH_OFF)\n"
         "    else:\n"
         "        self.get_logger().info('Approach slow-down enabled (final_k9map W014b): %s rule=%s' % (\n"
         "            json.dumps(self.left_assist.approach_params, sort_keys=True), self.left_assist.AP.__file__))\n")
    pf = os.path.join(tree, 'final_k9map/deploy/tools/preflight_final.py')
    sub1(pf, "        report['approach_selftest'] = approach_selftest() if a.closestop == 'on' else 'off'\n",
         "        report['approach_selftest'] = approach_selftest() if a.closestop == 'on' else 'off'\n"
         "        report['approach_node'] = 'off (final_k9map/deploy/APPROACH_OFF exists)' if (Path(__file__).resolve().parents[1] / 'APPROACH_OFF').exists() else 'on'\n")
    s = open(pf, encoding='utf-8').read(); a = s.index('def approach_selftest():'); b = s.index('\n\n\ndef ', a)
    s = s[:a] + SELFTEST + s[b:]
    open(pf, 'w', encoding='utf-8').write(s)


SELFTEST = '''def approach_selftest():
    """approach slow-down on synthetic scans, real-car bumper 0.22 m, with the parameters the node uses (APPROACH_REAL_CAR): a car-shaped
    rear 3.0 m ahead of the bumper at 5 m/s is capped after 3 frames to sqrt(v_floor^2 + 2 a_dec max(0, 3.0 - d_stop)) and the limiter
    state follows; an empty track, a wall across the lane at the same distance and the same car beside the corridor (corridor + corr_k * 3
    + 0.27 m with corr_k, else 0.45 m) are not capped."""
    class Lim:
        speed = 5.0

    def run(scan, n=4, v=5.0):
        L = Lim(); X = CloseStopAssist(lambda: L.speed, limiter=L); sp = []
        for _ in range(n): sp.append(round(X.update(scan, 0., v, 0.)[1], 2))
        return sp, round(L.speed, 2), X.state
    ang = CloseStopAssist(lambda: 1.0).CS.ANG; out = {}; prm = CloseStopAssist(lambda: 1.0).approach_params
    exp = round(float(np.sqrt(prm['v_floor'] ** 2 + 2. * prm['a_dec'] * max(0., 3.0 - prm['d_stop']))), 2)
    side = 0.45 if not prm.get('corr_k') else round(max(0.45, prm['corridor'] + prm['corr_k'] * 3.0 + 0.27), 2)

    def car_at(x, yc):
        sc = np.full(1080, 8., np.float32); y = np.tan(ang) * x; m = (np.abs(ang) < 1.2) & (np.abs(y - yc) <= .12); sc[m] = x / np.cos(ang[m]); return sc
    sp, lim, st = run(car_at(3.22, 0.)); out['car_3.0m_v5'] = dict(speed=sp, limiter=lim, state=st, expected=exp)
    if sp[:2] != [5.0, 5.0] or not (abs(sp[2] - exp) <= .08 and abs(sp[3] - exp) <= .08) or lim > exp + .08 or st != 'slow_car':
        raise ValueError('approach self-test: car 3.0 m ahead not capped to ~%.2f m/s after 3 frames: %s' % (exp, out['car_3.0m_v5']))
    wall = np.full(1080, 8., np.float32); mm = np.abs(ang) < 1.0; wall[mm] = 3.22 / np.cos(ang[mm])
    for k, sc in (('empty', np.full(1080, 8., np.float32)), ('wall_3.0m', wall), ('car_3.0m_side_%.2fm' % side, car_at(3.22, side))):
        sp, lim, st = run(sc); out[k] = dict(speed=sp, state=st)
        if sp != [5.0] * 4 or st != 'idle': raise ValueError('approach self-test: %s capped: %s' % (k, out[k]))
    out['params'] = prm
    return out'''


def selftest(tree):
    """Run the patched preflight approach_selftest against the patched CloseStopAssist (synthetic scans only)."""
    dep = os.path.join(tree, 'final_k9map/deploy')
    sys.path.insert(0, dep)
    for m in ('closestop_assist',): sys.modules.pop(m, None)
    import closestop_assist as CA    # noqa: E402
    src = open(os.path.join(dep, 'tools/preflight_final.py'), encoding='utf-8').read()
    fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'approach_selftest'][0]
    ns = dict(np=np, CloseStopAssist=CA.CloseStopAssist)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), 'preflight_final.approach_selftest', 'exec'), ns)
    res = ns['approach_selftest']()
    sys.path.remove(dep)
    return res


def node_mock(tree):
    """Start the patched agent_closestop with a fake f1tenth_stack.agent_node: approach on without APPROACH_OFF, off with it."""
    dep = os.path.join(tree, 'final_k9map/deploy'); fake = os.path.join(tree, 'fake_pkg', 'f1tenth_stack')
    os.makedirs(fake, exist_ok=True); open(os.path.join(fake, '__init__.py'), 'w').close()
    open(os.path.join(fake, 'agent_node.py'), 'w').write(
        "class _Log:\n    def __init__(self): self.lines = []\n"
        "    def info(self, m): self.lines.append(('info', m))\n    def warn(self, m): self.lines.append(('warn', m))\n"
        "class _Lim:\n    speed = 5.0\n"
        "class AgentNode:\n    def __init__(self): self.left_assist = None; self.speed_limiter = _Lim(); self._log = _Log(); self.last_assist_state = None\n"
        "    def get_logger(self): return self._log\n    def report_assist_state(self): self.last_assist_state = self.left_assist.state\n"
        "def main(): pass\n")
    code = ("import sys, json; sys.path[:0] = [%r, %r]; import agent_closestop as A, f1tenth_stack.agent_node as AN; n = AN.AgentNode(); "
            "print(json.dumps(dict(off_file=A.APPROACH_OFF.exists(), ap=n.left_assist.ap is not None, logs=n._log.lines)))") % (os.path.join(tree, 'fake_pkg'), dep)
    res = {}
    for k in ('on', 'off'):
        flag = os.path.join(dep, 'APPROACH_OFF')
        if k == 'off': open(flag, 'w').close()
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        if os.path.exists(flag): os.remove(flag)
        if r.returncode: raise SystemExit('node mock %s failed: %s' % (k, r.stderr[-800:]))
        res[k] = json.loads(r.stdout.strip().splitlines()[-1])
    if not (res['on']['ap'] and not res['on']['off_file'] and not res['off']['ap'] and res['off']['off_file']
            and any(l[0] == 'warn' and 'DISABLED' in l[1] for l in res['off']['logs'])
            and any('Approach slow-down enabled' in l[1] for l in res['on']['logs'])):
        raise SystemExit('node mock: APPROACH_OFF switch not as expected: %s' % res)
    return res


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]; gap10 = '--gap10' in sys.argv
    if len(args) != 3: raise SystemExit(__doc__)
    out, label, over = args[0], args[1], json.loads(args[2])
    bad = set(over) - ALLOWED
    if bad: raise SystemExit('unexpected override keys %s' % sorted(bad))
    tmp = tempfile.mkdtemp(prefix='approach_patch_')
    try:
        A, Bt, C = (os.path.join(tmp, x) for x in 'abc')
        export(A); export(Bt)
        if gap10:
            apply(A, os.path.join(REVIEW, 'closestop_gap10.patch')); apply(Bt, os.path.join(REVIEW, 'closestop_gap10.patch'))
            apply(Bt, os.path.join(REVIEW, 'approach_slow_deploy_after_gap10.patch'))
        else:
            apply(Bt, os.path.join(REVIEW, 'approach_slow_deploy.patch'))
        edit(Bt, label, over, gap10)
        d = subprocess.run(['diff', '-ruN', 'a', 'b'], cwd=tmp, capture_output=True, text=True)
        if d.returncode != 1: raise SystemExit('diff failed %s' % d.stderr)
        open(out, 'w', encoding='utf-8').write(d.stdout)
        export(C)
        if gap10: apply(C, os.path.join(REVIEW, 'closestop_gap10.patch'))
        apply(C, os.path.abspath(out))
        res = selftest(C); nm = node_mock(C)
        prm = res.pop('params')
        print('PATCH', out, 'lines', d.stdout.count('\n'))
        print('VARIANT', label, json.dumps({k: prm[k] for k in sorted(set(over) | {'bumper'})}))
        for k, v in res.items(): print('SELFTEST', k, v)
        for k in ('on', 'off'): print('NODE_MOCK', k, 'approach', nm[k]['ap'], [l[0] + ': ' + l[1][:70] for l in nm[k]['logs']])
        print('SELFTEST_OK')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
