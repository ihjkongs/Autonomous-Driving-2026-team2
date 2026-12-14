"""Offline policy/watchdog/Foxy compatibility contracts; no ROS or simulation."""
import importlib
import json
import math
from pathlib import Path
import sys
import time
import types

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'car_lidar_trial/tools'))
from model_profile import Profile, UPSTREAM, scan_array, prediction_packet
from control_gate import CommandGate


def packet(seq, stamp, **changes):
    p=dict(valid=True, seq=seq, input_stamp=stamp, speed_cap_mps=3., mode='lidar',
           steering_rad=.1, target_speed_mps=2., command_speed_mps=2., compute_ms=1., model_enabled=True)
    p.update(changes)
    return p


def ready_gate():
    gate=CommandGate(Profile().data,3.)
    gate.vehicle_verified=True
    for i in range(100):
        t=10+i*.025
        gate.on_core(t,0.,0,3350.,source_age_ms=0.)
        assert gate.on_candidate(packet(i,t),t,t)
    assert gate.ready(t)==(True,'ready_press_l')
    return gate,t


def test_calibration_frozen_sources_and_disabled_driver():
    p=Profile();p.verify()
    assert p.data['vehicle']['erpm_per_mps']==p.data['vehicle']['speed_to_erpm_gain']==3350.
    driver=p.make_driver(3.)
    scan=np.full(1081,4.,np.float32)
    assert driver.on_scan(1.,scan,-2.355,4.71/1080)==(0.,0.)
    assert driver.loc is None and driver.line is None and driver.walls is None
    driver.on_core(1.,3350.)
    assert driver.v==1.
    driver.set_enabled(True)
    steer,speed=driver.on_scan(1.025,scan,-2.355,4.71/1080)
    assert abs(steer)<=.48 and 0.<=speed<=3.
    assert driver.last['obs'].shape==(177,)
    driver.set_enabled(False)
    assert driver.on_scan(1.05,scan,-2.355,4.71/1080)==(0.,0.)


@pytest.mark.parametrize('solo,gate',[('it0650','off'),('it0850','off'),('it0650','c0'),('it0650','b'),('it0650','r')])
def test_all_admitted_policy_combinations_are_finite_on_recorded_inputs(solo,gate):
    driver=Profile(solo,gate).make_driver(3.);driver.set_enabled(True)
    with np.load(UPSTREAM/'racing/bench_scans_1207.npz',allow_pickle=False) as d:
        scans=d['ranges'][:32]
        amin,ainc=float(d['amin']),float(d['ainc'])
    for i,scan in enumerate(scans):
        t=1+i*.025
        driver.on_core(t,3350.)
        s,c=driver.on_scan(t,scan,amin,ainc)
        p=prediction_packet(driver,i,t,s,c,3.)
        json.dumps(p,allow_nan=False)
        assert abs(s)<=.48 and 0.<=c<=3.00001
    with pytest.raises(ValueError):Profile('it0650','a')


@pytest.mark.parametrize('ranges,amin,inc',[
    (np.full(1081,np.nan),-2.355,4.71/1080),
    (np.full(360,4.),-2.355,4.71/359),
    (np.full(1081,4.),0.,4.71/1080),
    (np.full(1081,4.),-2.355,.01),
])
def test_bad_lidar_contract_is_rejected(ranges,amin,inc):
    with pytest.raises(ValueError):scan_array(ranges,amin,inc)


def test_keyboard_stop_is_immediate_and_recovery_needs_a_new_l():
    g,t=ready_gate();assert g.tick(t)==(0.,0.)
    assert g.on_key('first',True,t)
    assert g.tick(t)==(.1,2.)
    g.on_key('stop',False,t+.01)
    assert g.tick(t+.01)==(0.,0.)
    assert not g.on_key('stop',True,t+.02)
    assert g.on_key('second',True,t+.02)


@pytest.mark.parametrize('changes',[
    {'steering_rad':float('nan')},{'steering_rad':.49},
    {'target_speed_mps':3.1},{'command_speed_mps':2.1},
    {'mode':'pose'},{'compute_ms':101.},{'valid':False},
    {'input_stamp':1.},{'speed_cap_mps':8.},
])
def test_bad_or_stale_prediction_stops_and_latches(changes):
    g,t=ready_gate();assert g.on_key('l',True,t)
    assert not g.on_candidate(packet(100,t+.025,**changes),t+.025,t+.025)
    assert g.tick(t+.025)==(0.,0.) and not g.armed


def test_telemetry_fault_stale_source_and_keyboard_loss_stop():
    for kind in ('fault','stale_core','keyboard'):
        g,t=ready_gate();assert g.on_key('l',True,t)
        if kind=='fault':g.on_core(t,0.,5,3350.,0.)
        if kind=='stale_core':g.on_core(t,0.,0,3350.,1000.)
        if kind=='keyboard':
            t+=.51;g.on_core(t,0.,0,3350.,0.)
            assert g.on_candidate(packet(200,t),t,t)
        assert g.tick(t)==(0.,0.) and not g.armed


def test_preflight_receipt_is_jetson_boot_cap_and_model_specific(tmp_path,monkeypatch):
    import preflight
    p=Profile();monkeypatch.setattr(p,'runtime_digest',lambda:'runtime')
    monkeypatch.setattr(preflight.platform,'machine',lambda:'aarch64')
    monkeypatch.setattr(preflight.platform,'node',lambda:'jetson')
    monkeypatch.setattr(preflight,'boot_id',lambda:'boot')
    good=dict(passed=True,runtime_digest='runtime',machine='aarch64',node='jetson',boot_id='boot',
        created_unix=time.time(),solo='it0650',gate='off',speed_cap_mps=3.,timing=dict(paced_at_hz=40,budget_ms=25.))
    path=tmp_path/'receipt.json';path.write_text(json.dumps(good))
    preflight.validate_receipt(path,p,3.)
    for change in ({'runtime_digest':'old'},{'boot_id':'old'},{'speed_cap_mps':8.},{'gate':'c0'},
                   {'created_unix':time.time()-22000},{'machine':'x86_64'},{'passed':False}):
        path.write_text(json.dumps(dict(good,**change)))
        with pytest.raises(ValueError):preflight.validate_receipt(path,p,3.)


@pytest.mark.parametrize('live',[False,True])
def test_foxy_node_readonly_clients_property_and_dry_run_tick(monkeypatch,live):
    """Instantiate the ROS guard with minimal stand-ins; catch Node.clients collisions and status errors."""
    class Msg:
        def __init__(self,data=None):
            self.data=data
            self.header=types.SimpleNamespace(stamp=types.SimpleNamespace(sec=0,nanosec=0))
            self.drive=types.SimpleNamespace(speed=0.,steering_angle=0.)
    class Publisher:
        def __init__(self):self.messages=[]
        def publish(self,msg):self.messages.append(msg)
    class Node:
        @property
        def clients(self):return []
        def __init__(self,*args):self.params={};self.publishers={}
        def declare_parameter(self,k,v):self.params[k]=str(ROOT) if k=='project_root' else live if k=='live' else v
        def get_parameter(self,k):return types.SimpleNamespace(value=self.params[k])
        def create_publisher(self,kind,topic,depth):
            pub=Publisher();self.publishers[topic]=pub;return pub
        def create_subscription(self,*args):return object()
        def create_client(self,*args):return types.SimpleNamespace(service_is_ready=lambda:False)
        def create_timer(self,*args):return object()
        def get_logger(self):return types.SimpleNamespace(info=lambda *a:None)
        def get_clock(self):
            return types.SimpleNamespace(now=lambda:types.SimpleNamespace(nanoseconds=10**12,
                to_msg=lambda:types.SimpleNamespace(sec=1000,nanosec=0)))
    for name,attrs in {
        'rclpy':{'ok':lambda:True},'rclpy.node':{'Node':Node},'rcl_interfaces':{},
        'rcl_interfaces.srv':{'GetParameters':type('GetParameters',(),{})},
        'ackermann_msgs':{},'ackermann_msgs.msg':{'AckermannDriveStamped':Msg},
        'std_msgs':{},'std_msgs.msg':{'Bool':Msg,'String':Msg},
        'vesc_msgs':{},'vesc_msgs.msg':{'VescStateStamped':Msg},
    }.items():
        module=types.ModuleType(name);module.__dict__.update(attrs);monkeypatch.setitem(sys.modules,name,module)
    monkeypatch.syspath_prepend(str(ROOT/'src/car_lidar_field'))
    import preflight
    monkeypatch.setattr(preflight,'validate_receipt',lambda *args:None)
    mod=importlib.import_module('car_lidar_field.guard_node')
    # Reload after replacing ROS module types for this parametrized case.
    mod=importlib.reload(mod)
    node=mod.TrialGuard();node.tick();node.query_vehicle()
    assert ('/drive' in node.publishers) is live
    value=json.loads(node.publishers['/car_lidar/status'].messages[-1].data)
    assert value['localization_used'] is False and value['armed'] is False and value['live'] is live
    node.stop_output()
    if live:
        assert all(m.drive.speed==0. and m.drive.steering_angle==0. for m in node.publishers['/drive'].messages)
