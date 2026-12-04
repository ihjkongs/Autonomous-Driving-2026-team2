from pathlib import Path
import sys

import numpy as np
from PIL import Image
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parents[1]))
from f1tenth_monitor.core import MapData


@pytest.fixture
def map_data(tmp_path):
    pixels = np.full((40,60),255,dtype=np.uint8)
    pixels[0,:]=pixels[-1,:]=pixels[:,0]=pixels[:,-1]=0
    pixels[10,10]=205
    Image.fromarray(pixels).save(tmp_path/'map.png')
    p=tmp_path/'map.yaml'
    p.write_text(yaml.safe_dump(dict(image='map.png',resolution=.1,
        origin=[-1.,-2.,0.],negate=0,occupied_thresh=.65,free_thresh=.196)))
    return MapData(p)


@pytest.fixture
def wall_points():
    return np.array([[-.95,-1.95+i*.08] for i in range(45)])
