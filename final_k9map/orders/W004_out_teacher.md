# W004 — 외곽 경로 교사선·교사 선택, 새 지도 평가 패치 동일성, X9 진동 기준

| 항목 | 값 |
|---|---|
| 작업 ID | W004 (재시도는 W004b …) |
| 상태 | **승인** — 사용자 계획 개정(외곽만, 앞차 DAgger, 2026-12-15 밤 KST)에 포함 |
| 작성 | 노트북 Claude, 2026-12-15 23:05 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 학습은 하지 않는다. W005a DAgger에 쓸 다음 세 가지를 만든다. |
| | (1) 새 지도 평가 패치(`mzK_patch`)가 예선 지도 Q에서 W001 원본 결과와 같은지 확인한다. |
| | (2) 외곽 경로 K9 방식 교사선 두 개와 교사 하나(`T_out.json`)를 만든다. 교사는 결과를 보기 전에 고정한 규칙으로 고른다. |
| | (3) 외곽 경로에서 X9 dev D1 진동 기준(`osc_limit.json`)과 K9 참고값을 잰다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `6758de7cefbaf9446f2e5af79f1b44a66533ede5` |
| 입력 | 묶음 A `k9_knowhow_pkg_261210.tar.gz`(W001과 같은 파일) |
| | W001 실행 폴더 `~/projects/final_k9map_runs/W001/out/bound_out/path_g_c8_a3_d4.npz`(외곽 8/3/4 랩 하한 경로), `out/q_d1_orig.jsonl` |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9). 교사선 차량 8/3/4(K9 교사선 K3와 같은 방식). 노드 값 해당 없음 |
| 시드 | 교사 점검 301001–301002, dev D1 301901–301903. 판정 시드 3099xx는 쓰지 않는다. |
| 시간 상한 | 75분(벽시계) |
| 자원 상한 | 동시 워커 ≤ 4, 학습 0, GPU 사용 없음, 새 폴더 합계 ≤ 3GB |
| 결과 경로 | 실행 결과 `~/projects/final_k9map_runs/W004/out/` |
| | 보고 `final_k9map/lab/reports/W004.md`, 작은 결과 사본 `final_k9map/lab/reports/W004_files/` |

## 배경(노트북 확인, 2026-12-15 22:50 KST)

- K 평가 코드 일부는 지도 Q에 고정돼 있다.
  - 직선 진동 구간이 "중심선 s 2–13m"(Q 윗직선)로 고정돼 있다.
  - G5 감사(`hj_gate97j.Geo`)가 Q 지도 파일을 이름으로 연다.
  - 그래서 W001 6단계의 새 지도 K9 결과에서 `clr`·감사·진동 값은 믿을 수 없다. 완주 여부와 `min_clearance_m`만 의미가 있다.
- 이번 커밋의 `mzK_patch.py`는 `MZK_MAP`이 있을 때만 해당 함수의 원문을 정확히 치환해 다시 컴파일한다.
  - Q에서는 원래 함수와 같은 값을 낸다. 노트북에서 합성 기록으로 확인했다.
  - 외곽 경로의 직선 구간은 아래 긴 직선 s ≥ 42.2 또는 s ≤ 6.8(약 15.5m)이다.

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only
git merge-base --is-ancestor 6758de7cefbaf9446f2e5af79f1b44a66533ede5 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
export W1=~/projects/final_k9map_runs/W001
tail -1 "$W1/logs/same_qbound.txt"
tail -1 "$W1/logs/same_q_d1.txt"
grep max_abs_diff "$W1/logs/reexport.txt"
ls -l "$W1/out/bound_out/path_g_c8_a3_d4.npz" "$W1/out/q_d1_orig.jsonl"
grep -A4 '^FinalIsland_20261215_out' "$W1/logs/bounds_summary.txt"
uptime
nproc
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 하나라도 아니면 시작하지 않고 보고한다.

- `COMMIT_OK`, 호스트 `[OK]`
- W001 두 비교가 `IDENTICAL`
- `max_abs_diff`가 1e-5 이하
- 두 파일이 있다.
- 외곽 `g_c8_a3_d4` 줄에 `ERROR`가 없다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W004 6758de7cefbaf9446f2e5af79f1b44a66533ede5 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 19여야 한다.

### 2. 환경과 패치 확인(시뮬 없음)

이후 모든 블록은 아래 변수 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W004
export W1=~/projects/final_k9map_runs/W001
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export TOOLS=$RUN/src/final_k9map/tools
export K9TS=$REPO/.local/hj/261208/deploy_1208K/driving_policy_99d_K9_A7_0039m_off.ts
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
export MZK_W=$RUN/out/unused
unset MZK_MAP
mkdir -p "$RUN/out/tline" "$RUN/out/teach" "$RUN/out/dev"
pwd
```

```bash
for M in Qualifying_20261201 FinalIsland_20261215_out; do MZK_MAP=$M "$PY" -c "import os, hj_tsim99da as T, sim, hj_sim97b as H7, hj_sim99da as S, hj_gate97j as G, hj_dev99da as D, mzK_dagger as A, mzK_dev, mzK_tsweep, mzK_select, hj_eval_qual86 as E86; print(os.environ['MZK_MAP'], E86.MAP, round(S.TL,2), [m._MZK_PATCHED['objects'] for m in (sim, H7, S, G)], G.MAPD.name, S.COMBOS['K9'], A.T98.__name__, A.S98.__name__)"; done 2>&1 | tee "$RUN/logs/patch_check.txt"
```

기대 출력은 아래와 같다(노트북 임시 실행 폴더, 2026-12-15 22:55 KST). 다르면 멈추고 보고한다.

```text
Qualifying_20261201 Qualifying_20261201 57.99 [['metrics'], ['osc_metrics'], ['metrics'], ['wobble', 'Geo']] Qualifying_20261201 (8.0, 4.0, 4.0) hj_tsim99da hj_sim99da
FinalIsland_20261215_out FinalIsland_20261215_out 50.9 [['metrics'], ['osc_metrics'], ['metrics'], ['wobble', 'Geo']] FinalIsland_20261215_out (8.0, 4.0, 4.0) hj_tsim99da hj_sim99da
```

### 3. 병렬 1(프로세스 4개): Q 패치 동일성 + 교사선 두 개

블록 전체를 한 셸에서 실행한다. `wait`에서 셋이 모두 끝날 때까지 기다린다.

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/phase1_start.txt"
MZK_MAP=Qualifying_20261201 "$PY" hj_dev99da.py run "$RUN/out/q_d1_patch.jsonl" 2 K9 D1 "K9A7=$K9TS" > "$RUN/logs/q_d1_patch.log" 2>&1 &
echo $! > "$RUN/logs/q_d1_patch.pid"
B=$W1/out/bound_out/path_g_c8_a3_d4.npz
for C1 in 0.02 0.03; do
  T=$RUN/out/tline/out_vm${C1#0.}
  ( MZK_MAP=FinalIsland_20261215_out HJ98_COMBO=K3 HJ98_VMARGIN=0.05,$C1,$B "$PY" hj_tline98a.py "$B" 0.10 0.02 "${T}_lam02.npz" && MZK_MAP=FinalIsland_20261215_out HJ98_COMBO=K3 HJ98_VMARGIN=0.05,$C1,$B "$PY" hj_tline98a.py straight "${T}_lam02.npz" 0.10 "${T}_v07.npz" 0.7 ) > "$RUN/logs/tline_vm${C1#0.}.log" 2>&1 &
  echo $! > "$RUN/logs/tline_vm${C1#0.}.pid"
done
wait
date '+%F %T' > "$RUN/logs/phase1_end.txt"
"$PY" "$TOOLS/same_results.py" "$W1/out/q_d1_orig.jsonl" "$RUN/out/q_d1_patch.jsonl" --ignore ts 2>&1 | tee "$RUN/logs/same_q_d1_patch.txt"
cat "$RUN/out/tline/"*.json | tee "$RUN/logs/tline_summary.txt"
ls -l "$RUN/out/tline/"
```

- 교사선은 K9 교사선(`K3_vmk0.02_v0.7`)과 같은 방식이다.
  - 기준점 여유 = max(10cm, 5cm + c1 × 속도), c1은 0.02와 0.03이다.
  - 곡률 벌점 0.02로 다시 최적화한 뒤, 속도 상한 구간(0.7 × 상한 이상)의 직선을 다듬는다.
- `hp_in`/`hp_out` 값은 Q 직선 구간 기준이라 이 지도에서는 의미가 없다. 그대로 적기만 한다.
- `same_q_d1_patch.txt`가 `IDENTICAL`이 아니면 5단계 이후를 실행하지 않고 보고한다. 이 경우 W005a도 시작하지 않는다.
- 교사선 하나가 실패하면 남은 하나로 계속한다. 아래 `G`에서 실패한 항목만 지운다. 둘 다 실패하면 멈추고 보고한다.

### 4. 교사 1차 점검(워커 4)

- 변형 8개: 교사선 2개 × 계획 감속 계수 fdec0 {0.8, 0.9} × 계획 가속 facc {1.5, 1.75}
  - 나머지 값은 `T_K9da`(Th 0.25, tpv 0.05, lag_adapt tpv, smooth_v 0, ffw_v 0.2, γ 1, vmax 8)와 같다.
- plant 3개(PF, TM, PCtau.06) × 시드 2개 × 3랩으로 잰다.
- X9도 같은 조건으로 함께 돈다.

```bash
cd "$SRC"
export MZK_MAP=FinalIsland_20261215_out
G="{\"path\":{\"vm02\":\"$RUN/out/tline/out_vm02_v07.npz\",\"vm03\":\"$RUN/out/tline/out_vm03_v07.npz\"},\"fdec0\":[0.8,0.9],\"facc\":[1.5,1.75]}"
echo "$G" > "$RUN/out/teach/grid.json"
date '+%F %T' > "$RUN/logs/phase2_start.txt"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_s1.json" K9 PF,TM,PCtau.06 "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" hj_tsim99da.py "$RUN/out/teach/s1.json" 4 3 301001,301002 "$RUN/out/teach/jobs_s1.json" > "$RUN/logs/teach_s1.log" 2>&1
"$PY" mzK_tsweep.py pick "$RUN/out/teach/rank_s1.json" "$RUN/out/teach/s1.json" 2>&1 | tee "$RUN/logs/teach_rank_s1.txt"
date '+%F %T' > "$RUN/logs/phase2_end.txt"
```

### 5. 교사 관문(워커 4): 1차 상위 3개

- 상위 3개와 X9를 8 plant × 시드 2개 × 3랩으로 잰다(워커 3).
- PF 10랩 × 시드 2개도 잰다(워커 1).

```bash
cd "$SRC"
export MZK_MAP=FinalIsland_20261215_out
G=$(cat "$RUN/out/teach/grid.json")
date '+%F %T' > "$RUN/logs/phase3_start.txt"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_all.json" K9 all "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" mzK_tsweep.py filter "$RUN/out/teach/jobs_all.json" "$RUN/out/teach/jobs_gate.json" "$RUN/out/teach/rank_s1.json" 3
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_pfall.json" K9 PF "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" mzK_tsweep.py filter "$RUN/out/teach/jobs_pfall.json" "$RUN/out/teach/jobs_pf10.json" "$RUN/out/teach/rank_s1.json" 3
"$PY" hj_tsim99da.py "$RUN/out/teach/gate.json" 3 3 301001,301002 "$RUN/out/teach/jobs_gate.json" > "$RUN/logs/teach_gate.log" 2>&1 &
echo $! > "$RUN/logs/teach_gate.pid"
"$PY" hj_tsim99da.py "$RUN/out/teach/pf10.json" 1 10 301001,301002 "$RUN/out/teach/jobs_pf10.json" > "$RUN/logs/teach_pf10.log" 2>&1 &
echo $! > "$RUN/logs/teach_pf10.pid"
wait
"$PY" mzK_tsweep.py pick "$RUN/out/teach/pick.json" "$RUN/out/teach/gate.json" "$RUN/out/teach/pf10.json" "$RUN/out/teach/pf10.json" 2>&1 | tee "$RUN/logs/teach_pick.txt"
"$PY" mzK_tsweep.py teacher "$RUN/out/teach/T_out.json" "$RUN/out/teach/jobs_pfall.json" "$RUN/out/teach/pick.json" 2>&1 | tee -a "$RUN/logs/teach_pick.txt"
date '+%F %T' > "$RUN/logs/phase3_end.txt"
```

**교사 선택 규칙**(결과 전 고정, `mzK_tsweep.py pick`):

- 통과 조건(모두 만족):
  - 8 plant × 2시드 × 3랩 16/16 완주
  - PF 10랩 × 2시드 2/2 완주
  - 최소 여유 3cm 이상
  - PF 10랩 `osc_rms`가 같은 시드 X9 값의 1.5배 이하
- 통과한 교사 중 PF 10랩 랩타임이 가장 빠른 것을 고른다.
- 통과한 교사가 없을 때:
  - 완주 수가 가장 많은 것 → 여유 3cm 이상 → PF 랩 순으로 고른다.
  - 결과에 `teacher_rule_not_met`로 표시한다. 그래도 W005a는 진행한다. 교사는 라벨을 만드는 용도이고, 판정은 학생 관문이 한다.

### 6. 외곽 dev 기준(워커 4): X9 진동 기준과 K9 참고

```bash
cd "$SRC"
export MZK_MAP=FinalIsland_20261215_out
date '+%F %T' > "$RUN/logs/phase4_start.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/base_d1.jsonl" 4 K9 D1 "X9=$X9TS" "K9A7=$K9TS" > "$RUN/logs/dev_base.log" 2>&1
"$PY" hj_dev99da.py table "$RUN/out/dev/base_d1.jsonl" --md "$RUN/out/dev/base_d1.md"
"$PY" mzK_select.py osc "$RUN/out/dev/base_d1.jsonl" "$RUN/out/dev/osc_limit.json" X9 2>&1 | tee "$RUN/logs/osc_limit.txt"
date '+%F %T' > "$RUN/logs/phase4_end.txt"
```

- X9가 외곽에서 완주하지 못해 진동 값이 없으면 `osc_limit.json`이 만들어지지 않는다(`[STOP]` 출력).
  - 그때는 그 사실과 X9 실패 위치를 보고하고 W005a를 시작하지 않는다.
  - 노트북이 기준을 다시 정한다.

### 7. 마무리와 결과 사본

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN"
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W004_files
mkdir -p "$D"
cp "$RUN/out/tline/"* "$RUN/out/teach/"*.json "$RUN/out/dev/"* "$RUN/out/q_d1_patch.jsonl" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
du -sh "$D"
```

`W004_files`가 20MB를 넘으면 `s1.json`·`gate.json`·`pf10.json`은 빼고 크기를 보고한다.

## 통과 기준

- 0–2단계: `COMMIT_OK`, 호스트 `[OK]`, `overlay_added` 19, `patch_check.txt`가 기대 출력과 같다.
- **`same_q_d1_patch.txt`가 `IDENTICAL`이다(가장 중요).**
- 교사선 하나 이상이 생겼다. 각 교사선의 `lap_out`, `infeasible`, `body_clr_min`을 보고한다.
- `T_out.json`이 생겼다. 선택 규칙 종류(통과 / `teacher_rule_not_met`)를 보고한다.
- `osc_limit.json`이 생겼다.
- `MANIFEST_OK`가 나온다.

W005a는 위 기준을 모두 만족할 때만 시작한다. 연구실 시작 프롬프트의 자동 진행 규칙에 따른다.

## 중단 기준

- 0단계 조건이나 `patch_check.txt`가 다르면 즉시 멈춘다.
- `same_q_d1_patch.txt`가 `IDENTICAL`이 아니면 4단계 이후를 하지 않는다. 차이 전체를 보고한다.
- 교사 1차 점검에서 8개 교사의 완주가 모두 0이면 멈추고 보고한다.
- 75분을 넘으면 다음 순서를 따른다.
  1. 실행 중인 자기 프로세스만 PID 파일로 멈춘다.
  2. 결과를 보고한다.
  3. 멈춘 단계는 다시 하지 않는다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- 0단계 자원 출력 전문
- 로그 전문:
  - `patch_check.txt`, `same_q_d1_patch.txt`, `tline_summary.txt`
  - `teach_rank_s1.txt`, `teach_pick.txt`, `osc_limit.txt`
- `base_d1.md` 표
- 교사 표: 변형별 완주 수, 최소 여유, PF 랩, osc, 실패 위치(`end_s`)
  - 1차는 `rank_s1.json`, 관문은 `pick.json`에서 가져온다.
- 고른 교사(`T_out.json`의 name과 tp)
- 단계별 시작·종료 시각, 10랩 에피소드 벽시계 시간 범위
- `W004_files/`를 커밋한다.

## 하지 않는 것

- 학습(DAgger·SAC), 패키지 설치, 실행 폴더 `src/` 수정
- 교사 변형 추가, 선택 규칙 변경. 규칙대로 나온 결과를 그대로 보고한다.
- W001 실행 폴더 수정(읽기만 한다)
