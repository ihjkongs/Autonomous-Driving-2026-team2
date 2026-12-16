# W023b — R19s 가속·감속 제한 조합과 ERPM 게인의 시뮬 비교

| 항목 | 값 |
|---|---|
| 작업 ID | W023b |
| 상태 | 승인(사용자 12/17 00:0x: "감가속 제한을 더 공격적으로 하면 9~10초대로 줄일 수 있을지 검토해봐. 시뮬레이션상으로 다양한 후보를 만들면 될듯. 847이 기준이니까 857 856 등 등 다양한 조합으로 검토해줘.", 00:1x: "시뮬레이션 보정을 방금 R21 데이터로 한번 더 하고 수행해줘. … 3350이라는 게인을 4000이나 4400 이런식으로 올렸을때 속도가 더 나아질지도 검토해줘.") |
| 작성 | 노트북 Claude, 2026-12-17 00:21 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차에 다시 맞춘 시뮬에서 R19s의 노드 가속·감속 제한과 속도→ERPM 게인을 바꿨을 때 랩, 완주, 벽 여유가 어떻게 달라지는지 잰다. 학습은 하지 않는다 |
| 코드 버전 | 커밋 **`d09a5d08e22738aa7b2e8e716ac231c87c24d42c`**(`overlay_added` 74). `tools/w023b.sh` SHA256 `42da8309293ff387428752c6983d582d9a9e1d2c5fc7d383d3199b438019b7c1`, `tools/w023b_cond.json` SHA256 `3dd5c8b810ce7b532c951b6306a2585a5fe4251bb76034ef3b4887493c0cd589` |
| 입력(읽기만) | 저장소 `deploy/models/final_out_R19s_S_r4.ts`(SHA256 `dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455`), 지도 `FinalIsland_20261216_out_x`(12/16 23:31 밤 벽)·`_e`(19:58 저녁 벽) |
| 조합 | 제한: 가속 4·5·6·8 × 감속 6·7·8·10과 3/8(게인 3350). 게인: 3560·3800·4000·4400 × 4/7·5/7·6/8. 모터 전류 제한을 올린 경우: 4/7·5/7·6/8·8/8. 상한은 모두 8 |
| 시드 | 301991, 301992 |
| 시간 상한 | 30분. 예상 7–9분(396회) |
| 자원 상한 | 시뮬 워커 4(`WK=4`), GPU 학습 없음, 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W023b/out/w023b/`, 보고 `final_k9map/lab/reports/W023b.md`, 사본 `final_k9map/lab/reports/W023b_files/` |

`W023`을 대체한다.

## 배경

- **바퀴 응답(실차 녹화):** 명령의 0.94배, 시간 상수 0.28초, 모터 전류 30A에서 가속 3.3m/s²가 끝이다.
- **차량 조건:** 조향 3종(R21 밤 주행에 맞춘 `N`, R17s·R19s 저녁 주행에 맞춘 `E`, 기존 `C3`), 지면/바퀴 비율 1.02, 조향 지연 1프레임. 이 조건에서 R21(상한 6, 8)·R19s·R17s·R17f의 실차 다섯 주행이 모두 완주하고 랩 오차는 평균 0초, 주행별 0.2–0.45초다(`review/w021/cal/joint1.txt`).
- **맞지 않는 것:** 첫 직선 끝 굽이의 벽 여유. 시뮬 약 20cm, 실차 R21 상한 8은 0–11cm다. 그래서 굽이 여유는 안전 판단에 쓰지 않고, 굽이 진입 속도(s 6)가 4/7보다 빨라지는지를 함께 본다.

## 규칙(결과 전 고정)

- 안전 표시(`SAFE`): 12회 모두 완주하고, 최소 여유(전체, 굽이)가 같은 모터 조건의 8/4/7·게인 3350보다 1cm 넘게 줄지 않은 조합.
- 이 작업은 실차 설정을 정하지 않는다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W023b_accel_decel_gain.md | cut -c1-60
git merge-base --is-ancestor d09a5d08e22738aa7b2e8e716ac231c87c24d42c HEAD && echo COMMIT_OK
git diff --quiet d09a5d08e22738aa7b2e8e716ac231c87c24d42c HEAD -- final_k9map/tools/w023b.sh && echo CODE_SAME
sha256sum final_k9map/tools/w023b.sh final_k9map/tools/w023b_cond.json final_k9map/deploy/models/final_out_R19s_S_r4.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 세 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W023b d09a5d08e22738aa7b2e8e716ac231c87c24d42c ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **74**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W023b
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W023b_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_w023b as M, os; print(E86.MAP, os.path.isfile('installation/maps/FinalIsland_20261216_out_x/FinalIsland_20261216_out_x_map.png'), len(M.COMBOS), M.GAINS, M.ACT)" 2>&1 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w023b.sh" > "$RUN/logs/w023b_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w023b.pid"
```

- 환경 확인 줄이 `FinalIsland_20261216_out True 17 (3560, 3800, 4000, 4400) {'car': 3.3, 'amp': 6.5}`여야 한다.
- 진행은 `W023b_files/w023b_progress.txt`에서 본다. `FIRST`(9회 시험)와 `GRID` 줄 뒤 `W023b_END`로 끝난다.
- **`W023b_END`가 나오면 `W023b_files/`를 바로 커밋·push한다. 경기가 12/17 오전이다.** 보고서 글은 그 뒤에 쓴다.
- `W023b_END STOP …`이면 `run_t.txt`의 오류 내용을 보고에 그대로 넣고 바로 push한다.

## 통과 기준

- `w023b_progress.txt`가 `W023b_END`로 끝나고 `table.txt`에 표 3개(제한 17줄, 게인 15줄, 전류 제한을 올린 모터 4줄)가 있다.

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족, 디스크 여유 20GB 미만, 시간 상한 초과.
- 이 작업이 만든 프로세스만 PID 파일로 끝낸다.

## 보고

`final_k9map/lab/reports/W023b.md`에 AGENTS.md 8절 항목과 함께 `table.txt` 전체, 오류 수, 완주하지 못한 조합의 위치를 적는다. 해석은 노트북이 한다.
