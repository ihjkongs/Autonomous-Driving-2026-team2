"""Offline localization checks with an ambiguous periodic sequence and known geometry."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from localize_recorded_drive import Localizer, periodic_alignment
from f1tenth_monitor.core import transform_points


def test_periodic_sequence_survives_ambiguous_scan_and_wrap():
    n=40
    expected=(np.arange(70)*2+7)%n
    cost=np.full((len(expected),n),.7)
    cost[np.arange(len(expected)),expected]=0.
    # A single bad descriptor suggests a different corridor.
    cost[21,expected[21]]=.3
    cost[21,(expected[21]+17)%n]=0.
    path=periodic_alignment(cost,np.full(70,2.),np.full(70,.1),.1)
    assert np.array_equal(path,expected)


def test_register_scan_to_known_translated_rotated_room(tmp_path):
    pixels=np.full((140,200),254,dtype=np.uint8)
    pixels[20,20:180]=0;pixels[120,20:180]=0
    pixels[20:121,20]=0;pixels[20:121,179]=0
    Image.fromarray(pixels).save(tmp_path/'room.pgm')
    m=tmp_path/'map.yaml'
    m.write_text('image: room.pgm\nresolution: 0.05\norigin: [0, 0, 0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    loc=Localizer(m)
    yy,xx=np.where(loc.map.occupied)
    world=np.c_[(xx+.5)*.05,(yy+.5)*.05][::3]
    true=np.array([3.5,3.2,.3])
    scan=transform_points(world-true[:2],[0,0,-true[2]])
    pose,q=loc.refine(scan,true+[.15,-.12,.04],bound=.4,yaw_bound=.2,prior_weight=.01)
    assert np.linalg.norm(pose[:2]-true[:2])<.03
    assert abs(pose[2]-true[2])<.01
    assert q['within_20cm']>.99
