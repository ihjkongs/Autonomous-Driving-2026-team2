# W023 — R19s 가속·감속 제한 조합의 시뮬 비교

| 항목 | 값 |
|---|---|
| 작업 ID | W023 |
| 상태 | 폐기(`W023b`로 대체. 12/17 00:18 노트북: 시작 기록이 없어 멈춘다. 사용자 00:1x 지시로 시뮬을 R21 실차에 다시 맞춘 뒤 `W023b`로 낸다. 이미 시작했으면 끝까지 돌리고 보고한다). 원래 승인(사용자 12/17 00:0x: "R19S 8을 기준으로 하면, 감가속 제한을 더 공격적으로 하면 9~10초대로 줄일 수 있을지 검토해봐. 시뮬레이션상으로 다양한 후보를 만들면 될듯. 847이 기준이니까 857 856 등 등 다양한 조합으로 검토해줘.") |
| 작성 | 노트북 Claude, 2026-12-17 00:09 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 속도 상한 8을 두고 노드의 가속·감속 제한만 바꿨을 때 R19s의 랩, 완주, 벽 여유가 어떻게 달라지는지 잰다. 학습은 하지 않는다 |
| 코드 버전 | 커밋 **`266093e604bf38c2ade82c846d55fd21d51a2d9b`**(`overlay_added` 68). `tools/w023.sh` SHA256 `47394969d7b3a6a270fab722f734f95300eafac2c636559b9c9396c220f08cfa` |
| 입력(읽기만) | 저장소 `deploy/models/final_out_R19s_S_r4.ts`(SHA256 `dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455`), 지도 `FinalIsland_20261216_out`·`_n`·`_e`(overlay) |
| 조합 | 가속 4·5·6·8 × 감속 6·7·8·10, 그리고 3/8. 상한 8. 기준은 4/7 |
| 시드 | 301991, 301992 |
| 시간 상한 | 30분. 예상 10–12분(612회, W022 단독 평가 속도 기준) |
| 자원 상한 | 시뮬 워커 4(`WK=4`), GPU 학습 없음, 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W023/out/w023/`, 보고 `final_k9map/lab/reports/W023.md`, 사본 `final_k9map/lab/reports/W023_files/` |

## 배경

- 실차 녹화 11개에서 모터 전류가 명령과 바퀴의 차이와 상관없이 약 30A에서 멈춘다. 그때 바퀴 가속은 약 3.3m/s²다. 바퀴는 명령의 0.94배에 시간 상수 0.26초로 따라간다(`review/field_20261216/scripts/wheel_response.py`).
- 그래서 차량 조건을 둘로 나눈다. `car`는 지금 실차(가속 천장 3.3), `amp`는 모터 전류 제한을 올렸다고 가정한 경우(천장 6.5)다.
- 차량 모델 3종(저녁 실차에 맞춘 k 1.18·Ku 0.135, 지면/바퀴 비율 1.00과 1.05, 헤어핀 출구에 맞춘 k 1.26·Ku 0.13) × 벽 배치 3종.
- **이 시뮬은 첫 직선 끝 굽이의 여유를 실차보다 크게 본다**(12/16 R21: 시뮬 20cm, 실차 상한 8에서 접촉). 절대값이 아니라 4/7과의 차이를 본다. 굽이 진입 속도(s 6)를 함께 적는다.

## 규칙(결과 전 고정)

- 안전 표시(`SAFE`): 18회 모두 완주하고, 최소 여유(전체, 굽이 s 8.5–12)가 같은 차량 조건의 4/7보다 1cm 넘게 줄지 않은 조합.
- 이 작업은 실차 설정을 정하지 않는다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W023_accel_decel_grid.md | cut -c1-60
git merge-base --is-ancestor 266093e604bf38c2ade82c846d55fd21d51a2d9b HEAD && echo COMMIT_OK
git diff --quiet 266093e604bf38c2ade82c846d55fd21d51a2d9b HEAD -- final_k9map/tools/w023.sh && echo CODE_SAME
sha256sum final_k9map/tools/w023.sh final_k9map/deploy/models/final_out_R19s_S_r4.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 두 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W023 266093e604bf38c2ade82c846d55fd21d51a2d9b ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **68**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W023
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W023_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_w021 as X, mzK_w023 as M; print(E86.MAP, list(X.WALLS.values()), len(M.COMBOS), M.ACT, M.GAIN)" 2>&1 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w023.sh" > "$RUN/logs/w023_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w023.pid"
```

- 환경 확인 줄에 `FinalIsland_20261216_out`과 지도 3개, 조합 수 `17`, 천장 3.3과 6.5, `0.94`가 나와야 한다.
- 진행은 `W023_files/w023_progress.txt`에서 본다. `FIRST`(6회 시험)와 `GRID` 줄 뒤 `W023_END`로 끝난다.
- **`W023_END`가 나오면 `W023_files/`를 바로 커밋·push한다. 경기가 12/17 오전이다.** 보고서 글은 그 뒤에 쓴다.
- `W023_END STOP …`이면 `run_t.txt`의 오류 내용을 보고에 그대로 넣고 바로 push한다.

## 통과 기준

- `w023_progress.txt`가 `W023_END`로 끝나고 `table.txt`에 차량 조건 2개 × 조합 17줄이 있다.

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족, 디스크 여유 20GB 미만, 시간 상한 초과.
- 이 작업이 만든 프로세스만 PID 파일로 끝낸다.

## 보고

`final_k9map/lab/reports/W023.md`에 AGENTS.md 8절 항목과 함께 `table.txt` 전체, 오류 수, 완주하지 못한 조합의 위치를 적는다. 해석은 노트북이 한다.
