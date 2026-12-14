"""Geometry-only design review: one racing loop with accessible dead-end decoys.

Writes to map_design_v2, never to the frozen maps/ or runs/ directories.
These examples are NOT a replacement training split or a driving qualification.
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
import yaml
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from common import ROOT, SRC, atomic_json, sha


def rounded_loop(vertices, radius=.8):
    vertices = np.asarray(vertices, dtype=float)
    points, corners = [], []
    for i, v in enumerate(vertices):
        incoming = v - vertices[i - 1]
        outgoing = vertices[(i + 1) % len(vertices)] - v
        incoming /= np.linalg.norm(incoming)
        outgoing /= np.linalg.norm(outgoing)
        if abs(float(incoming @ outgoing)) > 1e-8:
            raise ValueError('Review layouts require perpendicular corners')
        entry, exit_point = v - radius * incoming, v + radius * outgoing
        center = entry + radius * outgoing
        start = math.atan2(*(entry - center)[::-1])
        turn = float(np.cross(incoming, outgoing))
        theta = start + np.linspace(0, turn * math.pi / 2, 32, endpoint=False)
        points.extend(center + radius * np.c_[np.cos(theta), np.sin(theta)])
        next_v = vertices[(i + 1) % len(vertices)]
        next_entry = next_v - radius * outgoing
        line_length = float(np.linalg.norm(next_entry - exit_point))
        if line_length < .05:
            raise ValueError('Corners overlap')
        points.extend(np.linspace(exit_point, next_entry,
                                  max(2, int(math.ceil(line_length / .05))), endpoint=False))
        corners.append(dict(entry=entry.tolist(), exit=exit_point.tolist(),
                            incoming=incoming.tolist(), outgoing=outgoing.tolist()))
    return np.asarray(points), corners


def pixels(points, md, height):
    p = np.rint((np.asarray(points) - np.asarray(md['origin'][:2])) / md['resolution']).astype(int)
    p[:, 1] = height - 1 - p[:, 1]
    return p


def draw_tube(image, points, width, md):
    radius = int(math.ceil(width / 2 / md['resolution']))
    p = pixels(points, md, image.shape[0])
    for a, b in zip(p[:-1], p[1:]):
        cv2.line(image, tuple(a), tuple(b), 255, 2 * radius + 1)
    for a in p:
        cv2.circle(image, tuple(a), radius, 255, -1)


def build_example(index, md, shape, width_floor):
    # Separate underlying geometry; mirrors are NOT counted as new training maps.
    right, left, top = [(11., 8., -2.), (12.2, 8.8, -1.7), (10.4, 7., -2.4)][index]
    vertices = [(1, 1), (17, 1), (17, -5), (right, -5),
                (right, top), (left, top), (left, -5), (1, -5)]
    route, corners = rounded_loop(vertices)
    planned = [(1, (19., 1.)), (7, (-1.3, -5.)),
               (3, (left + 1.3, -5.)), (4, (right, -.35))]
    # Reverse the direction for the second example so correct actions are not all right turns.
    reverse = index == 1
    if reverse:
        # Tangential decoys for the opposite travel direction, still with a single mouth.
        planned = [(0, (-1.3, 1.)), (2, (19., -5.)),
                   (6, (right - 1.3, -5.)), (5, (left, -.35))]
    image = np.zeros(shape, np.uint8)
    draw_tube(image, np.r_[route, route[:1]], 1.1, md)
    branches = []
    for k, (corner_id, tip) in enumerate(planned, 1):
        c = corners[corner_id]
        mouth = np.asarray(c['exit'] if reverse else c['entry'])
        tip = np.asarray(tip)
        length = float(np.linalg.norm(tip - mouth))
        branch_points = np.linspace(mouth, tip, max(2, int(math.ceil(length / .04))))
        draw_tube(image, branch_points, 1.0, md)
        branches.append(dict(id='D%d' % k, mouth=mouth.tolist(), tip=tip.tolist(),
                             centerline_length_m=length, nominal_full_width_m=1.,
                             correct_exit=c['entry'] if reverse else c['exit'],
                             type='accessible_dead_end_decoy', terminal_openings=0))
    components = cv2.connectedComponents((image > 0).astype(np.uint8), connectivity=8)[0] - 1
    contours, hierarchy = cv2.findContours(image, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    holes = 0 if hierarchy is None else sum(int(h[3] >= 0) for h in hierarchy[0])
    if components != 1 or holes != 1:
        raise ValueError('Branch joined another road or changed main-loop topology: %s' % ((components, holes),))
    if image[0].any() or image[-1].any() or image[:, 0].any() or image[:, -1].any():
        raise ValueError('Road leaves original map canvas')
    distance = cv2.distanceTransform(image, cv2.DIST_L2, cv2.DIST_MASK_PRECISE) * md['resolution']
    coords = pixels(route, md, image.shape[0])
    widths = distance[coords[:, 1], coords[:, 0]]
    if float(2 * widths.min()) < width_floor:
        raise ValueError('Main route narrower than qualifying reference')
    # Each documented dead end has a wall along the branch direction beyond its rounded cap.
    for b in branches:
        a, tip = np.asarray(b['mouth']), np.asarray(b['tip'])
        beyond = tip + .7 * (tip - a) / np.linalg.norm(tip - a)
        p = pixels([beyond], md, image.shape[0])[0]
        if image[p[1], p[0]]:
            raise ValueError('A decoy does not end at a wall')
        b['terminal_wall_checked'] = True
    if reverse:
        route, widths = route[::-1].copy(), widths[::-1].copy()
    return image, route, widths, branches, dict(free_space_components=components,
             infield_holes=holes, minimum_main_route_width_m=float(2 * widths.min()),
             reference_minimum_width_m=width_floor, dead_end_terminal_checks=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'map_design_v2')
    args = parser.parse_args()
    out = args.output.resolve()
    if any(out == p or p in out.parents for p in (ROOT / 'maps', ROOT / 'runs')):
        raise ValueError('Refusing to modify frozen experiment assets')
    source_dir = SRC / 'installation/maps/Qualifying_20261201'
    md = yaml.safe_load((source_dir / 'Qualifying_20261201_map.yaml').read_text())
    original = cv2.imread(str(source_dir / md['image']), 0)
    source_route = np.loadtxt(source_dir / 'Qualifying_20261201_centerline.csv', delimiter=',')
    width_floor = float((source_route[:, 2] + source_route[:, 3]).min())
    out.mkdir(parents=True, exist_ok=True)
    views = [('Measured qualifying map', original, None, [])]
    records = []
    for i in range(3):
        image, route, widths, branches, checks = build_example(i, md, original.shape, width_floor)
        name = 'dead_end_review_%02d' % (i + 1)
        dest = out / name
        dest.mkdir(exist_ok=True)
        cv2.imwrite(str(dest / (name + '_map.png')), image)
        config = dict(md, image=name + '_map.png')
        (dest / (name + '_map.yaml')).write_text(yaml.safe_dump(config, sort_keys=False))
        np.savetxt(dest / (name + '_centerline.csv'), np.c_[route, widths, widths],
                   delimiter=',', fmt='%.6f')
        meta = dict(name=name, scope='Geometry review only; not a training split',
                    physical_vehicle_validated=False, teacher_driving_validated=False,
                    canvas_shape=list(original.shape), resolution_m=md['resolution'],
                    branches=branches, checks=checks,
                    image_sha256=sha(dest / (name + '_map.png')))
        atomic_json(dest / 'design.json', meta)
        records.append(meta)
        views.append(('Review %d: main loop + 4 dead ends' % (i + 1), image, route, branches))
    origin = md['origin']
    extent = [origin[0], origin[0] + original.shape[1] * md['resolution'],
              origin[1], origin[1] + original.shape[0] * md['resolution']]
    fig, axes = plt.subplots(2, 2, figsize=(18, 9), sharex=True, sharey=True,
                             layout='constrained')
    for ax, (title, image, route, branches) in zip(axes.flat, views):
        ax.imshow(image, cmap='gray', vmin=0, vmax=255, extent=extent)
        if route is not None:
            ax.plot(route[:, 0], route[:, 1], color='#25bd78', lw=2, label='Correct racing loop')
            for j, b in enumerate(branches):
                p = np.array([b['mouth'], b['tip']])
                ax.plot(p[:, 0], p[:, 1], color='#ff9a31', lw=3,
                        label='Accessible dead end' if j == 0 else None)
                ax.scatter(*b['tip'], marker='x', s=45, color='#e33131', zorder=5)
                ax.annotate(b['id'], b['tip'], xytext=(3, 8), textcoords='offset points',
                            color='#ffb857', fontsize=9, weight='bold')
                mouth = np.asarray(b['mouth'])
                approach = (np.asarray(b['tip']) - mouth)
                approach /= np.linalg.norm(approach)
                ax.annotate('', xy=mouth - .3 * approach, xytext=mouth - 1.4 * approach,
                            arrowprops=dict(arrowstyle='->', color='#4ca8ff', lw=2))
            ax.legend(loc='lower right', fontsize=8)
        ax.set_title(title)
        ax.set_xlabel('x (m)');ax.set_ylabel('y (m)')
        ax.set_aspect('equal')
        ax.label_outer()
    fig.suptitle('Corrected requirement: enterable false branches ending at walls\n'
                 'Blue: approach direction | Green: correct route | Orange/red: dead end\n'
                 'Three geometry examples only; no expert or student driving validation', fontsize=13)
    fig.savefig(out / 'dead_end_design_review.png', dpi=150)
    plt.close(fig)
    atomic_json(out / 'design_manifest.json', dict(scope='Untrained geometry review examples',
                 original_experiment_unchanged=True, examples=records))
    print(out / 'dead_end_design_review.png')


if __name__ == '__main__':
    main()
