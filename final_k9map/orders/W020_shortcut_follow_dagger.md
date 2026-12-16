# W020 — R19s 학습 방법으로 지름길을 달리고 앞차를 따라가는 모델

| 항목 | 값 |
|---|---|
| 작업 ID | W020 |
| 상태 | 승인(사용자, 2026-12-16 20:3x KST: "지금 19s가 기본 모델이 될 것으로 예상되는데, 내가볼땐 단독 실측 랩타임이 9초 ~ 10초 는 되어야할 것 같음. 19s 학습 방법을 이용해서 지름길 사용하는것을 학습시키자. 랩타임 최적화와 앞차 팔로잉이 모두 수행되어야 함."). 세부 설계는 노트북이 정했다. 실차 사용·등록은 이 승인에 들어 있지 않다 |
| 작성 | 노트북 Claude, 2026-12-16 21:0x KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 매 랩 지름길로 달리면서 앞차를 따라가고, R19s보다 빠른 모델을 만든다. 근거: `review/field_20261216/SHORTCUT.md` |
| 코드 버전 | 오버레이·실행 스크립트 커밋 **`e8fe259a6d4b505ad84239e5476c2f969e1f6bbe`**(`overlay_added` 48). `tools/w020.sh` SHA256 `934daf9a5433516aa153add6b794789e21d0fe79c31401e66de2cdd2a26e0522` |
| 지도 | `FinalIsland_20261216_sc`(좁은 벽, 설계·빠른 점검용) `_map.png` SHA256 `ea0138d185d2ddf1889a3730b755ea0f602d7fabf76b4588b74910855b76b83b`. 벽만 다른 `_sc_d`(낮, 20261216_out과 같은 파일) `25d7091a…592ac2034`, `_sc_e`(저녁 19:58) `5485b778…77c45e` |
| 입력(읽기만) | R19s: `~/projects/final_k9map_runs/W019/out/dagger/dTs/`의 `students/S_r4.pt`, `ts/S_r4.ts`(SHA256 `dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455`). 이전 작업의 `data/`는 쓰지 않는다(분기점의 정답이 반대다) |
| 학습 조합 / 노드 값 | 학습 K9(8/4/4), 상한 8 · 노드 8/4/7. 차량 무작위화 Ku [0.08, 0.15](W019와 같음) |
| 시드 | DAgger `seed_base` 301870000(s)·301880000(f), 빠른 점검 301801–02, 단독 301951–52, 2대 301941–42. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 110분(벽시계). 예상 50–80분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 `WK=4`, DAgger 수집 3 + GPU 학습 1, 새 폴더 합계 ≤ 5GB |
| 결과 경로 | `~/projects/final_k9map_runs/W020/out/w020/`, 보고 `final_k9map/lab/reports/W020.md`, 사본 `final_k9map/lab/reports/W020_files/`(고른 모델은 `models/`) |

## W019와 달라진 점

- **경로:** 중심선과 레이스라인이 지름길이다. 레이스라인은 노트북에서 계산해 지도 폴더에 넣었다(`FinalIsland_20261216_sc_line.npz`, 이론 랩 9.95초).
- **벽 배치 3종:** 호스가 하루 사이 10–25cm 움직였다. 학습 에피소드마다 좁은 벽 0.4, 낮 0.3, 저녁 0.3의 비율로 벽을 고르고, 단독 평가는 세 가지 모두에서 한다(`CFG maps`, `pol map`).
- **속도 계획:** 교사 후보 6개. 계획 가속 3 또는 4, 감속 3.2 또는 4, 계획 Ku 0.15(가지 s) 또는 0.12(가지 f).
- **앞차:** W019의 조건(`p_opp` 0.7, `lat_run` 0.35, `lat_max` 1.2)에 **외곽 경로로 도는 앞차**를 35% 섞는다(`p_out`). 통로를 나오면서 합류 지점에서 만난다. 이 앞차는 바로 앞에 우리 차가 있으면 속도를 맞춘다(`polite`).
- **분기 학습:** R19s는 분기점에서 직진하므로 처음 세 회차는 교사가 섞어 운전한다(beta 0.85, 0.5, 0.25, 이후 0).
- 새 설정을 쓰지 않으면 앞차 표본·기존 2대 세트가 이전과 같음을 노트북에서 확인했다. **새 코드로 주행 시뮬을 돌려 본 적은 없다.** 그래서 첫 단계(교사 평가)에서 오류가 하나라도 나오면 스크립트가 멈춘다.

## 방법과 규칙(결과 전 고정, `tools/w020.sh`, `mzK_w020.py`)

- **A. 교사:** T0–T5를 C1–C4 × 벽 3종, 상한 8, 3랩 × 시드 2로 단독 평가한다(144회).
  - 가지 s는 T0–T2, 가지 f는 T3–T5에서 고른다. C3·C4의 모든 벽에서 전부 완주하고 최소 여유 6cm 이상인 것 중 가장 빠른 것이다.
  - 없으면 미완주 2회 이하인 것 중 완주가 많은 것(같으면 여유가 큰 것)을 `RELAXED`로 고른다. 그것도 없으면 멈춘다(가지 f만 없으면 f만 건너뛴다).
  - 고른 s 교사를 2대 세트 `sc2`에서도 돌린다(보고용, 오류만 중단 기준).
- **B. 가지 s:** R19s에서 8회차 → 5회차 이후 후보 4개를 C1–C4 × 벽 3종 × 상한 8·6, 5랩 × 시드 2, 근접 정지 켬(FOV 50°)으로 평가한다.
  - **단독 규칙(상한 8):** C3·C4의 모든 벽에서 전부 완주, 최소 여유 5cm 이상. 통과한 것 중 빠른 순으로 2개를 2대 세트로 보낸다. C1·C2와 근접 정지 횟수는 보고만 한다.
  - **2대 규칙:** `sc2`에서 `sg3a`(섰다 가는 차)를 뺀 40회 중 미완주 2회 이하면 자격이 있다. 미완주가 적은 것, 같으면 단독 랩이 빠른 것을 고른다.
- **C. 가지 f:** s의 마지막 학생에서 5회차(1회차 beta 0.3) → 3회차 이후 후보를 같은 규칙으로 고른다.
- 고른 모델은 `models/final_sc_R20s_<S_rN>.ts`, `final_sc_R20f_<S_rN>.ts`로 복사한다. 단독 규칙만 통과했으면 이름 끝에 `_solo_only`가 붙는다.
- 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W020_shortcut_follow_dagger.md | cut -c1-60
git merge-base --is-ancestor e8fe259a6d4b505ad84239e5476c2f969e1f6bbe HEAD && echo COMMIT_OK
git diff --quiet e8fe259a6d4b505ad84239e5476c2f969e1f6bbe HEAD -- final_k9map/overlay final_k9map/tools/w020.sh && echo CODE_SAME
sha256sum final_k9map/tools/w020.sh ~/projects/final_k9map_runs/W019/out/dagger/dTs/ts/S_r4.ts
ls ~/projects/final_k9map_runs/W019/out/dagger/dTs/students/S_r4.pt
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고, `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 두 개가 위 표와 같아야 한다. 다른 연구실 작업이 돌고 있으면 시작하지 않는다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W020 e8fe259a6d4b505ad84239e5476c2f969e1f6bbe ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **48**이어야 한다.

### 2. 환경 확인

이후 블록은 이 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W020
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W020_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_sc
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import numpy as np; import hj_eval_qual86 as E86, mzK_dagger as A, mzK_w020 as W, mzK_patch as PP, mzK_opp as O; print(E86.MAP, E86.MZK_ROUTE is not None, PP.WIN[E86.MAP], A.S98.COMBOS['K9'], list(W.WALLS.values()), W.TEACH_CLR, W.SOLO_CLR, [n for n, _ in O.SETS['sc2']], O.sample_opp(np.random.RandomState(5), {'lat_run': 0.35, 'p_out': 0.35}))" 2>&1 | tee "$RUN/logs/env_check.txt"
sha256sum "$SRC"/installation/maps/FinalIsland_20261216_sc*/*_map.png | tee -a "$RUN/logs/env_check.txt"
```

- 첫 출력이 `FinalIsland_20261216_sc True ((36.5, 1000000000.0), (-1000000000.0, 2.0)) (8.0, 4.0, 4.0) ['FinalIsland_20261216_sc', 'FinalIsland_20261216_sc_d', 'FinalIsland_20261216_sc_e'] 6.0 5.0 ['none', 'pp2', 'pp3', 'pp45', 'oL28', 'oR28', 'm28', 'm35', 'm45', 'm50', 'sg3a'] {'kind': 'pp', 'v': 2.17, 'alat': 4.0, 'frac': 0.222, 'lat': -0.008, 'shape': 'dr', 'lat_run': -0.008}`이고 지도 SHA256 세 개가 위 표와 같아야 한다. 다르면 멈추고 보고한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w020_start.txt"
nohup bash "$TOOLS/w020.sh" > "$RUN/logs/w020_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w020.pid"
```

- 진행은 `W020_files/w020_progress.txt`에서 본다. **`TEACHER`, `TEACHER2`, `PICK s`, `MODEL`, `PICK f`, `W020_END` 줄이 나올 때마다 `W020_files/`를 바로 커밋·push한다.** 경기가 12/17 오전이라 가지 s의 모델을 먼저 받아야 한다.
- `W020_END STOP …`이면 `run_t.txt` 또는 `t_sc2_run.txt`의 오류 내용을 보고에 그대로 넣고 바로 push한다. 노트북이 고친 새 지시서를 낸다.
- DAgger 1회차에서 에피소드 절반 이상이 `error`이거나, 가지 s가 45분·가지 f가 30분을 넘으면 `touch $MZK_W/dSs/STOP`(f는 `dSf`)로 다음 회차 전에 멈춘다. 그 뒤 평가는 스크립트가 이어서 한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w020_progress.txt"
cat "$OUTF/tpick_s.txt" "$OUTF/tpick_f.txt" "$OUTF/table_t.txt"
cat "$OUTF/pick_s.txt" "$OUTF/table_e_s.txt" "$OUTF/pick_f.txt" "$OUTF/table_e_f.txt" 2>/dev/null
grep -h "\[r[0-9]*\]" "$OUTF"/progress_dS*.txt | cut -c1-400
cat "$OUTF/models/SHA256SUMS" 2>/dev/null
du -sh "$RUN" "$OUTF"
```

## 통과 기준

- 0–2단계 조건과 기대 출력이 같고 `w020_progress.txt`가 `W020_END`로 끝난다(`none`도 정상 종료다).
- 고른 모델마다 `models/`에 TS가 있고 `SHA256SUMS`에 적혀 있다.

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족, 디스크 여유 20GB 미만, 시간 상한 초과.
- 이 작업이 만든 프로세스만 PID 파일로 끝낸다.

## 보고

`final_k9map/lab/reports/W020.md`에 AGENTS.md 8절 항목과 함께 적는다: 교사별 랩·여유(벽 배치별), 회차별 빠른 점검, 후보별 단독 표(벽 배치 × C1–C4 × 상한), 통로 구간 속도(`mouth`·`chan`·`exit`), 근접 정지 횟수, `sc2` 장면별 완주·접촉·벽, 실패한 위치.
