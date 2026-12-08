"""Physical units, causal localization and selected-command feedback contracts."""
import copy
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.mapped_route import CausalLocalizer, Grid, MappedPolicy, Route, SegmentController

DIRECTORY = ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames'


@pytest.fixture
def room(tmp_path):
    image = np.full((89, 209), 255, np.uint8)
    image[:3] = image[-3:] = 0; image[:, :3] = image[:, -3:] = 0
    Image.fromarray(image).save(tmp_path/'room.png')
    (tmp_path/'map.yaml').write_text(yaml.safe_dump(dict(image='room.png', resolution=.05,
        origin=[-5.225, -2.225, 0.], negate=0, occupied_thresh=.65, free_thresh=.196)))
    return Grid(tmp_path/'map.yaml')


def room_scan(x=0., y=0., yaw=0.):
    angles = np.linspace(-2.35, 2.35, 1080)+yaw
    c, s = np.cos(angles), np.sin(angles)
    x += .13*np.cos(yaw); y += .13*np.sin(yaw)
    rx = np.where(c>0, (5.075-x)/np.maximum(c, 1e-9), (-5.075-x)/np.minimum(c, -1e-9))
    ry = np.where(s>0, (2.075-y)/np.maximum(s, 1e-9), (-2.075-y)/np.minimum(s, -1e-9))
    return np.minimum(rx, ry).astype(np.float32)


def options():
    return yaml.safe_load((DIRECTORY/'profile.yaml').read_text())


def test_initial_pose_must_be_known_free_and_finite(room):
    tracker = CausalLocalizer(room, options()['localization'])
    for p in [[30., 0., 0.], [0., np.nan, 0.], [5.2, 0., 0.]]:
        with pytest.raises(ValueError):
            tracker.initialize(p, 0.)
    assert not tracker.update(room_scan(), 0.)['valid']


def test_scan_matching_recovers_initial_error_without_pose_feedback(room):
    tracker = CausalLocalizer(room, options()['localization'])
    tracker.initialize([.06, -.04, .03], 0.)
    for i in range(24):
        status = tracker.update(room_scan(), i*.025)
    assert status['valid']
    assert np.linalg.norm(np.asarray(status['pose'])[:2]) < .08
    assert abs(status['pose'][2]) < .02
    assert np.isfinite(status['covariance']).all()


def test_missing_returns_and_time_discontinuity_revoke_validity(room):
    tracker = CausalLocalizer(room, options()['localization'])
    tracker.initialize([0., 0., 0.], 0.)
    for i in range(20):
        tracker.update(room_scan(), i*.025)
    assert tracker.snapshot(.475)['valid']
    assert not tracker.update(np.full(1080, 30.), .6)['valid']
    assert not tracker.update(room_scan(), 1.)['valid']
    assert tracker.reinitialize_required


def test_route_projection_keeps_progress_continuous():
    route = Route(ROOT/options()['route_csv'])
    s = 5.; p = route.point(s); index = int(s/route.ds)
    result = route.project(np.r_[p, route.heading[index]], previous=s-.1)
    assert abs(result['s']-s) < .15
    assert result['distance'] < .03


def test_active_controller_stops_without_a_fresh_localization():
    route = Route(ROOT/options()['route_csv'])
    ctrl = SegmentController(route, options()['controller'], 6.)
    ctrl.record([.2, 2.], 1.)
    command, status = ctrl.select([-.3, 6.], {'valid':False}, room_scan(), 1.025)
    assert status['mode'] == 'localization_stop'
    assert command[0] == .2
    assert 0. < command[1] < 2.


def test_map_control_is_bounded_and_never_forces_eight_at_a_turn():
    route = Route(ROOT/options()['route_csv'])
    ctrl = SegmentController(route, options()['controller'], 8.)
    p = route.point(6.); i = int(6./route.ds)
    loc = dict(valid=True, pose=[*p, route.heading[i]], speed_estimate_mps=3.)
    for k in range(40):
        command, status = ctrl.select([.3, 2.], loc, np.full(1080, 30.), 1.+k*.025)
        previous = ctrl.previous.copy()
        assert abs(command[0]-previous[0]) <= 3.5*.025+1e-8
        assert -6.*.025-1e-8 <= command[1]-previous[1] <= 6.*.025+1e-8
        assert abs(command[0]) <= .48 and 0 <= command[1] <= 8.
        ctrl.record(command, 1.+k*.025)
    assert status['mode'] == 'map_route'
    assert ctrl.profile.min() < 8.


def test_front_obstacle_can_veto_map_acceleration():
    route = Route(ROOT/options()['route_csv'])
    ctrl = SegmentController(route, options()['controller'], 8.)
    scan = np.full(1080, 30.); scan[535:545] = .20
    cmd, status = ctrl.select([0., 8.], {'valid':False}, scan, 1.)
    assert status['mode'] == 'front_stop' and cmd[1] == 0.


class BasePolicy:
    metadata = dict(format='f1tenth-recurrent-lidar-v2', model_number=24)
    startup_stats = {}; recurrent = True
    def __init__(self):
        self.commands = []
        self.calls = 0
    def predict(self, scan, now):
        self.calls += 1
        return .12, 2.4
    def record_command(self, steer, speed):
        self.commands.append((steer, speed))
    def reset(self):
        pass


def test_shadow_keeps_nominal_and_feedback_uses_actual_selected_command():
    base = BasePolicy()
    runner = MappedPolicy(base, DIRECTORY/'profile.yaml', ROOT, 6., 'shadow')
    assert runner.predict(room_scan(), 1.) == (.12, 2.4)
    assert runner.status['candidate'][1] == 0.
    runner.record_command(.1, 1.5)
    assert base.commands == [(.1, 1.5)]
    assert runner.localizer.motion.history[-1][1:] == (.1, 1.5)


def test_frozen_profile_rejects_changed_map_hash(tmp_path):
    cfg = options(); cfg['map_image_sha256'] = '0'*64
    path = tmp_path/'profile.yaml'; path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match='Map differs'):
        MappedPolicy(BasePolicy(), path, ROOT)


def test_new_controller_does_not_mutate_source_scan(room):
    tracker = CausalLocalizer(room, options()['localization'])
    tracker.initialize([0., 0., 0.], 0.)
    scan = room_scan(); original = scan.copy()
    tracker.update(scan, .025)
    np.testing.assert_array_equal(scan, original)


def test_active_waits_for_pose_without_advancing_neural_state():
    base = BasePolicy()
    runner = MappedPolicy(base, DIRECTORY/'profile.yaml', ROOT, 6., 'active')
    for i in range(8):
        assert runner.predict(room_scan(), 1.+i*.025) == (0., 0.)
        runner.record_command(0., 0.)
    assert base.calls == 0


def test_outside_segment_is_exact_parent_passthrough():
    route = Route(ROOT/options()['route_csv'])
    ctrl = SegmentController(route, options()['controller'], 6.)
    s = 30.; p = route.point(s)
    loc = dict(valid=True, pose=[*p, route.heading[int(s/route.ds)]], speed_estimate_mps=3.)
    nominal = [.123456789, 3.456789123]
    action, status = ctrl.select(nominal, loc, np.full(1080, 30.), 1.)
    assert status['mode'] == 'base_policy'
    np.testing.assert_array_equal(action, nominal)


def test_stop_clears_diagnostic_commands_and_preserves_initial_map_pose():
    runner = MappedPolicy(BasePolicy(), DIRECTORY/'profile.yaml', ROOT, 6., 'shadow')
    pose = np.load(DIRECTORY/'preflight_scans.npz')['initial_pose']
    runner.initialize(pose, 1.)
    runner.predict(room_scan(), 1.025)
    runner.record_command(.1, 2.)
    before = runner.localizer.pose.copy()
    runner.reset()
    np.testing.assert_array_equal(runner.localizer.pose, before)
    assert runner.status['selected'] == [0., 0.]
    assert runner.localizer.motion.history[-1][1:] == (0., 0.)


def test_recorded_scan_tracking_is_prefix_causal():
    data = np.load(DIRECTORY/'preflight_scans.npz')
    cfg = options()['localization']
    results = []
    for with_tail in [False, True]:
        tracker = CausalLocalizer(Grid(ROOT/options()['map_yaml']), cfg)
        tracker.initialize(data['initial_pose'], 10.)
        trajectory = []
        # A later unrelated scan must never change any of the prefix outputs.
        count = 16 if with_tail else 12
        for k in range(count):
            raw = data['ranges'][k].astype(float) if k < 12 else np.full(1081, 30.)
            status = tracker.update(raw, 10.+float(data['times'][k]),
                                    float(data['angle_min']), float(data['angle_increment']))
            trajectory.append(status['pose'])
        results.append(trajectory[:12])
    np.testing.assert_array_equal(results[0], results[1])
