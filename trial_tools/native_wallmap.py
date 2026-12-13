"""Optional exact-operation WallMap acceleration, outside frozen upstream code.

Array gathering and bilinear lookups use compiled kernels. Refinement reuses
identical intermediates and constant matrices. Original search grids, iterations,
beams, map, filter, recovery and policy remain intact. NumPy matrix/reduction
operations retain their original order.
"""
import argparse
import ctypes
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(__file__).with_suffix('.cpp')
FLAGS = ['-std=c++11', '-O3', '-shared', '-fPIC', '-fno-fast-math', '-ffp-contract=off']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def artifact_paths():
    name = 'wallmap_%s_%s' % (sha(SOURCE)[:16], platform.machine())
    folder = ROOT/'reports/local/native_wallmap'
    return folder/(name+'.so'), folder/(name+'.json')


def validate_build():
    library, record = artifact_paths()
    if not library.is_file() or not record.is_file():
        raise RuntimeError('Native WallMap not built; run bash trial_tools/trial.sh build')
    meta = json.loads(record.read_text())
    if (meta['source_sha256'] != sha(SOURCE) or meta['library_sha256'] != sha(library)
            or meta['machine'] != platform.machine() or meta['flags'] != FLAGS):
        raise RuntimeError('Native WallMap build hash or target mismatch; rebuild')
    return meta


def build():
    library, record = artifact_paths()
    if library.exists() and record.exists():
        try:
            validate_build()
            return library
        except (RuntimeError, ValueError, KeyError):
            # Rebuilding repairs a stale/corrupt cache instead of asking the
            # operator to repeat a build which can never replace it.
            pass
    compiler = shutil.which(os.environ.get('CXX', 'c++'))
    if compiler is None:
        raise RuntimeError('C++ compiler unavailable; native WallMap cannot be built')
    library.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='wallmap_', suffix='.so', dir=str(library.parent))
    os.close(fd)
    try:
        subprocess.run([compiler, *FLAGS, str(SOURCE), '-o', temporary], check=True)
        os.replace(temporary, str(library))
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    record.write_text(json.dumps(dict(source_sha256=sha(SOURCE), library_sha256=sha(library),
        machine=platform.machine(), flags=FLAGS, compiler=compiler,
        compiler_version=subprocess.check_output([compiler, '--version'], text=True).splitlines()[0]), indent=2)+'\n')
    validate_build()
    return library


@lru_cache(maxsize=1)
def kernels():
    validate_build()
    lib = ctypes.CDLL(str(artifact_paths()[0]))
    lib.wallmap_kernel_abi.restype = ctypes.c_int
    if lib.wallmap_kernel_abi() != 1:
        raise RuntimeError('Wrong native WallMap ABI')
    f32 = np.ctypeslib.ndpointer(dtype=np.float32, ndim=1, flags=('C_CONTIGUOUS', 'ALIGNED'))
    f64 = np.ctypeslib.ndpointer(dtype=np.float64, ndim=1, flags=('C_CONTIGUOUS', 'ALIGNED'))
    lib.wallmap_gather.argtypes = [f32, ctypes.c_int, ctypes.c_int,
        f32, f32, f32, f32, f32, f32, ctypes.c_size_t, ctypes.c_size_t, f32]
    lib.wallmap_gather.restype = ctypes.c_int
    lib.wallmap_lookup.argtypes = [f32, ctypes.c_int, ctypes.c_int,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, f64, f64, ctypes.c_size_t, f32]
    lib.wallmap_lookup.restype = ctypes.c_int
    return lib


@lru_cache(maxsize=64)
def search_grid(dxy, dth, sxy, sth):
    """Same relative candidates as upstream; cache only constant construction."""
    xs = np.arange(-dxy, dxy+1e-9, sxy)
    ths = np.arange(-dth, dth+1e-9, sth)
    grid = np.stack(np.meshgrid(xs, xs, ths, indexing='ij'), -1).reshape(-1, 3)
    grid.setflags(write=False)
    return grid


def accelerate_wallmap(wall, verify=False, counts=None):
    if getattr(wall, '_native_wallmap', False):
        return wall
    lib = kernels()
    original_score, original_lookup, original_refine = wall.score, wall.lookup, wall.refine
    if (wall.lik_flat.dtype != np.float32 or not wall.lik_flat.flags.c_contiguous
            or wall.dg_flat.dtype != np.float32 or not wall.dg_flat.flags.c_contiguous):
        raise ValueError('Unsupported WallMap storage contract')
    counts = counts if counts is not None else dict(score=0, lookup=0, grids=0, refine=0)
    regularization = np.diag([1e-3, 1e-3, 1e-3])
    regularization.setflags(write=False)

    def score(pts, poses):
        poses = np.asarray(poses, float)
        pts = np.asarray(pts)
        if poses.ndim != 2 or poses.shape[1] != 3 or pts.ndim != 2 or pts.shape[1] != 2:
            raise ValueError('Bad WallMap score shape')
        inv = 1./wall.res
        cosine = np.cos(poses[:, 2]).astype(np.float32)
        sine = np.sin(poses[:, 2]).astype(np.float32)
        ox = ((poses[:, 0]-wall.org[0])*inv-.5).astype(np.float32)
        oy = ((poses[:, 1]-wall.org[1])*inv-.5).astype(np.float32)
        px = np.ascontiguousarray(pts[:, 0]*inv, dtype=np.float32)
        py = np.ascontiguousarray(pts[:, 1]*inv, dtype=np.float32)
        out = np.empty(len(poses)*len(pts), np.float32)
        status = lib.wallmap_gather(wall.lik_flat, *wall.shape, cosine, sine, ox, oy,
                                   px, py, len(poses), len(pts), out)
        if status:
            raise RuntimeError('Native WallMap score failed: %d' % status)
        # Preserve NumPy's pairwise sum order, rather than a C serial reduction.
        result = out.reshape(len(poses), len(pts)).mean(1)
        if verify and not np.array_equal(result, original_score(pts, poses)):
            raise RuntimeError('Native/NumPy WallMap score mismatch; drive unavailable')
        counts['score'] += 1
        return result

    def lookup(wx, wy):
        wx, wy = np.asarray(wx), np.asarray(wy)
        # Upstream tracking uses double coordinates. Keep all other NumPy dtype
        # promotion/shape behavior by delegating uncommon input forms verbatim.
        if wx.dtype != np.float64 or wy.dtype != np.float64 or wx.ndim != 1 or wy.ndim != 1:
            return original_lookup(wx, wy)
        if wx.shape != wy.shape:
            raise ValueError('Bad WallMap lookup input')
        x, y = np.ascontiguousarray(wx), np.ascontiguousarray(wy)
        out = np.empty(len(x)*3, np.float32)
        status = lib.wallmap_lookup(wall.dg_flat.reshape(-1), *wall.shape,
            float(wall.org[0]), float(wall.org[1]), float(wall.res), x, y, len(x), out)
        if status:
            raise RuntimeError('Native WallMap lookup failed: %d' % status)
        result = out.reshape(-1, 3)
        if verify and not np.array_equal(result, original_lookup(wx, wy)):
            raise RuntimeError('Native/NumPy WallMap lookup mismatch; drive unavailable')
        counts['lookup'] += 1
        return result

    def search(pts, guess, dxy, dth, sxy, sth, levels=2, coarse_pts=None):
        best = np.asarray(guess, float)
        for lv in range(levels):
            relative = search_grid(dxy, dth, sxy, sth)
            if verify:
                xs = np.arange(-dxy, dxy+1e-9, sxy)
                ths = np.arange(-dth, dth+1e-9, sth)
                expected = np.stack(np.meshgrid(xs, xs, ths, indexing='ij'), -1).reshape(-1, 3)
                if not np.array_equal(relative, expected):
                    raise RuntimeError('Native WallMap cached grid mismatch; drive unavailable')
            counts['grids'] += 1
            grid = relative+best
            sc = score(coarse_pts if lv == 0 and coarse_pts is not None else pts, grid)
            best = grid[int(np.argmax(sc))]
            dxy, dth, sxy, sth = sxy, sth, sxy/3, sth/3
        return best

    def refine(pts, pose, iters=6, huber=0.10):
        # Same Gauss-Newton equations as the frozen WallMap.refine. Reuse the
        # identical weighted Jacobian and diagonal; avoid np.clip's dispatcher
        # for the two-element/scalar step bounds. No iterations are removed.
        p = np.array(pose, float)
        for _ in range(iters):
            c, s = np.cos(p[2]), np.sin(p[2])
            wx = c*pts[:, 0]-s*pts[:, 1]+p[0]
            wy = s*pts[:, 0]+c*pts[:, 1]+p[1]
            dg = wall.lookup(wx, wy).astype(float)
            d, gx, gy = dg[:, 0], dg[:, 1], dg[:, 2]
            dwx_dth = -s*pts[:, 0]-c*pts[:, 1]
            dwy_dth = c*pts[:, 0]-s*pts[:, 1]
            J = np.stack([gx, gy, gx*dwx_dth+gy*dwy_dth], 1)
            w = np.where(d < huber, 1.0, huber/np.maximum(d, 1e-6))
            weighted = J*w[:, None]
            H = weighted.T@J+regularization
            step = -np.linalg.solve(H, weighted.T@d)
            step[:2] = np.minimum(np.maximum(step[:2], -0.1), 0.1)
            step[2] = np.minimum(np.maximum(step[2], -0.05), 0.05)
            p += step
            if np.abs(step).max() < 1e-4:
                break
        inl = d < 0.15
        Ji = J[inl]
        info = Ji.T@Ji
        rms = float(np.sqrt(np.mean(d[inl]**2))) if inl.any() else 1.0
        result = (p, rms, float(inl.mean()), info, int(inl.sum()))
        if verify and not all(np.array_equal(a, b) for a, b in
                              zip(result, original_refine(pts, pose, iters=iters, huber=huber))):
            raise RuntimeError('Native/NumPy WallMap refinement mismatch; drive unavailable')
        counts['refine'] = counts.get('refine', 0)+1
        return result

    wall.score, wall.lookup, wall.search, wall.refine = score, lookup, search, refine
    wall._native_wallmap = True
    wall._native_verified_calls = counts
    return wall


def accelerate_driver(driver, verify=False):
    """Only the new localizer factory is wrapped; upstream files stay frozen."""
    original = driver._new_localizer
    counts = dict(score=0, lookup=0, grids=0, refine=0)

    def new_localizer(*args, **kwargs):
        loc = original(*args, **kwargs)
        accelerate_wallmap(loc.M, verify=verify, counts=counts)
        return loc

    driver._new_localizer = new_localizer
    driver._native_verified_calls = counts
    return driver


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', required=True)
    parser.parse_args()
    print('Native WallMap built:', build())
