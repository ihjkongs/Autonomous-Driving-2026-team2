"""Collect full-lap expert reference routes and realized vehicle trajectories."""

import argparse
from datetime import date
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from easydict import EasyDict
from ruamel.yaml import YAML

from leaderboard import MAPS
from utils.env import F1Wrapper
from utils.rule_based import PurePursuitPlanner
from utils.speed_profile import curvature_speed_profile


WHEELBASE = 0.17145 + 0.15875
EPS = 1e-8


def make_env(seed, reset_type, max_steps, max_speed):
    args = EasyDict(seed=seed)
    yaml = YAML()
    for config_path in ("configs/task/f1tenth.yaml", "configs/task/dynamic.yaml"):
        with open(config_path, encoding="utf-8") as source:
            args.update(yaml.load(source))
    args.reset_config = {"type": reset_type}
    args.max_episode_steps = max_steps
    args.max_speed = max_speed
    return F1Wrapper(args, maps=MAPS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", nargs="+", default=MAPS, choices=MAPS)
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--seed-base", type=int, default=124)
    parser.add_argument("--reset-type", default="cl_random_static")
    parser.add_argument("--max-steps", type=int, default=15000)
    parser.add_argument("--max-speed", type=float, default=8.0)
    parser.add_argument("--vgain", type=float, default=0.35)
    parser.add_argument("--tlad", type=float, default=0.82461887897713965)
    parser.add_argument("--lookahead-time", type=float, default=0.08)
    parser.add_argument("--max-lookahead", type=float, default=1.5)
    parser.add_argument("--lateral-accel-limit", type=float, default=1.0)
    parser.add_argument("--accel-limit", type=float, default=1.5)
    parser.add_argument("--brake-limit", type=float, default=2.0)
    parser.add_argument("--date-prefix", default=date.today().strftime("%Y%m%d"),
                        help="YYYYMMDD prefix for all generated output names")
    parser.add_argument("--name", default="expert_trajectories",
                        help="descriptive dataset name after the date prefix")
    args = parser.parse_args()
    if (args.trials < 1 or args.max_steps < 1 or args.max_speed <= 1 or
            min(args.vgain, args.tlad, args.max_lookahead,
                args.lateral_accel_limit, args.accel_limit,
                args.brake_limit) <= 0 or args.lookahead_time < 0 or
            len(args.date_prefix) != 8 or not args.date_prefix.isdigit()):
        parser.error("invalid run settings or date prefix; use YYYYMMDD")

    run_name = f"{args.date_prefix}_{args.name}"
    output_dir = Path("results") / run_name
    output_dir.mkdir(parents=True, exist_ok=False)
    env = make_env(args.seed_base, args.reset_type, args.max_steps,
                   args.max_speed)

    reference_xy, reference_speed, reference_offsets = [], [], [0]
    trajectory_xy, actual_speed, requested_speed = [], [], []
    expert_steering, action_steering, action_speed = [], [], []
    trajectory_offsets = [0]
    trajectory_map_indices, trajectory_seeds = [], []
    trajectory_outcomes, trajectory_lap_times = [], []
    records = []
    params = {"mass": 3.463388126201571, "lf": 0.15597534362552312,
              "tlad": args.tlad, "vgain": args.vgain,
              "lookahead_time": args.lookahead_time,
              "max_lookahead": args.max_lookahead}

    try:
        for map_index, map_name in enumerate(args.maps):
            for trial in range(args.trials):
                seed = args.seed_base + trial
                observation, info = env.reset(
                    seed=seed, options={"map": map_name}
                )
                track = env._env.unwrapped.track
                line = track.centerline
                profile = curvature_speed_profile(
                    line, env.min_speed, env.max_speed,
                    args.lateral_accel_limit, args.accel_limit,
                    args.brake_limit,
                )
                map_xy = np.column_stack((line.xs, line.ys)).astype(np.float32)
                reference_xy.extend(map_xy)
                reference_speed.extend(profile.astype(np.float32))
                reference_offsets.append(len(reference_xy))

                planner = PurePursuitPlanner(
                    track=SimpleNamespace(raceline=line), wb=WHEELBASE
                )
                nearest = np.argmin(
                    np.sum((planner.waypoints[:, None, :2] - map_xy[None, :, :]) ** 2,
                           axis=2),
                    axis=1,
                )
                planner.waypoints[:, 2] = profile[nearest] / args.vgain

                start = [float(info["obs_dict"][key][0])
                         for key in ("poses_x", "poses_y", "poses_theta")]
                outcome = "other"
                steps = 0
                while steps < args.max_steps:
                    obs_dict = info["obs_dict"]
                    speed_now = float(np.hypot(
                        obs_dict["linear_vels_x"][0],
                        obs_dict["linear_vels_y"][0],
                    ))
                    speed_cmd, steer_cmd = planner.plan(obs_dict, params)
                    normalized_action = np.clip([
                        steer_cmd / (env.max_steer + EPS),
                        2 * (speed_cmd - env.min_speed) /
                        (env.max_speed - env.min_speed) - 1,
                    ], -1.0, 1.0).astype(np.float32)

                    trajectory_xy.append([
                        float(obs_dict["poses_x"][0]),
                        float(obs_dict["poses_y"][0]),
                    ])
                    actual_speed.append(speed_now)
                    requested_speed.append(float(speed_cmd))
                    expert_steering.append(float(steer_cmd))
                    action_steering.append(float(normalized_action[0]))
                    action_speed.append(float(normalized_action[1]))

                    observation, _, terminated, truncated, info = env.step(
                        normalized_action
                    )
                    steps += 1
                    if terminated or truncated:
                        if bool(np.asarray(info["checkpoint_done"])[0]):
                            outcome = "complete"
                        elif bool(np.asarray(info["obs_dict"]["collisions"])[0]):
                            outcome = "collision"
                        elif truncated:
                            outcome = "timeout"
                        break

                trajectory_offsets.append(len(trajectory_xy))
                trajectory_map_indices.append(map_index)
                trajectory_seeds.append(seed)
                trajectory_outcomes.append(outcome)
                lap_time = (float(env._env.unwrapped.lap_times[0])
                            if outcome == "complete" else np.nan)
                trajectory_lap_times.append(lap_time)
                records.append({
                    "map": map_name, "map_index": map_index, "trial": trial,
                    "seed": seed, "start_pose": start, "outcome": outcome,
                    "steps": steps, "lap_seconds": lap_time,
                    "actual_speed_max": float(np.max(actual_speed[
                        trajectory_offsets[-2]:trajectory_offsets[-1]])),
                    "requested_speed_max": float(np.max(requested_speed[
                        trajectory_offsets[-2]:trajectory_offsets[-1]])),
                })
                print(f"{map_name} seed {seed}: {outcome}; steps={steps}; "
                      f"actual peak={records[-1]['actual_speed_max']:.2f} m/s",
                      flush=True)
    finally:
        env.close()

    np.savez_compressed(
        output_dir / f"{args.date_prefix}_expert_trajectories.npz",
        map_names=np.asarray(args.maps),
        reference_xy=np.asarray(reference_xy, dtype=np.float32),
        reference_speed=np.asarray(reference_speed, dtype=np.float32),
        reference_offsets=np.asarray(reference_offsets, dtype=np.int64),
        trajectory_xy=np.asarray(trajectory_xy, dtype=np.float32),
        actual_speed=np.asarray(actual_speed, dtype=np.float32),
        requested_speed=np.asarray(requested_speed, dtype=np.float32),
        expert_steering=np.asarray(expert_steering, dtype=np.float32),
        action_steering=np.asarray(action_steering, dtype=np.float32),
        action_speed=np.asarray(action_speed, dtype=np.float32),
        trajectory_offsets=np.asarray(trajectory_offsets, dtype=np.int64),
        trajectory_map_indices=np.asarray(trajectory_map_indices, dtype=np.int16),
        trajectory_seeds=np.asarray(trajectory_seeds, dtype=np.int32),
        trajectory_outcomes=np.asarray(trajectory_outcomes),
        trajectory_lap_times=np.asarray(trajectory_lap_times, dtype=np.float32),
    )
    metadata = {
        "run_name": run_name, "date_prefix": args.date_prefix,
        "maps": args.maps, "trials": args.trials,
        "reset_type": args.reset_type, "max_steps": args.max_steps,
        "max_speed": args.max_speed, "speed_profile": "curvature",
        "lateral_accel_limit": args.lateral_accel_limit,
        "accel_limit": args.accel_limit,
        "brake_limit": args.brake_limit, "controller": params,
        "sample_period_seconds": 0.025,
        "trajectory_fields": ["xy", "actual_speed", "requested_speed",
                              "expert_steering", "normalized_actions"],
        "reference_fields": ["xy", "curvature_limited_speed"],
        "records": records,
    }
    with open(output_dir / f"{args.date_prefix}_metadata.json", "w",
              encoding="utf-8") as dest:
        json.dump(metadata, dest, indent=2)
    print(f"Saved dated expert routes and trajectories to {output_dir}",
          flush=True)


if __name__ == "__main__":
    main()
