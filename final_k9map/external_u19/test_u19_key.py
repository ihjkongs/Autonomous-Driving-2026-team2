"""Laptop test of the U19 keyboard gate logic (no ROS). Run: python3 final_k9map/external_u19/test_u19_key.py"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from u19_key import Gate, cap_command, MAX_STEER  # noqa: E402


def test():
    cap = cap_command(2.5)
    assert abs(cap - (2.5 * 2950 / 3350 + 0.02)) < 1e-9
    g = Gate(cap)
    assert g.go(0.0) is not None and not g.armed                 # no inputs yet: refuses
    g.on_core(0.0, 0)
    assert g.on_u19(0.0, 0.1, 1.0) is None                       # not armed: nothing forwarded
    assert g.go(0.05) is None and g.armed
    s, v = g.on_u19(0.06, 0.9, 9.0)
    assert s == MAX_STEER and abs(v - cap) < 1e-12               # steering and speed clamped
    s, v = g.on_u19(0.07, -0.2, -1.0)
    assert s == -0.2 and v == 0.0                                # never reverse
    assert g.on_u19(0.08, math.nan, 1.0) is None and not g.armed  # non-finite stops
    g.on_core(0.08, 0); g.go(0.08); assert g.armed
    g.on_core(0.09, 0); g.on_u19(0.09, 0.0, 1.0)
    assert not g.tick(0.25) and g.armed                          # 0.16 s old: still fine
    assert g.tick(0.30) and not g.armed and 'u19' in g.reason.lower()   # 0.21 s old: stops
    g.on_u19(0.31, 0.0, 1.0); g.on_core(0.31, 0); assert g.go(0.31) is None
    g.on_u19(0.70, 0.0, 1.0)
    assert g.tick(0.82) and 'VESC' in g.reason                   # core 0.51 s old: stops
    g.on_core(0.83, 0); g.on_u19(0.83, 0.0, 1.0); assert g.go(0.83) is None
    assert g.on_core(0.84, 5) and not g.armed and '5' in g.reason  # VESC fault stops
    assert g.go(0.85) is not None                                # and blocks a new start
    g.on_core(0.86, 0); assert g.go(0.86) is None
    assert g.stop('S') and not g.armed
    print('u19 gate test OK')


if __name__ == '__main__':
    test()
