"""Exercise scan/TF synchronization methods with explicit clocks, without ROS."""
import ast
from collections import deque
from pathlib import Path
import threading
from types import SimpleNamespace as NS

import numpy as np
import pytest

from f1tenth_monitor.core import MonitorState, scan_points, transform_points


class FakeTime:
    def __init__(self,ns=0):self.nanoseconds=ns
    @classmethod
    def from_msg(cls,msg):return cls(msg.sec*10**9+msg.nanosec)
    def to_msg(self):
        sec,ns=divmod(self.nanoseconds,10**9)
        return NS(sec=sec,nanosec=ns)


def compile_process(name='process_scan'):
    path=Path(__file__).parents[1]/'f1tenth_monitor/ros_node.py'
    cls=next(n for n in ast.parse(path.read_text()).body if isinstance(n,ast.ClassDef))
    fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name)
    class Pose:
        def __init__(self):
            self.header=NS(frame_id='',stamp=None)
            self.pose=NS(position=NS(x=0.,y=0.),orientation=NS(z=0.,w=1.))
    class PoseCov:
        def __init__(self):
            p=Pose();self.header=p.header
            self.pose=NS(pose=p.pose,covariance=[0.]*36)
    ns=dict(Time=FakeTime,Duration=lambda **kw:None,time=NS(monotonic=lambda:10.25),
            np=np,math=__import__('math'),scan_points=scan_points,
            transform_points=transform_points,PoseStamped=Pose,
            PoseWithCovarianceStamped=PoseCov,TransformException=LookupError)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'<monitor ROS time test>','exec'),ns)
    return ns[name]


def fixture_node(map_data):
    def scan(t):
        sec,ns=divmod(t,10**9)
        return NS(header=NS(stamp=NS(sec=sec,nanosec=ns),frame_id='laser'),
                  ranges=[1.]*1081,angle_min=-2.35,angle_increment=4.7/1080,
                  range_min=.05,range_max=30.)
    scans=[(scan(1_000_000_000),10.),(scan(1_100_000_000),10.1),(scan(1_200_000_000),10.2)]
    looked_up=[]
    def lookup(target,source,stamp,timeout):
        looked_up.append((source,stamp.nanoseconds))
        return NS(header=NS(stamp=NS(sec=1,nanosec=100_000_000)),
                  transform=NS(translation=NS(x=.5,y=0.),rotation=NS(x=0.,y=0.,z=0.,w=1.)))
    published_scans=[];published_poses=[]
    node=NS(p=dict(map_frame='map',base_frame='base_link',data_source='live'),
        state=MonitorState(map_data),scan_lock=threading.Lock(),pending_scan=scans[-1],
        scan_queue=deque(scans),last_relay_stamp=None,last_processed_stamp=None,
        last_covariance=np.eye(3)*.01,covariance_time=10.,
        scan_pub=NS(publish=published_scans.append),pose_pub=NS(publish=published_poses.append),
        buffer=NS(lookup_transform=lookup),
        get_clock=lambda:NS(now=lambda:FakeTime(1_250_000_000)),
        xy_yaw=lambda tf:[tf.transform.translation.x,tf.transform.translation.y,0.])
    return node,looked_up,published_scans,published_poses


def test_tf_lag_uses_available_older_scan_instead_of_starving(map_data):
    node,calls,scans,poses=fixture_node(map_data)
    process=compile_process();process(node)
    assert node.last_processed_stamp==(1,100_000_000)
    assert ('laser',1_100_000_000) in calls
    assert scans[0].header.stamp.nanosec==200_000_000  # Fresh scan is relayed to AMCL.
    assert poses[0].header.stamp.nanosec==100_000_000 # Display uses coherent older TF.
    assert abs(node.state.snapshot(10.5)['frame_age_s']-.4)<1e-8
    process(node)
    assert len(poses)==1 and len(scans)==1


def test_no_amcl_never_invents_map_pose_but_keeps_scan_relay(map_data):
    node,calls,scans,poses=fixture_node(map_data)
    node.last_covariance=None
    compile_process()(node)
    assert scans and not poses and not calls
    assert node.state.snapshot(10.3)['pose'] is None


def test_stale_sensor_clock_does_not_publish_pose_or_amcl_input(map_data):
    node,calls,scans,poses=fixture_node(map_data)
    node.get_clock=lambda:NS(now=lambda:FakeTime(3_000_000_000))
    compile_process()(node)
    assert not scans and not poses
    assert '시계' in node.state.snapshot(10.3)['reason']


def test_old_amcl_pose_cannot_revalidate_a_new_initialization(map_data):
    node=NS(p=dict(map_frame='map'),last_initial_stamp_ns=2_000_000_000,
            last_covariance=None,covariance_time=None)
    covariance=(np.eye(6)*.01).reshape(-1).tolist()
    msg=NS(header=NS(frame_id='map',stamp=NS(sec=1,nanosec=0)),
           pose=NS(covariance=covariance))
    callback=compile_process('amcl');callback(node,msg)
    assert node.last_covariance is None
    msg.header.stamp.sec=3;callback(node,msg)
    assert node.last_covariance.shape==(3,3)
    assert node.covariance_time==10.25


def test_initialization_ignores_own_observer_when_checking_amcl_peer():
    published=[];observed=[]
    node=NS(initial_pub=NS(get_subscription_count=lambda:1,publish=published.append),
            p=dict(map_frame='map'),initial_observed=observed.append,
            get_clock=lambda:NS(now=lambda:FakeTime(2_000_000_000)),
            get_logger=lambda:NS(info=lambda message:None))
    initialize=compile_process('initialize')
    with pytest.raises(RuntimeError,match='AMCL'):
        initialize(node,1.,2.,.5)
    assert not published
    node.initial_pub.get_subscription_count=lambda:2
    initialize(node,1.,2.,.5)
    assert len(published)==1 and published==observed
    assert published[0].header.frame_id=='map'
    assert published[0].pose.covariance[0]==.09


def test_distinct_initial_poses_at_same_paused_clock_are_not_deduplicated(map_data):
    node=NS(p=dict(map_frame='map'),last_initial_key=None,last_initial_stamp_ns=None,
            state=MonitorState(map_data),last_covariance=np.eye(3),covariance_time=10.)
    msg=NS(header=NS(frame_id='map',stamp=NS(sec=3,nanosec=0)),
           pose=NS(pose=NS(position=NS(x=0.,y=0.),orientation=NS(x=0.,y=0.,z=0.,w=1.))))
    callback=compile_process('initial_observed');callback(node,msg)
    assert node.last_covariance is None
    node.last_covariance=np.eye(3)
    callback(node,msg)
    assert node.last_covariance is not None  # Own DDS echo does not reset again.
    msg.pose.pose.position.x=1.;callback(node,msg)
    assert node.last_covariance is None     # A new click while paused does reset.
