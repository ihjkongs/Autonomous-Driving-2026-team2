"""final_k9map: run the K scripts on another map without editing them. INACTIVE unless env MZK_MAP is set.

When MZK_MAP is set:
  1. `import hj_<name>` loads `mzK_<name>.py` from this folder under the ORIGINAL module name
     (only for the names in _REDIRECT whose mzK_ file exists).
  2. after the modules in _PATCH have been executed normally, mzK_patch.apply(module) re-compiles a few of their
     functions with exact text replacements (straight-line oscillation window, G5 audit map files). See mzK_patch.py.
Every other module is untouched, so the downstream scripts (dev, sim, dagger, gate) keep their own code and pick up the
map through hj_eval_qual86.MAP.

Python imports this file at start-up because env_pkg.sh puts '.' (= src/f1tenth, the cwd of every K script) on
PYTHONPATH; subprocesses started by the scripts inherit both the env var and the cwd.
Check:  MZK_MAP=X python -c "import hj_eval_qual86 as E, hj_sim99da as S; print(E.__file__, E.MAP, S._MZK_PATCHED)"
"""
import os

_REDIRECT = ('hj_eval_qual86', 'hj_bound97b')
_PATCH = ('sim', 'hj_sim97b', 'hj_sim99da', 'hj_gate97j')

if os.environ.get('MZK_MAP'):
    import sys
    import importlib.abc
    import importlib.util
    from pathlib import Path

    _HERE = Path(__file__).resolve().parent

    class _MzkPatchLoader(importlib.abc.Loader):
        def __init__(self, inner):
            self._inner = inner

        def create_module(self, spec):
            return self._inner.create_module(spec)

        def exec_module(self, module):
            self._inner.exec_module(module)
            import mzK_patch
            mzK_patch.apply(module)

        def __getattr__(self, k):
            return getattr(self._inner, k)

    class _MzkFinder(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name in _REDIRECT:
                f = _HERE / ('mzK_' + name[3:] + '.py')
                if not f.is_file():
                    return None
                return importlib.util.spec_from_file_location(name, str(f))
            if name in _PATCH:
                for finder in sys.meta_path:
                    if finder is self or not hasattr(finder, 'find_spec'):
                        continue
                    spec = finder.find_spec(name, path, target)
                    if spec is not None:
                        if spec.loader is not None and not isinstance(spec.loader, _MzkPatchLoader):
                            spec.loader = _MzkPatchLoader(spec.loader)
                        return spec
            return None

    if not any(type(f).__name__ == '_MzkFinder' for f in sys.meta_path):
        sys.meta_path.insert(0, _MzkFinder())
