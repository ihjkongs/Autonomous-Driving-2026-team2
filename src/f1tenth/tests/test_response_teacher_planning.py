"""A planning ablation must change labels and predictions consistently."""
from types import SimpleNamespace

import numpy as np
import pytest

from utils.response_learning import ResponseTeacher


def test_pruned_projection_matches_exhaustive_search_including_ties():
    from utils.response_learning import nearest_route,route_boxes
    rng=np.random.RandomState(3401)
    line=np.cumsum(rng.normal(size=(130,2)),axis=0)
    line=np.vstack([line,line[0]])
    boxes=route_boxes(line)
    for x,y in np.vstack([rng.normal(size=(200,2))*10,line]):
        best=(0,1e30,0.)
        for j in range(len(line)-1):
            dx,dy=line[j+1,0]-line[j,0],line[j+1,1]-line[j,1]
            f=min(1.,max(0.,((x-line[j,0])*dx+(y-line[j,1])*dy)/(dx*dx+dy*dy+1e-12)))
            d=(x-line[j,0]-f*dx)**2+(y-line[j,1]-f*dy)**2
            if d<best[1]:best=(j,d,f)
        actual=nearest_route(x,y,line,boxes)
        assert actual[0]==best[0]
        assert actual[1:]==pytest.approx(best[1:],abs=1e-14,rel=1e-14)


def track():
    angle=np.linspace(0,2*np.pi,32,endpoint=False)
    line=SimpleNamespace(xs=2*np.cos(angle),ys=2*np.sin(angle),vxs=np.full(32,8.))
    return SimpleNamespace(name='Test',centerline=line,
        occupancy_map=np.ones((100,100)),spec=SimpleNamespace(resolution=.1,origin=[-5.,-5.,0.]))


def make_teacher(monkeypatch,options):
    import utils.rule_based as rules
    monkeypatch.setattr(rules,'PurePursuitPlanner',lambda *a:SimpleNamespace(plan=lambda *a:(8.,0.)))
    config=SimpleNamespace(max_speed=8.,timestep=.025,expert_parameters={'speed_cap':8.})
    p=[1.,0.,.1,.1,3.,1.,0.,.2,.1,3.,3.,0.,0.]
    return ResponseTeacher(track(),p,config,options)


def test_command_rates_match_predicted_rates_without_changing_physical_plant(monkeypatch):
    import utils.response_learning as module
    seen=[]
    def predictor(*args):
        seen.append(args)
        return 0.,8.
    monkeypatch.setattr(module,'predictive_teacher',predictor)
    teacher=make_teacher(monkeypatch,dict(mpc=True,command_acceleration=4.,command_deceleration=5.,steering_slew=3.))
    p=teacher.p.copy()
    raw={key:np.zeros(1) for key in ('poses_x','poses_y','poses_theta')}
    assert teacher.command(raw,np.zeros(7))[1]==pytest.approx(.1)
    assert seen[0][-3:]==(4.,5.,3.)
    assert np.array_equal(teacher.p,p)
    teacher.speed=4.
    monkeypatch.setattr(module,'predictive_teacher',lambda *a:(0.,0.))
    assert teacher.command(raw,np.zeros(7))[1]==pytest.approx(3.875)


def test_mpc_reference_matches_external_racing_line(monkeypatch,tmp_path):
    angle=np.linspace(0,2*np.pi,32,endpoint=False)
    points=np.c_[1.5*np.cos(angle),1.5*np.sin(angle)]
    np.savez(tmp_path/'Test.npz',points=points,speed=np.full(32,6.))
    teacher=make_teacher(monkeypatch,dict(mpc=True,raceline_directory=str(tmp_path)))
    assert np.array_equal(teacher.line[:-1],points)
    assert np.array_equal(teacher.line[0],teacher.line[-1])
    assert teacher.work['raceline_directory']==str(tmp_path)


@pytest.mark.parametrize('value',[0.,-1.,np.inf,np.nan])
def test_bad_rates_rejected(monkeypatch,value):
    with pytest.raises(ValueError,match='positive and finite'):
        make_teacher(monkeypatch,dict(command_acceleration=value))
