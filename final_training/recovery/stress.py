"""Deterministic, separate stress fixtures for the frozen dev geometry."""
import math

import cv2
import numpy as np
import yaml

from common import atomic_json, sha
from preview_dead_end_maps import pixels
from recovery.maps import freeze_assets, topology


def shifted_walls(source, output, maps, seed):
    """Move raster walls inward 5–10 cm, retaining accessible branch axes."""
    output.mkdir()
    rng = np.random.default_rng(seed)
    records = []
    for m in maps:
        base_name = m['name']
        name = f'recovery_dev_wall_{base_name.rsplit("_",1)[-1]}'
        sd, dest = source/base_name, output/name
        md = yaml.safe_load((sd/f'{base_name}_map.yaml').read_text())
        image = cv2.imread(str(sd/md['image']), cv2.IMREAD_GRAYSCALE)
        centerline = np.loadtxt(sd/f'{base_name}_centerline.csv', delimiter=',')
        route = pixels(centerline[:, :2], md, len(image))
        preferred = int(rng.integers(1, 3))
        result = None
        for step in range(preferred, 0, -1):
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*step+1, 2*step+1))
            changed = cv2.erode(image, kernel)
            width = cv2.distanceTransform(changed, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)*md['resolution']
            rw = width[route[:, 1], route[:, 0]]
            if topology(changed) != (1, 1) or 2*rw.min() < m['reference_width_m']:
                continue
            branch_open = []
            for b in m['branches']:
                axis = pixels(np.linspace(b['mouth'],b['tip'],25),md,len(image))
                branch_open.append(bool((changed[axis[:, 1],axis[:, 0]] > 0).all()))
            if not all(branch_open):
                continue
            result = changed, rw
            break
        if result is None:
            raise ValueError(f'Neither 5 nor 10 cm wall shift preserved usable geometry: {name}')
        changed, rw = result
        dest.mkdir()
        yml, png, csv = f'{name}_map.yaml', f'{name}_map.png', f'{name}_centerline.csv'
        cv2.imwrite(str(dest/png), changed)
        (dest/yml).write_text(yaml.safe_dump(dict(md,image=png),sort_keys=False))
        np.savetxt(dest/csv, np.c_[centerline[:, :2], rw, rw], delimiter=',', fmt='%.6f')
        row = dict(m, name=name, source_map=base_name, image_sha256=sha(dest/png), source_image_sha256=m['image_sha256'],
                   wall_shift_m=step*md['resolution'], wall_seed=seed,
                   minimum_width_m=float(2*rw.min()), branch_axes_open=True)
        atomic_json(dest/'design.json', row)
        records.append(row)
    atomic_json(output/'manifest.json', dict(seed=seed, maps=records, profile='inward raster walls'))
    return records, freeze_assets(output)


def vary_vehicle(plant, rng):
    return dict(plant, k=plant['k']*rng.uniform(.96,1.04), s=plant['s']*rng.uniform(.95,1.04),
                tau=plant['tau']+rng.uniform(.005,.025), delay=plant['delay']+int(rng.integers(0,2)),
                ld=plant['ld']+rng.uniform(.015,.045), tc=plant['tc']+rng.uniform(.015,.055),
                acc=plant['acc']*rng.uniform(.90,.98), dec=plant['dec']*rng.uniform(.88,.98),
                scan_delay=plant['scan_delay']+int(rng.integers(0,2)))


def clearance_speed_label(state, steering, reverse_speed, guard, plant):
    """Privileged training label using swept-pose samples of the reference raster."""
    x, y, speed, yaw = state[0], state[1], state[3], state[4]
    at_rest = abs(speed)<.035
    distance = -.025 if at_rest else -max(.045, abs(speed)*.22)
    curvature = math.tan(plant['k']*steering+plant['b'])/.35
    poses = [(x, y, yaw)]
    for fraction in (.5, 1.):
        d = distance*fraction
        heading = yaw+curvature*d/2
        poses.append((x+d*math.cos(heading), y+d*math.sin(heading), yaw+curvature*d))
    clearance, inside = guard.measure(poses)
    if not inside.all() or min(clearance[1:])<.035:
        return 0.
    if min(clearance)<.085:
        return max(float(reverse_speed), -.17)
    return float(reverse_speed)
