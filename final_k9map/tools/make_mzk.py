#!/usr/bin/env python3
"""Generate the parameterised copies mzK_*.py from the ORIGINAL K package files (laptop tool, deterministic).

    python make_mzk.py PKG_SRC_DIR OUT_DIR

PKG_SRC_DIR = <k9_knowhow_pkg>/files/src/f1tenth (original package, read only).
Every edit is an exact text replacement that must occur exactly once; otherwise nothing is written.
With env MZK_MAP unset or = Qualifying_20261201 the copies execute the original code path (W002 checks bit identity).
"""
import hashlib, sys
from pathlib import Path

Q = 'Qualifying_20261201'

E86_GUARD = '''

def _mzk_route_guard():
    """mzK: if installation/maps/<MAP>/<MAP>_route.png exists, a car whose centre leaves that mask (= drives into the
    other branch of a multi-route map) is marked as collided by the simulator, so every K loop (eval, dev, dagger,
    SAC env, gate) ends the episode exactly like a wall hit. The LiDAR map itself is not changed. Never active on Q."""
    route=SRC/'installation/maps'/MAP/(MAP+'_route.png')
    if not route.is_file():return None
    import yaml
    from PIL import Image
    import f1tenth_gym.envs.base_classes as bc
    if getattr(bc.Simulator,'_mzk_route',None):return bc.Simulator._mzk_route
    spec=yaml.safe_load((SRC/'installation/maps'/MAP/(MAP+'_map.yaml')).read_text())
    res=float(spec['resolution']);ox,oy=float(spec['origin'][0]),float(spec['origin'][1])
    ok=np.array(Image.open(route).convert('L'))[::-1]>127          # row 0 = lowest y
    H,W=ok.shape
    orig_set_map,orig_step=bc.Simulator.set_map,bc.Simulator.step
    def set_map(self,map):
        if isinstance(map,str):name=map
        else:
            name=Path(str(getattr(map,'filepath','') or '')).name
            name=name[:-4] if name.endswith('_map') else name
        self._mzk_on=(name==MAP)
        return orig_set_map(self,map)
    def step(self,control_inputs):
        out=orig_step(self,control_inputs)
        if getattr(self,'_mzk_on',False):
            for i in range(self.num_agents):
                c=int(np.floor((self.agent_poses[i,0]-ox)/res));r=int(np.floor((self.agent_poses[i,1]-oy)/res))
                if not(0<=r<H and 0<=c<W and ok[r,c]):
                    self.collisions[i]=1.0;self._mzk_violations=getattr(self,'_mzk_violations',0)+1
        return out
    bc.Simulator.set_map=set_map;bc.Simulator.step=step;bc.Simulator._mzk_route=str(route)
    return str(route)


MZK_ROUTE=_mzk_route_guard() if MAP!=''' + repr(Q) + ''' else None
'''

EDITS = {
    'hj_eval_qual86.py': [
        ('"""86a evaluator on Qualifying_20261201', '"""[mzK copy: MAP from env MZK_MAP (default Qualifying_20261201) + route guard for multi-route maps]\n86a evaluator on Qualifying_20261201'),
        ("MAP='Qualifying_20261201'\n", "MAP=os.environ.get('MZK_MAP','Qualifying_20261201')\n"),
        ("torch.set_num_threads(1)\n", "torch.set_num_threads(1)\n" + E86_GUARD),
    ],
    'hj_bound97b.py': [
        ('"""97b: time-optimal lap lower bound on Qualifying_20261201', '"""[mzK copy: map from env MZK_MAP (default Qualifying_20261201); RES/origin from its yaml; road limited to <MAP>_route.png if present]\n97b: time-optimal lap lower bound on Qualifying_20261201'),
        ("import json, math, sys, time\n", "import json, math, os, sys, time\n"),
        ("MAPD = SRC / 'installation/maps/Qualifying_20261201'\nRES = 0.05; OX, OY = -3.275, -6.675\n",
         "MAP = os.environ.get('MZK_MAP', 'Qualifying_20261201')\nMAPD = SRC / 'installation/maps' / MAP\nRES = 0.05; OX, OY = -3.275, -6.675\n"
         "if MAP != 'Qualifying_20261201':\n"
         "    import yaml\n"
         "    _spec = yaml.safe_load((MAPD / (MAP + '_map.yaml')).read_text())\n"
         "    RES = float(_spec['resolution']); OX, OY = float(_spec['origin'][0]), float(_spec['origin'][1])\n"),
        ("Image.open(MAPD / 'Qualifying_20261201_map.png')", "Image.open(MAPD / (MAP + '_map.png'))"),
        ("np.loadtxt(MAPD / 'Qualifying_20261201_centerline.csv', delimiter=',')", "np.loadtxt(MAPD / (MAP + '_centerline.csv'), delimiter=',')"),
        ("    road = flab == flab[r0, c0]\n",
         "    road = flab == flab[r0, c0]\n"
         "    if (MAPD / (MAP + '_route.png')).is_file():      # mzK: keep only this route's branch (planning corridor only)\n"
         "        road &= np.array(Image.open(MAPD / (MAP + '_route.png')).convert('L').transpose(Image.FLIP_TOP_BOTTOM)) > 127\n"),
        ("map='Qualifying_20261201',", "map=MAP,"),
    ],
}


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    made = {}
    for name, edits in EDITS.items():
        text = (src / name).read_text()
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f'[STOP] {name}: expected 1 occurrence, found {n}: {old[:60]!r}')
            text = text.replace(old, new)
        made['mzK_' + name[3:]] = (text, hashlib.sha256((src / name).read_bytes()).hexdigest())
    out.mkdir(parents=True, exist_ok=True)
    for fn, (text, orig_sha) in made.items():
        (out / fn).write_text(text)
        print(fn, 'from', orig_sha[:12], '->', hashlib.sha256(text.encode()).hexdigest()[:12])


if __name__ == '__main__':
    main()
