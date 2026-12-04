import math

import numpy as np
import pytest

from f1tenth_monitor.core import MonitorState, scan_points, transform_points, yaw_from_quaternion


def test_map_pixels_ros_axes_unknown_and_rotated_origin(map_data):
    assert map_data.valid_initial_pose(1.,0.,0.)
    assert not map_data.valid_initial_pose(-.95,-1.95,0.)
    assert not map_data.valid_initial_pose(.05,.95,0.)  # Unknown image pixel(10,10).
    assert not map_data.valid_initial_pose(99.,0.,0.)
    assert not map_data.valid_initial_pose(0.,0.,float('nan'))
    assert map_data.cell_indices([[-.95,-1.95]])[0].tolist()==[0,0]
    map_data.origin=np.array([2.,3.,math.pi/2])
    assert map_data.cell_indices([[1.85,3.25]])[0].tolist()==[2,1]


def test_laser_filtering_quaternion_and_planar_transform():
    points=scan_points([1.,float('nan'),float('inf'),.01,10.,2.],0.,.1,.05,10.,stride=1)
    assert len(points)==2
    assert transform_points([[1,0]],[2,3,math.pi/2])[0]==pytest.approx([2,4])
    assert yaw_from_quaternion(0,0,2,0)==pytest.approx(math.pi)
    with pytest.raises(ValueError):
        yaw_from_quaternion(0,0,0,0)


def test_tracking_requires_map_agreement_and_covariance(map_data,wall_points):
    s=MonitorState(map_data,max_path=3)
    cov=np.diag([.01,.01,.01])
    s.frame([0,0,0],wall_points,cov,1.,now=10.)
    assert s.snapshot(10.1)['status']=='tracking'
    assert len(s.path)==1
    s.frame([.2,0,0],wall_points,cov,1.1,now=10.1)
    assert len(s.path)==2
    s.frame([.3,0,0],wall_points+100,cov,1.2,now=10.2)
    assert s.snapshot(10.2)['status']=='uncertain'
    assert len(s.path)==2
    s.frame([.4,0,0],wall_points,None,1.3,now=10.3)
    assert s.snapshot(10.3)['status']=='uncertain'
    assert s.snapshot(11.2)['status']=='stale'
    s.localization_reset()
    assert not s.path and s.pose is None and s.snapshot(11.2)['status']=='initializing'


def test_trajectory_is_bounded_and_jumps_are_not_joined(map_data,wall_points):
    s=MonitorState(map_data,max_path=3)
    cov=np.diag([.01,.01,.01])
    for i in range(6):
        s.frame([i*.2,0,0],wall_points,cov,i,now=float(i))
    assert len(s.path)==3
    segment=s.path[-1][3]
    s.frame([4.,0,0],wall_points,cov,7.,now=7.)
    assert s.path[-1][3]!=segment
    assert len(s.path)==3
    with pytest.raises(ValueError):
        s.frame([0,0,0],wall_points,np.diag([-1.,0,0]),8.)


def test_recorded_slam_is_explicitly_distinct_and_pause_is_not_live(map_data,wall_points):
    s=MonitorState(map_data,source='recorded_slam')
    s.frame([0,0,0],wall_points,None,1.,now=1.)
    assert s.snapshot(1.)['source']=='recorded_slam'
    assert s.snapshot(1.)['status']=='tracking'
    s.playback={'paused':True}
    assert s.snapshot(100.)['status']=='tracking'
    assert s.snapshot(100.)['frame_age_s']==99.
