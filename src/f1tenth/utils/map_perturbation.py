"""Deterministic wall-position tests; never change the original map or policy.

Arrays use image row order. Axis warps move whole raster rows/columns locally,
preserving wall thickness, rather than adding independent noise to LiDAR rays.
"""
from copy import copy
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, label
import shapely
from shapely.geometry import box
from ruamel.yaml import YAML

from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment


def axis_warp(occupied, resolution, origin, amplitude, axis, patches):
    """Bounded, coherent inverse raster warp along one world-coordinate axis."""
    if axis not in ('x', 'y') or amplitude < 0:
        raise ValueError('Invalid deformation')
    iy, ix = np.indices(occupied.shape)
    x = origin[0] + (ix + .5) * resolution
    y = origin[1] + (occupied.shape[0] - iy - .5) * resolution
    field = np.zeros(occupied.shape)
    for cx, cy, rx, ry, weight in patches:
        radius = np.sqrt(((x-cx)/rx)**2 + ((y-cy)/ry)**2)
        field += weight * .5 * (1 + np.cos(np.pi*np.minimum(radius, 1.)))
    field /= max(1., float(np.max(np.abs(field))))
    displacement = np.rint(amplitude / resolution * field).astype(int)
    sx, sy = ix.copy(), iy.copy()
    if axis == 'x':
        sx -= displacement
    else:
        sy += displacement  # image rows point downwards
    valid = (sx >= 0) & (sx < occupied.shape[1]) & (sy >= 0) & (sy < occupied.shape[0])
    result = np.ones_like(occupied, dtype=bool)
    result[valid] = occupied[sy[valid], sx[valid]]
    return result, dict(axis=axis, patches=patches,
                        maximum_raster_displacement_m=float(abs(displacement).max()*resolution))


def bounded_inward(occupied, resolution, origin, amplitude, original_geometry):
    """Push walls inward, adding only complete cells within the stated distance.

All four vertices of each added cell must lie within amplitude of an original
occupied square. This avoids the diagonal overreach of square morphology.
The final boundary Hausdorff distance is independently audited afterwards.
"""
    if amplitude <= 0:
        raise ValueError('Amplitude must be positive')
    count = int(np.ceil(amplitude / resolution)) + 1
    components, _ = label(~occupied)
    sizes = np.bincount(components.ravel())
    sizes[0] = 0
    main_corridor = components == int(np.argmax(sizes))
    # Tiny disconnected white speckles outside the drivable corridor are scan
    # artifacts, not movable track walls. Filling them erases old boundaries.
    candidates = binary_dilation(occupied, iterations=count) & main_corridor
    iy, ix = np.nonzero(candidates)
    x = origin[0] + ix * resolution
    y = origin[1] + (occupied.shape[0]-iy-1) * resolution
    distances = []
    for dx, dy in [(0, 0), (resolution, 0), (0, resolution), (resolution, resolution)]:
        distances.append(shapely.distance(shapely.points(x+dx, y+dy), original_geometry.obstacles))
    accepted = np.max(distances, axis=0) <= amplitude + 1e-9
    result = occupied.copy()
    result[iy[accepted], ix[accepted]] = True
    return result


def write_variant(directory, occupied, original_spec):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.where(occupied, 0, 255).astype(np.uint8)).save(directory/'map.png')
    spec = dict(original_spec, image='map.png')
    with (directory/'map.yaml').open('w') as stream:
        YAML().dump(spec, stream)
    return directory/'map.yaml'


def bound_cell_edits(original, proposed, resolution, origin, amplitude, geometry):
    """Reject raster edits whose full square exceeds the geometric offset.

Nearest-neighbour warps alone can produce diagonal corner overreach. This
map-only constraint is applied before any policy rollout, never after a fail.
"""
    result = proposed.copy()
    iy, ix = np.nonzero(original != proposed)
    x = origin[0]+ix*resolution
    y = origin[1]+(original.shape[0]-iy-1)*resolution
    bounds = box(origin[0], origin[1], origin[0]+original.shape[1]*resolution,
                 origin[1]+original.shape[0]*resolution)
    free_geometry = bounds.difference(geometry.obstacles)
    add = proposed[iy, ix]
    maximum = np.zeros(len(ix))
    for dx, dy in [(0, 0), (resolution, 0), (0, resolution), (resolution, resolution)]:
        points = shapely.points(x+dx, y+dy)
        distances = np.where(add, shapely.distance(points, geometry.obstacles),
                             shapely.distance(points, free_geometry))
        maximum = np.maximum(maximum, distances)
    reject = maximum > amplitude+1e-9
    result[iy[reject], ix[reject]] = original[iy[reject], ix[reject]]
    return result, int(np.sum(reject))


def audit_variant(original_occupied, occupied, original_geometry, geometry, amplitude):
    boundary_distance = float(shapely.hausdorff_distance(
        original_geometry.obstacles.boundary, geometry.obstacles.boundary, densify=.25))
    return dict(changed_cells=int(np.sum(original_occupied != occupied)),
        added_occupied_cells=int(np.sum(~original_occupied & occupied)),
        removed_occupied_cells=int(np.sum(original_occupied & ~occupied)),
        original_free_components_4connected=int(label(~original_occupied)[1]),
        variant_free_components_4connected=int(label(~occupied)[1]),
        boundary_hausdorff_sampled_m=boundary_distance,
        boundary_hausdorff_densify_fraction=.25,
        boundary_distance_within_nominal=boundary_distance <= amplitude+1e-8,
        boundary_distance_is_continuous_proof=False)


def restore_overreaching_corners(original, proposed, old_geometry, new_geometry, spec, amplitude):
    """Preserve tiny raster features that would otherwise disappear in a warp."""
    bad = []
    for source, target in [(old_geometry.obstacles.boundary, new_geometry.obstacles.boundary),
                           (new_geometry.obstacles.boundary, old_geometry.obstacles.boundary)]:
        lines = list(source.geoms) if hasattr(source, 'geoms') else [source]
        sampled = []
        for line in lines:
            vertices = np.asarray(line.coords)
            for fraction in [0., .25, .5, .75, 1.]:
                sampled.append(vertices[:-1]*(1-fraction)+vertices[1:]*fraction)
        coordinates = np.concatenate(sampled)
        distance = shapely.distance(shapely.points(coordinates), target)
        bad.extend(coordinates[distance > amplitude+1e-8])
    result = proposed.copy()
    r = float(spec['resolution'])
    ox, oy = spec['origin'][:2]
    for x, y in bad:
        ix = int(round((x-ox)/r))
        iy = original.shape[0]-int(round((y-oy)/r))
        radius = int(np.ceil(amplitude/r))+1
        x0, x1 = max(0, ix-radius), min(original.shape[1], ix+radius+1)
        y0, y1 = max(0, iy-radius), min(original.shape[0], iy+radius+1)
        if x1 > x0 and y1 > y0:
            result[y0:y1, x0:x1] = original[y0:y1, x0:x1]
    return result


def build_suite(original_map, output):
    original_map, output = Path(original_map), Path(output)
    spec = YAML(typ='safe').load(original_map.read_text())
    occupied = np.asarray(Image.open(original_map.parent/spec['image']).convert('L')) <= 128
    original_geometry = RasterBodyClearance(original_map)
    cases = []
    definitions = [
        ('left_corner_x_minus', 'x', [(1.4, -1.8, 2.2, 1.5, -1.)]),
        ('left_corner_x_plus', 'x', [(1.4, -1.8, 2.2, 1.5, 1.)]),
        ('right_corner_y_minus', 'y', [(15.5, -2.3, 2.8, 1.8, -1.)]),
        ('right_corner_y_plus', 'y', [(15.5, -2.3, 2.8, 1.8, 1.)]),
    ]
    for axis, seed in [('x', 265001), ('y', 265002)]:
        rng = np.random.RandomState(seed)
        patches = [(float(x), float(y), float(rng.uniform(1.4, 3.)),
                    float(rng.uniform(.8, 1.5)), float(rng.choice([-1., 1.])))
                   for x, y in [(0., -1.), (3.5, -3.), (7., .5), (11., -3.5), (16., -1.5)]]
        definitions.append(('mixed_walls_'+axis, axis, patches))
    for cm in [0, 5, 10]:
        amplitude = cm/100.
        kinds = [('unchanged', None, None)] if cm == 0 else definitions + [('inward_walls', None, None)]
        for name, axis, patches in kinds:
            detail = {}
            if cm == 0:
                array = occupied.copy()
            elif axis:
                array, detail = axis_warp(occupied, spec['resolution'], spec['origin'], amplitude, axis, patches)
            else:
                array = bounded_inward(occupied, spec['resolution'], spec['origin'], amplitude, original_geometry)
            if cm:
                array, rejected = bound_cell_edits(occupied, array, spec['resolution'], spec['origin'],
                                                   amplitude, original_geometry)
                detail['raster_edits_removed_to_respect_offset'] = rejected
            case = f'{cm:02d}cm_{name}'
            yaml_file = write_variant(output/case, array, spec)
            geometry = RasterBodyClearance(yaml_file)
            audit = audit_variant(occupied, array, original_geometry, geometry, amplitude)
            for _ in range(16):
                if audit['boundary_distance_within_nominal']:
                    break
                previous = array.copy()
                array = restore_overreaching_corners(occupied, array, original_geometry, geometry, spec, amplitude)
                detail['corner_cells_restored_for_boundary_bound'] = detail.get('corner_cells_restored_for_boundary_bound', 0) + int(np.sum(array != previous))
                yaml_file = write_variant(output/case, array, spec)
                geometry = RasterBodyClearance(yaml_file)
                audit = audit_variant(occupied, array, original_geometry, geometry, amplitude)
            if cm and (audit['changed_cells'] == 0 or not audit['boundary_distance_within_nominal']):
                raise ValueError(f'Invalid deformation bound: {case}: {audit}')
            cases.append(dict(id=case, nominal_wall_displacement_m=amplitude,
                              map_yaml=str(yaml_file.resolve()), construction=detail, geometry_audit=audit))
    return cases


class PerturbedMapEnvironment(ClearanceEnvironment):
    """Install one identical occupied raster for sensing and body collision.

The old centerline is retained solely for paired starts and lap scoring. It is
never sent to the policy. No replanning, body shrinking or collision relaxation.
"""
    def __init__(self, map_file, max_steps=24000, noise=0.):
        self.variant_map = Path(map_file)
        self.spec = YAML(typ='safe').load(self.variant_map.read_text())
        self.occupied = np.asarray(Image.open(self.variant_map.parent/self.spec['image']).convert('L')) <= 128
        self.default_noise = float(noise)
        super().__init__(RasterBodyClearance(map_file), max_steps=max_steps)
        original_init = self.native.init_map

        def install(map=None):
            original_init(map)
            track = copy(self.native.track)
            track.spec = copy(track.spec)
            track.spec.resolution = float(self.spec['resolution'])
            track.spec.origin = tuple(self.spec['origin'])
            track.occupancy_map = np.where(self.occupied[::-1], 0., 255.).astype(np.float32)
            self.native.track = track
            self.native.sim.set_map(track)
            # Native collision uses this very same scan simulator.
            if not np.array_equal(self.car.scan_simulator.map_img <= 128, self.occupied[::-1]):
                raise RuntimeError('Sensing and scoring occupied maps disagree')

        self.native.init_map = install

    def reset(self, seed, parameters, laps=2, jitter=True, noise=None):
        result = super().reset(seed, parameters, laps, jitter,
                               self.default_noise if noise is None else noise)
        if self.minimum <= 1e-9 or bool(self.raw['collisions'][0]):
            raise ValueError(f'Initial pose overlaps a wall: {seed}, {self.variant_map}')
        return result
