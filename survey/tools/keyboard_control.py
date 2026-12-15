"""ROS-independent state machine for the survey's held-key controller.

This generates command values for unit tests; it does not model vehicle motion.
The old Model5 policy, assist and speed limiter remain untouched.
"""
from dataclasses import dataclass
import math
import secrets


ARROWS = frozenset(('ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'))


@dataclass(frozen=True)
class Settings:
    forward_speed: float = .5
    reverse_speed: float = .3
    max_steer: float = .45
    steering_rate: float = .7
    centering_rate: float = 1.4
    acceleration: float = 1.
    input_timeout: float = .3
    takeover_wait: float = .6  # longer than the historical agent's 0.5s keyboard lease
    direction_wait: float = .5

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in self.__dict__.values()):
            raise ValueError('Controller settings must be finite and positive')
        if self.forward_speed > 1. or self.reverse_speed > .3 or self.max_steer > .45:
            raise ValueError('Survey limits: forward <=1m/s, reverse <=0.3m/s, steer <=0.45rad')


class Controller:
    def __init__(self, settings=None, autonomy_enabled=True):
        self.settings = settings or Settings()
        self.autonomy_enabled = autonomy_enabled
        self.owner = None
        self.nonce = None
        self.nonce_time = None
        self.sequence = -1
        self.last_input = None
        self.last_tick = None
        self.keys = frozenset()
        self.manual_target = None
        self.mode = 'stop'
        self.reason = '연결 후 조종 영역을 클릭하세요'
        self.needs_neutral = True
        self.speed = self.steer = 0.
        self.manual_after = 0.
        self.auto_at = 0.
        self.last_direction = 0
        self.direction_after = 0.
        self.still_since = None
        self.manual_help = None

    def stop(self, reason):
        self.mode, self.reason = 'stop', reason
        self.speed = self.steer = 0.
        self.keys = frozenset()
        self.manual_target = None
        self.needs_neutral = True

    def expire(self, now):
        if self.last_input is not None and now-self.last_input > self.settings.input_timeout:
            self.stop('조종창 연결 지연: 키를 놓고 다시 누르세요')
            self.owner = self.nonce = None
            self.last_input = None

    def session(self, client, now):
        self.expire(now)
        if not isinstance(client, str) or not 8 <= len(client) <= 100:
            raise ValueError('Invalid browser client')
        if self.owner is not None and self.owner != client:
            raise ValueError('다른 조종창이 연결되어 있습니다. 기존 창을 닫으세요')
        self.stop('연결됨: 방향키를 모두 놓으세요')
        self.owner, self.sequence, self.last_input = client, -1, now
        self.nonce, self.nonce_time = secrets.token_urlsafe(24), now
        return self.nonce

    def disconnect(self, client):
        if client == self.owner:
            self.stop('조종창 포커스 이탈 또는 종료')
            self.owner = self.nonce = None
            self.last_input = None

    def accept(self, packet, now, health='', wheel_speed=0.):
        self.expire(now)
        if packet.get('client') != self.owner or self.owner is None:
            raise ValueError('조종창을 다시 연결하세요')
        # Each response supplies a one-use, short-lived challenge. Delayed or
        # queued start/held-key requests cannot re-arm a timed-out connection.
        if (not isinstance(packet.get('nonce'), str) or
                not secrets.compare_digest(packet['nonce'], self.nonce or '') or
                now-self.nonce_time > self.settings.input_timeout):
            self.disconnect(self.owner)
            raise ValueError('오래된 조종 입력: 재연결 후 다시 조작하세요')
        seq, keys = packet.get('seq'), packet.get('keys')
        action, focused = packet.get('action'), packet.get('focused')
        target = packet.get('target')
        if (type(seq) is not int or seq <= self.sequence or
                not isinstance(keys, list) or not all(isinstance(k, str) for k in keys) or
                not set(keys) <= ARROWS or action not in ('none', 'auto', 'stop') or
                type(focused) is not bool):
            self.disconnect(self.owner)
            raise ValueError('Invalid controller packet')
        if target is not None and (not isinstance(target, list) or len(target) != 2 or
                not all(type(v) in (float, int) and math.isfinite(v) for v in target) or
                not -self.settings.reverse_speed <= target[0] <= self.settings.forward_speed or
                abs(target[1]) > self.settings.max_steer):
            self.disconnect(self.owner)
            raise ValueError('Invalid manual speed/steering target')
        self.sequence, self.last_input = seq, now
        self.nonce, self.nonce_time = secrets.token_urlsafe(24), now
        held = frozenset(keys)
        if not focused or action == 'stop':
            self.stop('S / Space: 정지')
        elif health:
            self.stop(health)
        elif (('ArrowUp' in held and 'ArrowDown' in held) or
              ('ArrowLeft' in held and 'ArrowRight' in held)):
            self.stop('반대 방향 동시 입력: 키를 모두 놓으세요')
        elif self.needs_neutral:
            if not held and target is None and action == 'none':
                self.needs_neutral = False
                self.reason = ('준비: 방향키=수동, L=Model5, S=정지' if self.autonomy_enabled
                               else '준비: 방향키=수동, S=정지 (수동 전용)')
        elif action == 'auto':
            if not self.autonomy_enabled:
                self.stop('수동 전용 수집입니다. 방향키로 조종하세요')
            elif held or abs(wheel_speed) > .15:
                self.stop('차량과 방향키가 정지한 뒤 L을 다시 누르세요')
            else:
                self.keys = frozenset()
                self.manual_target = None
                self.speed = self.steer = 0.
                self.mode, self.auto_at = 'auto_wait', now
                self.reason = '수동 명령 해제 후 Model5로 전환 중'
        elif held or target is not None:
            if self.mode != 'manual':
                self.mode = 'manual'
                self.manual_after = now+self.settings.takeover_wait
                self.direction_after = self.manual_after
                self.speed = self.steer = 0.
            self.keys = held
            self.manual_target = target
        else:
            self.keys = frozenset()
            self.manual_target = None
        return self.nonce

    def tick(self, now, health='', wheel_speed=0.):
        self.expire(now)
        dt = 0. if self.last_tick is None else now-self.last_tick
        self.last_tick = now
        if dt < 0 or dt > .2:
            self.stop('조종 처리 지연: 키를 놓고 다시 누르세요')
        dt = max(0., min(dt, .05))
        if health:
            self.stop(health)
        if abs(wheel_speed) <= .15:
            if self.still_since is None:
                self.still_since = now
        else:
            self.still_since = None
        control, publish_teleop = 'stop', True
        if self.mode == 'auto_wait':
            # Publish zeros for 0.3s; then leave /teleop silent for > the
            # unchanged mux's 0.2s lease before sending a single start edge.
            elapsed = now-self.auto_at
            publish_teleop = elapsed < .3
            if elapsed >= .55:
                self.mode, control = 'auto', 'start'
                self.reason = 'Model5 자율주행: 방향키로 수동 전환, S로 정지'
        elif self.mode == 'auto':
            control, publish_teleop = 'heartbeat', False
        elif self.mode == 'manual':
            self.reason = ('수동 조종: 방향키를 놓으면 정지, L로 자율 복귀' if self.autonomy_enabled
                           else '수동 조종: 앞뒤 키를 놓으면 정지')
            if self.manual_help:
                self.reason = self.manual_help
            turn = int('ArrowLeft' in self.keys)-int('ArrowRight' in self.keys)
            target_steer = turn*self.settings.max_steer if self.manual_target is None else self.manual_target[1]
            if self.manual_target is not None:
                turn = int(abs(target_steer) > 1e-9)
            rate = self.settings.steering_rate if turn else self.settings.centering_rate
            self.steer += max(-rate*dt, min(rate*dt, target_steer-self.steer))
            direction = int('ArrowUp' in self.keys)-int('ArrowDown' in self.keys)
            target = self.settings.forward_speed if direction > 0 else -self.settings.reverse_speed
            if self.manual_target is not None:
                target = self.manual_target[0]
                direction = (target > 0)-(target < 0)
            if direction and self.last_direction and direction != self.last_direction:
                self.direction_after = now+self.settings.direction_wait
                self.speed = 0.
            if direction:
                self.last_direction = direction
            still = self.still_since is not None and now-self.still_since >= self.settings.direction_wait
            reversing_direction = now < self.direction_after or (self.direction_after > 0 and not still)
            if not direction or now < self.manual_after or reversing_direction:
                self.speed = 0.
                if now < self.manual_after:
                    self.reason = 'Model5 정지 확인 대기 중 (0.6초)'
                elif direction and reversing_direction:
                    self.reason = '전후진 전환: 바퀴 정지 대기 중'
            else:
                self.direction_after = 0.
                self.speed += max(-self.settings.acceleration*dt,
                                  min(self.settings.acceleration*dt, target-self.speed))
        return dict(mode=self.mode, reason=self.reason, speed=self.speed, steer=self.steer,
                    control=control, publish_teleop=publish_teleop,
                    needs_neutral=self.needs_neutral)
