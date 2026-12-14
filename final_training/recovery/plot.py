"""Plot recorded recovery traces against their actual raster, with signed speed."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import yaml
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection


def render(row_path, map_root, output):
    row = json.loads(Path(row_path).read_text())
    data = np.load(row['trace'])['trace']
    name = row['map']; folder = Path(map_root)/name
    md = yaml.safe_load((folder/(name+'_map.yaml')).read_text())
    image = cv2.imread(str(folder/md['image']), 0)
    design = json.loads((folder/'design.json').read_text())
    branch = next(b for b in design['branches'] if b['id'] == row['branch'])
    fig, axes = plt.subplots(2, 1, figsize=(13, 7), gridspec_kw={'height_ratios': [2.4, 1.]})
    ax = axes[0]
    x, y = md['origin'][:2]; r = md['resolution']
    ax.imshow(image, cmap='gray', origin='upper', extent=(x, x+image.shape[1]*r, y, y+image.shape[0]*r))
    xy = data[:, 1:3]
    segments = np.stack([xy[:-1], xy[1:]], axis=1)
    path = LineCollection(segments, cmap='coolwarm', norm=plt.Normalize(-.6, 3.))
    path.set_array(data[1:, 4]); path.set_linewidth(2.5); ax.add_collection(path)
    ax.plot(*xy[0], 'go', label='Start')
    ax.plot(*xy[-1], 'kx', label='End')
    ax.plot(*branch['mouth'], 'o', color='orange', label='Branch mouth')
    low, high = xy.min(0)-1., xy.max(0)+1.
    ax.set_xlim(low[0], high[0]); ax.set_ylim(low[1], high[1])
    ax.set_aspect('equal'); ax.set_xlabel('Map x (m)'); ax.set_ylabel('Map y (m)')
    fig.colorbar(path, ax=ax, label='Signed vehicle speed (m/s); negative = reverse')
    ax.legend(loc='best', fontsize=8)
    ax.set_title('%s / %s / %s / %s' % (name, row['branch'],
        'student' if row['student_controlled'] else 'expert', row['outcome']))
    ax = axes[1]
    ax.plot(data[:, 0], data[:, 4], label='Simulated signed vehicle speed')
    ax.plot(data[:, 0], data[:, 6], label='Selected signed command', alpha=.8)
    ax.plot(data[:, 0], data[:, 8], label='Teacher target', alpha=.65, linestyle='--')
    ax.axhline(0., color='gray', linewidth=.5)
    ax.set_xlabel('Simulation time (s)'); ax.set_ylabel('Speed (m/s)'); ax.grid(alpha=.2)
    ax.legend(loc='best', fontsize=8)
    fig.suptitle('Simulation only; reverse response is uncalibrated; rear corridor is controlled clear', fontsize=10)
    fig.tight_layout(); fig.savefig(output, dpi=130); plt.close(fig)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('result', type=Path); p.add_argument('--maps', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path); a = p.parse_args()
    render(a.result, a.maps, a.output)
