"""Training-data acceptance and full-car geometry for the fast policy."""
import json

import numpy as np
from PIL import Image
import pytest

from train_fast_response_policy import verified_data
from utils.body_clearance import RasterBodyClearance
import torch
from algorithm.imitation.response_policy import ResponsePolicy
from train_response_policy import export


def test_free_center_is_not_enough_and_car_orientation_changes_wall_gap(tmp_path):
    image=np.full((20,20),255,np.uint8);image[:,-1]=0
    Image.fromarray(image).save(tmp_path/'map.png')
    (tmp_path/'map.yaml').write_text('image: map.png\nresolution: 0.1\norigin: [0., 0., 0.]\n')
    geometry=RasterBodyClearance(tmp_path/'map.yaml',length=.6,width=.2)
    d=geometry.distance([[1.5,1.],[1.5,1.],[1.8,1.]],[0.,np.pi/2,0.])
    assert d.tolist()==pytest.approx([.1,.3,0.],abs=1e-12)


def test_only_complete_finite_in_range_expert_labels_are_accepted(tmp_path):
    path=tmp_path/'episode30000';path.mkdir()
    row=dict(seed=30000,outcome='complete',labels_accepted=True,steps=100,teacher_steps=0,policy=None)
    (path/'episode.json').write_text(json.dumps(row))
    data=dict(scans=np.ones((100,1080),np.float32),actions=np.tile([.1,7.],(100,1)),
              previous=np.zeros((100,2)),applied=np.tile([.1,7.],(100,1)))
    np.savez(path/'episode.npz',**data)
    result=verified_data(tmp_path)
    assert result['frames']==100 and result['max_command_speed_mps']==7.
    assert result['details'][0]['teacher_fraction']==1.
    row['outcome']='collision';row['labels_accepted']=False
    (path/'episode.json').write_text(json.dumps(row))
    with pytest.raises(ValueError,match='Failed demonstrations'):verified_data(tmp_path)
    row['outcome']='complete';row['labels_accepted']=True
    (path/'episode.json').write_text(json.dumps(row))
    data['actions'][0,1]=8.1;np.savez(path/'episode.npz',**data)
    with pytest.raises(ValueError,match='physical action range'):verified_data(tmp_path)


def test_exported_fast_policy_respects_teacher_command_rates_and_full_steering_range(tmp_path):
    torch.set_num_threads(1)
    actor=ResponsePolicy(max_speed=8.,steering_saturation=1.1,command_limits=True).eval()
    with torch.no_grad():actor.head.bias.fill_(100.)
    path=tmp_path/'policy.ts';export(actor,path)
    extra={'metadata.json':''};module=torch.jit.load(str(path),_extra_files=extra)
    assert json.loads(extra['metadata.json'])['internal_command_rates']['acceleration_mps2']==3.
    x=torch.ones(1,4320);h=torch.zeros(1,1,96);previous=torch.tensor([[0.,-1.]]);dt=torch.tensor([[.025]])
    outputs=[]
    with torch.no_grad():
        for _ in range(8):
            action,h=module(x,h,previous,dt);outputs.append(action[0].tolist())
            previous=torch.stack([action[:,0]/.48,action[:,1]/4.-1.],-1)
    assert outputs[0]==pytest.approx([.0875,.075],abs=1e-6)
    assert outputs[-1][0]==pytest.approx(.48,abs=1e-6)
    assert np.diff(np.asarray(outputs)[:,1]).tolist()==pytest.approx([.075]*7,abs=1e-6)
    with torch.no_grad():actor.head.bias.fill_(-100.)
    action,_=actor(x,torch.zeros(1,1,96),previous,dt)
    assert action[0,0].item()==pytest.approx(.48-.0875,abs=1e-6)
    assert action[0,1].item()==pytest.approx(outputs[-1][1]-.1,abs=1e-6)
