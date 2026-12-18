#!/usr/bin/env bash
# External U19-P6 trial on the Team2 car (Team2 tool; the external package stays unchanged in U19_DIR, default ~/car_u19_p6).
set -euo pipefail
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$HERE/../.." && pwd)
ACTION=${1:-help}
case "$ACTION" in
  help|--help)
    printf '%s\n' '외부 U19-P6 시험 / LiDAR 전용 / ROS_DOMAIN_ID=2 / 근접 정지·가감속 제한 없음' \
      'bash final_k9map/external_u19/u19.sh check               # 파일·출력·Jetson 계산시간 (모터 명령 없음)' \
      'bash final_k9map/external_u19/u19.sh start --speed 2.5   # 창1: 차량 + U19 (출발은 창2의 L)' \
      'bash final_k9map/external_u19/u19.sh key                 # 창2: L 출발 / S 정지 / Q 종료' \
      'bash final_k9map/external_u19/u19.sh record              # 창3(선택): 녹화'
    exit 0;;
  check|start|key|record) ;;
  *) echo '사용법: bash final_k9map/external_u19/u19.sh check|start|key|record' >&2; exit 2;;
esac
if [[ ${U19_CLEAN_ENV:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG=C.UTF-8 ROS_DOMAIN_ID=2 ROS_LOCALHOST_ONLY=0 \
    PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
    U19_DIR="${U19_DIR:-$HOME/car_u19_p6}" U19_CLEAN_ENV=1 \
    bash --noprofile --norc "$HERE/u19.sh" "$@"
fi
shift
STATE="$HOME/.u19_trial_state"
POLICY_SHA=d2a13f76f5c70f0a67e081bf9625397b13b77967d591490fd0fc8e318198a2ec
die() { echo "[FAIL] $*" >&2; exit 1; }

package_ok() {
  [[ -f "$U19_DIR/race_node.py" && -f "$U19_DIR/SHA256SUMS" ]] || die "외부 패키지가 없습니다: $U19_DIR (README의 1단계)"
  (cd "$U19_DIR" && sha256sum --quiet -c SHA256SUMS) || die '외부 패키지 파일이 받은 것과 다릅니다 (SHA256SUMS)'
  echo "$POLICY_SHA  $U19_DIR/src/f1tenth/runs/final_1217/ppo_u19/U19/policy.npz" | sha256sum --quiet -c - || die 'U19-P6 가중치가 아닙니다'
}

ros_env() {
  cd "$REPO"
  [[ -f /opt/ros/foxy/setup.bash ]] || die 'Jetson ROS2 Foxy SSH에서 실행하세요.'
  [[ -f install/setup.bash ]] || die '최초 1회: bash k9_trial/run.sh build'
  set +u; source /opt/ros/foxy/setup.bash; source install/setup.bash; set -u
}

procs() {  # running processes whose program or script file name is exactly one of the arguments: "pid name"
  /usr/bin/python3 - "$$" "$@" <<'EOF'
import os, sys
me, names = {sys.argv[1], str(os.getpid())}, set(sys.argv[2:])
for pid in filter(str.isdigit, os.listdir('/proc')):
    try:
        args = open('/proc/%s/cmdline' % pid, 'rb').read().decode(errors='replace').split('\0')
        state = next(l.split()[1] for l in open('/proc/%s/status' % pid) if l.startswith('State:'))
    except (OSError, StopIteration):
        continue
    hit = [os.path.basename(a) for a in args if a and os.path.basename(a) in names]
    if hit and pid not in me and state != 'Z':
        print(pid, hit[0])
EOF
}

conflicts() {
  local found
  found=$(procs agent_node agent_keyboard urg_node_driver vesc_driver_node ackermann_to_vesc_node vesc_to_odom_node \
                ackermann_mux agent_closestop.py race_node.py u19_key.py u19_car.launch.py)
  [[ -z $found ]] && return 0
  echo "$found" | sed 's/^/  실행 중: pid /' >&2; return 1
}

case "$ACTION" in
  check)
    package_ok; echo '[OK] 파일 SHA256'
    cd "$U19_DIR"
    /usr/bin/python3 check_u19.py || die '출력 검사 실패 (numpy/scipy/yaml이 없으면 README의 설치 줄)'
    echo '[..] Jetson 40Hz 계산시간 (기록된 스캔, 약 1분, 모터 명령 없음)'
    rc=0; /usr/bin/python3 bench_40hz.py --paced > "$HOME/.u19_bench.json" || rc=$?
    /usr/bin/python3 - "$HOME/.u19_bench.json" <<'EOF' || die '계산 결과를 읽지 못했습니다'
import json, sys
r = json.load(open(sys.argv[1])); s = r['scheduled_start_to_finish'] or r['on_scan']; o = r['on_scan']
print('[%s] nonfinite %d · 스캔 처리 평균 %.1fms 최대 %.1fms · 25ms 넘김 %d/%d (예정시각 기준 최대 %.1fms) · numpy %s'
      % ('OK' if not r['nonfinite'] and not s['over_25ms'] else '주의', r['nonfinite'], o['mean_ms'], o['max_ms'],
         s['over_25ms'], s['n'], s['max_ms'], r['numpy']))
sys.exit(1 if r['nonfinite'] else 0)
EOF
    [[ $rc == 0 ]] || echo '[주의] 25ms를 넘긴 스캔이 있습니다. 몇 개뿐이면 시험해도 되지만 많으면 알려 주세요.'
    ros_env
    ros2 pkg prefix f1tenth_stack > /dev/null || die 'f1tenth_stack 패키지가 없습니다'
    echo '[OK] 검사 끝. 모터 명령은 보내지 않았습니다.';;
  start)
    SPEED=2.5
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --speed) SPEED=${2:-}; shift 2;;
        *) die "모르는 옵션: $1 (--speed만 있습니다)";;
      esac
    done
    awk -v s="$SPEED" 'BEGIN{exit !(s ~ /^[0-9]+(\.[0-9]+)?$/ && s >= 1.0 && s <= 8.0)}' || die '--speed는 1.0–8.0 (외부 모델의 실제속도 상한)'
    package_ok
    conflicts || die '다른 주행·키보드 프로그램이 켜져 있습니다. 그 창에서 Ctrl+C로 끄고 다시 실행하세요.'
    ros_env
    printf 'SPEED=%s\nSTARTED=%s\n' "$SPEED" "$(date '+%Y%m%d_%H%M%S')" > "$STATE"
    CMD=$(awk -v s="$SPEED" 'BEGIN{printf "%.2f", s*2950/3350}')
    echo "[START] U19-P6 · 실제속도 상한 $SPEED → 명령 상한 $CMD (ERPM $(awk -v c="$CMD" 'BEGIN{printf "%d", c*3350}')) · 차는 창2의 L 전까지 서 있습니다"
    export U19_SPEED="$SPEED"
    exec ros2 launch "$HERE/u19_car.launch.py";;
  key)
    [[ -n $(procs u19_car.launch.py) ]] || die '창1의 u19.sh start가 켜져 있지 않습니다.'
    [[ -z $(procs u19_key.py) ]] || die '키보드 창이 이미 켜져 있습니다.'
    [[ -z $(procs agent_node agent_keyboard agent_closestop.py) ]] || die 'Team2 주행 노드가 켜져 있습니다. final.sh 창을 끄세요.'
    ros_env
    exec /usr/bin/python3 "$HERE/u19_key.py";;
  record)
    [[ -n $(procs u19_car.launch.py) ]] || die '창1의 u19.sh start가 켜져 있지 않습니다.'
    ros_env
    SPEED=$(sed -n 's/^SPEED=//p' "$STATE" 2>/dev/null || true)
    OUT="$HOME/drive_external_u19_limit${SPEED:-x}_$(date '+%Y%m%d_%H%M%S')"
    echo "[REC] $OUT  (Ctrl+C로 끝)"
    exec ros2 bag record -o "$OUT" /scan /odom /sensors/core /drive /u19/drive /ackermann_cmd /race_enable \
      /u19/gate_status /commands/motor/speed /commands/servo/position /rosout;;
esac
