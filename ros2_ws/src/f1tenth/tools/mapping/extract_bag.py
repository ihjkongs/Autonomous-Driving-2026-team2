"""Extract LiDAR scans and odometry from a rosbag2 sqlite bag into an .npz (no ROS needed).

usage: python extract_bag.py <bag_dir> <out.npz>
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bagdec

bag, out = sys.argv[1], sys.argv[2]
ts, R = [], []
meta = None
for t, m in bagdec.read(bag, '/scan'):
    ts.append(m['stamp']); R.append(np.asarray(m['ranges'], dtype=np.float32))
    meta = meta or (m['amin'], m['ainc'], m['rmax'])
n = min(len(r) for r in R)
scans = np.stack([r[:n] for r in R])
od = [(m['stamp'], m['x'], m['y'], m['yaw'], m['vx']) for _, m in bagdec.read(bag, '/odom')]
od = np.array(od)
np.savez_compressed(out, scan_t=np.array(ts), scans=scans, amin=meta[0], ainc=meta[1], rmax=meta[2], odom=od)
print('scans', scans.shape, 'odom', od.shape, 'duration %.1f s' % (ts[-1] - ts[0]), 'amin %.3f ainc %.5f' % meta[:2])
