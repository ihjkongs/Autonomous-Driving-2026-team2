import http.client
import json

import pytest

from f1tenth_monitor.core import MonitorState
from f1tenth_monitor.server import MonitorServer


@pytest.fixture
def running(map_data):
    calls=[]
    server=MonitorServer(MonitorState(map_data),port=0,
                         on_initial=lambda x,y,yaw:calls.append((x,y,yaw)))
    server.start()
    yield server,calls
    server.close()


def request(server,path,method='GET',data=None,headers=None):
    c=http.client.HTTPConnection('127.0.0.1',server.port,timeout=5)
    payload=None if data is None else json.dumps(data)
    c.request(method,path,body=payload,headers=headers or {})
    response=c.getresponse();body=response.read();c.close()
    return response.status,body


def test_browser_assets_and_no_unintended_routes(running):
    server,_=running
    for path in ['/','/style.css','/app.js','/map.png','/api/map','/api/state']:
        status,body=request(server,path)
        assert status==200 and body
    assert request(server,'/../package.xml')[0]==404
    assert request(server,'/api/state',headers={'Host':'evil.example'})[0]==403
    assert request(server,'/api/drive','POST',{}, {'X-Track-Monitor':'1'})[0]==404


def test_initial_pose_requires_explicit_same_origin_and_free_cell(running):
    server,calls=running
    p=dict(x=1.,y=0.,yaw=.5)
    assert request(server,'/api/initialpose','POST',p)[0]==403
    assert request(server,'/api/initialpose','POST',p,{
        'X-Track-Monitor':'1','Origin':'https://evil.example'})[0]==403
    assert calls==[]
    assert request(server,'/api/initialpose','POST',dict(x=999,y=0,yaw=0),{'X-Track-Monitor':'1'})[0]==400
    assert request(server,'/api/initialpose','POST',dict(x=0,y=0,yaw=float('nan')),{'X-Track-Monitor':'1'})[0]==400
    assert request(server,'/api/initialpose','POST',p,{'X-Track-Monitor':'1'})[0]==200
    assert calls==[(1.,0.,.5)]
