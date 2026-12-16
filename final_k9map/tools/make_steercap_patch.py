#!/usr/bin/env python3
"""Build the real-car steering-linked speed cap deploy patch (final_k9map W015 rule mzK_steercap.SteerCap). Laptop only: the
repository, deploy/ and the Jetson are not changed; the result is a new patch file for the user to approve.

    python make_steercap_patch.py OUT.patch LABEL 'JSON_PARAMS'

    e.g. python make_steercap_patch.py ../review/steercap_deploy_sc18n.patch sc18n \
         '{"u0": 0.36, "u1": 0.45, "vtop": 3.0, "vmin": 1.8, "hold": 0.6}'

Written 2026-12-16 10:4x KST after the field bags (B cap 3: front-corner contact twice a lap at the left-end hairpin; review/
field_20261216/ANALYSIS.md). The patch is against HEAD without the approach slow-down patch (they touch the same files; if both are
approved, rebuild this one on top of the approach patch).
  1. export HEAD's deploy files and the overlay rule files into two scratch trees (git archive; the worktree is not touched)
  2. edit the second tree:
     - deploy/closestop_assist.py: load overlay mzK_steercap.SteerCap (same file as the W015 sim), STEERCAP_REAL_CAR = the variant;
       in update() after the close-range stop: target speed = min(target speed, cap(model steer, now)); state 'steer_cap' while it
       lowers the speed (published on /agent/assist_status and logged by the node); blocked_close keeps priority
     - field switch: if final_k9map/deploy/STEERCAP_OFF exists when the node starts, the cap is off (warn log at start; preflight
       reports steercap_node off). final.sh starts the node with env -i, so an environment variable would not reach it
     - deploy/agent_closestop.py: start log of the cap (or DISABLED warn)
     - deploy/tools/final_profile.py: CODE gains overlay mzK_steercap.py (hash-registered by freeze_final --refresh)
     - deploy/tools/freeze_final.py: rel['steercap'] records the variant
     - deploy/tools/preflight_final.py: steercap_selftest() (synthetic: empty scan, steer 0 / u1 / back to 0 within and after hold)
  3. diff the trees into OUT.patch, re-apply it to a fresh export, run the patched preflight self-tests there (close-stop + steer cap;
     no torch, ROS or simulator) and the node start with a fake f1tenth_stack.agent_node with and without STEERCAP_OFF
"""
import ast, json, os, shutil, subprocess, sys, tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.check_output(['git', '-C', HERE, 'rev-parse', '--show-toplevel'], text=True).strip()
PATHS = ['final_k9map/deploy/agent_closestop.py', 'final_k9map/deploy/closestop_assist.py', 'final_k9map/deploy/tools/final_profile.py',
         'final_k9map/deploy/tools/freeze_final.py', 'final_k9map/deploy/tools/preflight_final.py',
         'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py', 'final_k9map/overlay/files/src/f1tenth/mzK_steercap.py']
KEYS = ('u0', 'u1', 'vtop', 'vmin', 'hold')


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


def pylit(p):
    return 'dict(%s)' % ', '.join('%s=%r' % (k, float(p[k])) for k in KEYS)


def edit(tree, label, p):
    ca = os.path.join(tree, 'final_k9map/deploy/closestop_assist.py')
    sub1(ca, "the speed limiter's last command (the node has no odometry), as in the bag replay.\n\"\"\"",
         "the speed limiter's last command (the node has no odometry), as in the bag replay.\n\n"
         "Steering-linked speed cap (final_k9map W015, tools/make_steercap_patch.py): the real car turns less than every sim gate plant,\n"
         "so the target speed is also capped by overlay mzK_steercap.SteerCap (the W015 sim rule) from the model steering:\n"
         "min(target, cap(|steer|, now)); the state is 'steer_cap' while it lowers the speed (blocked_close keeps priority). Off when the\n"
         "file deploy/STEERCAP_OFF exists at node start.\n\"\"\"")
    sub1(ca, "REAL_CAR = dict(bumper=0.22)\n",
         "REAL_CAR = dict(bumper=0.22)\n"
         "SC_RULE_FILE = ROOT / 'final_k9map/overlay/files/src/f1tenth/mzK_steercap.py'\n"
         "STEERCAP_REAL_CAR = %s   # W015 variant %s (tools/make_steercap_patch.py)\n"
         "STEERCAP_OFF = Path(__file__).resolve().parent / 'STEERCAP_OFF'   # field switch: touch + restart = steer-linked cap off\n" % (pylit(p), label))
    sub1(ca, "def load_rule():\n    spec = importlib.util.spec_from_file_location('mzK_closestop_deploy', str(RULE_FILE))\n"
             "    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n    return mod\n",
         "def load_rule(path=RULE_FILE, name='mzK_closestop_deploy'):\n    spec = importlib.util.spec_from_file_location(name, str(path))\n"
         "    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n    return mod\n")
    sub1(ca, "        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'; self.n_engage = 0; self.last_event = None\n",
         "        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'; self.n_engage = 0; self.last_event = None\n"
         "        self.SC = load_rule(SC_RULE_FILE, 'mzK_steercap_deploy')\n"
         "        self.sc = None if STEERCAP_OFF.exists() else self.SC.SteerCap(**STEERCAP_REAL_CAR)\n")
    sub1(ca, "    @property\n    def blocked(self):\n",
         "    @property\n    def steercap_params(self):\n        return dict(STEERCAP_REAL_CAR) if self.sc is not None else None\n\n"
         "    @property\n    def blocked(self):\n")
    sub1(ca, "        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'\n\n",
         "        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'\n"
         "        if self.sc is not None: self.sc.reset()\n\n")
    sub1(ca, "        self.state = 'blocked_close' if active else 'idle'\n        return steer, speed\n",
         "        capped = False\n"
         "        if self.sc is not None:\n"
         "            cap = self.sc.update(float(steer), float(now))\n"
         "            if cap < speed: speed = cap; capped = True\n"
         "        self.state = 'blocked_close' if active else ('steer_cap' if capped else 'idle')\n        return steer, speed\n")
    sub1(ca, "    def engagements(self):\n        return self.n_engage + self.cs.n_engage\n",
         "    def engagements(self):\n        return self.n_engage + self.cs.n_engage\n\n"
         "    def steercap_engagements(self):\n        return self.sc.n_engage if self.sc is not None else 0\n")
    ac = os.path.join(tree, 'final_k9map/deploy/agent_closestop.py')
    sub1(ac, "from closestop_assist import CloseStopAssist  # noqa: E402\n", "from closestop_assist import CloseStopAssist, STEERCAP_OFF  # noqa: E402\n")
    sub1(ac, "        json.dumps(self.left_assist.params, sort_keys=True), self.left_assist.CS.__file__))\n",
         "        json.dumps(self.left_assist.params, sort_keys=True), self.left_assist.CS.__file__))\n"
         + ("    if self.left_assist.sc is None:\n"
          "        self.get_logger().warn('Steer-linked speed cap DISABLED: %s exists (delete it and restart to enable)' % STEERCAP_OFF)\n"
          "    else:\n"
          "        self.get_logger().info('Steer-linked speed cap enabled (final_k9map W015 LABEL): %s rule=%s' % (\n"
          "            json.dumps(self.left_assist.steercap_params, sort_keys=True), self.left_assist.SC.__file__))\n").replace('LABEL', label))
    fp = os.path.join(tree, 'final_k9map/deploy/tools/final_profile.py')
    sub1(fp, "'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py', ",
         "'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py', 'final_k9map/overlay/files/src/f1tenth/mzK_steercap.py', ")
    ff = os.path.join(tree, 'final_k9map/deploy/tools/freeze_final.py')
    sub1(ff, "rel['files'] = {c: digest(ROOT / c) for c in CODE}\n",
         "rel['steercap'] = dict(%s, variant=%r, rule='final_k9map/overlay/files/src/f1tenth/mzK_steercap.py SteerCap, parameters "
         "deploy/closestop_assist.STEERCAP_REAL_CAR (W015 %s); runs inside the close-stop assist; off when deploy/STEERCAP_OFF exists')\n"
         "rel['files'] = {c: digest(ROOT / c) for c in CODE}\n" % (', '.join('%s=%r' % (k, float(p[k])) for k in KEYS), label, label))
    pf = os.path.join(tree, 'final_k9map/deploy/tools/preflight_final.py')
    sub1(pf, "        report['closestop_selftest'] = closestop_selftest() if a.closestop == 'on' else 'off'\n",
         "        report['closestop_selftest'] = closestop_selftest() if a.closestop == 'on' else 'off'\n"
         "        report['steercap_selftest'] = steercap_selftest() if a.closestop == 'on' else 'off'\n"
         "        report['steercap_node'] = 'off (final_k9map/deploy/STEERCAP_OFF exists)' if (Path(__file__).resolve().parents[1] / 'STEERCAP_OFF').exists() else 'on'\n")
    sub1(pf, "\n\ndef main():\n", "\n\n" + SELFTEST + "\n\n\ndef main():\n")


SELFTEST = '''def steercap_selftest():
    """steering-linked speed cap on an empty synthetic scan with the node's parameters (STEERCAP_REAL_CAR): steer 0 at 3 m/s is not
    capped; steer u1 caps to vmin (state steer_cap); steer 0 again stays at vmin within `hold` s and is released after it."""
    X = CloseStopAssist(lambda: 1.0); prm = X.steercap_params
    if prm is None: return 'off (STEERCAP_OFF)'
    empty = np.full(1080, 8., np.float32); out = {}; h = float(prm['hold'])
    seq = [(0., 0.), (prm['u1'], .1), (-prm['u1'], .2), (0., .2 + max(.5 * h, .01)), (0., .25 + h)]
    got = []
    for st, t in seq:
        _, sp = X.update(empty, st, 3.0, t); got.append((round(sp, 2), X.state))
    out['speed_state'] = got
    vm = round(float(prm['vmin']), 2); exp_held = vm if h > 0 else 3.0
    exp = [(3.0, 'idle'), (vm, 'steer_cap'), (vm, 'steer_cap'), (exp_held, 'steer_cap' if h > 0 else 'idle'), (3.0, 'idle')]
    if got != exp: raise ValueError('steer-cap self-test: expected %s, got %s' % (exp, got))
    out['params'] = prm
    return out'''


def selftest(tree):
    """Run the patched preflight closestop_selftest and steercap_selftest against the patched CloseStopAssist (synthetic scans only)."""
    dep = os.path.join(tree, 'final_k9map/deploy')
    sys.path.insert(0, dep)
    sys.modules.pop('closestop_assist', None)
    import closestop_assist as CA    # noqa: E402
    src = open(os.path.join(dep, 'tools/preflight_final.py'), encoding='utf-8').read()
    fns = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ('closestop_selftest', 'steercap_selftest')]
    ns = dict(np=np, CloseStopAssist=CA.CloseStopAssist)
    exec(compile(ast.Module(body=fns, type_ignores=[]), 'preflight_final.selftests', 'exec'), ns)
    res = dict(closestop=ns['closestop_selftest'](), steercap=ns['steercap_selftest']())
    flag = os.path.join(dep, 'STEERCAP_OFF'); open(flag, 'w').close()
    try: res['steercap_with_off_file'] = ns['steercap_selftest']()
    finally: os.remove(flag)
    sys.path.remove(dep); sys.modules.pop('closestop_assist', None)
    return res


def node_mock(tree):
    """Start the patched agent_closestop with a fake f1tenth_stack.agent_node: cap on without STEERCAP_OFF, off with it."""
    dep = os.path.join(tree, 'final_k9map/deploy'); fake = os.path.join(tree, 'fake_pkg', 'f1tenth_stack')
    os.makedirs(fake, exist_ok=True); open(os.path.join(fake, '__init__.py'), 'w').close()
    open(os.path.join(fake, 'agent_node.py'), 'w').write(
        "class _Log:\n    def __init__(self): self.lines = []\n"
        "    def info(self, m): self.lines.append(('info', m))\n    def warn(self, m): self.lines.append(('warn', m))\n"
        "class _Lim:\n    speed = 5.0\n"
        "class AgentNode:\n    def __init__(self): self.left_assist = None; self.speed_limiter = _Lim(); self._log = _Log(); self.last_assist_state = None\n"
        "    def get_logger(self): return self._log\n    def report_assist_state(self): self.last_assist_state = self.left_assist.state\n"
        "def main(): pass\n")
    code = ("import sys, json, numpy as np; sys.path[:0] = [%r, %r]; import agent_closestop as A, f1tenth_stack.agent_node as AN; n = AN.AgentNode(); "
            "s, v = n.left_assist.update(np.full(1080, 8., np.float32), 0.47, 3.0, 0.0); "
            "print(json.dumps(dict(off_file=A.STEERCAP_OFF.exists(), sc=n.left_assist.sc is not None, v=v, state=n.left_assist.state, logs=n._log.lines)))") % (
        os.path.join(tree, 'fake_pkg'), dep)
    res = {}
    for k in ('on', 'off'):
        flag = os.path.join(dep, 'STEERCAP_OFF')
        if k == 'off': open(flag, 'w').close()
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        if os.path.exists(flag): os.remove(flag)
        if r.returncode: raise SystemExit('node mock %s failed: %s' % (k, r.stderr[-800:]))
        res[k] = json.loads(r.stdout.strip().splitlines()[-1])
    if not (res['on']['sc'] and not res['on']['off_file'] and res['on']['v'] < 3.0 and res['on']['state'] == 'steer_cap'
            and not res['off']['sc'] and res['off']['off_file'] and res['off']['v'] == 3.0 and res['off']['state'] == 'idle'
            and any(l[0] == 'warn' and 'DISABLED' in l[1] for l in res['off']['logs'])
            and any('Steer-linked speed cap enabled' in l[1] for l in res['on']['logs'])):
        raise SystemExit('node mock: STEERCAP_OFF switch not as expected: %s' % res)
    return res


def main():
    args = sys.argv[1:]
    if len(args) != 3: raise SystemExit(__doc__)
    out, label, p = args[0], args[1], json.loads(args[2])
    if set(p) != set(KEYS): raise SystemExit('parameters must be exactly %s' % (KEYS,))
    tmp = tempfile.mkdtemp(prefix='steercap_patch_')
    try:
        A, Bt, C = (os.path.join(tmp, x) for x in 'abc')
        export(A); export(Bt); edit(Bt, label, p)
        d = subprocess.run(['diff', '-ruN', 'a', 'b'], cwd=tmp, capture_output=True, text=True)
        if d.returncode != 1: raise SystemExit('diff failed %s' % d.stderr)
        open(out, 'w', encoding='utf-8').write(d.stdout)
        export(C); apply(C, os.path.abspath(out))
        res = selftest(C); nm = node_mock(C)
        print('PATCH', out, 'lines', d.stdout.count('\n'))
        print('VARIANT', label, json.dumps(res['steercap'].pop('params')))
        print('SELFTEST closestop', {k: v for k, v in res['closestop'].items() if k != 'params'})
        print('SELFTEST steercap', res['steercap'])
        print('SELFTEST steercap_with_off_file', res['steercap_with_off_file'])
        for k in ('on', 'off'): print('NODE_MOCK', k, 'cap', nm[k]['sc'], 'v', nm[k]['v'], nm[k]['state'], [l[0] + ': ' + l[1][:80] for l in nm[k]['logs']])
        print('SELFTEST_OK')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
