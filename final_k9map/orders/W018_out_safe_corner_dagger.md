# W018 — 고친 지도, C3·C4 기준: W017 학생 재판정 + 빠른 코너를 덜 세게 도는 교사로 DAgger

| 항목 | 값 |
|---|---|
| 작업 ID | W018 |
| 상태 | 승인(사용자, 2026-12-16 17:15 KST: "연구실에 승인 전달하고, 그럼 일단 w17 시험할 수 있다고 이해했으니까 이거 상한 8로 달려보자 바로."). W017c(복사만, 1분)를 먼저 끝낸 뒤 시작한다 |
| 작성 | 노트북 Claude, 2026-12-16 15:55 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W017은 `PICK none`으로 끝났다. 선택 기준에 C1·C2를 넣은 것이 지나쳤다. 실차의 방향 변화를 0.5초 구간으로 다시 재니 C3(Ku 0.12)가 실차와 맞고(실측/모델 0.96–1.17) C1(Ku 0.148)은 실차보다 2–33% 덜 돈다. 근거: `review/field_20261216/MAP_GAP.md`의 "차량 모델". W017 학생은 C3·C4에서 모두 완주했고 여유가 16–19cm다(같은 지도에서 R16은 2–5cm). 한편 실차 상한 8 충돌 코너(s 13–17.5)의 횡가속도는 약 1.0g(상한 5는 0.87g)였고, W017 교사 T2는 그 코너를 4.71m/s로 돈다. **(1) W017 학생을 C3·C4 기준으로 다시 판정하고(`FAST`), (2) 그 코너를 4.2–4.4m/s로 도는 교사(계획 Ku 0.15)로 한 번 더 학습해(`SAFE`) 두 후보를 내보낸다** |
| 코드 버전 | 오버레이는 W017과 같다(커밋 `6091d8582639b46aa3a3c4d1d5610745f340af53`, `overlay_added` 31). 실행 스크립트 `tools/w018.sh`(새 파일)는 커밋 **`800e06e68ce4521c4a2910bd98a9d6679d1bcbad`**, SHA256 `7a44125681087d7c21369f2645b07f06c59dc43dbfce1f90f05849a29699a8ae` |
| 지도 | `FinalIsland_20261216_out`(W017과 같음, `_map.png` SHA256 `25d7091ab02d677c91c4bde9e645daa4a9b9fcd614289083293045f592ac2034`) |
| 입력(읽기만) | W017 결과 `~/projects/final_k9map_runs/W017/out/w017/`의 `line_new.npz`, `res_a.json`, `res_e.json`, `cands.txt`, `teach/T1·T2·T3·T5·T7.json`. W017 학생 `~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r3·S_r4·S_r5.ts`. R16 `~/projects/final_k9map_runs/W016/out/dagger/dR/students/S_r6.pt`, `…/ts/S_r6.ts`(SHA256 `a630a766ae4f5e879241493421cc6984e46ebb2574396315bd84190f71a2715a`) |
| 학습 조합 / 노드 값 | W017과 같다: K9(8/4/4), 상한 8, 2대 에피소드 `p_opp` 0.5, 차량 무작위화 Ku [0.08, 0.15]. 평가는 가속 4·감속 7 판정형 |
| 시드 | DAgger `seed_base` 301840000, 빠른 점검 301801–02, 평가 dev 301951–53(5랩, W017과 같음), 2대 dev2 301941–42. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 70분(벽시계). 예상: 교사 30회 약 1분, DAgger 5회차 약 10분, 평가 최대 144회 약 3분, 2대 dev2 두 번 약 10분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 `WK=4`, DAgger 수집 3 + GPU 학습 1, 새 폴더 합계 ≤ 4GB |
| 결과 경로 | `~/projects/final_k9map_runs/W018/out/w018/`, 보고 `final_k9map/lab/reports/W018.md`, 사본 `final_k9map/lab/reports/W018_files/`(고른 모델은 `models/`) |

## 방법과 규칙(결과 전 고정, `tools/w018.sh`)

- 모든 단계는 `MZK_MAP=FinalIsland_20261216_out`에서 돈다. 판정 차량 모델은 **C3·C4**다. C1·C2는 표에 적기만 한다.
- **교사:** W017의 계획 Ku 0.15 교사 4개(`T1` 옛 선 vmax 6, `T3` 옛 선 vmax 7, `T5` 새 선 vmax 6, `T7` 새 선 vmax 7)를 C3·C4에서 상한 8, 5랩 × 시드 3으로 돌린다. `T2`(W017 교사, Ku 0.12)는 비교용으로 함께 돌리고 고르지 않는다(30회).
  - `TCHOICE`: T1·T3·T5·T7 가운데 C3·C4 모든 회차 완주, 최소 여유 8cm 이상인 것 중 느린 쪽 랩 중앙값이 가장 빠른 것. 없으면 DAgger와 새 평가를 건너뛰고 `FAST`만 판정한다.
- **DAgger:** R16(`S_r6`)에서 시작해 5회차, `TCHOICE` 라벨만. 그 밖의 값은 W017과 같다.
- **평가:** 새 후보(3회차 이후, 빠른 점검 모두 완주, 마지막 4개) × C1–C4 × 상한 8·6·5, 5랩 × 시드 3. W017 학생의 같은 평가는 W017의 `res_e.json`을 그대로 쓴다(시드 같음).
- **선택(`pick.txt`):**
  - 자격: **C3·C4 모든 회차 완주, 최소 여유 8cm 이상.** 순위는 랩 중앙값(2–5랩)의 C3·C4 중 느린 값.
  - `REF`: W017 A단계의 R16 상한 5(C4 12.01초).
  - `PICK_SAFE`: 이번 학생 가운데 자격을 얻고 `REF`보다 빠른 설정 중 가장 빠른 것. `PICK_FAST`: W017 학생 가운데 같은 규칙. 없으면 각각 `none`.
- **내보내기:** `PICK_SAFE`는 `W018_files/models/final_out_R17s_<S_rN>.ts`, `PICK_FAST`는 `final_out_R17f_<S_rN>.ts`로 복사한다. 각각 2대 dev2(PF·TM, 근접 정지 `lidar`, R16과 함께)를 돌려 보고만 한다.
- 실차 사용·등록은 노트북이 결과를 보고 사용자 승인을 받아서 한다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W018_out_safe_corner_dagger.md
git merge-base --is-ancestor 800e06e68ce4521c4a2910bd98a9d6679d1bcbad HEAD && echo COMMIT_OK
git diff --quiet 6091d8582639b46aa3a3c4d1d5610745f340af53 HEAD -- final_k9map/overlay && echo OVERLAY_SAME
sha256sum final_k9map/tools/w018.sh
tail -1 final_k9map/lab/reports/W017_files/w017_progress.txt
bash final_k9map/tools/host_guard.sh
ls ~/projects/final_k9map_runs/W017/out/w017/line_new.npz ~/projects/final_k9map_runs/W017/out/w017/res_a.json ~/projects/final_k9map_runs/W017/out/w017/res_e.json ~/projects/final_k9map_runs/W017/out/w017/cands.txt ~/projects/final_k9map_runs/W017/out/w017/teach/T1.json ~/projects/final_k9map_runs/W017/out/w017/teach/T2.json ~/projects/final_k9map_runs/W017/out/w017/teach/T3.json ~/projects/final_k9map_runs/W017/out/w017/teach/T5.json ~/projects/final_k9map_runs/W017/out/w017/teach/T7.json
ls ~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r3.ts ~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r4.ts ~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r5.ts ~/projects/final_k9map_runs/W016/out/dagger/dR/students/S_r6.pt
sha256sum ~/projects/final_k9map_runs/W016/out/dagger/dR/ts/S_r6.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `OVERLAY_SAME`, 호스트 `[OK]`가 나와야 한다.
- `w018.sh` SHA256이 위 표의 값이어야 한다. W017 진행 파일의 마지막 줄에 `W017_END`가 있어야 한다.
- R16 SHA256은 `a630a766…a2715a`여야 한다. `ls`의 파일이 모두 있어야 한다.
- 다른 연구실 작업이 돌고 있으면 시작하지 않고 다음 `git pull`에 다시 확인한다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W018 6091d8582639b46aa3a3c4d1d5610745f340af53 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **31**이어야 한다.

### 2. 환경과 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W018
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W018_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_dagger as A, mzK_w017 as W, mzK_patch as P, mzK_calib as C; print(E86.MAP, W.NEW_MAP, len(W.TV), W.TEACH_CLR, W.PICK_CLR, P.WIN[E86.MAP], A.S98.COMBOS['K9'], sorted(C.PLANTS)[:4])" 2>&1 | tee "$RUN/logs/env_check.txt"
sha256sum "$SRC/installation/maps/FinalIsland_20261216_out/FinalIsland_20261216_out_map.png" | tee -a "$RUN/logs/env_check.txt"
echo '{"tag": "W018", "plants": ["C3", "C4"]}' > "$RUN/logs/plants_smoke.json"
"$PY" mzK_w017.py plant_dr "$RUN/logs/plants_smoke.json" 2>&1 | tee -a "$RUN/logs/env_check.txt"
```

- 첫 줄 끝이 `FinalIsland_20261216_out FinalIsland_20261216_out 8 8.0 8.0 ((43.3, 1000000000.0), (-1000000000.0, 5.2)) (8.0, 4.0, 4.0) ['C1', 'C2', 'C3', 'C4']`이어야 한다.
- 지도 SHA256이 위 표의 값이어야 한다.
- 마지막 줄이 `{"Ku": [0.08, 0.15], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}`이어야 한다(노트북 확인값).
- 하나라도 다르면 멈추고 보고한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w018_start.txt"
nohup bash "$TOOLS/w018.sh" > "$RUN/logs/w018_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w018.pid"
```

- 같은 셸에서 실행한다(위 export 값을 쓴다).
- 진행은 `W018_files/w018_progress.txt`에서 본다(`TEACHER`, `DAGGER start/end`, `EVAL`, `PICK`, `MODEL`, `W018_END`).
  - **`TEACHER` 줄이 나오면 `W018_files/`(`table_t.txt`, `tpick.txt`)를 바로 커밋·push한다.**
  - `MODEL` 줄(모델 파일 포함)마다, 그리고 `W018_END`에서 커밋·push한다.
- DAgger가 40분을 넘으면 `touch ~/projects/final_k9map_runs/W018/out/dagger/dP/STOP`
- 1회차에서 에피소드 절반 이상이 `error`이면 같은 STOP을 만들고 보고한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w018_progress.txt"
cat "$OUTF/tpick.txt" "$OUTF/table_t.txt" "$OUTF/pick.txt" "$OUTF/table_e.txt" "$OUTF/dev2_gate_s.txt" "$OUTF/dev2_gate_f.txt" 2>/dev/null
grep -h "\[r[0-9]*\]" "$OUTF/progress_dP.txt" | cut -c1-400
cat "$OUTF/models/SHA256SUMS"
du -sh "$RUN" "$OUTF"
```

- 참고(노트북 확인, 멈춤 기준 아님): 교사 평가 작업은 10개(× 시드 3 = 30회)다. W017의 C4 결과로는 T7이 10.97초·19.1cm, T5 11.35초, T3 11.40초, T1 11.67초, T2 10.72초·14.6cm였다. W017의 `res_e.json`으로 같은 규칙을 돌리면 `PICK_FAST S_r5@L8.0@none 11.12`가 나온다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `w018_progress.txt`가 `W018_END`로 끝난다(`PICK_SAFE none`, `PICK_FAST none`도 정상 종료다).
- `none`이 아닌 선택마다 `W018_files/models/`에 TS가 있고 `SHA256SUMS`에 적혀 있다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, GPU 오류, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 70분을 넘으면 STOP을 만들고, 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `w018_progress.txt`, `tpick.txt`, `table_t.txt`, `pick.txt`, `table_e.txt` 전문
- DAgger 회차별 `collected`·`devq` 줄(400자까지), `dev2_gate_s.txt`·`dev2_gate_f.txt`(있으면), 내보낸 모델의 SHA256
- 표에서 후보별 s 8–11.5·13–17.5 최저 속도(`c10`, `c15`)를 R16·W017 학생과 나란히 적는다
- 벽시계, 안 된 것과 미검증 항목
