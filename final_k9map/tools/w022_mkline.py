# race lines on the shortcut's narrow walls (FinalIsland_20261216_sc is already day ^ evening ^ survey): mzK_w021.line without its extra wall mask
import sys, mzK_w021 as X
X.MAP = 'FinalIsland_20261216_sc'
import numpy as np
from PIL import Image
_o = Image.open
def op(p, *a, **k): return _o(str(p).replace('FinalIsland_20261216_sc_n/FinalIsland_20261216_sc_n_map', 'FinalIsland_20261216_sc/FinalIsland_20261216_sc_map'), *a, **k)
Image.open = op; X.line(*sys.argv[1:])
