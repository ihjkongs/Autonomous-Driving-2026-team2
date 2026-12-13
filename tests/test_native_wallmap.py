"""Kernel parity at boundaries and recorded-pipeline parity with filter state."""
import json
import sys

import numpy as np
import pytest

from trial_profile import ROOT, make_driver, verify_bundle
from native_wallmap import accelerate_wallmap, build, validate_build
import native_wallmap

sys.path.insert(0, str(ROOT/'ros2_ws/src/f1tenth/tools/mapping'))
from loc_filter import WallMap


@pytest.fixture(scope='module', autouse=True)
def compiled_kernel():
    build()
    return validate_build()


def small_map():
    # Binary-exact cell geometry lets ties-to-even rounding be tested directly.
    wall = WallMap.__new__(WallMap)
    wall.res = .125
    wall.org = np.array([-2., -3.])
    wall.shape = (11, 13)
    rng = np.random.RandomState(123)
    wall.lik_flat = rng.uniform(0, 1, 143).astype(np.float32)
    wall.dg_flat = rng.uniform(-1, 1, (143, 3)).astype(np.float32)
    return wall


@pytest.mark.parametrize('dtype', [np.float32, np.float64])
def test_score_exact_at_random_poses_cell_ties_and_clamped_edges(dtype):
    wall = small_map(); rng = np.random.RandomState(49)
    poses = np.r_[rng.uniform(-20, 20, (137, 3)), [[-1.9375, -2.9375, 0.]]]
    points = np.r_[rng.uniform(-10, 10, (359, 2)),
                   [[.0625, .0625], [.1875, .1875], [.3125, .3125], [-.0625, -.0625]]].astype(dtype)
    expected = wall.score(points, poses)
    accelerate_wallmap(wall, verify=True)
    assert np.array_equal(wall.score(points, poses), expected)


@pytest.mark.parametrize('dtype', [np.float32, np.float64])
def test_lookup_exact_at_edges_and_strided_coordinates(dtype):
    wall = small_map(); rng = np.random.RandomState(98)
    x = np.r_[rng.uniform(-20, 20, 600), [-2., -1.9375, -1.875, -.5, 0., 100.]].astype(dtype)[::2]
    y = np.r_[rng.uniform(-20, 20, 600), [-3., -2.9375, -2.875, -1.75, 0., 100.]].astype(dtype)[::2]
    expected = wall.lookup(x, y)
    accelerate_wallmap(wall, verify=True)
    assert np.array_equal(wall.lookup(x, y), expected)
    assert wall.lookup(np.zeros(0), np.zeros(0)).shape == (0, 3)


def test_cached_search_preserves_result_and_does_not_mutate_guess():
    wall = small_map(); rng = np.random.RandomState(70)
    pts = rng.normal(size=(90, 2))*.3; guess = np.array([-1.5, -2.5, .03])
    saved = guess.copy()
    expected = wall.search(pts, guess, .12, np.radians(6), .04, np.radians(2))
    accelerate_wallmap(wall, verify=True)
    assert np.array_equal(wall.search(pts, guess, .12, np.radians(6), .04, np.radians(2)), expected)
    assert np.array_equal(guess, saved)


@pytest.mark.parametrize('huber', [.01, .10, .5])
def test_refinement_reuse_preserves_every_result_and_inputs(huber):
    wall = small_map(); rng = np.random.RandomState(41)
    points = rng.normal(size=(90, 2))*.3
    pose = np.array([-1.5, -2.5, .03])
    saved_points, saved_pose = points.copy(), pose.copy()
    expected = wall.refine(points, pose, iters=9, huber=huber)
    accelerate_wallmap(wall, verify=True)
    actual = wall.refine(points, pose, iters=9, huber=huber)
    assert all(np.array_equal(a, b) for a, b in zip(actual, expected))
    assert np.array_equal(points, saved_points) and np.array_equal(pose, saved_pose)


def test_refinement_keeps_the_no_inlier_result():
    wall = small_map()
    wall.dg_flat[:, 0] = 5.
    points, pose = np.ones((25, 2))*.1, np.zeros(3)
    expected = wall.refine(points, pose)
    accelerate_wallmap(wall, verify=True)
    actual = wall.refine(points, pose)
    assert all(np.array_equal(a, b) for a, b in zip(actual, expected))
    assert actual[1] == 1. and actual[-1] == 0


def test_nonfinite_coordinates_fail_without_a_native_array_access():
    wall = accelerate_wallmap(small_map())
    with pytest.raises(RuntimeError, match='lookup failed'):
        wall.lookup(np.array([float('nan')]), np.array([0.]))
    with pytest.raises(RuntimeError, match='score failed'):
        wall.score(np.array([[float('nan'), 0.]]), np.zeros((1, 3)))


def test_divergent_native_kernel_is_rejected_by_exact_value_validation(monkeypatch):
    class WrongKernel:
        def wallmap_gather(self, *args):
            args[-1][:] = 0.
            return 0

    monkeypatch.setattr(native_wallmap, 'kernels', lambda: WrongKernel())
    wall = accelerate_wallmap(small_map(), verify=True)
    with pytest.raises(RuntimeError, match='score mismatch'):
        wall.score(np.zeros((4, 2)), np.zeros((2, 3)))


def replay(backend, cap):
    meta = json.loads((ROOT/'fixtures/qualifying_real_900.json').read_text())
    driver = make_driver(cap, start_pose=meta['initial_rough_pose'], backend=backend,
                         verify_native=backend == 'native_wallmap')
    driver.set_enabled(True)
    rows, modes = [], []
    with np.load(ROOT/'fixtures/qualifying_real_900.npz') as f:
        d = {k:f[k] for k in f.files}
    for i, scan in enumerate(d['scans']):
        if i in (300, 650):
            driver.set_enabled(False)
        if i in (305, 655):
            driver.set_enabled(True)
        t = 10.+float(d['t'][i])
        driver.on_core(t, float(d['erpm'][i])); driver.on_steer(t, float(d['steering'][i]))
        command = driver.on_scan(t, scan, float(d['amin']), float(d['ainc']))
        p = driver.last; loc = driver.loc
        rows.append(np.r_[command, p['x'], p['y'], p['yaw'], p['quality'], p['s'],
                          loc.P.ravel(), loc.w, loc.k, loc.n_rej, loc.dxy_ema,
                          driver.prev_action, driver.hist.features()])
        modes.append((p['mode'], bool(loc.last.get('accepted')), p['res_on']))
    return np.asarray(rows), modes


@pytest.mark.parametrize('cap', [3., 8.])
def test_full900_frame_commands_poses_covariance_quality_and_restart_history_bit_exact(cap):
    original, a_modes = replay('numpy', cap)
    native, b_modes = replay('native_wallmap', cap)
    assert original.shape[0] == 900
    assert np.array_equal(original, native)
    assert a_modes == b_modes
    verify_bundle()  # Frozen source, weights and maps still match their manifest.
