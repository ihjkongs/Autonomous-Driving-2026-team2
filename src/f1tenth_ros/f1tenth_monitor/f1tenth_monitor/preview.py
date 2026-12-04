"""ROS-free browser preview of recorded SLAM poses, never live AMCL localization."""
import argparse
import gzip
import json
from pathlib import Path
import threading
import time

from .core import MapData, MonitorState
from .server import MonitorServer


class Replay:
    def __init__(self, state, session):
        self.state = state
        self.frames = session['frames']
        if not self.frames or session.get('schema')!='f1tenth-monitor-replay-v1':
            raise ValueError('Invalid preview session')
        self.state.source = 'recorded_slam'
        self.index, self.rate, self.paused = 0, 1., False
        self.position = self.frames[0]['t']
        self.lock = threading.RLock()

    def control(self, data):
        with self.lock:
            action = data.get('action')
            if action=='pause':
                self.paused = True
            elif action=='play':
                self.paused = False
            elif action=='restart':
                self.index = 0
                self.position = self.frames[0]['t']
                self.state.frame_stamp = None
                self.state.clear_path()
                self.paused = False
            elif action=='rate' and float(data['value']) in (.5, 1., 2., 4.):
                self.rate = float(data['value'])
            else:
                raise ValueError('Unsupported replay action')

    def tick(self, elapsed):
        with self.lock:
            frame = self.frames[self.index]
            now = time.monotonic()
            if self.state.frame_stamp!=frame['t']:
                self.state.frame(frame['pose'], frame['points'], None, frame['t'], now)
                for name, value in frame.get('telemetry', {}).items():
                    self.state.update_telemetry(name, value, now)
            self.state.playback = dict(paused=self.paused, rate=self.rate,
                                       elapsed_s=frame['t']-self.frames[0]['t'],
                                       duration_s=self.frames[-1]['t']-self.frames[0]['t'])
            if not self.paused:
                self.position += elapsed*self.rate
                while self.index<len(self.frames)-1 and self.frames[self.index+1]['t']<=self.position:
                    self.index += 1
                if self.index==len(self.frames)-1:
                    self.paused = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--map', type=Path, required=True)
    parser.add_argument('--session', type=Path)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    state = MonitorState(MapData(args.map), source='preview')
    replay = None
    if args.session:
        opener = gzip.open if args.session.suffix=='.gz' else open
        with opener(args.session, 'rt') as stream:
            session = json.load(stream)
        if session['map_sha256']!=__import__('hashlib').sha256(state.map.yaml_path.read_bytes()).hexdigest():
            raise ValueError('Session map differs from --map')
        if session.get('map_image_sha256',state.map.image_sha256)!=state.map.image_sha256:
            raise ValueError('Session map image differs from --map')
        replay = Replay(state, session)
    else:
        state.reason = '지도 미리보기입니다. 실시간 센서나 위치 추정에 연결되지 않았어요.'
    server = MonitorServer(state, args.port, on_playback=replay.control if replay else None)
    server.start()
    print('Monitor preview: http://127.0.0.1:%d | source=%s | Ctrl+C to exit' % (server.port, state.source), flush=True)
    try:
        accumulated = 0.
        last = time.monotonic()
        while True:
            now = time.monotonic(); accumulated += now-last; last = now
            if replay and accumulated>=.1/replay.rate:
                replay.tick(accumulated)
                accumulated = 0.
            time.sleep(.02)
    except KeyboardInterrupt:
        pass
    finally:
        server.close()


if __name__=='__main__':
    main()
