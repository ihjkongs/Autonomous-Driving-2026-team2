# W017 — 실차 LiDAR로 고친 지도에서 실차 결과 재현 점검, 새 교사, R16에서 DAgger

| 항목 | 값 |
|---|---|
| 작업 ID | W017 |
| 상태 | 승인(사용자, 2026-12-16 15:04 KST. 노트북이 "연구실 재학습 W017을 시작하고 … 할까요?"라고 물은 데 대한 답: "시뮬과 차이가 있는 부분을 시뮬에 반영해서 학습을 시켜야할거같음. 지금 7.7 까지 나오는건 좋은 현상인거같은데, 랩타임이 빨라졌잖아."). 시뮬 학습·평가만 한다. 배포 코드·등록 파일·Jetson·실차 설정은 바꾸지 않는다. 다른 연구실 작업이 없으면 **바로 시작한다** |
| 작성 | 노트북 Claude, 2026-12-16 15:2x KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | R16 실차(14:32–14:43): 상한 5는 5랩 접촉 0(12.0초), 상한 8은 s≈15.7 오른쪽 벽 충돌. W016b 시뮬은 상한 8을 여유 12.6cm로 봤다. 원인 후보를 찾았다: **12/15 지도의 벽이 실제보다 약 6cm 안쪽이다.** 같은 자리에서 12/15 지도의 시뮬 LiDAR를 넣으면 R16 속도 출력이 실제 LiDAR보다 0.4–0.5m/s(s 12–18에서는 0.6–0.9m/s) 낮다. 오늘 느린 주행 녹화 3개로 벽을 고친 지도 `FinalIsland_20261216_out`에서는 지도 제작에 쓰지 않은 녹화(R16 상한 5·8)에서 차이가 0.1m/s 안이다. 근거: `review/field_20261216/MAP_GAP.md`. 이 지도에서 (A) 실차 결과가 재현되는지 보고 (B) 교사를 다시 고르고 (C) R16에서 DAgger를 돌려 (D) 실차 후보를 고른다 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 **`6091d8582639b46aa3a3c4d1d5610745f340af53`** |
| 코드 변경(ffbe4fd → 6091d85) | 시뮬 쪽 새 파일만 더했다: 지도 폴더 `installation/maps/FinalIsland_20261216_out/`(5개), `mzK_w017.py`. `mzK_patch.py`는 새 지도 이름의 직선 구간 한 줄만 더했다. `overlay_added` **31**. `mzK_opp`·`mzK_dagger`·`mzK_calib`·`mzK_closestop`·`mzK_select`는 같다. 실행 스크립트 `tools/w017.sh`(새 파일) |
| 지도 | `FinalIsland_20261216_out_map.png` SHA256 `25d7091ab02d677c91c4bde9e645daa4a9b9fcd614289083293045f592ac2034`. 격자·원점·크기, 중심선, 경로 마스크는 12/15 지도와 같다(s 좌표 같음). 벽 → 빈칸 3426칸, 빈칸 → 벽 3897칸 |
| 입력(읽기만) | R16 `~/projects/final_k9map_runs/W016/out/dagger/dR/students/S_r6.pt`, `…/ts/S_r6.ts`(SHA256 `a630a766ae4f5e879241493421cc6984e46ebb2574396315bd84190f71a2715a`). W016 교사 `…/W016/out/w016/teach/T_R1.json`. 교사선 `~/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz`. B `~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts` |
| 학습 조합 / 노드 값 | DAgger는 W016과 같다: K9(8/4/4), 상한 8, 2대 에피소드 `p_opp` 0.5. 평가는 가속 4·감속 7 판정형 |
| 시드 | DAgger `seed_base` 301820000, 빠른 점검 301801–02, 평가 dev 301951–53(5랩), 2대 dev2 301941–42. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 100분(벽시계). 예상: A 72회 + 교사선 약 6분, B 최대 96회 약 6분, C 5회차 약 23분, D 최대 144회 약 10분, 2대 약 5분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 `WK=4`(A는 교사선 계산 1개 + 워커 3), DAgger 수집 3 + GPU 학습 1, 새 폴더 합계 ≤ 4GB |
| 결과 경로 | `~/projects/final_k9map_runs/W017/out/w017/`, 보고 `final_k9map/lab/reports/W017.md`, 사본 `final_k9map/lab/reports/W017_files/`(고른 모델은 `models/`) |

## 방법과 규칙(결과 전 고정, `mzK_w017.py`)

- **모든 단계는 `MZK_MAP=FinalIsland_20261216_out`에서 돈다.**
- **A 재현 점검:** R16 상한 3·5·8과 B 상한 2·3·5를 C1–C4에서 5랩 × 시드 3으로 돌린다(72회). 표에 랩, 최소 여유와 위치(s), 끝난 위치, 헤어핀 굽이 3개와 s 8–11.5·13–17.5의 최저 속도, 헤어핀(s 31–45) 통과 시간을 적는다.
  - 실차 값: R16 상한 3 접촉 0·11.9cm·16.3초, 상한 5 접촉 0·5.0cm·12.0초, 상한 8 s 15.7 충돌·11.5초. B 상한 2 접촉 0·13.8cm, 상한 3 헤어핀 스침, 상한 5 충돌(s 10–16).
  - `PLANTS`: C1·C2(Ku 0.148, 실측 회전 반응과 일치) 가운데 B 상한 2와 R16 상한 5를 모두 완주한 것. 없으면 C3·C4 가운데 같은 조건인 것. 그것도 없으면 `STOP no_plants`.
  - `REPRO` 줄: R16 상한 8이 s 12.5–18.5에서 끝나거나 그곳 여유가 5cm 미만인 회차 수. **보고만 하고 선택을 바꾸지 않는다.**
- **교사선(`line`, A와 함께 계산):** 고친 지도에서 `hj_tline98a`의 두 단계를 실측 차량(k 1.18, b −0.011, Ku 0.148, vmax 7, 가속 3, 감속 4)으로 돌린다. 시작 선은 W004 `out_vm03_v07`이다. 실패하면 옛 선만 쓴다.
- **B 교사:** W016 `T_R1`에서 경로(옛 선/새 선) × vmax(6/7) × 계획 Ku(가장 덜 도는 PLANTS의 Ku + 0/+0.03)만 바꾼 8개(`T0`–`T7`). PLANTS에서 상한 8, 5랩 × 시드 3.
  - `TCHOICE`: 모든 회차 완주, 최소 여유 **8cm 이상**인 것 가운데 느린 쪽 랩이 가장 빠른 것. 없으면 `STOP no_teacher`.
- **C DAgger:** R16(`S_r6`)에서 시작해 5회차, 새 교사 라벨만. 차량 무작위화: k [1.11, 1.25], Ku [PLANTS 최소 − 0.04, 최대 + 0.03], 나머지는 W016과 같다. 그 밖의 값도 W016과 같다.
- **D 평가와 선택(`pick`):** 후보(3회차 이후, 빠른 점검 모두 완주, 마지막 4개) × **C1–C4 모두** × 상한 8·6·5, 5랩 × 시드 3.
  - 자격: C1–C4 모든 회차 완주, 최소 여유 **8cm 이상**. 순위는 모델별 랩 중앙값(2–5랩) 중 느린 값.
  - `REF`: A단계의 R16 상한 5와 8(같은 지도).
  - `PICK`: 자격을 얻고 R16 상한 5의 랩보다 빠른 설정 가운데 가장 빠른 것. 없으면 `PICK none`.
- **PICK이 있으면:** 모델을 `W017_files/models/final_out_R17_<S_rN>.ts`로 복사하고, 2대 dev2(PF·TM, 근접 정지 `lidar`, R16과 함께)를 돌려 **보고만 한다.**
- 실차 사용·등록은 노트북이 결과를 보고 사용자 승인을 받아서 한다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W017_out_map_fix_dagger.md
git merge-base --is-ancestor 6091d8582639b46aa3a3c4d1d5610745f340af53 HEAD && echo COMMIT_OK
git diff --quiet ffbe4fdaeb0a544995effad3494f6250748e7df4 6091d8582639b46aa3a3c4d1d5610745f340af53 -- final_k9map/overlay/files/src/f1tenth/mzK_opp.py final_k9map/overlay/files/src/f1tenth/mzK_dagger.py final_k9map/overlay/files/src/f1tenth/mzK_calib.py final_k9map/overlay/files/src/f1tenth/mzK_closestop.py final_k9map/overlay/files/src/f1tenth/mzK_select.py && echo SIM_SAME
bash final_k9map/tools/host_guard.sh
ls ~/projects/final_k9map_runs/W016/out/dagger/dR/students/S_r6.pt ~/projects/final_k9map_runs/W016/out/w016/teach/T_R1.json ~/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz
sha256sum ~/projects/final_k9map_runs/W016/out/dagger/dR/ts/S_r6.ts ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `SIM_SAME`, 호스트 `[OK]`가 나와야 한다.
- R16 SHA256은 `a630a766…a2715a`, B는 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`여야 한다.
- 다른 연구실 작업이 돌고 있으면 시작하지 않고 다음 `git pull`에 다시 확인한다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W017 6091d8582639b46aa3a3c4d1d5610745f340af53 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **31**이어야 한다.

### 2. 환경과 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W017
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W017_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_dagger as A, mzK_w017 as W, mzK_patch as P, mzK_calib as C; print(E86.MAP, W.NEW_MAP, len(W.TV), W.TEACH_CLR, W.PICK_CLR, P.WIN[E86.MAP], A.S98.COMBOS['K9'], sorted(C.PLANTS)[:4])" 2>&1 | tee "$RUN/logs/env_check.txt"
sha256sum "$SRC/installation/maps/FinalIsland_20261216_out/FinalIsland_20261216_out_map.png" | tee -a "$RUN/logs/env_check.txt"
"$PY" mzK_w017.py jobs_field "$RUN/logs/jobs_smoke.json" "R16=$HOME/projects/final_k9map_runs/W016/out/dagger/dR/ts/S_r6.ts" "B=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts" 2>&1 | tee -a "$RUN/logs/env_check.txt"
```

- 첫 줄 끝이 `FinalIsland_20261216_out FinalIsland_20261216_out 8 8.0 8.0 ((43.3, 1000000000.0), (-1000000000.0, 5.2)) (8.0, 4.0, 4.0) ['C1', 'C2', 'C3', 'C4']`이어야 한다(노트북 확인값).
- 지도 SHA256이 위 표의 값이어야 한다. 마지막 줄은 `24 jobs …`로 시작해야 한다.
- 하나라도 다르면 멈추고 보고한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w017_start.txt"
nohup bash "$TOOLS/w017.sh" > "$RUN/logs/w017_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w017.pid"
```

- 같은 셸에서 실행한다(위 export 값을 쓴다).
- 진행은 `W017_files/w017_progress.txt`에서 본다(`FIELD`, `LINE`, `TEACHER`, `DAGGER start/end`, `EVAL`, `MODEL`, `W017_END`).
  - **`FIELD` 줄이 나오면 `W017_files/`(`table_a.txt`, `plants.txt`)를 바로 커밋·push한다.** 노트북이 재현 결과를 먼저 본다.
  - `TEACHER` 줄, `MODEL` 줄(모델 파일 포함), `W017_END`에서도 각각 커밋·push한다.
- DAgger가 50분을 넘으면 `touch ~/projects/final_k9map_runs/W017/out/dagger/dM/STOP`
- 1회차에서 에피소드 절반 이상이 `error`이면 같은 STOP을 만들고 보고한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w017_progress.txt"
cat "$OUTF/plants.txt" "$OUTF/table_a.txt" "$OUTF/line.txt" "$OUTF/teachers.txt" "$OUTF/tpick.txt" "$OUTF/table_t.txt" "$OUTF/pick.txt" "$OUTF/table_e.txt" "$OUTF/dev2_gate.txt" 2>/dev/null
grep -h "\[r[0-9]*\]" "$OUTF/progress_dM.txt" | cut -c1-400
du -sh "$RUN" "$OUTF"
```

- 참고(노트북 계산, 멈춤 기준 아님): 교사선 `line.txt`는 `lap_out` 약 11.0초, 새 선 최소 반지름 h1 0.78 / h2 0.75 / h3 0.82 / c10 2.60 / c15 2.18m 근처다. 교사 8개 이름은 `T0 old 6 0.148` … `T7 new 7 0.178`(PLANTS가 C1·C2일 때), 차량 무작위화 Ku는 [0.108, 0.178]이다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `w017_progress.txt`가 `W017_END`로 끝난다(`STOP no_plants`, `STOP no_teacher`, `STOP no_cands`, `PICK none`도 정상 종료다).
- `PICK`이 있으면 `W017_files/models/`에 TS 하나와 `SHA256SUMS`가 있다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, GPU 오류, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 100분을 넘으면 STOP을 만들고, 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `w017_progress.txt`, `plants.txt`, `table_a.txt`, `line.txt`, `teachers.txt`, `tpick.txt`, `table_t.txt`, `pick.txt`, `table_e.txt` 전문
- DAgger 회차별 `collected`·`devq` 줄(400자까지), `dev2_gate.txt`(있으면), PICK 모델 SHA256
- 벽시계, 안 된 것과 미검증 항목

## 하지 않는 것

- 다른 실행 폴더 수정·종료(읽기만 한다), 기존 모델 파일 덮어쓰기
- 결과를 보고 지도, 차량 모델, 교사 변형, 무작위화 범위, 시드, 선택 규칙을 바꾸는 것
- 판정 시드 3099xx 사용, `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
