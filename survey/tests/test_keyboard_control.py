"""Held-key/protocol tests only: no ROS imports, inference or vehicle rollout."""
import json
import math
from pathlib import Path
import re
import sys
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]/'tools'))
from keyboard_control import Controller, Settings
from control_web import make_server


class Rig:
    def __init__(self):
        self.control = Controller()
        self.now = 100.
        self.nonce = self.control.session('browser-one', self.now)
        self.seq = 0
        self.step()

    def step(self, keys=(), action='none', focused=True, health='', wheel=0., dt=.02):
        self.now += dt
        self.seq += 1
        self.nonce = self.control.accept(dict(client='browser-one', nonce=self.nonce,
            seq=self.seq, keys=list(keys), action=action, focused=focused), self.now, health, wheel)
        return self.control.tick(self.now, health, wheel)

    def hold(self, keys=(), seconds=1., **kwargs):
        for _ in range(round(seconds/.02)):
            result = self.step(keys, **kwargs)
        return result


def test_forward_left_is_simultaneous_and_steering_is_progressive():
    r = Rig()
    first = r.step(['ArrowUp', 'ArrowLeft'])
    assert first['speed'] == 0.
    assert 0. < first['steer'] < .45
    result = r.hold(['ArrowUp', 'ArrowLeft'])
    assert result['speed'] == pytest.approx(.4, abs=.05)
    assert result['steer'] == pytest.approx(.45)
    assert result['control'] == 'stop'  # autonomous agent remains disarmed
    assert result['publish_teleop']


def test_releasing_left_keeps_forward_and_centers_steering():
    r = Rig()
    r.hold(['ArrowUp', 'ArrowLeft'], seconds=1.3)
    result = r.hold(['ArrowUp'], seconds=.5)
    assert result['speed'] == pytest.approx(.5)
    assert result['steer'] == pytest.approx(0.)


def test_releasing_forward_stops_immediately_while_steering_can_be_held():
    r = Rig()
    r.hold(['ArrowUp', 'ArrowLeft'], seconds=1.3)
    result = r.step(['ArrowLeft'])
    assert result['speed'] == 0.
    assert result['steer'] > 0.
    result = r.hold(seconds=.5)
    assert result['speed'] == result['steer'] == 0.


def test_reverse_has_signed_low_speed_and_car_style_front_steering():
    r = Rig()
    result = r.hold(['ArrowDown', 'ArrowLeft'], seconds=1.4)
    assert result['speed'] == pytest.approx(-.3)
    assert result['steer'] == pytest.approx(.45)


def test_reverse_waits_for_measured_wheels_to_stop():
    r = Rig()
    r.hold(['ArrowUp'], seconds=1.4)
    result = r.hold(['ArrowDown'], seconds=1., wheel=.8)
    assert result['speed'] == 0.
    result = r.hold(['ArrowDown'], seconds=.3, wheel=0.)
    assert result['speed'] == 0.
    result = r.hold(['ArrowDown'], seconds=.6, wheel=0.)
    assert result['speed'] < 0.


def test_initial_takeover_also_waits_for_wheels_to_stop():
    r = Rig()
    result = r.hold(['ArrowDown'], seconds=1.5, wheel=1.)
    assert result['speed'] == 0.


def test_stop_cannot_restart_from_still_held_keys():
    r = Rig()
    r.hold(['ArrowUp'], seconds=1.3)
    assert r.step(['ArrowUp'], action='stop')['speed'] == 0.
    assert r.hold(['ArrowUp'], seconds=1.)['mode'] == 'stop'
    r.step()
    assert r.hold(['ArrowUp'], seconds=1.3)['speed'] > 0.


@pytest.mark.parametrize('keys', [('ArrowUp', 'ArrowDown'), ('ArrowLeft', 'ArrowRight')])
def test_opposing_keys_stop_until_neutral(keys):
    r = Rig()
    assert r.step(keys)['mode'] == 'stop'
    assert r.hold(['ArrowUp'])['speed'] == 0.


def test_auto_releases_manual_mux_then_sends_one_start_edge():
    r = Rig()
    r.step(action='auto')
    results = [r.step() for _ in range(40)]
    assert any(x['mode'] == 'auto_wait' and x['publish_teleop'] for x in results)
    assert any(x['mode'] == 'auto_wait' and not x['publish_teleop'] for x in results)
    assert sum(x['control'] == 'start' for x in results) == 1
    assert results[-1]['control'] == 'heartbeat'
    assert not results[-1]['publish_teleop']


def test_manual_takeover_disarms_auto_and_never_auto_resumes():
    r = Rig()
    r.step(action='auto')
    assert r.hold()['mode'] == 'auto'
    first = r.step(['ArrowUp', 'ArrowRight'])
    assert first['mode'] == 'manual' and first['control'] == 'stop'
    assert first['speed'] == 0.
    r.hold(['ArrowUp', 'ArrowRight'], seconds=1.3)
    stopped = r.hold(seconds=1.)
    assert stopped['mode'] == 'manual'
    assert stopped['control'] == 'stop' and stopped['speed'] == 0.


def test_auto_is_rejected_while_wheels_are_moving():
    r = Rig()
    result = r.step(action='auto', wheel=.5)
    assert result['mode'] == 'stop'
    assert r.hold()['mode'] == 'stop'


def test_manual_only_mode_never_arms_a_policy():
    r = Rig()
    r.control.autonomy_enabled = False
    assert r.step(action='auto')['mode'] == 'stop'
    assert r.hold()['control'] == 'stop'
    assert r.hold(['ArrowUp'], seconds=1.4)['speed'] > .4


@pytest.mark.parametrize('health', ['stale_scan', 'vesc_fault', 'duplicate_control'])
def test_sensor_faults_stop_and_do_not_resume_from_held_keys(health):
    r = Rig()
    r.hold(['ArrowUp'], seconds=1.3)
    assert r.step(['ArrowUp'], health=health)['speed'] == 0.
    assert r.hold(['ArrowUp'], seconds=.5)['mode'] == 'stop'


def test_input_loss_stops_and_invalidates_delayed_start():
    r = Rig()
    r.step(action='auto')
    r.hold()
    old_nonce = r.nonce
    stopped = r.control.tick(r.now+.31)
    assert stopped['mode'] == 'stop' and stopped['speed'] == 0.
    with pytest.raises(ValueError):
        r.control.accept(dict(client='browser-one', nonce=old_nonce, seq=999,
            keys=[], action='auto', focused=True), r.now+.32)


def test_nonce_is_one_use_even_when_a_request_is_replayed_quickly():
    r = Rig()
    used = r.nonce
    r.step()
    with pytest.raises(ValueError, match='오래된'):
        r.control.accept(dict(client='browser-one', nonce=used, seq=999,
            keys=['ArrowUp'], action='none', focused=True), r.now+.01)
    assert r.control.mode == 'stop'


def test_delayed_request_is_rejected_without_waiting_for_ros_timer():
    r = Rig()
    with pytest.raises(ValueError):
        r.step(action='auto', dt=.4)
    assert r.control.mode == 'stop'


def test_second_browser_cannot_take_control_of_live_session():
    r = Rig()
    with pytest.raises(ValueError, match='다른 조종창'):
        r.control.session('browser-two', r.now+.01)
    r.control.disconnect('browser-two')
    assert r.control.owner == 'browser-one'


def test_focus_loss_stops_both_manual_and_auto():
    r = Rig()
    r.step(action='auto')
    r.hold()
    assert r.step(focused=False)['mode'] == 'stop'
    assert r.step()['mode'] == 'stop'


def test_large_tick_gap_stops_even_when_network_inputs_are_current():
    r = Rig()
    r.hold(['ArrowUp'], seconds=1.3)
    assert r.step(['ArrowUp'], dt=.25)['mode'] == 'stop'


@pytest.mark.parametrize('kwargs', [dict(forward_speed=8.), dict(reverse_speed=.5),
                                   dict(max_steer=.6), dict(acceleration=math.nan)])
def test_manual_limits_cannot_be_bypassed_with_cli_settings(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)


def test_http_serves_real_ui_and_checks_origin_and_one_use_session():
    controller = Controller()
    server = make_server(controller, threading.RLock(), lambda: ('', 0.), port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = 'http://127.0.0.1:%d' % server.server_port
    try:
        with urlopen(base) as response:
            page = response.read().decode()
        token = re.search('name="survey-token" content="([^"]+)"', page).group(1)
        assert '__TOKEN__' not in page and '↑와 ←' in page
        with urlopen(base+'/control.js') as response:
            js = response.read().decode()
        assert 'keyup' in js and 'keydown' in js and 'event.repeat' in js
        def post(path, body, origin=base, auth=token):
            req = Request(base+path, data=json.dumps(body).encode(), method='POST', headers={
                'Content-Type': 'application/json', 'X-Survey-Token': auth, 'Origin': origin})
            with urlopen(req) as response:
                return json.loads(response.read())
        with pytest.raises(HTTPError) as error:
            post('/session', {'client': 'browser-one'}, origin='http://evil.invalid')
        assert error.value.code == 403
        with pytest.raises(HTTPError):
            post('/session', {'client': 'browser-one'}, auth='wrong')
        state = post('/session', {'client': 'browser-one'})
        state = post('/input', dict(client='browser-one', nonce=state['nonce'], seq=1,
            keys=[], action='none', focused=True))
        assert not state['needs_neutral']
        state = post('/input', dict(client='browser-one', nonce=state['nonce'], seq=2,
            keys=['ArrowUp', 'ArrowLeft'], action='none', focused=True))
        assert state['mode'] == 'manual'
        post('/stop', {'client': 'browser-one'})
        assert controller.mode == 'stop' and controller.owner is None
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.)


def test_recorder_keeps_manual_commands_and_mode_markers():
    import field
    assert '/teleop' in field.TOPICS
    assert '/survey/keyboard_status' in field.TOPICS
    assert '/agent/control' in field.TOPICS
    script = (Path(__file__).parents[1]/'run.sh').read_text()
    assert 'record-island)' in script
    assert 'field.py recording' in script
