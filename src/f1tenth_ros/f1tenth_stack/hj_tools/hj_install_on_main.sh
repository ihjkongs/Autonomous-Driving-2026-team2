#!/usr/bin/env bash
# Put the hj files (node, guard, launch, config, models, tools) into the car's working tree WITHOUT touching
# the current branch: files come from origin/hj/deploy-files, are left untracked, and are hidden from
# `git status` through the local-only .git/info/exclude. No tracked file of main is modified; vesc.yaml,
# agent.yaml and bringup_launch.py are not touched. Run after `git fetch origin hj/deploy-files`.
set -e
REPO=${HJ_REPO:-$HOME/Autonomous-Driving-2026-team2}; B=${HJ_REF:-origin/hj/deploy-files}; S=src/f1tenth_ros/f1tenth_stack
cd "$REPO"
echo "== before: branch $(git branch --show-current), $(git rev-parse --short HEAD)"; git status -sb | head -15
for p in "f1tenth_stack/hj_*" "config/hj_*" "launch/hj_*" models hj_tools; do
  git checkout "$B" -- "$S/$p"
  git reset -q -- "$S/$p"            # unstage: nothing of this goes into a commit by accident
done
EX=$(git rev-parse --git-path info/exclude); mkdir -p "$(dirname "$EX")"; touch "$EX"
for line in "$S/f1tenth_stack/hj_*" "$S/config/hj_*" "$S/launch/hj_*" "$S/models/" "$S/hj_tools/"; do
  grep -qxF "$line" "$EX" || echo "$line" >> "$EX"
done
chmod +x $S/hj_tools/*.sh
(cd $S/models && sha256sum -c SHA256SUMS)
if [ -z "$HJ_SKIP_BUILD" ]; then
  set +e; source /opt/ros/foxy/setup.bash; set -e
  colcon build --symlink-install --packages-select f1tenth_stack || colcon build --packages-select f1tenth_stack
fi
echo "== after (tracked changes below should be the same as before):"; git status -sb | head -15
echo "installed. To remove later: delete the hj_* files, models/ and hj_tools/ under $S and the lines in $EX"
