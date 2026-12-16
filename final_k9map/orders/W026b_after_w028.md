# W026b — W026을 W027·W028 뒤로 미루기(순서만 바꾼다)

| 항목 | 값 |
|---|---|
| 작업 ID | W026b |
| 상태 | 폐기(쓰지 않는다. 사용자 12/17 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 사용자가 08:00까지 자리를 비우고, 지금 순서로도 W026·W027·W028이 모두 그 전에 끝날 것으로 보여 순서를 바꿀 이유가 없어졌다. **연구실은 이 지시서를 실행하지 않는다. 대기 중인 W026을 멈추지 않는다.** 순서는 W024L → W025 → W026 → W027 → W028 그대로다) |
| 작성 | 노트북 Claude, 2026-12-17 04:12 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 경기(12/17 오전)에 쓸 수 있는 결과인 W027(다른 차와 깨끗한 빠른 모델)과 W028(S3 위 잔차 SAC)을 먼저 돌린다. W026(8m/s 제한을 푼 시뮬)은 노드 상한을 8보다 올려야 실차에 쓸 수 있으므로 맨 뒤로 보낸다. 내용은 W026과 같고 순서만 바뀐다 |
| 코드 버전 | W026과 같다. 커밋 **`84570e7506f58d184c616f106d05389d7482203c`**(`overlay_added` 77). `tools/w026.sh` SHA256 `3743dbbd073e122c10977ba1d8af1dfedd77a8833fee2117f4f5ad92cf5d19b7`, `overlay/files/src/f1tenth/mzK_w026.py` SHA256 `bec4231b4aa2e4289bd9fad66b0c0afa2024e17776dcd889ee7d52daaa1c0bde`, `mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982` |
| 입력, 조합, 시드, 규칙 | `orders/W026_vmax_unlocked.md`와 같다(그 지시서의 "규칙", "결과를 읽을 때의 전제", "통과 기준", "보고"를 그대로 쓴다. 보고 파일 이름만 `W026b`) |
| 시간 상한 | 시작 뒤 110분(스크립트 자체 예산 90분). 예상 35–50분. `W028_END`를 기다리는 시간은 따로다 |
| 자원 상한 | 시뮬 워커 4(`WK=4`). 학습 프로세스 1개(DAgger, GPU ≤ 2.4GB). 새 폴더 ≤ 8GB |
| 결과 경로 | `~/projects/final_k9map_runs/W026b/out/w026/`, 보고 `final_k9map/lab/reports/W026b.md`, 사본 `final_k9map/lab/reports/W026b_files/`(진행 파일 이름은 스크립트가 정한 대로 `w026_progress.txt`, 끝 줄은 `W026_END`) |

## 배경

- 연구실 `STATE.md`(03:58): W026 스크립트가 03:39:15에 떠서 W027(03:58 대기 시작)보다 앞에 있다. 지금 순서는 W024L → W025 → W026 → W027 → W028이다.
- W027 스크립트는 `W026_files/w026_progress.txt`가 있고 `W026_END`가 없으면 W026이 끝날 때까지 기다린다. W028 스크립트는 W024L·W025·W026·W027의 `END` 줄을 모두 기다린다.
- 그래서 W026을 그냥 멈추기만 하면 W027과 W028이 끝없이 기다린다. 아래 1단계의 `W026_END STOP …` 줄을 진행 파일에 적어야 둘이 풀린다.

## 이 지시서가 유효한 조건

- **`W026_files/w026_progress.txt`에 `W026 start` 줄이 아직 없을 때만** 실행한다(W026이 대기 중).
- 이미 `W026 start`가 찍혔으면 아무것도 하지 않고, 이 지시서는 쓰지 않는다고 `STATE.md`에 적는다. 돌고 있는 W026은 멈추지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W026b_after_w028.md | cut -c1-60
grep -c "W026 start" final_k9map/lab/reports/W026_files/w026_progress.txt
git merge-base --is-ancestor 84570e7506f58d184c616f106d05389d7482203c HEAD && echo COMMIT_OK
git diff --quiet 84570e7506f58d184c616f106d05389d7482203c HEAD -- final_k9map/tools/w026.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
bash final_k9map/tools/host_guard.sh
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고, `W026 start` 개수가 **0**이고, `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나와야 한다. 하나라도 아니면 멈추고 보고한다.

### 1. 대기 중인 W026을 끝내고 W027·W028의 대기를 푼다

```bash
LR=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports
grep -q "W026 start" "$LR/W026_files/w026_progress.txt" && echo ALREADY_STARTED
kill "$(cat ~/projects/final_k9map_runs/W026/logs/w026.pid)"
sleep 25
grep -q "W026 start" "$LR/W026_files/w026_progress.txt" && echo STARTED_MEANWHILE
echo "$(date '+%F %T') W026_END STOP stopped while waiting, runs again as W026b after W028 (order W026b)" >> "$LR/W026_files/w026_progress.txt"
tail -2 "$LR/W026_files/w026_progress.txt"
```

- `ALREADY_STARTED`가 나오면 그 아래 줄을 실행하지 않는다.
- `STARTED_MEANWHILE`가 나오면(멈추는 사이에 시작했다면) `W026_END` 줄을 적지 않고 보고한다.
- `kill`은 W026 지시서가 적어 둔 PID 파일의 프로세스 하나만 끝낸다(`STATE.md`의 대기 PID 724725와 같은지 먼저 본다). 다른 프로세스는 건드리지 않는다.

### 2. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W026b 84570e7506f58d184c616f106d05389d7482203c ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **77**이어야 한다.

### 3. 환경 확인과 실행(`W028_END` 뒤에 스스로 시작한다)

```bash
export RUN=~/projects/final_k9map_runs/W026b
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export LR=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports
export OUTF=$LR/W026b_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W26_VMAX=12 W24_CAP=10 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
W26_VMAX=8 W24_CAP=10 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -1 | tee -a "$RUN/logs/env_check.txt"
nohup bash -c 'while ! grep -q "W028_END" "$LR/W028_files/w028_progress.txt" 2> /dev/null; do sleep 20; done; sleep 30; exec bash "$TOOLS/w026.sh"' > "$RUN/logs/w026b_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w026b.pid"
```

- 환경 확인 세 줄은 W026 지시서의 기대 출력과 같아야 한다.
- 마지막 명령은 `W028_END`가 나올 때까지 기다렸다가 W026 스크립트를 시작한다(기다리는 동안 CPU를 쓰지 않는다).
- W028을 시작하지 못했으면(선행 조건 불일치 등) 이 대기는 끝나지 않는다. 그때는 PID 파일로 이 대기를 끝내고, 다른 학습·시뮬이 없을 때 `nohup bash "$TOOLS/w026.sh" > "$RUN/logs/w026b_stdout.txt" 2>&1 &`로 바로 시작한다.
- 진행은 `W026b_files/w026_progress.txt`에서 본다. 줄 순서와 중간 push는 W026 지시서와 같다.

## 통과 기준, 중단 기준, 보고

- `orders/W026_vmax_unlocked.md`와 같다. 보고는 `final_k9map/lab/reports/W026b.md`에 쓰고, 1단계에서 W026을 멈춘 시각과 `tail` 출력을 함께 적는다.
- 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다. 이 작업이 만든 프로세스만 끝낸다(`logs/w026b.pid`).
