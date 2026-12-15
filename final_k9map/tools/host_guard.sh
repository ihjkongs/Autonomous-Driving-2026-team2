#!/usr/bin/env bash
# 학습·주행 시뮬레이션 명령 바로 앞에 실행한다. 연구실 WSL이 아니면 중단한다.
# 조건은 연구 브랜치 final_training/recovery/location.py와 같다(호스트 이름 + WSL 커널).
set -euo pipefail
host=$(hostname)
kernel=$(uname -r)
if [[ ${host,,} != desktop-g6ldqdh || ${kernel,,} != *microsoft* ]]; then
  echo "[STOP] 학습·시뮬레이션은 연구실 WSL DESKTOP-G6LDQDH에서만 실행한다 (현재 $host / $kernel)" >&2
  exit 1
fi
echo "[OK] 연구실 WSL: $host / $kernel"
