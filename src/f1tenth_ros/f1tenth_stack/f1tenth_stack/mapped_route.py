"""Model25: causal LiDAR map tracking and a bounded, optional route controller.

No simulator state, future scan, recorded trajectory alignment or global pose
topic is an input. A manually supplied initial pose is required. The same core
runs on ROS, recorded scans and the identified-response simulator.
"""
from collections import deque
import hashlib
import math
from pathlib import Path
import time

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, distance_transform_edt, gaussian_filter1d, map_coordinates
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
import yaml


def wrap(angle):
    return (np.asarray(angle)+np.pi) % (2*np.pi)-np.pi


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compose_pose(a, b):
    c, s = np.cos(a[2]), np.sin(a[2])
    return np.r_[a[:2]+np.array([[c, -s], [s, c]])@b[:2], float(wrap(a[2]+b[2]))]


def relative_pose(a, b):
    c, s = np.cos(a[2]), np.sin(a[2])
    return np.r_[np.array([[c, s], [-s, c]])@(b[:2]-a[:2]), float(wrap(b[2]-a[2]))]


def scan_motion(reference, normals, current, prior):
    """Robust point-to-line registration against the PREVIOUS scan only."""
    tree = cKDTree(reference)
    pose = np.asarray(prior, float).copy()
    for _ in range(18):
        c, s = np.cos(pose[2]), np.sin(pose[2])
        q = current@np.array([[c, s], [-s, c]])
        p = q+pose[:2]
        distance, ids = tree.query(p)
        n = normals[ids]
        error = np.sum(n*(p-reference[ids]), axis=1)
        keep = (distance<.4)&(abs(error)<.2)
        if keep.sum() < 45:
            return None
        jac = np.c_[n[:, 0], n[:, 1], -n[:, 0]*q[:, 1]+n[:, 1]*q[:, 0]]
        weights = np.sqrt(np.minimum(1., .025/np.maximum(abs(error[keep]), 1e-6)))
        a = jac[keep]*weights[:, None]; b = -error[keep]*weights
        regularizer = np.diag([.03, .03, .01])
        h = a.T@a+regularizer
        delta = np.linalg.solve(h, a.T@b-regularizer@(pose-prior))
        delta = np.clip(delta, [-.15, -.15, -.12], [.15, .15, .12])
        pose += delta
        if np.linalg.norm(delta) < 1e-5:
            break
    rmse = float(np.sqrt(np.mean(error[keep]**2)))
    if rmse > .07 or np.mean(keep) < .55 or np.linalg.norm(pose[:2]-prior[:2]) > .3 or abs(pose[2]-prior[2]) > .15:
        return None
    return pose, rmse


class Grid:
    def __init__(self, path):
        self.path = Path(path).resolve()
        cfg = yaml.safe_load(self.path.read_text())
        self.resolution = float(cfg['resolution'])
        self.origin = np.asarray(cfg['origin'], float)
        if (self.origin.shape != (3,) or not np.isfinite(self.origin).all()
                or not 0 < self.resolution < 1.):
            raise ValueError('Invalid map geometry')
        self.image_path = (self.path.parent/cfg['image']).resolve()
        pixels = np.asarray(Image.open(self.image_path).convert('L'), float)[::-1]/255.
        probability = pixels if cfg.get('negate', 0) else 1.-pixels
        occupied = probability > float(cfg.get('occupied_thresh', .65))
        self.free = probability < float(cfg.get('free_thresh', .196))
        if not occupied.any():
            raise ValueError('Empty occupancy map')
        # Match the observed-free-space boundary, including its border with
        # unknown space. Unknown cells are NOT a verified physical wall: this
        # likelihood field is only a tracking heuristic, not obstacle evidence.
        boundary = self.free & ~binary_erosion(self.free)
        self.observed_occupied = occupied
        self.observed_field = distance_transform_edt(~occupied)*self.resolution
        self.field = distance_transform_edt(~(occupied|boundary))*self.resolution
        # Body/initial-pose checks conservatively include unknown cells.
        self.clearance = distance_transform_edt(self.free)*self.resolution
        self.height, self.width = pixels.shape

    def local(self, points):
        p = np.asarray(points)-self.origin[:2]
        c, s = np.cos(self.origin[2]), np.sin(self.origin[2])
        return p@np.array([[c, -s], [s, c]])

    def distances(self, points, clearance=False):
        uv = self.local(points)/self.resolution-.5
        return map_coordinates(self.clearance if clearance else self.field,
                               [uv[:, 1], uv[:, 0]], order=1,
                               mode='constant', cval=0. if clearance else 2.)

    def check_pose(self, pose):
        return (np.asarray(pose).shape == (3,) and np.isfinite(pose).all()
                and self.distances([pose[:2]], True)[0] > .18)


class Route:
    def __init__(self, path, spacing=.08):
        xy = np.loadtxt(path, delimiter=',')[:, :2]
        if len(xy) < 20 or not np.isfinite(xy).all():
            raise ValueError('Invalid closed reference route')
        if np.linalg.norm(xy[0]-xy[-1]) < .01:
            xy = xy[:-1]
        line = np.vstack([xy, xy[0]])
        arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        self.length = float(arc[-1])
        self.s = np.linspace(0., self.length, int(np.ceil(self.length/spacing)), endpoint=False)
        self.ds = self.length/len(self.s)
        self.xy = np.stack([np.interp(self.s, arc, line[:, i]) for i in [0, 1]], 1)
        self.xy = gaussian_filter1d(self.xy, 1., axis=0, mode='wrap')
        tangent = np.roll(self.xy, -1, axis=0)-np.roll(self.xy, 1, axis=0)
        self.heading = np.arctan2(tangent[:, 1], tangent[:, 0])
        self.curvature = wrap(np.roll(self.heading, -1)-np.roll(self.heading, 1))/(2*self.ds)
        self.closed_s = np.r_[self.s, self.length]
        self.closed_xy = np.vstack([self.xy, self.xy[0]])

    def point(self, distance):
        return np.array([np.interp(distance % self.length, self.closed_s, self.closed_xy[:, i])
                         for i in [0, 1]])

    def project(self, pose, previous=None, allowed=1.5):
        delta = np.roll(self.xy, -1, axis=0)-self.xy
        fraction = np.clip(np.sum((pose[:2]-self.xy)*delta, axis=1)
                           /np.sum(delta*delta, axis=1), 0., 1.)
        points = self.xy+fraction[:, None]*delta
        distances = np.linalg.norm(points-pose[:2], axis=1)
        angles = wrap(self.heading-pose[2])
        score = distances**2+.15*angles**2
        positions = self.s+fraction*self.ds
        if previous is not None:
            travel = wrap_distance(positions-previous, self.length)
            score = score+np.where(abs(travel) > allowed, 1e4, .01*travel**2)
        i = int(np.argmin(score))
        tangent = delta[i]/np.linalg.norm(delta[i])
        cross = tangent[0]*(pose[1]-points[i, 1])-tangent[1]*(pose[0]-points[i, 0])
        return dict(s=float(positions[i] % self.length), distance=float(distances[i]),
                    cross_track=float(cross), heading_error=float(-angles[i]), index=i)

    def speed_profile(self, cap, lateral, braking):
        result = np.minimum(cap, np.sqrt(lateral/np.maximum(abs(self.curvature), .01)))
        for _ in range(3):
            for i in range(len(result)-1, -1, -1):
                result[i] = min(result[i], math.sqrt(result[(i+1) % len(result)]**2+2*braking*self.ds))
        return result


def wrap_distance(value, length):
    return (np.asarray(value)+length/2) % length-length/2


class CommandMotion:
    """Fixed response prior; an estimate, never a measured steering angle."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.history = deque([(float('-inf'), 0., 0.)], maxlen=80)
        self.steering, self.speed = 0., 0.
        self.wheel = None

    def record(self, steer, speed, now):
        if not np.isfinite([steer, speed, now]).all():
            raise ValueError('Non-finite selected command')
        self.history.append((float(now), float(steer), float(speed)))

    def advance(self, dt, now):
        def past(delay, index):
            for row in reversed(self.history):
                if row[0] <= now-delay:
                    return row[index]
            return self.history[0][index]
        self.steering += np.clip((.90354*past(.08655, 1)-.02070-self.steering)/.06128,
                                 -5.77, 5.77)*dt
        self.speed = max(0., self.speed+np.clip(
            (.97623*past(.03740, 2)-.09591-self.speed)/.26199, -5., 3.4468)*dt)
        if self.wheel is not None and 0 <= now-self.wheel[0] < .15:
            self.speed = max(0., float(self.wheel[1]))
        return self.speed, self.speed*math.tan(self.steering)/.35, .2508*self.steering


class LandmarkFilter:
    """Forward-only route belief using scans from the PAST mapping run."""
    def __init__(self, path):
        data = np.load(path)
        self.descriptors = data['descriptors'].astype(np.float32)
        self.bins = data['bins']; self.poses = data['poses']
        self.s = data['s']; self.length = float(data['length'])
        self.angles = data['angles']; self.ds = self.length/len(self.s)
        self.belief = None

    def initialize(self, pose):
        distance = np.linalg.norm(self.poses[:, :2]-pose[:2], axis=1)
        angle = wrap(self.poses[:, 2]-pose[2])
        score = distance**2/.25**2+angle**2/.25**2
        self.belief = np.exp(-.5*(score-score.min()))
        self.belief /= self.belief.sum()

    def condition(self, pose):
        score = np.linalg.norm(self.poses[:, :2]-pose[:2], axis=1)**2/.5**2
        score += wrap(self.poses[:, 2]-pose[2])**2/.35**2
        weights = self.belief*np.exp(-.5*np.minimum(score, 100.))
        self.belief = np.maximum(1e-30, weights)
        self.belief /= self.belief.sum()

    def update(self, raw, angle_min, increment, travel):
        angles = angle_min+np.arange(len(raw))*increment
        descriptor = np.log1p(np.interp(self.angles, angles, np.clip(raw, .05, 12.)))
        if not np.isfinite(descriptor).all():
            return None, None
        distance = np.mean(abs(self.descriptors-descriptor), axis=1)
        costs = np.full(len(self.s), .8)
        np.minimum.at(costs, self.bins, distance)
        # Prediction and measurement update, without backward smoothing or
        # access to any later scan from the current drive.
        predicted = np.interp((self.s-travel) % self.length, np.r_[self.s, self.length],
                              np.r_[self.belief, self.belief[0]])
        predicted = gaussian_filter1d(predicted, .15/self.ds, mode='wrap')
        likelihood = np.exp(-(costs-costs.min())/.025)
        self.belief = np.maximum(1e-30, predicted*likelihood)
        self.belief /= self.belief.sum()
        best = int(np.argmax(self.belief))
        offsets = wrap_distance(self.s-self.s[best], self.length)
        mean = float(np.sum(self.belief*offsets))
        spread = float(np.sqrt(np.sum(self.belief*(offsets-mean)**2)))
        s = (self.s[best]+mean) % self.length
        nearest = int(round(s/self.ds)) % len(self.s)
        return self.poses[nearest].copy(), dict(route_phase_m=s, route_phase_std_m=spread,
                                              descriptor_error=float(costs[best]))


class CausalLocalizer:
    def __init__(self, grid, options):
        self.grid, self.options = grid, options
        self.pose = None
        self.last = self.last_match = None
        self.last_good_match = None
        self.valid_count = 0
        self.valid = False
        self.reinitialize_required = False
        self.motion = CommandMotion()
        self.stats = dict(reason='initial_pose_required', median_error_m=None)
        self.previous_scan = None
        self.landmarks = LandmarkFilter(options['landmarks_path']) if options.get('landmarks_path') else None
        self.distance_since_match = 0.

    def initialize(self, pose, now):
        pose = np.asarray(pose, float)
        if not self.grid.check_pose(pose):
            raise ValueError('Initial base_link pose must be in observed free space')
        self.pose = pose.copy(); self.pose[2] = wrap(self.pose[2])
        self.covariance = np.diag([.08**2, .08**2, .06**2])
        self.last = float(now); self.last_match = None
        self.last_good_match = None
        self.valid_count = 0; self.valid = False
        self.reinitialize_required = False
        self.motion.reset()
        self.previous_scan = None
        self.distance_since_match = 0.
        if self.landmarks is not None:
            self.landmarks.initialize(pose)
        self.stats = dict(reason='initializing', median_error_m=None)

    def update(self, ranges, now, angle_min=-2.35, increment=None, time_increment=0.):
        started = time.perf_counter()
        if not np.isfinite(now):
            raise ValueError('Invalid localization time')
        if self.pose is None or self.reinitialize_required:
            return self.snapshot(now)
        dt = now-self.last
        if dt < -1e-6 or dt > .30:
            self.reinitialize_required = True; self.valid = False
            self.stats = dict(reason='time_gap_requires_initial_pose', median_error_m=None)
            return self.snapshot(now)
        dt = max(0., dt); self.last = float(now)
        velocity, omega, beta = self.motion.advance(dt, now)
        self.distance_since_match += velocity*dt
        self.pose[:2] += velocity*dt*np.array([math.cos(self.pose[2]+beta+omega*dt/2),
                                               math.sin(self.pose[2]+beta+omega*dt/2)])
        self.pose[2] = float(wrap(self.pose[2]+omega*dt))
        self.covariance += np.diag([(.03+.04*velocity)**2, (.03+.04*velocity)**2,
                                    (.04+.1*abs(omega))**2])*dt
        if self.last_match is not None and now-self.last_match < self.options['match_period_s']-1e-5:
            return self.snapshot(now)
        self.last_match = float(now)
        raw = np.asarray(ranges, float)
        if raw.ndim != 1 or len(raw) < 100:
            raise ValueError('Invalid localization scan')
        increment = 4.7/(len(raw)-1) if increment is None else increment
        indices = np.arange(0, len(raw), self.options['beam_stride'])
        r = raw[indices]; a = angle_min+indices*increment
        good = np.isfinite(r)&(r>.12)&(r<12.)
        all_points = np.c_[raw*np.cos(angle_min+np.arange(len(raw))*increment)+self.options['laser_x_m'],
                           raw*np.sin(angle_min+np.arange(len(raw))*increment)]
        # Rolling-scan correction uses only the current motion prior and sensor
        # timing. Simulator scans are instantaneous (time_increment=0).
        if time_increment:
            offsets = (np.arange(len(raw))-(len(raw)-1)/2)*time_increment
            c, s = np.cos(omega*offsets), np.sin(omega*offsets)
            xx, yy = all_points[:, 0].copy(), all_points[:, 1].copy()
            all_points = np.c_[c*xx-s*yy+velocity*offsets, s*xx+c*yy]
        tangent = np.roll(all_points, -2, axis=0)-np.roll(all_points, 2, axis=0)
        length = np.linalg.norm(tangent, axis=1)
        normals = np.c_[-tangent[:, 1], tangent[:, 0]]/np.maximum(length[:, None], 1e-6)
        usable = np.isfinite(all_points).all(1)&np.isfinite(normals).all(1)&(raw>.15)&(raw<12.)&(length>.012)&(length<.5)
        usable[:2] = False; usable[-2:] = False
        surface = all_points[usable][::2]; surface_normals = normals[usable][::2]
        points = all_points[indices][good]
        if len(points) < 45:
            self.valid = False; self.valid_count = 0
            self.stats = dict(reason='too_few_scan_points', median_error_m=None)
            return self.snapshot(now)
        prior = self.pose.copy()
        motion_rmse = None
        if self.previous_scan is not None and len(surface) >= 45:
            old_points, old_normals, old_pose = self.previous_scan
            result = scan_motion(old_points, old_normals, surface, relative_pose(old_pose, prior))
            if result is not None:
                prior = compose_pose(old_pose, result[0]); motion_rmse = result[1]
        landmark_status = None
        anchor = None
        if self.landmarks is not None:
            anchor, landmark_status = self.landmarks.update(raw, angle_min, increment, self.distance_since_match)
        self.distance_since_match = 0.
        scale = np.array([.04, .04, .02])
        def residual(change):
            p = prior+change
            c, s = math.cos(p[2]), math.sin(p[2])
            world = points@np.array([[c, s], [-s, c]])+p[:2]
            return np.r_[self.grid.distances(world), change*scale]
        fit = least_squares(residual, np.zeros(3), bounds=([-.50, -.50, -.30], [.50, .50, .30]),
                            loss='soft_l1', f_scale=.055, max_nfev=35,
                            ftol=1e-5, xtol=1e-5, gtol=1e-5)
        errors = residual(fit.x)[:-3]
        candidate = prior+fit.x; candidate[2] = wrap(candidate[2])
        median = float(np.median(errors)); fraction = float(np.mean(errors<.20))
        accepted = (median < self.options['max_median_error_m'] and fraction > .65
                    and np.linalg.norm(fit.x[:2]) < .45 and abs(fit.x[2]) < .28
                    and self.grid.check_pose(candidate))
        if not accepted and anchor is not None and landmark_status['route_phase_std_m'] < .8:
            if np.linalg.norm(anchor[:2]-prior[:2]) < .8 and abs(float(wrap(anchor[2]-prior[2]))) < .5:
                old_prior = prior.copy()
                prior = anchor
                alternative = least_squares(residual, np.zeros(3), bounds=([-.5, -.5, -.3], [.5, .5, .3]),
                    loss='soft_l1', f_scale=.055, max_nfev=35, ftol=1e-5, xtol=1e-5, gtol=1e-5)
                ee = residual(alternative.x)[:-3]
                cc = prior+alternative.x; cc[2] = wrap(cc[2])
                if np.median(ee)<self.options['max_median_error_m'] and np.mean(ee<.20)>.65 and self.grid.check_pose(cc):
                    fit, errors, candidate = alternative, ee, cc
                    median, fraction = float(np.median(ee)), float(np.mean(ee<.20))
                    accepted = True
                else:
                    prior = old_prior
        if accepted:
            self.pose = candidate
            # Bound information gain: scan beams are correlated and map pixels
            # are uncertain. This is NOT a certified absolute-error bound.
            jac = fit.jac[:-3]
            information = jac.T@jac/(max(len(points)/12., 1.)*.07**2)
            self.covariance = np.linalg.inv(np.linalg.inv(self.covariance)+information)
            self.covariance += np.diag([.018**2, .018**2, .008**2])
            self.valid_count += 1
            self.last_good_match = float(now)
            self.valid = self.valid or self.valid_count >= 3
            if self.landmarks is not None:
                self.landmarks.condition(self.pose)
        else:
            self.valid_count = 0
            self.valid = bool(self.valid and self.last_good_match is not None
                              and now-self.last_good_match < .18)
            # Retain the causal scan-odometry prediction when map registration
            # fails; the quality gate still stops map control.
            self.pose = prior
        if len(surface) >= 45:
            self.previous_scan = (surface, surface_normals, self.pose.copy())
        self.stats = dict(reason='tracking' if accepted and self.valid else 'prediction_hold' if self.valid
                          else 'initializing' if accepted else 'scan_map_mismatch',
                          median_error_m=median, inlier_fraction=fraction,
                          correction_m=float(np.linalg.norm(fit.x[:2])),
                          match_ms=1000*(time.perf_counter()-started), points=len(points),
                          scan_motion_rmse_m=motion_rmse, landmarks=landmark_status)
        return self.snapshot(now)

    def snapshot(self, now):
        if self.pose is None:
            return dict(valid=False, reason='initial_pose_required', pose=None)
        position_std = float(np.sqrt(max(self.covariance[0, 0], self.covariance[1, 1])))
        heading_std = float(np.sqrt(self.covariance[2, 2]))
        age = float('inf') if self.last_good_match is None else max(0., now-self.last_good_match)
        valid = (self.valid and not self.reinitialize_required and age < .18
                 and position_std < self.options['max_position_std_m']
                 and heading_std < self.options['max_heading_std_rad'])
        return dict(self.stats, valid=bool(valid), pose=self.pose.tolist(),
                    covariance=self.covariance.tolist(), position_std_m=position_std,
                    heading_std_rad=heading_std, match_age_s=None if not np.isfinite(age) else age,
                    speed_estimate_mps=float(self.motion.speed),
                    reinitialize_required=self.reinitialize_required)


class SegmentController:
    def __init__(self, route, options, cap):
        self.route, self.options, self.cap = route, options, float(cap)
        if not 0 < self.cap <= 8:
            raise ValueError('Command cap must be in (0,8]')
        self.profile = route.speed_profile(self.cap, options['lateral_acceleration_mps2'],
                                            options['planning_deceleration_mps2'])
        self.reset()

    def reset(self):
        self.last = None; self.previous = np.zeros(2)
        self.route_s = None; self.entered = False; self.blend = 0.

    def record(self, command, now):
        self.previous = np.asarray(command, float).copy()
        self.last = float(now)

    def select(self, nominal, localization, scan, now):
        dt = .025 if self.last is None else min(.1, max(.001, now-self.last))
        nominal = np.asarray(nominal, float)
        if not np.isfinite(nominal).all() or nominal.shape != (2,):
            raise ValueError('Invalid nominal command')
        status = dict(mode='base_policy', blend=0., segment=None)
        target = nominal.copy(); target[1] = np.clip(target[1], 0., self.cap)
        if not localization['valid']:
            target = np.array([self.previous[0], 0.])
            self.entered = False; self.blend = 0.
            status['mode'] = 'localization_stop'
        else:
            pose = np.asarray(localization['pose'])
            projection = self.route.project(pose, self.route_s,
                allowed=max(1., localization['speed_estimate_mps']*dt*3+.4))
            self.route_s = projection['s']
            status.update(projection)
            a, b = self.options['start_s_m'], self.options['end_s_m']
            inside = a <= self.route_s <= b
            suitable = projection['distance'] < .35 and abs(projection['heading_error']) < .65
            weight = (min((self.route_s-a)/self.options['transition_m'],
                          (b-self.route_s)/self.options['transition_m'], 1.) if inside and suitable else 0.)
            self.blend += np.clip(max(0., weight)-self.blend, -dt/.10, dt/.15)
            if self.blend > .001:
                speed = localization['speed_estimate_mps']
                lookahead = self.options['lookahead_m']+self.options['lookahead_speed_s']*speed
                aim = self.route.point(self.route_s+lookahead)
                dx, dy = aim-pose[:2]
                lateral = -math.sin(pose[2])*dx+math.cos(pose[2])*dy
                effective = math.atan(.7*lateral/max(dx*dx+dy*dy, .1))
                mapped = np.clip((effective+.02070)/.90354, -.48, .48)
                reference_speed = float(self.profile[projection['index']])
                target[0] += self.blend*(mapped-target[0])
                target[1] += self.blend*(reference_speed-target[1])
                status.update(mode='map_route', segment='long_straight', blend=float(self.blend),
                              route_steer_rad=float(mapped), route_speed_mps=reference_speed)
        # A closer obstacle can veto a map command; overrange holes are not walls.
        scan = np.asarray(scan, float)
        angles = np.linspace(-2.35, 2.35, len(scan))
        x, y = scan*np.cos(angles), scan*np.sin(angles)
        valid = np.isfinite(scan)&(scan>.05)&(scan<29.9)&(x>0.)&(abs(y)<.18)
        front = float(np.min(x[valid])) if valid.any() else 30.
        emergency = front < .24
        if localization['valid'] and self.blend <= .001 and not emergency:
            # Exact passthrough matters: the parent already bounds rates using
            # its selected-command state. Do not round/re-limit it a second time.
            return target, status
        if self.blend > .001:
            target[1] = min(target[1], math.sqrt(2*3.*max(0., front-.45)))
        accel = self.options['straight_acceleration_mps2'] if self.blend > .8 else 3.
        action = self.previous+np.clip(target-self.previous,
                    [-3.5*dt, -6.*dt], [3.5*dt, accel*dt])
        action = np.clip(action, [-.48, 0.], [.48, self.cap])
        if emergency:
            action[1] = 0.; status['mode'] = 'front_stop'
        status['front_clearance_sensor_m'] = front
        return action, status


class MappedPolicy:
    def __init__(self, base, profile_file, project_root, cap=6., mode='shadow'):
        if mode not in ('shadow', 'active'):
            raise ValueError('Map mode must be shadow or active')
        self.base, self.mode, self.cap = base, mode, float(cap)
        cfg = yaml.safe_load(Path(profile_file).read_text())
        root = Path(project_root)
        self.grid = Grid(root/cfg['map_yaml'])
        self.route = Route(root/cfg['route_csv'])
        if sha(self.grid.path) != cfg['map_yaml_sha256'] or sha(self.grid.image_path) != cfg['map_image_sha256']:
            raise ValueError('Map differs from the frozen Model25 profile')
        if sha(root/cfg['route_csv']) != cfg['route_sha256']:
            raise ValueError('Reference route differs from the Model25 profile')
        localization = dict(cfg['localization'])
        if cfg.get('map_landmarks'):
            if sha(root/cfg['map_landmarks']) != cfg['map_landmarks_sha256']:
                raise ValueError('Map landmarks differ from the Model25 profile')
            localization['landmarks_path'] = root/cfg['map_landmarks']
        self.localizer = CausalLocalizer(self.grid, localization)
        self.controller = SegmentController(self.route, cfg['controller'], cap)
        self.metadata = dict(base.metadata, model_number=25, experiment='map_segment_hybrid')
        self.startup_stats = base.startup_stats
        self.recurrent = base.recurrent
        self.status = dict(mode='initial_pose_required', localization={'valid': False})
        self.raw_scan = None
        self.last_now = None
        self.started = False

    def initialize(self, pose, now):
        self.localizer.initialize(pose, now)
        self.base.reset(); self.controller.reset()
        self.started = False

    def reset(self):
        self.base.reset(); self.controller.reset()
        self.started = False
        # Keyboard stop resets selected-command history, not the map origin.
        self.localizer.motion.reset()
        self.status = dict(mode='stopped', execution_mode=self.mode,
                           localization=self.status.get('localization', {'valid':False}),
                           nominal=[0., 0.], candidate=[0., 0.], selected=[0., 0.])

    def ingest_raw(self, ranges, angle_min, increment, time_increment=0.):
        self.raw_scan = (np.asarray(ranges), float(angle_min), float(increment), float(time_increment))

    def track_only(self, scan, now):
        raw, angle, increment, time_increment = self.raw_scan if self.raw_scan is not None else (scan, -2.35, None, 0.)
        self.raw_scan = None
        self.last_now = float(now)
        location = self.localizer.update(raw, now, angle, increment, time_increment)
        self.status = dict(self.status, localization=location)
        return location

    def predict(self, scan, now):
        location = self.track_only(scan, now)
        if self.mode == 'active' and not self.started and not location['valid']:
            # Initial localization is stationary preparation, not a stream of
            # unexecuted neural actions. Preserve the parent's cold-start state.
            self.status = dict(mode='localization_stop', execution_mode=self.mode,
                               localization=location, nominal=None, candidate=[0., 0.], selected=[0., 0.])
            return 0., 0.
        self.started = True
        nominal = np.asarray(self.base.predict(scan, now), float)
        nominal[1] = np.clip(nominal[1], 0., self.cap)
        candidate, control = self.controller.select(nominal, location, scan, now)
        selected = candidate if self.mode == 'active' else nominal
        self.status = dict(control, execution_mode=self.mode, localization=location,
                           nominal=nominal.tolist(), candidate=candidate.tolist(), selected=selected.tolist())
        return tuple(map(float, selected))

    def record_command(self, steering, speed):
        if self.last_now is None:
            return
        self.base.record_command(steering, speed)
        self.controller.record([steering, speed], self.last_now)
        self.localizer.motion.record(steering, speed, self.last_now)
