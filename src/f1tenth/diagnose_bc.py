"""Compare a saved BC actor with its Pure Pursuit expert on fixed map starts."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
from easydict import EasyDict
from ruamel.yaml import YAML

from leaderboard import MAPS
from utils.env import F1Wrapper, unnormalize_speed
from utils.rule_based import PurePursuitPlanner
from utils.speed_profile import curvature_speed_profile
from utils.vectorize import RunningMeanStd


EXPERT_PARAMS = {
    "mass": 3.463388126201571,
    "lf": 0.15597534362552312,
    "tlad": 0.82461887897713965,
    "vgain": 0.5,
}
EPS = 1e-8


def load_args(reset_type, max_steps, seed, max_speed=None):
    args = EasyDict()
    yaml = YAML()
    for path in ("configs/task/f1tenth.yaml", "configs/task/dynamic.yaml"):
        with open(path, encoding="utf-8") as source:
            args.update(yaml.load(source))
    args.reset_config = {"type": reset_type}
    args.max_episode_steps = max_steps
    args.seed = seed
    if max_speed is not None:
        args.max_speed = max_speed
    return args


def run_episode(env, policy, actor, obs_rms, device, map_name, seed, speed_label,
                expert_params, expert_line, speed_profile, lateral_accel_limit,
                accel_limit, brake_limit, actor_speed_input,
                lidar_anomaly, anomaly_frame, anomaly_beams, anomaly_value,
                actor_speed_cap, fallback_actor=None, fallback_obs_rms=None,
                fallback_map=None, fallback_speed_cap=None,
                fallback_env=None):
    use_fallback = fallback_actor is not None and map_name == fallback_map
    if use_fallback and fallback_env is not None:
        env = fallback_env
    observation, info = env.reset(seed=seed, options={"map": map_name})
    planner = None
    if policy == "expert":
        track = env._env.unwrapped.track
        if expert_line == "centerline":
            track = SimpleNamespace(raceline=track.centerline)
        planner = PurePursuitPlanner(
            track=track, wb=0.17145 + 0.15875
        )
        if speed_profile == "curvature":
            line = env._env.unwrapped.track.centerline if expert_line == "centerline" else env._env.unwrapped.track.raceline
            profile = curvature_speed_profile(
                line, env.min_speed, env.max_speed, lateral_accel_limit,
                accel_limit, brake_limit,
            )
            line_points = np.column_stack((line.xs, line.ys))
            nearest = np.argmin(
                np.sum((planner.waypoints[:, None, :2] - line_points[None, :, :]) ** 2,
                       axis=2),
                axis=1,
            )
            planner.waypoints[:, 2] = profile[nearest] / expert_params["vgain"]

    requested_speeds = []
    applied_speeds = []
    realized_speeds = []
    steps = 0
    while steps < env._env.unwrapped.max_episode_steps:
        if policy == "actor":
            actor_observation = np.asarray(observation).copy()
            if lidar_anomaly == "spatial" or (
                    lidar_anomaly == "temporal" and steps == anomaly_frame):
                center = actor_observation.shape[-1] // 2
                start = max(0, center - anomaly_beams // 2)
                end = min(actor_observation.shape[-1], start + anomaly_beams)
                actor_observation[..., start:end] = anomaly_value
            if actor_speed_input and not use_fallback:
                speed_now = float(np.hypot(
                    info["obs_dict"]["linear_vels_x"][0],
                    info["obs_dict"]["linear_vels_y"][0],
                ))
                speed_feature = np.full(
                    actor_observation.shape[:-1] + (1,), speed_now,
                    dtype=actor_observation.dtype,
                )
                actor_observation = np.concatenate(
                    (actor_observation, speed_feature), axis=-1
                )
            state = torch.as_tensor(
                (fallback_obs_rms if use_fallback else obs_rms).normalize(actor_observation), dtype=torch.float32,
                device=device,
            )
            with torch.no_grad():
                action = (fallback_actor if use_fallback else actor)(state).loc.cpu().numpy()
        else:
            speed, steer = planner.plan(info["obs_dict"], expert_params)
            if speed_label == "original":
                speed_action = speed / env.max_speed
            else:
                speed_action = (
                    2 * (speed - env.min_speed) / (env.max_speed - env.min_speed) - 1
                )
            action = np.clip(
                [steer / (env.max_steer + EPS), speed_action], -1.0, 1.0
            )
            requested_speeds.append(float(speed))
            applied_speeds.append(
                float(unnormalize_speed(action[1], env.min_speed, env.max_speed))
            )

        if policy == "actor":
            action_row = np.asarray(action).reshape(-1, env.action_dim)[0]
            selected_speed_cap = fallback_speed_cap if use_fallback else actor_speed_cap
            if selected_speed_cap is not None:
                cap_action = 2 * (selected_speed_cap - env.min_speed) / (
                    env.max_speed - env.min_speed
                ) - 1
                action_row[1] = min(action_row[1], cap_action)
            applied_speeds.append(float(unnormalize_speed(
                action_row[1], env.min_speed, env.max_speed
            )))

        obs_dict = info["obs_dict"]
        realized_speeds.append(float(np.hypot(
            obs_dict["linear_vels_x"][0], obs_dict["linear_vels_y"][0]
        )))

        observation, _, terminated, truncated, info = env.step(action)
        steps += 1
        if terminated or truncated:
            break

    completed = bool(np.asarray(info["checkpoint_done"])[0])
    collision = bool(np.asarray(info["obs_dict"]["collisions"])[0])
    if completed:
        outcome = "complete"
    elif collision:
        outcome = "collision"
    elif truncated or steps >= env._env.unwrapped.max_episode_steps:
        outcome = "timeout"
    else:
        outcome = "other"

    result = {
        "map": map_name,
        "seed": seed,
        "outcome": outcome,
        "steps": steps,
        "sim_seconds": float(env._env.unwrapped.current_time),
        "lap_seconds": float(env._env.unwrapped.lap_times[0]) if completed else None,
    }
    if policy == "expert":
        for label, values in (("requested", requested_speeds),
                              ("applied", applied_speeds)):
            if values:
                result[f"{label}_speed_stats"] = {
                    "min": float(np.min(values)),
                    "max": float(np.max(values)),
                    "mean": float(np.mean(values)),
                    "std": float(np.std(values)),
                }
    if realized_speeds:
        result["realized_speed_stats"] = {
            "min": float(np.min(realized_speeds)),
            "max": float(np.max(realized_speeds)),
            "mean": float(np.mean(realized_speeds)),
            "std": float(np.std(realized_speeds)),
        }
    if policy == "actor" and applied_speeds:
        result["commanded_speed_stats"] = {
            "min": float(np.min(applied_speeds)),
            "max": float(np.max(applied_speeds)),
            "mean": float(np.mean(applied_speeds)),
            "std": float(np.std(applied_speeds)),
        }
        result["actor_variant"] = "fallback" if use_fallback else "primary"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", choices=("actor", "expert"), required=True)
    parser.add_argument("--name", default="bc")
    parser.add_argument("--algo_idx", type=int, default=1)
    parser.add_argument("--actor-path", default=None,
                        help="full Actor checkpoint; default is sim2real/actor.pt")
    parser.add_argument("--obs-rms-dir", default=None,
                        help="directory containing the actor's agent_obs_scale.pkl")
    parser.add_argument("--actor-speed-input", action="store_true",
                        help="append current speed in m/s to the actor's LiDAR input")
    parser.add_argument("--lidar-anomaly", choices=("none", "spatial", "temporal"),
                        default="none",
                        help="inject a persistent spatial block or one temporal LiDAR spike")
    parser.add_argument("--anomaly-frame", type=int, default=1000,
                        help="step for a temporal anomaly")
    parser.add_argument("--anomaly-beams", type=int, default=3,
                        help="number of consecutive beams altered around the forward index")
    parser.add_argument("--anomaly-value", type=float, default=0.1,
                        help="replacement range in meters (0.1 simulates a false near return)")
    parser.add_argument("--actor-speed-cap", type=float, default=None,
                        help="optional inference-time speed cap in m/s")
    parser.add_argument("--fallback-map", default=None,
                        help="optional known map assigned to a fallback actor")
    parser.add_argument("--fallback-actor-path", default=None,
                        help="checkpoint path for the map-specific fallback actor")
    parser.add_argument("--fallback-obs-rms-dir", default=None,
                        help="normalization directory for the fallback actor")
    parser.add_argument("--fallback-speed-cap", type=float, default=None,
                        help="optional inference-time speed cap for the fallback actor")
    parser.add_argument("--fallback-env-max-speed", type=float, default=4.0,
                        help="simulator max speed when running the fallback actor")
    parser.add_argument("--tag", default=None, help="suffix for the JSON report filename")
    parser.add_argument("--maps", nargs="+", default=MAPS, choices=MAPS)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--seed-base", type=int, default=124)
    parser.add_argument("--reset-type", default="cl_grid_static")
    parser.add_argument("--max-steps", type=int, default=10000)
    parser.add_argument("--speed-label", choices=("original", "inverse"), default="original")
    parser.add_argument("--expert-line", choices=("raceline", "centerline"),
                        default="raceline")
    parser.add_argument("--vgain", type=float, default=EXPERT_PARAMS["vgain"])
    parser.add_argument("--tlad", type=float, default=EXPERT_PARAMS["tlad"])
    parser.add_argument("--speed-profile", choices=("constant", "curvature"),
                        default="constant")
    parser.add_argument("--max-speed", type=float, default=None,
                        help="override task max_speed; curvature profile defaults to 8 m/s")
    parser.add_argument("--lateral-accel-limit", type=float, default=2.0)
    parser.add_argument("--accel-limit", type=float, default=1.5)
    parser.add_argument("--brake-limit", type=float, default=2.0)
    parser.add_argument("--lookahead-time", type=float, default=0.0,
                        help="add speed * time to the Pure Pursuit lookahead distance")
    parser.add_argument("--max-lookahead", type=float, default=None,
                        help="cap the speed-dependent Pure Pursuit lookahead")
    parser.add_argument("--anticipatory-braking", action="store_true",
                        help="preview the route speed envelope before corners")
    parser.add_argument("--reaction-time", type=float, default=0.0,
                        help="distance horizon used by anticipatory braking")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    if (args.trials < 1 or args.max_steps < 1 or args.vgain <= 0 or
            args.tlad <= 0 or args.lateral_accel_limit <= 0 or
            args.accel_limit <= 0 or args.brake_limit <= 0 or
            args.lookahead_time < 0 or args.reaction_time < 0 or
            (args.max_lookahead is not None and args.max_lookahead <= 0) or
            (args.max_speed is not None and args.max_speed <= 0) or
            args.anomaly_frame < 0 or args.anomaly_beams < 1 or
            args.anomaly_beams > 1080 or args.anomaly_value < 0 or
            (args.actor_speed_cap is not None and args.actor_speed_cap <= 0) or
            (args.fallback_speed_cap is not None and args.fallback_speed_cap <= 0) or
            args.fallback_env_max_speed <= 0 or
            bool(args.fallback_map) != bool(args.fallback_actor_path)):
        parser.error("--trials, --max-steps, --vgain and --tlad must be positive")

    max_speed = args.max_speed
    if max_speed is None and args.speed_profile == "curvature":
        max_speed = 8.0
    task_args = load_args(args.reset_type, args.max_steps, args.seed_base,
                          max_speed=max_speed)
    env = F1Wrapper(task_args, maps=MAPS)
    fallback_env = None
    actor = obs_rms = fallback_actor = fallback_obs_rms = None
    if args.policy == "actor":
        model_dir = Path("results") / args.name / str(args.algo_idx) / "sim2real"
        policy_obs_dim = env.obs_dim + int(args.actor_speed_input)
        obs_rms = RunningMeanStd("agent_obs", policy_obs_dim)
        obs_rms_dir = args.obs_rms_dir or str(model_dir)
        obs_rms.load(obs_rms_dir)
        actor_path = args.actor_path or str(model_dir / "actor.pt")
        actor = torch.load(actor_path, map_location=args.device).eval()
        if args.fallback_actor_path:
            fallback_task_args = load_args(
                args.reset_type, args.max_steps, args.seed_base,
                max_speed=args.fallback_env_max_speed,
            )
            fallback_env = F1Wrapper(fallback_task_args, maps=MAPS)
            fallback_rms_dir = args.fallback_obs_rms_dir or str(model_dir)
            fallback_obs_rms = RunningMeanStd("agent_obs", env.obs_dim)
            fallback_obs_rms.load(fallback_rms_dir)
            fallback_actor = torch.load(
                args.fallback_actor_path, map_location=args.device
            ).eval()

    episodes = []
    expert_params = dict(EXPERT_PARAMS, vgain=args.vgain, tlad=args.tlad)
    expert_params.update({
        "lookahead_time": args.lookahead_time,
        "anticipatory_braking": args.anticipatory_braking,
        "reaction_time": args.reaction_time,
    })
    if args.max_lookahead is not None:
        expert_params["max_lookahead"] = args.max_lookahead
    try:
        for map_name in args.maps:
            for trial in range(args.trials):
                seed = args.seed_base + trial
                result = run_episode(
                    env, args.policy, actor, obs_rms, args.device,
                    map_name, seed, args.speed_label, expert_params,
                    args.expert_line, args.speed_profile,
                    args.lateral_accel_limit, args.accel_limit, args.brake_limit,
                    args.actor_speed_input, args.lidar_anomaly,
                    args.anomaly_frame, args.anomaly_beams, args.anomaly_value,
                    args.actor_speed_cap, fallback_actor, fallback_obs_rms,
                    args.fallback_map, args.fallback_speed_cap, fallback_env,
                )
                episodes.append(result)
            per_map = episodes[-args.trials:]
            completed = sum(item["outcome"] == "complete" for item in per_map)
            print(f"{map_name}: {completed}/{args.trials} complete; "
                  f"outcomes={[item['outcome'] for item in per_map]}", flush=True)
    finally:
        env.close()
        if fallback_env is not None:
            fallback_env.close()

    totals = {outcome: sum(item["outcome"] == outcome for item in episodes)
              for outcome in ("complete", "collision", "timeout", "other")}
    report = {"policy": args.policy, "speed_label": args.speed_label,
              "expert_line": args.expert_line,
              "speed_profile": args.speed_profile,
              "max_speed": env.max_speed,
              "actor_path": actor_path if args.policy == "actor" else None,
              "obs_rms_dir": (obs_rms_dir if args.policy == "actor" else None),
              "actor_speed_input": args.actor_speed_input,
              "lidar_anomaly": {"type": args.lidar_anomaly,
                                "frame": args.anomaly_frame,
                                "beams": args.anomaly_beams,
                                "value": args.anomaly_value},
              "actor_speed_cap": args.actor_speed_cap,
              "fallback_map": args.fallback_map,
              "fallback_actor_path": args.fallback_actor_path,
              "fallback_obs_rms_dir": args.fallback_obs_rms_dir if fallback_actor else None,
              "fallback_speed_cap": args.fallback_speed_cap,
              "fallback_env_max_speed": args.fallback_env_max_speed,
              "reset_type": args.reset_type, "seed_base": args.seed_base,
              "trials": args.trials, "max_steps": args.max_steps,
              "expert_params": expert_params if args.policy == "expert" else None,
              "totals": totals, "episodes": episodes}
    output_dir = Path("results") / args.name / str(args.algo_idx) / "diagnostics"
    output_dir.mkdir(parents=True, exist_ok=True)
    settings = ""
    if args.policy == "expert":
        settings = (f"_{args.expert_line}_vgain{args.vgain:g}_"
                    f"tlad{args.tlad:g}")
        if args.lookahead_time or args.max_lookahead is not None:
            settings += (f"_lt{args.lookahead_time:g}_ml"
                         f"{args.max_lookahead if args.max_lookahead is not None else 'none'}")
        if args.anticipatory_braking:
            settings += f"_preview{args.reaction_time:g}"
        if args.speed_profile == "curvature":
            settings += (f"_curvature_a{args.lateral_accel_limit:g}_"
                         f"acc{args.accel_limit:g}_brake{args.brake_limit:g}")
    if args.tag:
        settings += f"_{args.tag}"
    output_path = output_dir / (
        f"{args.policy}_{args.speed_label}_{args.reset_type}_{args.seed_base}_"
        f"{args.trials}{settings}.json"
    )
    with open(output_path, "w", encoding="utf-8") as destination:
        json.dump(report, destination, indent=2)
    print(f"Totals: {totals}; report: {output_path}", flush=True)


if __name__ == "__main__":
    main()
