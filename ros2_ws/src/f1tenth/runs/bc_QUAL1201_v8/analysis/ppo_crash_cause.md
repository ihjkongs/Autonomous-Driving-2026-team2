# v8 residual PPO: why it crashes more than its BC (12/10)

96 seeds 40000-40095, v4 randomization, localization errors on (loc_level 1.0), line alat9b.
Scripts: crash_cause.py (per-step traces), cc_an.py (summaries), oracle_cf.py (true-pose counterfactual).

1. The extra crashes are in stale-map episodes (estimate slides 0.7-3 m in 1-3 places per lap).
   stale episodes (50): BC 5, PPO it1300 15, it1464 13 crashes. Other episodes (46): 2 / 2 / 1.
   No sign of over-reaction to yaw-rate spikes from pose jumps (residual the same on spike steps).
2. The residual follows the wrong pose. Same step, obs from the estimated vs the true pose (LiDAR, history,
   quality unchanged), pose error > 1.5 m: action change BC 0.021 steer / 0.017 speed; PPO 0.044 / 0.060,
   of which the residual alone 0.036 / 0.049 (more than the whole BC's change).
   BC learnt from DAgger labels on these states to lean on the LiDAR; the residual learnt from reward,
   where stale-zone crashes are rare per step.
3. Reward / selection conflict. The BC (like the MPC teacher) turns tighter than the measured limit on 2.75 %
   of steps and is over the grip limit on 1.8 %. With turn_penalty 10 and alat_penalty 10 the first thing
   PPO learnt was to remove that (iter 50: over_turn 0.0007, over_alat 0.0001), at the cost of speed
   (2.94 m/s) and crashes (9 % vs 4 %). The selection score multiplies by (1-10 over_turn)(1-10 over_alat):
   BC 0.59 x, so checkpoints with 2-4x its crash rate outranked it. No PPO evaluation ever had fewer
   crashes than the BC.
