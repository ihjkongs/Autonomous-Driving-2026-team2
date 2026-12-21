"""Map mismatch tests must change the physical raster, including reset scans."""
import numpy as np
from PIL import Image
import pytest
from ruamel.yaml import YAML
import torch

from train_clearance_rl import MAP, load_plants
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.map_perturbation import (axis_warp, audit_variant, bound_cell_edits,
    bounded_inward, PerturbedMapEnvironment, restore_overreaching_corners, write_variant)


def test_axis_warp_and_inward_use_metres_and_preserve_the_original(tmp_path):
    occupied = np.ones((50, 80), bool)
    occupied[10:40, 10:70] = False
    old = occupied.copy()
    spec = dict(resolution=.05, origin=[0., 0., 0.], negate=0,
                occupied_thresh=.65, free_thresh=.196, width=1.5)
    original_path = write_variant(tmp_path/'original', occupied, spec)
    geometry = RasterBodyClearance(original_path)
    shifted, detail = axis_warp(occupied, .05, [0., 0., 0.], .10, 'x',
                               [(2., 1.25, 100., 100., 1.)])
    assert detail['maximum_raster_displacement_m'] == pytest.approx(.1)
    assert np.array_equal(np.nonzero(~shifted)[1], np.nonzero(~occupied)[1]+2)
    narrowed = bounded_inward(occupied, .05, [0., 0., 0.], .10, geometry)
    assert np.array_equal(np.flatnonzero(~narrowed[25]), np.arange(12, 68))
    assert np.array_equal(occupied, old)
    path = write_variant(tmp_path/'shifted', shifted, spec)
    audit = audit_variant(occupied, shifted, geometry, RasterBodyClearance(path), .10)
    assert audit['boundary_distance_within_nominal']


def test_raster_edit_bound_rejects_diagonal_overreach(tmp_path):
    original = np.zeros((12, 12), bool)
    original[:4, :4] = True
    spec = dict(resolution=.05, origin=[0., 0., 0.], negate=0,
                occupied_thresh=.65, free_thresh=.196, width=1.)
    path = write_variant(tmp_path/'base', original, spec)
    proposed = original.copy()
    proposed[4, 4] = True  # opposite corner is sqrt(2)*5cm away
    bounded, rejected = bound_cell_edits(original, proposed, .05, [0., 0., 0.],
                                          .05, RasterBodyClearance(path))
    assert rejected == 1 and np.array_equal(original, bounded)


def test_boundary_check_includes_long_segment_midpoints(tmp_path):
    original = np.ones((50, 50), bool)
    original[10:12, 5:35] = False
    proposed = original.copy()
    proposed[10:12, 8:32] = True
    spec = dict(resolution=.05, origin=[0., 0., 0.], negate=0,
                occupied_thresh=.65, free_thresh=.196, width=1.)
    old_path = write_variant(tmp_path/'old', original, spec)
    new_path = write_variant(tmp_path/'new', proposed, spec)
    restored = restore_overreaching_corners(original, proposed,
        RasterBodyClearance(old_path), RasterBodyClearance(new_path), spec, .05)
    assert np.any(~restored[10:12, 17:23])


def test_changed_map_used_for_initial_lidar_body_scoring_and_every_reset(tmp_path):
    torch.set_num_threads(1)
    spec = YAML(typ='safe').load(MAP.read_text())
    occupied = np.asarray(Image.open(MAP.parent/spec['image']).convert('L')) <= 128
    geometry = RasterBodyClearance(MAP)
    changed = bounded_inward(occupied, spec['resolution'], spec['origin'], .1, geometry)
    path = write_variant(tmp_path/'changed', changed, spec)
    baseline = ClearanceEnvironment(geometry)
    modified = PerturbedMapEnvironment(path)
    parameters = load_plants()[0][0]
    try:
        first, _ = baseline.reset(266000, parameters)
        new, _ = modified.reset(266000, parameters)
        assert np.array_equal(baseline.car.state, modified.car.state)
        assert np.max(abs(new-first)) > .01
        assert np.array_equal(modified.native.track.occupancy_map <= 128, changed[::-1])
        assert np.array_equal(modified.car.scan_simulator.map_img <= 128, changed[::-1])
        assert modified.geometry.obstacles.equals(RasterBodyClearance(path).obstacles)
        assert np.array_equal(new[-1080:], modified.raw['scans'][0])
        for _ in range(3):
            modified.step([0., 0.])
        repeated, _ = modified.reset(266000, parameters)
        assert np.array_equal(new, repeated)
        # The scan simulator is class-shared; either environment must reinstall
        # its own map on reset rather than leaking a previous episode's map.
        original_again, _ = baseline.reset(266000, parameters)
        assert np.array_equal(first, original_again)
        changed_again, _ = modified.reset(266000, parameters)
        assert np.array_equal(new, changed_again)
    finally:
        baseline.close()
        modified.close()
