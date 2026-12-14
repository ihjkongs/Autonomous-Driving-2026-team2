#!/usr/bin/env bash
# Competition shortcuts. Driving policy and vehicle configs remain frozen.
set -euo pipefail
K9_RACE_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
K9_RACE_ACTION=${1:-help}
case "$K9_RACE_ACTION" in
  help|--help)
    printf '%s\n' 'K9 원본 / CPU / 상한8 / 가속4 / 감속7 / ERPM3350 / ROS_DOMAIN_ID=2' \
      'bash k9_trial/race.sh start   # 주행 준비만 (대회용, 자동 녹화 없음)' \
      'bash k9_trial/race.sh start --speed 8 --accel 3 --decel 8 # 속도/가속/감속 지정' \
      'bash k9_trial/race.sh start-d8 # 감속만8로 올린 비교 시험 (기본 start는7 유지)' \
      'bash k9_trial/race.sh key     # 다른 SSH 창: L 출발 / S 정지' \
      'bash k9_trial/race.sh record  # 시험할 때만 별도 SSH 창에서 녹화' \
      'bash k9_trial/race.sh vesc    # USB·장치 경로·권한 확인, 모터 명령 없음' \
      'bash k9_trial/race.sh list    # 기준 K9 기록을 최신순으로 표시'
    exit 0;;
  vesc|list)
    exec /usr/bin/python3 "$K9_RACE_ROOT/k9_trial/tools/race.py" "$@";;
  start|start-d8|key|record) ;;
  *) echo '사용법: bash k9_trial/race.sh start|start-d8|key|record|vesc|list' >&2; exit 2;;
esac
if [[ ${K9_RACE_CLEAN_ENV:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG=C.UTF-8 ROS_DOMAIN_ID=2 ROS_LOCALHOST_ONLY=0 \
    PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 K9_RACE_CLEAN_ENV=1 \
    bash --noprofile --norc "$K9_RACE_ROOT/k9_trial/race.sh" "$@"
fi
cd "$K9_RACE_ROOT"
[[ -f /opt/ros/foxy/setup.bash ]] || { echo 'Jetson ROS2 Foxy SSH에서 실행하세요.' >&2; exit 1; }
[[ -f install/setup.bash ]] || { echo '최초 1회: bash k9_trial/run.sh build' >&2; exit 1; }
set +u
source /opt/ros/foxy/setup.bash
source install/setup.bash
set -u
exec /usr/bin/python3 k9_trial/tools/race.py "$@"
