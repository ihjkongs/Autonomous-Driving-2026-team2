"""Plot recorded expert reference and realized paths over the simulator map."""

import argparse
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
import numpy as np

from leaderboard import MAPS
from installation.f1tenth_gym.envs.track.track import Track


SPEED_EDGES = np.arange(0.0, 8.5, 0.5)
SPEED_CMAP = plt.get_cmap("turbo", len(SPEED_EDGES) - 1)
SPEED_NORM = mcolors.BoundaryNorm(SPEED_EDGES, SPEED_CMAP.N, clip=True)


def add_speed_line(ax, xy, speeds, *, linewidth, linestyle="solid", alpha=1.0,
                   zorder=3):
    xy = np.asarray(xy, dtype=np.float32)
    speeds = np.asarray(speeds, dtype=np.float32)
    if len(xy) < 2 or len(speeds) != len(xy):
        return None
    segments = np.stack((xy[:-1], xy[1:]), axis=1)
    segment_speed = 0.5 * (speeds[:-1] + speeds[1:])
    collection = LineCollection(
        segments, cmap=SPEED_CMAP, norm=SPEED_NORM,
        linewidths=linewidth, linestyles=linestyle, alpha=alpha,
        zorder=zorder,
    )
    collection.set_array(segment_speed)
    ax.add_collection(collection)
    return collection


def draw_map(ax, track):
    image = track.occupancy_map
    ox, oy, yaw = track.spec.origin
    resolution = track.spec.resolution
    height, width = image.shape
    extent = (ox, ox + width * resolution, oy, oy + height * resolution)
    ax.imshow(image, cmap="gray", origin="lower", extent=extent,
              interpolation="nearest", vmin=0, vmax=255, zorder=0)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(track.name)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    if abs(yaw) > 1e-6:
        ax.text(0.02, 0.02, f"map origin yaw={yaw:.3f} rad",
                transform=ax.transAxes, fontsize=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset_dir", type=Path,
                        help="directory containing *_expert_trajectories.npz")
    parser.add_argument("--map", dest="map_name", choices=MAPS, default="Spa")
    parser.add_argument("--all-maps", action="store_true",
                        help="also create a 23-map overview")
    parser.add_argument("--date-prefix", default=date.today().strftime("%Y%m%d"),
                        help="YYYYMMDD prefix for output figures")
    args = parser.parse_args()
    if len(args.date_prefix) != 8 or not args.date_prefix.isdigit():
        parser.error("--date-prefix must use YYYYMMDD")

    source_path = next(args.dataset_dir.glob("*_expert_trajectories.npz"), None)
    if source_path is None:
        parser.error(f"no *_expert_trajectories.npz found in {args.dataset_dir}")
    with np.load(source_path) as data:
        content = {key: data[key] for key in data.files}
    map_names = [str(name) for name in content["map_names"]]

    def draw_one(ax, map_name, detailed=False):
        track = Track.from_track_name(map_name)
        draw_map(ax, track)
        indices = [i for i, name in enumerate(map_names) if name == map_name]
        for reference_index in indices:
            start = int(content["reference_offsets"][reference_index])
            end = int(content["reference_offsets"][reference_index + 1])
            route_xy = content["reference_xy"][start:end]
            route_speed = content["reference_speed"][start:end]
            if len(route_xy) > 1:
                closed_xy = np.vstack((route_xy, route_xy[0]))
                closed_speed = np.r_[route_speed, route_speed[0]]
                add_speed_line(ax, closed_xy, closed_speed,
                               linewidth=2.4 if detailed else 1.5,
                               linestyle="dashed", alpha=0.95, zorder=2)

        traj_map_indices = content["trajectory_map_indices"]
        for trajectory_index in np.flatnonzero(traj_map_indices == MAPS.index(map_name)):
            start = int(content["trajectory_offsets"][trajectory_index])
            end = int(content["trajectory_offsets"][trajectory_index + 1])
            path_xy = content["trajectory_xy"][start:end]
            path_speed = content["actual_speed"][start:end]
            add_speed_line(ax, path_xy, path_speed,
                           linewidth=1.7 if detailed else 1.0,
                           alpha=0.92, zorder=4)
            if len(path_xy):
                ax.scatter(*path_xy[0], marker="o", s=24 if detailed else 10,
                           color="#111111", edgecolors="white", linewidths=0.4,
                           zorder=5)
                ax.scatter(*path_xy[-1], marker="x", s=30 if detailed else 12,
                           color="#111111", linewidths=0.8, zorder=5)
        if not detailed:
            ax.set_title(map_name, fontsize=9, pad=2)
            ax.set_xlabel("")
            ax.set_ylabel("")
            ax.set_xticks([])
            ax.set_yticks([])

    colorbar_source = plt.cm.ScalarMappable(norm=SPEED_NORM, cmap=SPEED_CMAP)
    colorbar_source.set_array([])
    if args.all_maps:
        fig, axes = plt.subplots(5, 5, figsize=(18, 13), constrained_layout=True)
        for ax, map_name in zip(axes.ravel(), map_names):
            draw_one(ax, map_name)
        for ax in axes.ravel()[len(map_names):]:
            ax.axis("off")
        fig.suptitle("Expert route and realized path — speed by color",
                     fontsize=16, weight="bold")
        fig.colorbar(colorbar_source, ax=axes.ravel().tolist(),
                     ticks=np.arange(0, 8.1, 1.0), label="speed (m/s)",
                     shrink=0.82)
        overview_path = args.dataset_dir / (
            f"{args.date_prefix}_expert_speed_routes_all_maps.png"
        )
        fig.savefig(overview_path, dpi=180, bbox_inches="tight",
                    facecolor="white")
        plt.close(fig)
        print(overview_path.resolve())

    fig, ax = plt.subplots(figsize=(11, 9), constrained_layout=True)
    draw_one(ax, args.map_name, detailed=True)
    ax.legend(handles=[
        Line2D([0], [0], color="#222222", lw=2.2, linestyle="--",
               label="expert reference (centerline)"),
        Line2D([0], [0], color="#222222", lw=2.0,
               label="actual vehicle path"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#111111",
               markeredgecolor="white", label="episode start", markersize=7),
        Line2D([0], [0], marker="x", color="#111111", linestyle="none",
               label="recorded episode end", markersize=7),
    ], loc="upper right", framealpha=0.94)
    fig.colorbar(colorbar_source, ax=ax, boundaries=SPEED_EDGES,
                 ticks=np.arange(0, 8.01, 0.5), label="speed (m/s)",
                 spacing="proportional")
    ax.set_title(f"{args.map_name}: expert reference and realized path")
    detail_path = args.dataset_dir / (
        f"{args.date_prefix}_expert_speed_routes_{args.map_name}.png"
    )
    fig.savefig(detail_path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(detail_path.resolve())


if __name__ == "__main__":
    main()
