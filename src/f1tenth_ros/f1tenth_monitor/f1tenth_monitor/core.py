"""ROS-independent geometry, map validation, and bounded monitor state."""
import io
import hashlib
import math
from pathlib import Path
import threading
import time

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
import yaml


def finite(value):
    return value is not None and math.isfinite(float(value))


def yaw_from_quaternion(x, y, z, w):
    q = np.array([x, y, z, w], dtype=float)
    if not np.isfinite(q).all() or np.linalg.norm(q)<1e-9:
        raise ValueError('Invalid quaternion')
    x, y, z, w = q/np.linalg.norm(q)
    return math.atan2(2*(w*z+x*y), 1-2*(y*y+z*z))


def transform_points(points, pose):
    points = np.asarray(points, dtype=float).reshape(-1, 2)
    x, y, yaw = pose
    c, s = math.cos(yaw), math.sin(yaw)
    return points@np.array([[c, s], [-s, c]])+np.array([x, y])


def scan_points(ranges, angle_min, increment, range_min, range_max, stride=3):
    r = np.asarray(ranges, dtype=float)[::stride]
    a = angle_min+np.arange(0, len(ranges), stride)*increment
    valid = np.isfinite(r) & (r>max(range_min, .05)) & (r<range_max*.995)
    return np.column_stack([r[valid]*np.cos(a[valid]), r[valid]*np.sin(a[valid])])


class MapData:
    def __init__(self, yaml_path):
        self.yaml_path = Path(yaml_path).expanduser().resolve()
        config = yaml.safe_load(self.yaml_path.read_text())
        self.resolution = float(config['resolution'])
        self.origin = np.asarray(config['origin'], dtype=float)
        if (self.origin.shape!=(3,) or not np.isfinite(self.origin).all()
                or not finite(self.resolution) or self.resolution<=0):
            raise ValueError('Invalid map resolution or origin')
        image_path = (self.yaml_path.parent/config['image']).resolve()
        self.image_sha256 = hashlib.sha256(image_path.read_bytes()).hexdigest()
        image = Image.open(image_path).convert('L')
        self.width, self.height = image.size
        if self.width*self.height>16_000_000:
            raise ValueError('Map exceeds monitor size limit')
        pixels = np.asarray(image, dtype=float)/255.
        probability = pixels if int(config.get('negate', 0)) else 1-pixels
        occ = float(config.get('occupied_thresh', .65))
        free = float(config.get('free_thresh', .196))
        if not 0<=free<occ<=1:
            raise ValueError('Invalid occupancy thresholds')
        self.occupied = np.flipud(probability>occ)
        self.free = np.flipud(probability<free)
        if not self.occupied.any():
            raise ValueError('Map contains no occupied pixels')
        self.distance = distance_transform_edt(~self.occupied)*self.resolution
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        self.png = buffer.getvalue()
        self.metadata = dict(name=self.yaml_path.parent.name, image=image_path.name,
                             width=self.width, height=self.height,
                             resolution=self.resolution, origin=self.origin.tolist(),
                             image_sha256=self.image_sha256)

    def cell_indices(self, points):
        local = transform_points(np.asarray(points)-self.origin[:2], [0, 0, -self.origin[2]])
        return np.floor(local/self.resolution).astype(int)

    def valid_initial_pose(self, x, y, yaw):
        if not all(finite(v) for v in (x, y, yaw)):
            return False
        col, row = self.cell_indices([[x, y]])[0]
        return bool(0<=col<self.width and 0<=row<self.height and self.free[row, col])

    def agreement(self, points):
        cells = self.cell_indices(points)
        if not len(cells):
            return dict(points=0, within_20cm_fraction=None, median_error_m=None)
        col, row = cells.T
        inside = (col>=0)&(col<self.width)&(row>=0)&(row<self.height)
        errors = np.full(len(cells), 2.)
        errors[inside] = self.distance[row[inside], col[inside]]
        return dict(points=len(cells), within_20cm_fraction=float(np.mean(errors<=.20)),
                    median_error_m=float(np.median(errors)),
                    p90_error_m=float(np.quantile(errors, .9)))


class MonitorState:
    def __init__(self, map_data, source='live', max_path=4000):
        self.map = map_data
        self.source = source
        self.lock = threading.RLock()
        self.max_path = int(max_path)
        if not 1<=self.max_path<=10000:
            raise ValueError('Path capacity must be between1 and10000 points')
        self.path = []
        self.segment = 0
        self.pose = None
        self.points = []
        self.local_points = []
        self.last_scan = None
        self.covariance = None
        self.agreement = dict(points=0, within_20cm_fraction=None, median_error_m=None)
        self.last_frame = None
        self.frame_stamp = None
        self.frame_count = 0
        self.source_frame = 'laser'
        self.reason = '지도에서 시작 위치와 방향을 지정하세요.'
        self.localized = False
        self.pending_initial = False
        self.telemetry = {}
        self.updated = {}
        self.playback = None

    def update_telemetry(self, name, values, now=None):
        with self.lock:
            self.telemetry[name] = {k: float(v) for k, v in values.items() if finite(v)}
            self.updated[name] = time.monotonic() if now is None else now

    def update_scan(self, points, now=None):
        with self.lock:
            self.local_points = np.round(points, 3).tolist()
            self.last_scan = time.monotonic() if now is None else now

    def localization_reset(self):
        with self.lock:
            self.clear_path()
            self.pose = None
            self.points = []
            self.localized = False
            self.pending_initial = True
            self.covariance = None
            self.last_frame = None
            self.reason = '초기 위치를 보냈습니다. 지도와 라이다의 일치를 확인하고 있어요.'

    def clear_path(self):
        with self.lock:
            self.path = []
            self.segment += 1

    def unavailable(self, reason, now=None):
        with self.lock:
            self.reason = reason
            self.localized = False

    def frame(self, pose, points, covariance, stamp, now=None, source_frame='laser'):
        if not all(finite(v) for v in pose) or len(pose)!=3:
            raise ValueError('Invalid pose')
        points = np.asarray(points, dtype=float).reshape(-1, 2)
        points = points[np.isfinite(points).all(axis=1)]
        if covariance is not None:
            covariance = np.asarray(covariance, dtype=float).reshape(3, 3)
            if not np.isfinite(covariance).all() or np.min(np.linalg.eigvalsh(covariance))<-.000001:
                raise ValueError('Invalid pose covariance')
        now = time.monotonic() if now is None else now
        with self.lock:
            self.pose = list(map(float, pose))
            self.points = np.round(points[::max(1, len(points)//500)], 3).tolist()
            self.agreement = self.map.agreement(points)
            self.covariance = None if covariance is None else covariance.tolist()
            self.last_frame, self.frame_stamp = now, float(stamp)
            self.source_frame = source_frame
            self.frame_count += 1
            cov_ok = covariance is not None and max(covariance[0, 0], covariance[1, 1])<.5**2 and covariance[2, 2]<math.radians(25)**2
            fit_ok = self.agreement['points']>=40 and self.agreement['within_20cm_fraction']>=.55
            # Recorded SLAM poses are a distinct source, never presented as AMCL.
            self.localized = bool(fit_ok and (cov_ok or self.source=='recorded_slam'))
            if self.localized:
                self.pending_initial = False
                self.reason = ('기록된 SLAM 추정 궤적 재생' if self.source=='recorded_slam' else '지도와 라이다를 비교하며 위치를 추정하고 있어요.')
            else:
                self.reason = ('위치 불확실: 지도와 라이다의 정렬을 확인하세요.' if not fit_ok
                               else '위치 불확실: 추정 범위가 넓습니다. 초기 위치를 확인하세요.')
            if self.localized:
                last = self.path[-1] if self.path else None
                if last and math.hypot(pose[0]-last[0], pose[1]-last[1])>2.:
                    self.segment += 1
                if last is None or math.hypot(pose[0]-last[0], pose[1]-last[1])>.06 or abs(math.atan2(math.sin(pose[2]-last[2]), math.cos(pose[2]-last[2])))>.04:
                    self.path.append([*np.round(self.pose, 3).tolist(), self.segment])
                    self.path = self.path[-self.max_path:]

    def snapshot(self, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            age = None if self.last_frame is None else max(0., now-self.last_frame)
            paused = bool(self.playback and self.playback.get('paused'))
            status = 'tracking' if self.localized else ('initializing' if self.pending_initial else 'uncertain')
            reason = self.reason
            if self.pose is None:
                status = 'initializing' if self.pending_initial else 'waiting'
            elif age is not None and age>.75 and not paused:
                status, reason = 'stale', '데이터가 멈췄어요. 지도 위 표시는 마지막으로 받은 위치입니다.'
            telemetry = {k: dict(values=v, age_s=max(0., now-self.updated[k])) for k, v in self.telemetry.items()}
            return dict(source=self.source, status=status, reason=reason, frame_count=self.frame_count,
                        pose=self.pose, scan_points=self.points, local_scan_points=self.local_points,
                        scan_age_s=None if self.last_scan is None else max(0., now-self.last_scan), path=list(self.path),
                        covariance=self.covariance, agreement=self.agreement,
                        frame_age_s=age, stamp=self.frame_stamp, source_frame=self.source_frame,
                        telemetry=telemetry, playback=self.playback)
