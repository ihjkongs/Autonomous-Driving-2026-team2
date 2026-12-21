"""Body/path yaw relationship uses fitted slip sign, without altering the plant."""
from train_clearance_rl import ROOT
from torch_robust_raceline_v2 import main

if __name__=='__main__':
    main(maxima=[1.03],output=ROOT/'results/differentiable_racelines_v3_20261205',
         initial_path=ROOT/'results/differentiable_racelines_v2_20261205/k1.05/Qualifying_20261201.npz',
         footprint_margin=.06,correlated_slip=True)
