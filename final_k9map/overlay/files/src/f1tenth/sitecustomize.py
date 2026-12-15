"""final_k9map: run the K scripts on another map without editing them. INACTIVE unless env MZK_MAP is set.

When MZK_MAP is set, `import hj_<name>` loads `mzK_<name>.py` from this folder under the ORIGINAL module name
(only for the names in _REDIRECT whose mzK_ file exists). Every other module is untouched, so the downstream
scripts (dev, sim, env, dagger, sac, gate) keep their own code and pick up the map through hj_eval_qual86.MAP.

Python imports this file at start-up because env_pkg.sh puts '.' (= src/f1tenth, the cwd of every K script) on
PYTHONPATH; subprocesses started by the scripts inherit both the env var and the cwd.
Check:  MZK_MAP=X python -c "import hj_eval_qual86 as E; print(E.__file__, E.MAP)"
"""
import os

_REDIRECT = ('hj_eval_qual86', 'hj_bound97b')

if os.environ.get('MZK_MAP'):
    import sys
    import importlib.abc
    import importlib.util
    from pathlib import Path

    _HERE = Path(__file__).resolve().parent

    class _MzkFinder(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name not in _REDIRECT:
                return None
            f = _HERE / ('mzK_' + name[3:] + '.py')
            if not f.is_file():
                return None
            return importlib.util.spec_from_file_location(name, str(f))

    if not any(type(f).__name__ == '_MzkFinder' for f in sys.meta_path):
        sys.meta_path.insert(0, _MzkFinder())
