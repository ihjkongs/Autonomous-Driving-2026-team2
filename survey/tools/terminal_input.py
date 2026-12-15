"""Independent speed/steering targets from ordinary SSH terminal key events.

Terminals do not report ordinary key releases. Manual motion therefore has a
short input lease, not browser-style held-key semantics. No ROS is imported.
"""
import math
import time


class KeyDecoder:
    def __init__(self):
        self.buffer = b''
        self.pasting = False
        self.last_byte = 0.

    def feed(self, data, now=None):
        self.last_byte = time.monotonic() if now is None else now
        self.buffer += data
        result = []
        arrows = {65: 'up', 66: 'down', 67: 'right', 68: 'left'}
        while self.buffer:
            if self.pasting:
                end = self.buffer.find(b'\x1b[201~')
                if end < 0:
                    self.buffer = self.buffer[-5:]
                    break
                self.buffer = self.buffer[end+6:]
                self.pasting = False
                result.append('stop')
                continue
            if self.buffer[0] != 27:
                key, self.buffer = self.buffer[0], self.buffer[1:]
                if key in (3, 4, ord('q'), ord('Q')):
                    result.append('quit')
                elif key in (26, 32, ord('s'), ord('S')):
                    result.append('stop')
                elif key in (ord('l'), ord('L')):
                    result.append('auto')
                elif key in (ord('c'), ord('C')):
                    result.append('center')
                continue
            if len(self.buffer) < 2:
                break
            if self.buffer[1] == ord('O'):
                if len(self.buffer) < 3:
                    break
                key, self.buffer = self.buffer[2], self.buffer[3:]
                if key in arrows:
                    result.append(arrows[key])
                continue
            if self.buffer[1] != ord('['):
                self.buffer = self.buffer[1:] if self.buffer[1] == 27 else self.buffer[2:]
                result.append('stop')
                continue
            end = next((i for i in range(2, len(self.buffer)) if 64 <= self.buffer[i] <= 126), None)
            if end is None:
                if len(self.buffer) > 64:
                    self.buffer = b''
                    result.append('stop')
                break
            seq, self.buffer = self.buffer[:end+1], self.buffer[end+1:]
            if seq == b'\x1b[0n':
                result.append('reply')
            elif seq == b'\x1b[200~':
                self.pasting = True
                result.append('stop')
            elif seq == b'\x1b[O':
                result.append('focus_out')
            elif seq == b'\x1b[I':
                result.append('focus_in')
            elif seq[-1] in arrows and all(x in b'0123456789;' for x in seq[2:-1]):
                result.append(arrows[seq[-1]])
        return result

    def flush(self, now):
        if self.buffer and not self.pasting and now-self.last_byte > .08:
            self.buffer = b''
            return ['stop']
        return []


class TerminalInput:
    CLIENT = 'ssh-terminal-controller'

    def __init__(self, controller, input_timeout=.8, terminal_timeout=1.):
        if not all(math.isfinite(x) and x > 0 for x in (input_timeout, terminal_timeout)):
            raise ValueError('Terminal timeouts must be finite and positive')
        self.controller = controller
        controller.manual_help = 'SSH 수동: 입력 0.8초 없음=정지, C=조향 중앙, S=정지'
        self.input_timeout, self.terminal_timeout = input_timeout, terminal_timeout
        self.target_speed = self.target_steer = 0.
        self.manual = False
        self.action = 'none'
        self.blocked = False
        self.last_key = self.last_motion = self.last_reply = None
        self.last_symbol = None
        self.quit = False
        self.seq = 0
        self.nonce = None
        self.notice = 'SSH 방향키 준비 중'

    def halt(self, reason, send=True):
        self.target_speed = self.target_steer = 0.
        self.manual = False
        self.action = 'stop' if send else 'none'
        self.blocked = True
        self.notice = reason

    def key(self, key, now):
        if key == 'reply':
            self.last_reply = now
            return
        if key == 'focus_in':
            return
        gap = math.inf if self.last_key is None else now-self.last_key
        previous = self.last_symbol
        self.last_key, self.last_symbol = now, key
        if key in ('stop', 'focus_out', 'quit'):
            self.halt('정지: 키를 놓은 뒤 새로 조작하세요')
            self.quit = self.quit or key == 'quit'
            return
        if self.blocked and gap < .25:
            return
        if key == 'auto':
            # OS repeat of L is not a new start request.
            if previous == 'auto' and gap < .25:
                return
            self.blocked, self.manual = False, False
            self.target_speed = self.target_steer = 0.
            self.action = 'auto'
            return
        if key not in ('up', 'down', 'left', 'right', 'center'):
            return
        self.blocked, self.manual = False, True
        self.action, self.last_motion = 'none', now
        settings = self.controller.settings
        if key == 'up':
            self.target_speed = settings.forward_speed
        elif key == 'down':
            self.target_speed = -settings.reverse_speed
        elif key == 'left':
            self.target_steer = min(settings.max_steer, round(self.target_steer+.04, 6))
        elif key == 'right':
            self.target_steer = max(-settings.max_steer, round(self.target_steer-.04, 6))
        else:
            self.target_steer = 0.

    def health(self, now):
        if self.last_reply is None or now-self.last_reply > self.terminal_timeout:
            return 'SSH 터미널 응답 대기/끊김: 정지'
        return ''

    def feed(self, now, health, wheel_speed):
        c = self.controller
        if c.owner != self.CLIENT or c.nonce is None:
            c.session(self.CLIENT, now)
            self.nonce, self.seq = c.nonce, 0
            self.halt('SSH 제어 연결 준비: 방향키를 새로 누르세요', send=False)
        if health:
            self.halt(health)
        elif self.manual and now-self.last_motion > self.input_timeout:
            self.halt('수동 입력 0.8초 없음: 정지. 방향키를 다시 누르세요')
        self.seq += 1
        packet = dict(client=self.CLIENT, nonce=self.nonce, seq=self.seq,
                      keys=[], action=self.action, focused=True)
        if self.manual:
            packet['target'] = [self.target_speed, self.target_steer]
        self.action = 'none'
        try:
            self.nonce = c.accept(packet, now, health, wheel_speed)
        except ValueError:
            # Do not retry a start or a movement after a scheduling/lease fault.
            self.halt('조종 입력 지연: 키를 놓고 다시 누르세요', send=False)
            self.nonce = None
        if c.needs_neutral and self.manual:
            self.halt('방향키를 놓은 뒤 새로 누르세요', send=False)
