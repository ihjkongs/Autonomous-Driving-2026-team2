"""Collect expert corrections on states visited by an existing BC actor."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
from easydict import EasyDict
from ruamel.yaml import YAML

from leaderboard import MAPS
from utils.env import F1Wrapper
from utils.rule_based import PurePursuitPlanner
from utils.speed_profile import curvature_speed_profile
from utils.vectorize import RunningMeanStd


WHEELBASE = 0.17145 + 0.15875
EPS = 1e-8


def load_env(seed, reset_type, max_steps, max_speed):
    args = EasyDict(seed=seed)
    yaml = YAML()
    for path in ("configs/task/f1tenth.yaml", "configs/task/dynamic.yaml"):
        with open(path, encoding="utf-8") as source:
            args.update(yaml.load(source))
    args.reset_config = {"type": reset_type}
    args.max_episode_steps = max_steps
    args.max_speed = max_speed
    return F1Wrapper(args, maps=MAPS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-name", required=True,
                        help="source dataset name under results/")
    parser.add_argument("--source-algo-idx", type=int, default=1)
    parser.add_argument("--name", required=True,
                        help="new combined dataset name under results/")
    parser.add_argument("--maps", nargs="+", default=["Montreal"], choices=MAPS)
    parser.add_argument("--trials", type=int, default=3)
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
    parser.add_argument("--drop-collision-tail", type=int, default=20)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    if (args.trials < 1 or args.max_steps < 1 or args.max_speed <= 1 or
            args.vgain <= 0 or args.tlad <= 0 or args.lookahead_time < 0 or
            args.max_lookahead <= 0 or args.lateral_accel_limit <= 0 or
            args.accel_limit <= 0 or args.brake_limit <= 0 or
            args.drop_collision_tail < 0):
        parser.error("invalid episode, speed, or controller parameter")
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA was requested but is unavailable")

    source_dir = Path("results") / args.source_name
    source_algo_dir = source_dir / str(args.source_algo_idx) / "sim2real"
    actor = torch.load(source_algo_dir / "actor.pt", map_location=args.device).eval()
    obs_rms = RunningMeanStd("agent_obs", 1081)
    obs_rms.load(str(source_algo_dir))
    actor.eval()

    data_path = source_dir / "expert_data.npz"
    with np.load(data_path) as source:
        arrays = {key: source[key] for key in source.files}
    if arrays["observations"].shape[1] != 1081:
        raise ValueError("DAgger source actor must use LiDAR plus current speed")

    env = load_env(args.seed_base, args.reset_type, args.max_steps, args.max_speed)
    params = {
        "mass": 3.463388126201571,
        "lf": 0.15597534362552312,
        "tlad": args.tlad,
        "vgain": args.vgain,
        "lookahead_time": args.lookahead_time,
        "max_lookahead": args.max_lookahead,
    }
    dagger_obs, dagger_actions = [], []
    dagger_maps, dagger_episodes = [], []
    dagger_records = []
    episode_base = int(np.max(arrays["episode_indices"])) + 1
    try:
        for map_index, map_name in enumerate(args.maps):
            for trial in range(args.trials):
                seed = args.seed_base + trial
                observation, info = env.reset(
                    seed=seed, options={"map": map_name}
                )
                track = env._env.unwrapped.track
                planner = PurePursuitPlanner(
                    track=SimpleNamespace(raceline=track.centerline),
                    wb=WHEELBASE,
                )
                profile = curvature_speed_profile(
                    track.centerline, env.min_speed, env.max_speed,
                    args.lateral_accel_limit, args.accel_limit,
                    args.brake_limit,
                )
                line_points = np.column_stack((track.centerline.xs,
                                               track.centerline.ys))
                nearest = np.argmin(
                    np.sum((planner.waypoints[:, None, :2] -
                            line_points[None, :, :]) ** 2, axis=2),
                    axis=1,
                )
                planner.waypoints[:, 2] = profile[nearest] / args.vgain

                observations, labels, speeds = [], [], []
                outcome = "other"
                steps = 0
                while steps < args.max_steps:
                    current_speed = float(np.hypot(
                        info["obs_dict"]["linear_vels_x"][0],
                        info["obs_dict"]["linear_vels_y"][0],
                    ))
                    student_obs = np.concatenate((
                        np.asarray(observation, dtype=np.float32).reshape(-1),
                        np.asarray([current_speed], dtype=np.float32),
                    ))
                    with torch.no_grad():
                        state = torch.as_tensor(
                            obs_rms.normalize(student_obs), dtype=torch.float32,
                            device=args.device,
                        )
                        student_action = actor(state).loc.cpu().numpy()
                    student_action = np.clip(
                        student_action.reshape(-1, 2)[0], -1.0, 1.0
                    ).astype(np.float32)

                    expert_speed, expert_steer = planner.plan(
                        info["obs_dict"], params
                    )
                    expert_action = np.clip([
                        expert_steer / (env.max_steer + EPS),
                        2 * (expert_speed - env.min_speed) /
                        (env.max_speed - env.min_speed) - 1,
                    ], -1.0, 1.0).astype(np.float32)
                    observations.append(student_obs)
                    labels.append(expert_action)
                    speeds.append(current_speed)

                    observation, _, terminated, truncated, info = env.step(
                        student_action
                    )
                    steps += 1
                    completed = bool(np.asarray(info["checkpoint_done"])[0])
                    collision = bool(np.asarray(
                        info["obs_dict"]["collisions"]
                    )[0])
                    if terminated or truncated:
                        if completed:
                            outcome = "complete"
                        elif collision:
                            outcome = "collision"
                        elif truncated:
                            outcome = "timeout"
                        break

                keep = len(observations)
                if outcome == "collision":
                    keep = max(0, keep - args.drop_collision_tail)
                observations = observations[:keep]
                labels = labels[:keep]
                speeds = speeds[:keep]
                dagger_obs.extend(observations)
                dagger_actions.extend(labels)
                dagger_maps.extend([MAPS.index(map_name)] * keep)
                dagger_episodes.extend([episode_base] * keep)
                dagger_records.append({
                    "map": map_name,
                    "seed": seed,
                    "outcome": outcome,
                    "steps": steps,
                    "steps_kept": keep,
                    "actual_speed_max": max(speeds) if speeds else None,
                    "actual_speed_mean": float(np.mean(speeds)) if speeds else None,
                })
                episode_base += 1
                print(f"{map_name} seed {seed}: {outcome}; "
                      f"teacher labels kept={keep}", flush=True)
    finally:
        env.close()

    dagger_array = np.asarray(dagger_obs, dtype=np.float32)
    arrays["observations"] = np.concatenate(
        (arrays["observations"], dagger_array), axis=0
    )
    arrays["actions"] = np.concatenate((
        arrays["actions"], np.asarray(dagger_actions, dtype=np.float32)
    ), axis=0)
    arrays["map_indices"] = np.concatenate((
        arrays["map_indices"], np.asarray(dagger_maps, dtype=np.int16)
    ))
    arrays["episode_indices"] = np.concatenate((
        arrays["episode_indices"], np.asarray(dagger_episodes, dtype=np.int32)
    ))
    arrays["is_validation"] = np.concatenate((
        arrays["is_validation"], np.zeros(len(dagger_array), dtype=bool)
    ))

    output_dir = Path("results") / args.name
    output_dir.mkdir(parents=True, exist_ok=False)
    np.savez(output_dir / "expert_data.npz", **arrays)
    with open(source_dir / "expert_metadata.json", encoding="utf-8") as source:
        metadata = json.load(source)
    metadata["name"] = args.name
    metadata["source_dataset"] = args.source_name
    metadata["dagger_controller"] = params
    metadata["dagger_records"] = dagger_records
    metadata["dagger_samples"] = len(dagger_obs)
    with open(output_dir / "expert_metadata.json", "w", encoding="utf-8") as dest:
        json.dump(metadata, dest, indent=2)
    print(f"Saved {len(dagger_obs)} DAgger labels; combined samples="
          f"{len(arrays['observations'])} to {output_dir}", flush=True)


if __name__ == "__main__":
    main()
