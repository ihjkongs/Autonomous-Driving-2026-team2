import math

from f1tenth_stack.speed_cap import SpeedCap


def test_straight_is_not_capped():
    cap = SpeedCap()
    assert cap.apply(0.0, 6.0) == 6.0
    assert cap.apply(0.015, 6.0) == 6.0


def test_cap_follows_lateral_accel():
    cap = SpeedCap(a_lat_max=3.5, wheelbase=0.33, speed_scale=1.0, min_cap=0.0)
    steer = 0.1
    v = cap.apply(steer, 10.0)
    radius = 0.33 / math.tan(steer)
    assert math.isclose(v * v / radius, 3.5, rel_tol=1e-9)


def test_symmetric_in_steer_sign():
    cap = SpeedCap()
    assert cap.apply(0.2, 6.0) == cap.apply(-0.2, 6.0)


def test_full_lock_uses_floor():
    cap = SpeedCap(speed_scale=1.0, min_cap=2.0)
    assert cap.apply(0.48, 6.0) == 2.0


def test_scale_converts_real_limit_to_command():
    cap = SpeedCap(speed_scale=3350.0 / 2950.0, min_cap=2.0)
    assert math.isclose(cap.apply(0.48, 6.0), 2.0 * 2950.0 / 3350.0)


def test_slower_command_is_unchanged():
    cap = SpeedCap()
    assert cap.apply(0.3, 1.0) == 1.0
