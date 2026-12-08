"""Freeze past mapping scans as known-map landmarks; no current trial is used."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames'
source = ROOT.parent/'qualifying_mapping_model5_leftassist_20261201_214851_analysis'
poses = np.load(source/'final_graph_poses.npy')
graph = json.loads((source/'final_graph.json').read_text())
closure = next(x for x in graph['anchor_matches'] if x['accepted'])
route = poses[closure['a']:closure['b']].copy()
route[:, 2] = np.unwrap(route[:, 2])
s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(route[:, :2], axis=0), axis=1))]
length = s[-1]+np.linalg.norm(route[-1, :2]-route[0, :2])
ss = np.linspace(0., length, int(np.ceil(length/.12)), endpoint=False)
laser_xy = np.c_[np.interp(ss, s, route[:, 0]), np.interp(ss, s, route[:, 1])]
yaw = np.interp(ss, s, route[:, 2])
base = np.c_[laser_xy-.13*np.c_[np.cos(yaw), np.sin(yaw)], yaw]
features = np.c_[laser_xy, .5*np.cos(yaw), .5*np.sin(yaw)]
_, bins = cKDTree(features).query(np.c_[poses[:, :2], .5*np.cos(poses[:, 2]), .5*np.sin(poses[:, 2])])
selected = []; labels = []
for k in range(len(base)):
    ids = np.flatnonzero(bins == k)
    if len(ids):
        take = ids[np.unique(np.linspace(0, len(ids)-1, min(5, len(ids))).astype(int))]
        selected.extend(take); labels.extend([k]*len(take))
z = np.load(source/'extracted.npz'); scan_ids = np.load(source/'icp_odometry.npz')['sel'][selected]
angles = np.linspace(-2.35, 2.35, 136)
raw = z['ranges'][scan_ids]; raw_angles = np.linspace(-np.pi*.75, np.pi*.75, raw.shape[1])
descriptors = np.asarray([np.log1p(np.interp(angles, raw_angles, np.clip(x, .05, 12.))) for x in raw], np.float16)
path = DEST/'map_landmarks.npz'
np.savez_compressed(path, descriptors=descriptors, bins=np.asarray(labels, np.int32),
                    poses=base, s=ss, length=length, angles=angles)
manifest = dict(source_bag=source.name[:-9],
    current_test_scans_used=False, future_scans_from_current_test_used=False,
    creation_method='Past mapping-run scan landmarks binned along one accepted loop; all runtime filtering is forward only',
    landmarks=len(selected), route_bins=len(base), descriptor_points=136,
    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    source_sha256={name:hashlib.sha256((source/name).read_bytes()).hexdigest()
        for name in ['extracted.npz', 'final_graph_poses.npy', 'final_graph.json', 'icp_odometry.npz']})
(DEST/'landmarks.json').write_text(json.dumps(manifest, indent=2)+'\n')
print(json.dumps(manifest, indent=2))
