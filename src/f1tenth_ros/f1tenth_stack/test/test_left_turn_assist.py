"""Opt-in branch rule: persistence, handover, and stop behavior."""
import numpy as np
import pytest

from f1tenth_stack.left_turn_assist import LeftTurnAssist


def scene(front=2., left=6.):
    scan = np.full(1080, 1.)
    angles = np.linspace(-2.35, 2.35, 1080)
    scan[np.abs(angles) <= np.deg2rad(10)] = front
    scan[(angles >= np.deg2rad(85)) & (angles <= np.deg2rad(95))] = left
    return scan


def activate(rule):
    for i in range(3):
        result = rule.update(scene(), -.2, 1.5, i*.025)
    return result


@pytest.mark.parametrize('front,left', [(5., 6.), (2., 1.), (5., 1.), (1., 6.)])
def test_straight_and_no_left_opening_preserve_model(front, left):
    rule = LeftTurnAssist()
    for i in range(20):
        assert rule.update(scene(front, left), -.2, 1.5, i*.025) == (-.2, 1.5)
    assert rule.state == 'idle'


def test_one_frame_opening_does_not_trigger_and_turn_overrides_model_reversal():
    rule = LeftTurnAssist()
    assert rule.update(scene(), -.2, 1.5, 0.) == (-.2, 1.5)
    rule.update(scene(left=1.), -.2, 1.5, .025)
    assert rule.candidate_frames == 0
    assert activate(rule) == (.45, .8)
    assert rule.update(scene(left=1.), -.4, 1.5, .1) == (.45, .8)
    assert rule.update(scene(), -.4, .5, .2) == (.45, .5)


def test_model_already_turning_strongly_left_does_not_trigger():
    rule = LeftTurnAssist()
    for i in range(10):
        assert rule.update(scene(), .4, 1.5, i*.025) == (.4, 1.5)
    assert rule.state == 'idle'


def test_moderate_left_steering_still_needs_persistent_assistance():
    rule = LeftTurnAssist()
    for i, steer in enumerate([.31, .29, .28]):
        result = rule.update(scene(), steer, 1.4, i*.025)
    assert result == (.45, .8)
    assert rule.state == 'turning'
    assert rule.update(scene(left=1.3), .06, 1.4, .2) == (.45, .8)


@pytest.mark.parametrize('state', ['idle', 'cooldown'])
def test_front_stop_also_applies_without_an_active_turn(state):
    rule = LeftTurnAssist()
    rule.state = state
    # Even no left opening or a strong model turn must not bypass the stop.
    assert rule.update(scene(front=.3, left=1.), .4, 3., 0.) == (0., 0.)
    assert rule.state == 'blocked_front'
    assert rule.update(scene(front=5.), -.1, 3., .1) == (0., 0.)
    rule.reset()
    assert rule.update(scene(front=5.), -.1, 3., .2) == (-.1, 3.)


def test_front_handover_requires_hold_and_cooldown_requires_leaving_opening():
    rule = LeftTurnAssist()
    activate(rule)
    for t in [.1, .2, .3]:
        assert rule.update(scene(front=5.), -.1, 1.5, t) == (.45, .8)
    assert rule.update(scene(front=5.), -.1, 1.5, .5) == (-.1, .8)
    assert rule.state == 'cooldown'
    for i in range(20):
        assert rule.update(scene(), -.1, 1.5, .6+i*.025) == (-.1, 1.5)
    assert rule.state == 'cooldown'
    for i in range(10):
        rule.update(scene(left=1.), -.1, 1.5, 2+i*.025)
    assert rule.state == 'idle'


@pytest.mark.parametrize('scan,t,state', [(scene(front=.3), .2, 'blocked_front'),
                                         (scene(), 3.1, 'blocked_timeout')])
def test_failed_turn_stops_and_stays_stopped_until_reset(scan, t, state):
    rule = LeftTurnAssist()
    activate(rule)
    assert rule.update(scan, -.1, 1.5, t) == (0., 0.)
    assert rule.state == state and rule.blocked
    assert rule.update(scene(front=5.), -.1, 1.5, t+.1) == (0., 0.)
    rule.reset()
    assert rule.update(scene(front=5.), -.1, 1.5, t+.2) == (-.1, 1.5)
