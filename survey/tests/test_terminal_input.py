"""SSH byte parsing and command state only; no ROS/motors/vehicle simulation."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]/'tools'))
from keyboard_control import Controller
from terminal_input import KeyDecoder, TerminalInput


class TTYRig:
    def __init__(self, manual_only=False):
        self.now = 100.
        self.core = Controller(autonomy_enabled=not manual_only)
        self.inputs = TerminalInput(self.core)
        self.step()
        self.step()

    def step(self, key=None, reply=True, health='', wheel=0., dt=.02):
        self.now += dt
        if reply:
            self.inputs.key('reply', self.now)
        if key:
            self.inputs.key(key, self.now)
        problem = health or self.inputs.health(self.now)
        self.inputs.feed(self.now, problem, wheel)
        return self.core.tick(self.now, problem, wheel)

    def advance(self, seconds=1., key=None, **kwargs):
        for i in range(round(seconds/.02)):
            result = self.step(key=key if i % 5 == 0 else None, **kwargs)
        return result


@pytest.mark.parametrize('packet,expected', [(b'\x1b[A', 'up'), (b'\x1b[B', 'down'),
    (b'\x1b[C', 'right'), (b'\x1b[D', 'left'), (b'\x1bOA', 'up'), (b'\x1bOD', 'left'),
    (b'\x1b[1;2D', 'left'), (b'\x1b[0n', 'reply'), (b'\x1b[O', 'focus_out'),
    (b'\x1b[I', 'focus_in'), (b'\x03', 'quit'), (b'\x1a', 'stop')])
def test_terminal_sequences(packet, expected):
    assert KeyDecoder().feed(packet) == [expected]


def test_split_escape_sequences_are_not_confused_with_separate_keys():
    decoder = KeyDecoder()
    assert decoder.feed(b'\x1b', now=1.) == []
    assert decoder.feed(b'[', now=1.01) == []
    assert decoder.feed(b'A\x1b[D', now=1.02) == ['up', 'left']


def test_lone_escape_stops_and_does_not_leave_a_stale_sequence():
    decoder = KeyDecoder()
    decoder.feed(b'\x1b', now=1.)
    assert decoder.flush(1.1) == ['stop']
    assert decoder.feed(b'l', now=1.11) == ['auto']


def test_bracketed_paste_cannot_start_or_move_the_car():
    decoder = KeyDecoder()
    assert decoder.feed(b'\x1b[200~l\x1b[A') == ['stop']
    assert decoder.feed(b'hello ls\x1b[D') == []
    assert decoder.feed(b'\x1b[201~') == ['stop']
    assert decoder.feed(b'l') == ['auto']


def test_forward_then_left_preserves_speed_and_uses_small_angle():
    r = TTYRig()
    r.advance(1.3, key='up')
    assert r.core.speed == pytest.approx(.5)
    r.step('left')
    r.advance(.3, key='up')
    assert r.core.speed == pytest.approx(.5)
    assert r.core.steer == pytest.approx(.04)
    r.step('left')
    r.advance(.3, key='up')
    assert r.core.steer == pytest.approx(.08)


def test_steering_first_then_forward_preserves_both_targets():
    r = TTYRig()
    r.step('left')
    r.advance(1.4, key='up')
    assert r.core.speed == pytest.approx(.5)
    assert r.core.steer == pytest.approx(.04)


def test_center_c_keeps_forward_speed():
    r = TTYRig()
    r.advance(1.4, key='up')
    r.step('left')
    r.advance(.3, key='up')
    r.step('center')
    r.advance(.3, key='up')
    assert r.core.speed == pytest.approx(.5)
    assert r.core.steer == pytest.approx(0.)


def test_no_input_stops_even_while_terminal_answers_probes():
    r = TTYRig()
    r.advance(1.4, key='up')
    result = r.advance(1.)
    assert result['mode'] == 'stop' and result['speed'] == 0.
    assert r.inputs.last_reply == r.now


def test_s_stops_and_os_repeat_cannot_rearm_until_a_quiet_gap():
    r = TTYRig()
    r.advance(1.4, key='up')
    r.step('stop')
    result = r.advance(1., key='up')
    assert result['mode'] == 'stop'
    r.advance(.3)
    assert r.advance(1.4, key='up')['speed'] == pytest.approx(.5)


def test_l_only_starts_once_and_does_not_need_motion_key_repeat():
    r = TTYRig()
    r.step('auto')
    commands = [r.step()['control'] for _ in range(50)]
    assert commands.count('start') == 1
    assert r.advance(2.)['mode'] == 'auto'


def test_disconnect_stops_auto_and_reconnection_does_not_resume_it():
    r = TTYRig()
    r.step('auto')
    r.advance(1.)
    assert r.advance(1.2, reply=False)['mode'] == 'stop'
    assert r.advance(1.)['mode'] == 'stop'


def test_focus_out_stops_auto():
    r = TTYRig()
    r.step('auto')
    r.advance(1.)
    assert r.step('focus_out')['mode'] == 'stop'
    assert r.advance(1.)['mode'] == 'stop'


def test_manual_takeover_never_automatically_resumes_model5():
    r = TTYRig()
    r.step('auto')
    r.advance(1.)
    r.advance(1.5, key='up')
    assert r.core.mode == 'manual'
    assert r.advance(1.)['mode'] == 'stop'


def test_manual_only_l_is_rejected_but_arrows_work():
    r = TTYRig(manual_only=True)
    assert r.step('auto')['mode'] == 'stop'
    r.advance(.3)
    assert r.advance(1.4, key='up')['speed'] == pytest.approx(.5)


def test_reverse_interlock_still_uses_real_wheel_feedback():
    r = TTYRig()
    r.advance(1.4, key='up')
    assert r.advance(1., key='down', wheel=.5)['speed'] == 0.
    assert r.advance(1., key='down', wheel=0.)['speed'] == pytest.approx(-.3)


def test_health_fault_and_delayed_loop_do_not_resume_an_analog_target():
    r = TTYRig()
    r.advance(1.4, key='up')
    assert r.step(health='vesc_fault')['mode'] == 'stop'
    assert r.advance(1.)['mode'] == 'stop'
    r.advance(1.4, key='up')
    assert r.step(dt=.25)['mode'] == 'stop'
    assert r.advance(.5)['mode'] == 'stop'


@pytest.mark.parametrize('target', [[8., 0.], [0., .6], [-1., 0.], [True, 0.], [float('nan'), 0.]])
def test_analog_targets_cannot_bypass_limits(target):
    r = TTYRig()
    c = r.core
    with pytest.raises(ValueError):
        c.accept(dict(client=r.inputs.CLIENT, nonce=c.nonce, seq=999, focused=True,
                      keys=[], action='none', target=target), r.now+.01)
    assert c.mode == 'stop'
