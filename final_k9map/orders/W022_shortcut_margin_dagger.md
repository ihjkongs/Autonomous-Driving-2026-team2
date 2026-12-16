# W022 — 통로 벽 여유를 늘린 지름길·앞차 추종 재학습

| 항목 | 값 |
|---|---|
| 작업 ID | W022 |
| 상태 | 승인(사용자의 두 지시에 근거. 12/16 20:3x: "19s 학습 방법을 이용해서 지름길 사용하는것을 학습시키자. 랩타임 최적화와 앞차 팔로잉이 모두 수행되어야 함." 12/16 반복 점검 지시: "연구실이 중단 기준에 걸려 멈췄으면 원인을 고친 새 지시서를 push해."). W020이 여유 기준에 걸려 고른 모델 없이 끝났고 가지 f는 교사 기준에 걸려 시작하지 못했다. 실차 사용·등록은 이 승인에 들어 있지 않다 |
| 작성 | 노트북 Claude, 2026-12-16 21:5x KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 매 랩 지름길을 지나고 앞차를 따라가면서, 통로에서 벽 여유 5cm 이상을 지키는 모델 |
| 코드 버전 | 커밋 **`41729d8345dd92267e07c63c2c45b242746c44ec`**(`overlay_added` 67). `tools/w022.sh` SHA256 `a9e7cc3d0bd9ddccf139e09a23c1f6ed6e8bb734e1fd5f5f2d3841abf9bc2d09` |
| 지도 | W020과 같은 `FinalIsland_20261216_sc`(좁은 벽)·`_sc_d`(낮)·`_sc_e`(저녁). 새 레이스라인 6개 `w022_A/B/C/D/F/G.npz`(`w022_SHA256SUMS`) |
| 입력(읽기만) | W020 `S_r8`: `~/projects/final_k9map_runs/W020/out/dagger/dSs/`의 `students/S_r8.pt`, `ts/S_r8.ts`(SHA256 `2f862b142992881e4856cf566218dbd825f9f15c67e3565d86c8f50ad56b41ff`). W020의 `data/`는 쓰지 않는다 |
| 학습 조합 / 노드 값 | 학습 8/4/7(`mzK_w021.dagger`가 K9 조합의 감속 4를 노드 값 7로 바꾼다), 상한 8 · 노드 8/4/7 |
| 시드 | DAgger `seed_base` 301910000, 빠른 점검 301801, 단독 301951–52, 2대 301941–42. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 90분(벽시계). 예상 40–55분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 4(`WK=4`, 수집도 4), GPU 학습 1개(수집과 동시에 돌지 않는다), 새 폴더 ≤ 5GB |
| 결과 경로 | `~/projects/final_k9map_runs/W022/out/w022/`, 보고 `final_k9map/lab/reports/W022.md`, 사본 `final_k9map/lab/reports/W022_files/` |

## W020과 달라진 점

- **레이스라인:** 벽에서 11–16cm 떨어지게 계획한 6개(W020은 11cm 하나). 0.17m는 통로가 막혀 계산되지 않았다.
- **통로만 천천히:** s 2–11의 속도 계획에만 다른 Ku(0.15 / 0.19 / 0.24)를 쓰고 나머지는 0.135 / 0.15로 둔다. 계획 감속은 5. 교사 후보는 36개다.
- **실차 바퀴 응답:** 12/16 저녁 녹화(R17s·R19s 상한 8)에서 잰 값이다. 최대 가속 2.75·감속 5.5m/s²(지면), 지연 0.30초. 학습 에피소드의 60%와 평가 조건 `C3r`·`C4r`·`M1r`·`M2r`에 넣는다(`r` = 이 응답, M1·M2 = Ku 0.135).
- **TM 차량 모델을 뺐다**(`tm_share` 0). 실차(Ku 0.12–0.15)와 먼 Ku 0.025 모델이고, W020 교사 T1이 이 모델에서 통로 출구 벽에 부딪혀 잘못된 정답을 냈다. 빠른 점검의 TM 결과는 참고하지 않는다.
- **시작점:** 통로를 이미 지나는 W020 `S_r8`. 1·2회차에 교사를 0.4, 0.2 섞는다.
- `mzK_w021.py`의 학습·평가 함수는 노트북의 외곽 학습(W021)에서 시뮬로 돌고 있다. **지름길 지도에서 새 코드로 시뮬을 돌려 본 적은 없다**(계획 속도 계산과 규칙 코드만 확인). 교사 단계에서 오류가 나면 멈춘다.

## 방법과 규칙(결과 전 고정, `tools/w022.sh`, `mzK_w022.py`)

- **교사:** 36개 × C3·C4·C3r·C4r·M1r·M2r × 벽 3종, 상한 8, 3랩 × 시드 1(648회). 전부 완주하고 최소 여유가 C3·C4·C3r·C4r에서 7cm 이상, M1r·M2r에서 3cm 이상인 것 중 가장 빠른 것. 없으면 앞의 네 조건을 완주한 것 중 여유가 가장 큰 것(`RELAXED`). 그것도 없으면 멈춘다.
- **학습:** 9회차 × 80에피소드.
- **단독 규칙(4회차 이후 모든 학생, 시드 2):** 전부 완주, 최소 여유 C3·C4·C3r·C4r 5cm 이상, M1r·M2r 3cm 이상. 빠른 순으로 3개를 2대 평가로 보낸다. 점수는 C3r·C4r 랩 중앙값의 평균이다.
- **2대 규칙:** `sc2`를 C3r·C4r에서 좁은 벽으로 돈다. 움직이는 앞차 36회 중 미완주 2회 이하면 자격이 있고, 그중 단독 점수가 가장 빠른 것을 고른다. `sg3a`(3초 서 있는 차)는 보고만 한다.
- 고른 모델은 `models/final_sc_R22s_<V회차>.ts`다. 고른 것이 없으면 가장 가까운 학생을 `_not_picked`를 붙여 복사한다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W022_shortcut_margin_dagger.md | cut -c1-60
git merge-base --is-ancestor 41729d8345dd92267e07c63c2c45b242746c44ec HEAD && echo COMMIT_OK
git diff --quiet 41729d8345dd92267e07c63c2c45b242746c44ec HEAD -- final_k9map/tools/w022.sh && echo CODE_SAME
sha256sum final_k9map/tools/w022.sh ~/projects/final_k9map_runs/W020/out/dagger/dSs/ts/S_r8.ts
ls ~/projects/final_k9map_runs/W020/out/dagger/dSs/students/S_r8.pt
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 두 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W022 41729d8345dd92267e07c63c2c45b242746c44ec ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **67**이어야 한다.

### 2. 환경 확인

이후 블록은 이 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W022
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W022_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_sc
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_patch as PP, mzK_w022 as M, mzK_w021 as X, mzK_dagger as A; print(E86.MAP, E86.MZK_ROUTE is not None, PP.WIN[E86.MAP], A.S98.COMBOS['K9'], list(M.W.WALLS.values()), X.LON, M.LINES, M.CHAN, M.REST, M.TEACH_CLR, M.SOLO_CLR, M.MID_CLR)" 2>&1 | tee "$RUN/logs/env_check.txt"
(cd installation/maps/FinalIsland_20261216_sc && sha256sum -c w022_SHA256SUMS) | tee -a "$RUN/logs/env_check.txt"
```

- 첫 출력이 `FinalIsland_20261216_sc True ((36.5, 1000000000.0), (-1000000000.0, 2.0)) (8.0, 4.0, 4.0) ['FinalIsland_20261216_sc', 'FinalIsland_20261216_sc_d', 'FinalIsland_20261216_sc_e'] {'acceleration': 2.75, 'deceleration': 5.5, 'time_constant': 0.3, 'delay': 0.04} ABCDFG (0.15, 0.19, 0.24) (0.135, 0.15) 7.0 5.0 3.0`이고 파일 6개가 모두 `OK`여야 한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w022_start.txt"
nohup bash "$TOOLS/w022.sh" > "$RUN/logs/w022_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w022.pid"
```

- 진행은 `W022_files/w022_progress.txt`에서 본다. **`TEACHER`, `SOLO`, `MODEL`, `W022_END` 줄이 나올 때마다 `W022_files/`를 바로 커밋·push한다.** 경기가 12/17 오전이다.
- `W022_END STOP …`이면 `run_t.txt`의 오류 내용을 보고에 그대로 넣고 바로 push한다.
- DAgger 1회차에서 에피소드 절반 이상이 `error`이거나 학습이 45분을 넘으면 `touch $MZK_W/dV/STOP`으로 다음 회차 전에 멈춘다. 그 뒤 평가는 스크립트가 이어서 한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w022_progress.txt"
cut -c1-400 "$OUTF/tpick.txt"
cat "$OUTF/solo.txt" "$OUTF/pick.txt" "$OUTF/table_s.txt" 2>/dev/null
grep -h "\[r[0-9]*\]" "$OUTF/progress_dV.txt" | cut -c1-400
cat "$OUTF/models/SHA256SUMS" 2>/dev/null
du -sh "$RUN" "$OUTF"
```

## 통과 기준

- 0–2단계 조건과 기대 출력이 같고 `w022_progress.txt`가 `W022_END`로 끝난다(`none`도 정상 종료다).
- `models/`에 TS와 `SHA256SUMS`가 있다.

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족, 디스크 여유 20GB 미만, 시간 상한 초과.
- 이 작업이 만든 프로세스만 PID 파일로 끝낸다.

## 보고

`final_k9map/lab/reports/W022.md`에 AGENTS.md 8절 항목과 함께 적는다: 고른 교사와 상위 교사의 랩·여유, 회차별 수집 결과, 학생별 단독 표(벽 배치 × 차량 모델), 최소 여유 위치, 통로 구간 속도, `sc2` 장면별 완주·접촉·벽, 실패한 위치.
