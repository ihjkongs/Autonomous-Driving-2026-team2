# W017b — 고친 지도 + 실측 차량 모델로 교사를 다시 골라 R16에서 DAgger

| 항목 | 값 |
|---|---|
| 작업 ID | W017b |
| 상태 | 폐기(2026-12-16 15:5x KST, 노트북. **실행하지 않는다.** 전제가 틀렸다: 방향 변화로 다시 재니 실차 회전은 C1이 아니라 C3와 맞는다. `review/field_20261216/MAP_GAP.md`의 "차량 모델". 대신 `W018_out_safe_corner_dagger.md`) |
| 작성 | 노트북 Claude, 2026-12-16 15:42 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W017은 `PICK none`으로 끝났다. 학생은 C3·C4에서 모두 완주했지만(여유 16–19cm) C1·C2에서는 상한 5도 헤어핀 3굽이 출구(s 42.3)에서 닿았다. 원인: A단계 규칙이 C4만 골라 교사 T2가 Ku 0.12로 계획됐다. 실차 회전은 고속(지면 4–5.5m/s)에서 C1(Ku 0.148)과 0.94–1.11배, C3·C4와 0.80–0.95배다(상한 8 충돌이 난 속도). 조향을 끝까지 꺾은 저속에서도 C1과 0.95–1.03배다. C1·C2가 A단계에서 빠진 것은 고친 지도가 좁은 곳을 아직 3–10cm 좁게 읽어 1–2cm 차이로 닿았기 때문이다. 근거: `review/field_20261216/MAP_GAP.md`의 "W017 결과로 확인한 것". **교사를 실측 차량으로 계획하고 C1–C4 모두에서 뽑아 다시 학습한다** |
| 코드 버전 | 오버레이는 W017과 같다(커밋 `6091d8582639b46aa3a3c4d1d5610745f340af53`, `overlay_added` 31). 실행 스크립트 `tools/w017b.sh`(새 파일)는 커밋 **`be5f56fa51dcb93dc3e67c530fcc0dab9ad7c441`**, SHA256 `42fb24884e5a603d7886e67a184e6b5fa02961f693b09de2c41c09f9c992606f` |
| 지도 | `FinalIsland_20261216_out`(W017과 같음, `_map.png` SHA256 `25d7091ab02d677c91c4bde9e645daa4a9b9fcd614289083293045f592ac2034`) |
| 입력(읽기만) | W017 결과 `~/projects/final_k9map_runs/W017/out/w017/`의 `line_new.npz`, `res_a.json`, `teach/T0·T2·T4·T6.json`. R16 `~/projects/final_k9map_runs/W016/out/dagger/dR/students/S_r6.pt`, `…/ts/S_r6.ts`(SHA256 `a630a766ae4f5e879241493421cc6984e46ebb2574396315bd84190f71a2715a`). W016 교사 `…/W016/out/w016/teach/T_R1.json` |
| 학습 조합 / 노드 값 | W017과 같다: K9(8/4/4), 상한 8, 2대 에피소드 `p_opp` 0.5. 평가는 가속 4·감속 7 판정형 |
| 시드 | DAgger `seed_base` 301830000, 빠른 점검 301801–02, 평가 dev 301951–53(5랩, W017과 같아 표를 나란히 볼 수 있다), 2대 dev2 301941–42. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 80분(벽시계). 예상: 교사 144회 약 4분, DAgger 7회차 약 15분(W017은 5회차 10분), 평가 최대 144회 약 4분, 2대 약 5분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 `WK=4`, DAgger 수집 3 + GPU 학습 1, 새 폴더 합계 ≤ 4GB |
| 결과 경로 | `~/projects/final_k9map_runs/W017b/out/w017b/`, 보고 `final_k9map/lab/reports/W017b.md`, 사본 `final_k9map/lab/reports/W017b_files/`(고른 모델은 `models/`) |

## 방법과 규칙(결과 전 고정, `tools/w017b.sh`)

- 모든 단계는 `MZK_MAP=FinalIsland_20261216_out`에서 돈다. A단계(실차 재현 점검)와 교사선 계산은 W017 결과를 그대로 쓴다.
- **교사 12개, C1–C4 모두에서 상한 8, 5랩 × 시드 3(144회):**
  - `T0`–`T7`: W016 `T_R1`에서 경로(옛 선/W017 새 선) × vmax(6/7) × 계획 Ku(0.148/0.178)만 바꾼 것.
  - `K0`·`K2`·`K4`·`K6`: W017의 Ku 0.12 교사(T0·T2·T4·T6) 그대로. 비교용이며 같은 규칙으로 함께 본다.
  - `TCHOICE`: **C1–C4 모든 회차 완주, 최소 여유 8cm 이상**인 것 가운데 느린 쪽 랩 중앙값이 가장 빠른 것(줄 끝 `all`). 하나도 없으면 같은 조건을 C1·C2에서만 본다(줄 끝 `c1c2`). 그것도 없으면 `STOP no_teacher`.
- **DAgger:** R16(`S_r6`)에서 시작해 7회차, 새 교사 라벨만. 차량 무작위화는 k [1.11, 1.25], **Ku [0.108, 0.178]**, 나머지는 W017과 같다.
- **평가와 선택:** W017과 같다(`mzK_w017.py pick`). 후보(3회차 이후, 빠른 점검 모두 완주, 마지막 4개) × C1–C4 × 상한 8·6·5, 5랩 × 시드 3.
  - 자격: C1–C4 모든 회차 완주, 최소 여유 8cm 이상. `PICK`: 자격을 얻고 R16 상한 5의 랩(W017 A단계, 12.01초)보다 빠른 설정 가운데 가장 빠른 것. 없으면 `PICK none`.
- **PICK이 있으면:** 모델을 `W017b_files/models/final_out_R17b_<S_rN>.ts`로 복사하고, 2대 dev2(PF·TM, 근접 정지 `lidar`, R16과 함께)를 돌려 보고만 한다.
- 실차 사용·등록은 노트북이 결과를 보고 사용자 승인을 받아서 한다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W017b_out_measured_plant_dagger.md
git merge-base --is-ancestor be5f56fa51dcb93dc3e67c530fcc0dab9ad7c441 HEAD && echo COMMIT_OK
git diff --quiet 6091d8582639b46aa3a3c4d1d5610745f340af53 HEAD -- final_k9map/overlay && echo OVERLAY_SAME
sha256sum final_k9map/tools/w017b.sh
tail -1 final_k9map/lab/reports/W017_files/w017_progress.txt
bash final_k9map/tools/host_guard.sh
ls ~/projects/final_k9map_runs/W017/out/w017/line_new.npz ~/projects/final_k9map_runs/W017/out/w017/res_a.json ~/projects/final_k9map_runs/W017/out/w017/teach/T0.json ~/projects/final_k9map_runs/W017/out/w017/teach/T2.json ~/projects/final_k9map_runs/W017/out/w017/teach/T4.json ~/projects/final_k9map_runs/W017/out/w017/teach/T6.json
ls ~/projects/final_k9map_runs/W016/out/dagger/dR/students/S_r6.pt ~/projects/final_k9map_runs/W016/out/w016/teach/T_R1.json
sha256sum ~/projects/final_k9map_runs/W016/out/dagger/dR/ts/S_r6.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `OVERLAY_SAME`, 호스트 `[OK]`가 나와야 한다.
- `w017b.sh` SHA256이 위 표의 값이어야 한다. W017 진행 파일의 마지막 줄에 `W017_END`가 있어야 한다.
- R16 SHA256은 `a630a766…a2715a`여야 한다. `ls`의 파일이 모두 있어야 한다.
- 다른 연구실 작업이 돌고 있으면 시작하지 않고 다음 `git pull`에 다시 확인한다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W017b 6091d8582639b46aa3a3c4d1d5610745f340af53 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **31**이어야 한다.

### 2. 환경과 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W017b
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W017b_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_dagger as A, mzK_w017 as W, mzK_patch as P, mzK_calib as C; print(E86.MAP, W.NEW_MAP, len(W.TV), W.TEACH_CLR, W.PICK_CLR, P.WIN[E86.MAP], A.S98.COMBOS['K9'], sorted(C.PLANTS)[:4])" 2>&1 | tee "$RUN/logs/env_check.txt"
sha256sum "$SRC/installation/maps/FinalIsland_20261216_out/FinalIsland_20261216_out_map.png" | tee -a "$RUN/logs/env_check.txt"
echo '{"tag": "W017b", "plants": ["C1", "C2"]}' > "$RUN/logs/plants_smoke.json"
"$PY" mzK_w017.py plant_dr "$RUN/logs/plants_smoke.json" 2>&1 | tee -a "$RUN/logs/env_check.txt"
```

- 첫 줄 끝이 `FinalIsland_20261216_out FinalIsland_20261216_out 8 8.0 8.0 ((43.3, 1000000000.0), (-1000000000.0, 5.2)) (8.0, 4.0, 4.0) ['C1', 'C2', 'C3', 'C4']`이어야 한다.
- 지도 SHA256이 위 표의 값이어야 한다.
- 마지막 줄이 `{"Ku": [0.108, 0.178], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}`이어야 한다(노트북 확인값).
- 하나라도 다르면 멈추고 보고한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w017b_start.txt"
nohup bash "$TOOLS/w017b.sh" > "$RUN/logs/w017b_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w017b.pid"
```

- 같은 셸에서 실행한다(위 export 값을 쓴다).
- 진행은 `W017b_files/w017b_progress.txt`에서 본다(`TEACHER`, `DAGGER start/end`, `EVAL`, `MODEL`, `W017B_END`).
  - **`TEACHER` 줄이 나오면 `W017b_files/`(`table_t.txt`, `tpick.txt`, `teachers.txt`)를 바로 커밋·push한다.**
  - `MODEL` 줄(모델 파일 포함)과 `W017B_END`에서도 각각 커밋·push한다.
- DAgger가 50분을 넘으면 `touch ~/projects/final_k9map_runs/W017b/out/dagger/dN/STOP`
- 1회차에서 에피소드 절반 이상이 `error`이면 같은 STOP을 만들고 보고한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w017b_progress.txt"
cat "$OUTF/teachers.txt" "$OUTF/tpick.txt" "$OUTF/table_t.txt" "$OUTF/pick.txt" "$OUTF/table_e.txt" "$OUTF/dev2_gate.txt" 2>/dev/null
grep -h "\[r[0-9]*\]" "$OUTF/progress_dN.txt" | cut -c1-400
du -sh "$RUN" "$OUTF"
```

- 참고(노트북 확인, 멈춤 기준 아님): `teachers.txt`는 `TEACHER T0 old vmax 6 Ku 0.148` … `TEACHER T7 new vmax 7 Ku 0.178` 8줄이다. 교사 평가 작업은 48개(× 시드 3 = 144회)다. `tpick.txt`는 `all` 12줄, `c1c2` 12줄, `TCHOICE <이름> <all|c1c2>` 순서다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `w017b_progress.txt`가 `W017B_END`로 끝난다(`STOP no_teacher`, `STOP no_cands`, `PICK none`도 정상 종료다).
- `PICK`이 있으면 `W017b_files/models/`에 TS 하나와 `SHA256SUMS`가 있다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, GPU 오류, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 80분을 넘으면 STOP을 만들고, 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `w017b_progress.txt`, `teachers.txt`, `tpick.txt`, `table_t.txt`, `pick.txt`, `table_e.txt` 전문
- DAgger 회차별 `collected`·`devq` 줄(400자까지), `dev2_gate.txt`(있으면), PICK 모델 SHA256
- 벽시계, 안 된 것과 미검증 항목
