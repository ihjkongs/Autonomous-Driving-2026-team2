#!/usr/bin/env bash
# Final-map race shortcuts (final_k9map L-D). Copy of k9_trial/race.sh with the final model and the close-range stop.
set -euo pipefail
FINAL_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
FINAL_ACTION=${1:-help}
case "$FINAL_ACTION" in
  help|--help)
    printf '%s\n' '본선 외곽 모델 / CPU / 기본 상한8 / 가속4 / 감속7 / ERPM3350 / ROS_DOMAIN_ID=2 / 근접 정지 켬' \
      'bash final_k9map/deploy/final.sh check                          # 파일·모델·정지 자체시험·계산시간 (모터 명령 없음)' \
      'bash final_k9map/deploy/final.sh start --speed 3                # 주행 준비 (기본 모델, 근접 정지 켬)' \
      'bash final_k9map/deploy/final.sh start --model A2 --speed 8 --accel 4 --decel 7' \
      'bash final_k9map/deploy/final.sh start --no-closestop           # 근접 정지 끄고 (비교용)' \
      'bash final_k9map/deploy/final.sh key     # 다른 SSH 창: L 출발 / S 정지' \
      'bash final_k9map/deploy/final.sh record  # 시험할 때만 별도 SSH 창에서 녹화' \
      'bash final_k9map/deploy/final.sh vesc    # USB·장치 경로·권한 확인, 모터 명령 없음' \
      'bash final_k9map/deploy/final.sh list    # 본선 기록을 최신순으로 표시'
    exit 0;;
  vesc|list)
    exec /usr/bin/python3 "$FINAL_ROOT/final_k9map/deploy/tools/race_final.py" "$@";;
  start|check|key|record) ;;
  *) echo '사용법: bash final_k9map/deploy/final.sh check|start|key|record|vesc|list' >&2; exit 2;;
esac
if [[ ${FINAL_RACE_CLEAN_ENV:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG=C.UTF-8 ROS_DOMAIN_ID=2 ROS_LOCALHOST_ONLY=0 \
    PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 FINAL_RACE_CLEAN_ENV=1 \
    bash --noprofile --norc "$FINAL_ROOT/final_k9map/deploy/final.sh" "$@"
fi
cd "$FINAL_ROOT"
[[ -f /opt/ros/foxy/setup.bash ]] || { echo 'Jetson ROS2 Foxy SSH에서 실행하세요.' >&2; exit 1; }
[[ -f install/setup.bash ]] || { echo '최초 1회: bash k9_trial/run.sh build' >&2; exit 1; }
set +u
source /opt/ros/foxy/setup.bash
source install/setup.bash
set -u
exec /usr/bin/python3 final_k9map/deploy/tools/race_final.py "$@"
