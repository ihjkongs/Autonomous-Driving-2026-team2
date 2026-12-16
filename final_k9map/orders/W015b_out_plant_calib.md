# W015b — 실차 3결과(상한 2·3·5)로 시뮬 차량 모델 보정, 보정 모델에서 상한·조향 연동 감속 선택, 재출발 시험

| 항목 | 값 |
|---|---|
| 작업 ID | W015b |
| 상태 | 승인(사용자, 2026-12-16 10:5x KST 계획 승인 "실차 결과 반영 계획" 4a: "맞지 않으면 상한 2·3 녹화를 합쳐 차량 모델을 다시 맞추고, 시작 전 지시서만 고친다" + 11:0x "알아서 잘좀 해보자"). 시뮬 평가만 한다. 배포 코드·Jetson·실차 설정은 바꾸지 않는다 |
| 작성 | 노트북 Claude, 2026-12-16 11:16 KST(W013 끝남, W015 보고 11:15 도착 직후) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W015 c1에서 B는 R16a·R16b 차량 모델의 모든 상한(2.0 포함)에서 헤어핀에 부딪혔다. 하지만 실차 B 상한 2는 접촉 0으로 5바퀴를 돌았다(10:48 녹화). 실차 3결과를 재현하는 차량 모델을 고른다(A). 그 모델에서 코드 변경 없는 상한과 조향 연동 감속 조합을 고른다(B). 서 있다가 출발할 때 근접 정지가 풀리지 않는 현장 문제를 시뮬로 재현하고 수정 후보를 비교한다(C) |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 **`0be05e0d1245b5c0e35c3f4c334f2304f322d138`**. 2162a5d(W015)에 시뮬 전용 새 파일 `mzK_calib.py` 하나만 더했다(`overlay_added` 25). `mzK_opp`·`mzK_steercap`·`mzK_closestop`·`mzK_slow`는 같다 |
| 입력 | 실행 폴더 사본 `$RUN/src/final_k9map/deploy/models/final_out_B_S_r7.ts`(SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`) |
| 학습 조합 / 노드 값 | K9 판정형에서 **가속 4·감속 7**(실차 녹화 a4_d7과 같게, 정책 제한기와 차량 `lon` 모두). 상한(`limit`)만 바꾼다. A·B는 근접 정지 없음(단독), C는 근접 정지 변형 |
| 시드 | dev 301951–301953(A·B 5랩), 301951(C). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 60분(벽시계). 예상: A 105회, B 차량 모델 하나당 57회, C 약 765회(8초짜리). 워커 2면 약 40–50분, 워커 4면 약 25분 |
| 자원 상한 | **W015가 끝난 뒤 시작한다**(`final_k9map/lab/reports/W015.md`가 있어야 함). W013이 돌고 있으면 시뮬 워커 2, 끝났으면 워커 4. W013은 멈추지 않는다. GPU 안 씀, 새 폴더 합계 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W015b/out/`, 보고 `final_k9map/lab/reports/W015b.md`, 결과 사본 `final_k9map/lab/reports/W015b_files/` |

## 배경(노트북, 2026-12-16 11:3x KST, `review/field_20261216/CAP2_RESTART.md`)

- **곡률 모델은 맞다.** 녹화 6개(상한 2 포함)로 다시 맞추면 k 1.178, b −0.011, Ku 0.148이다. 상한 2의 강한 조향 구간에서 실측/예측은 1.04다. 횡가속도 포화 꼴은 더 낫지 않았다.
- **속도 손실이 빠져 있었다.** 실차의 지면 속도/명령은 |u| < 0.25에서 1.03–1.06배인데, |u| ≥ 0.38에서는 1.00–1.02배로 떨어진다(상한 2·3). 시뮬은 `s` 1.07로 늘 같아서 헤어핀을 5–7% 빨리 돈다. 그만큼 최소 반지름이 약 5% 커진다.
- 후보 차량 모델(`mzK_calib.PLANTS`, PF 기반: `steer_delay` 0, `steer_tau` 0.04, act real):

| 후보 | k | b | Ku | s | 강한 조향 속도 손실 |
|---|---|---|---|---|---|
| C1 | 1.18 | −0.011 | 0.148 | 1.00 | 없음 |
| C2 | 1.18 | −0.011 | 0.148 | 1.05 | \|u\| 0.25→0.40에서 1→0.955 |
| C3 | 1.18 | −0.011 | 0.12 | 1.00 | 없음 |
| C4 | 1.18 | −0.011 | 0.12 | 1.05 | 있음 |
| C5 | 1.18 | −0.011 | 0.10 | 1.00 | 없음 |
| C6 | 1.18 | −0.011 | 0.10 | 1.05 | 있음 |
| C7 | 1.03 | +0.019 | 0.111 | 1.00 | 없음 |

- 재출발 문제(실차 12/16 상한 2 마지막):
  - s 뒤 l을 세 번 눌렀지만 매번 0.07초 만에 `Close-range stop engaged`가 걸렸다.
  - 서 있는 B가 왼쪽 0.37rad를 명령해 휜 정지 상자가 왼쪽 0.57m 벽에 닿았다. 속도 0이라 작동 조건이 참이고, 움직이지 않으니 풀리지 않았다.
  - 노드 수정 후보(`review/closestop_startstraight.patch`, 미적용)는 속도가 1.0m/s에 이를 때까지 상자를 직선으로 둔다. 하지만 녹화로는 "출발한 뒤 다시 걸리는지"를 볼 수 없어 C단계로 확인한다.

## 판단 규칙(결과 전 고정, 코드 `mzK_calib.match`·`pick`·`restart_table`)

- **A `match`:** 후보마다(오류 회차는 빼고, 시드 3개)
  - a) B 상한 2.0: 모든 회차 5랩 완주, 최소 여유 3cm 이상(실차: 접촉 0)
  - b) B 상한 3.0: 2회 이상 충돌 또는 여유 3cm 미만(실차: 헤어핀 접촉 13회)
  - c) B 상한 5.0: 2회 이상 충돌(실차: 충돌 후 정지)
  - 판정
    - a·b·c를 모두 만족하는 후보가 있으면 `CALIB_MATCH`다.
    - 없으면 a를 만족하는 후보 가운데 b의 실패 회차가 가장 많은 후보를 `CALIB_FALLBACK`로 고른다.
    - a를 만족하는 후보가 하나도 없으면 `CALIB_NONE`이다(B 생략).
  - 고른 후보는 `match.txt.plants.json`에 저장된다.
- **B `pick`:** 고른 모든 차량 모델에서 조건을 만족하는 (상한, 변형)을 고른다.
  - 조건: 모든 회차 5랩 완주, 오류 0, 최소 여유 3cm 이상
  - 순위: 모델별 랩 중앙값(2–5랩) 중 느린 값이 짧은 순
  - `FIELD_PICK_NOCODE`(변형 없음, 실차 `--speed`만 바꿈)와 `FIELD_PICK_SC`(조향 연동 감속, 노드 패치 필요)를 따로 낸다.
  - 변형 값은 W015와 같다(`sc16`, `sc18`, `sc20`, `sc18n`, `sc20n`).
- **C `restart_table`:** 차량 모델 C1, B 상한 2.0으로 트랙 중심선 위에서 출발한다.
  - 출발 자리: 1.0m 간격 × 옆 위치 −0.2/0/+0.2m, 방향은 트랙 접선
  - 8초 동안 다음을 센다.
    - `locked`: 충돌 없이 1m 미만 진행
    - `protective`: 같은 자리에서 정지 없음(`off`)이면 충돌한 경우
    - `false`: `off`는 1m 이상 문제없이 간 경우
  - 변형: `off`(정지 없음), `cs0`(지금 규칙), `ssv10`(속도 1.0m/s까지 직선 상자 = 패치), `ssm05`·`ssm10`(이동 0.5·1.0m까지 직선 상자)
  - `RESTART_BEST`: 충돌이 `cs0`보다 많지 않은 변형 가운데 `false`가 가장 적은 것. 같으면 `locked`가 적은 것, 그다음 위 순서다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W015b_out_plant_calib.md
git merge-base --is-ancestor 0be05e0d1245b5c0e35c3f4c334f2304f322d138 HEAD && echo COMMIT_OK
git diff --quiet 2162a5dd9249bef9d5afe6dd1a6cce285a74ea01 0be05e0d1245b5c0e35c3f4c334f2304f322d138 -- final_k9map/overlay/files/src/f1tenth/mzK_opp.py final_k9map/overlay/files/src/f1tenth/mzK_steercap.py final_k9map/overlay/files/src/f1tenth/mzK_closestop.py final_k9map/overlay/files/src/f1tenth/mzK_slow.py && echo SIM_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W015.md && echo W015_DONE
kill -0 "$(cat ~/projects/final_k9map_runs/W013/logs/r1.pid 2>/dev/null)" 2>/dev/null && echo W013_RUNNING || echo W013_NOT_RUNNING
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `SIM_SAME`, 호스트 `[OK]`, `W015_DONE`
- `W015_DONE`이 없으면 시작하지 않고 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- `W013_RUNNING`이면 `WK=2`, 아니면 `WK=4`로 한다. **W013은 멈추지 않는다.**
- `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W015b 0be05e0d1245b5c0e35c3f4c334f2304f322d138 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **25**여야 한다.

### 2. 환경, 작업 목록, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다. `WK`는 0단계에서 정한 값이다.

```bash
export RUN=~/projects/final_k9map_runs/W015b
export PY=$HOME/venv/final/bin/python
export WK=2
export BX=$RUN/src/final_k9map/deploy/models/final_out_B_S_r7.ts
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out"
sha256sum "$BX" | tee "$RUN/logs/model_sha.txt"
cd "$SRC"
"$PY" -c "import mzK_calib as C; print(C.PLANTS, C.CALIB_LIMITS, C.FIELD_NONE, C.FIELD_SC, C.FIELD_SC_LIMITS, C.ACC, C.DEC, list(C.RESTART_VARIANTS), C.LATS, C.S_STEP, C.RESTART_PLANT, C.RESTART_LIMIT)" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" mzK_calib.py jobs_calib "$RUN/out/jobs_A.json" "B=$BX" 2>&1 | tee "$RUN/logs/jobs.txt"
"$PY" mzK_calib.py jobs_restart "$RUN/out/jobs_C.json" "B=$BX" 2>&1 | tee -a "$RUN/logs/jobs.txt"
"$PY" -c "import json; J=[j for j in json.load(open('$RUN/out/jobs_A.json')) if j['label']=='C2|B@L2.0@none|none']; json.dump(J, open('$RUN/out/jobs_smokeA.json','w')); C=json.load(open('$RUN/out/jobs_C.json')); K=[j for j in C if j['s0']==0.0 and j['lat']==0.0 and j['label'].split('|')[2] in ('cs0','ssm05')]; json.dump(K, open('$RUN/out/jobs_smokeC.json','w')); print(len(J), len(K))"
"$PY" mzK_calib.py run "$RUN/out/smokeA.json" 1 1 301951 "$RUN/out/jobs_smokeA.json" 2>&1 | tee "$RUN/logs/smoke.txt"
"$PY" mzK_calib.py run_restart "$RUN/out/smokeC.json" 2 301951 "$RUN/out/jobs_smokeC.json" 2>&1 | tee -a "$RUN/logs/smoke.txt"
```

- 모델 SHA256이 위 표와 같아야 한다.
- `env_check.txt` 첫 항목이 `{'C1': {'k': 1.18, 'b': -0.011, 'Ku': 0.148, 's': 1.0}, 'C2': {'k': 1.18, 'b': -0.011, 'Ku': 0.148, 's': 1.05, 'loss': 0.955}, ...`이고 `4.0 7.0`이 있다.
- `jobs.txt` 첫 줄 기대값: `35 jobs ['C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7'] [2.0, 2.2, 2.5, 3.0, 5.0] ['B'] acc/dec 4.0 7.0`
- 둘째 줄은 `... jobs ['off', 'cs0', 'ssv10', 'ssm05', 'ssm10'] poses N track L`이다. 본선 지도(약 50.9m)면 N 153, 작업 765개다.
  - 노트북은 본선 지도 사본이 없어 기본 지도(58.0m, 174자리, 870개)로 생성만 확인했다.
  - N = 3 × ⌈L⌉인지 본다.
- 작동 확인: `smoke.txt`가 `done 1 runs ... errors 0`, `done 2 runs ... errors 0`이어야 계속한다. `Traceback`이나 오류가 있으면 멈추고 전문을 보고한다.

### 3. A: 차량 모델 보정(105회, 5랩) → 먼저 push

```bash
cd "$SRC"
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W015b_files
mkdir -p "$OUTF/early_A"
date '+%F %T' > "$RUN/logs/run_start.txt"
"$PY" mzK_calib.py run "$RUN/out/res_A.json" "$WK" 5 301951,301952,301953 "$RUN/out/jobs_A.json" > "$RUN/logs/run_A.log" 2>&1
date '+%F %T' >> "$RUN/logs/run_parts.txt"; echo "A $(head -1 "$RUN/logs/run_A.log")" >> "$RUN/logs/run_parts.txt"
"$PY" mzK_calib.py table "$RUN/out/table_A.txt" "$RUN/out/res_A.json"
"$PY" mzK_calib.py match "$RUN/out/match.txt" "$RUN/out/res_A.json"
cp "$RUN/out/table_A.txt" "$RUN/out/match.txt" "$RUN/out/match.txt.plants.json" "$RUN/out/res_A.json" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$OUTF/early_A/"
```

- **A가 끝나면 바로** `W015b_files/early_A/`를 커밋·push한다(보고 본문은 나중에). 노트북이 이 결과로 다음 학습 지시서를 정한다.

### 4. B: 보정 모델에서 상한·조향 연동 감속(5랩)

```bash
cd "$SRC"
"$PY" mzK_calib.py jobs_field "$RUN/out/jobs_B.json" "$RUN/out/match.txt.plants.json" "B=$BX" 2>&1 | tee -a "$RUN/logs/jobs.txt"; echo "jobs_field exit ${PIPESTATUS[0]}" | tee -a "$RUN/logs/jobs.txt"
test -s "$RUN/out/jobs_B.json" && "$PY" mzK_calib.py run "$RUN/out/res_B.json" "$WK" 5 301951,301952,301953 "$RUN/out/jobs_B.json" > "$RUN/logs/run_B.log" 2>&1
date '+%F %T' >> "$RUN/logs/run_parts.txt"; echo "B $(head -1 "$RUN/logs/run_B.log" 2>/dev/null)" >> "$RUN/logs/run_parts.txt"
"$PY" -c "import json, os; R=[r for f in ('res_A.json','res_B.json') if os.path.exists('$RUN/out/'+f) for r in json.load(open('$RUN/out/'+f))['results']]; json.dump(dict(results=R), open('$RUN/out/res_AB.json','w')); print(len(R))"
"$PY" mzK_calib.py table "$RUN/out/table_AB.txt" "$RUN/out/res_AB.json"
"$PY" mzK_calib.py pick "$RUN/out/pick.txt" "$RUN/out/res_AB.json" "$RUN/out/match.txt.plants.json"
```

- `jobs_field exit 3`(`NO_PLANTS`)이면 B를 건너뛰고 C로 간다. `pick.txt`는 `QUALIFIED 0 of 0`이 된다.
- W013이 끝났으면 B·C는 `WK=4`로 바꿔도 된다(바꾼 시각을 보고).

### 5. C: 재출발 시험(약 765회, 각 8초)

```bash
cd "$SRC"
"$PY" mzK_calib.py run_restart "$RUN/out/res_C.json" "$WK" 301951 "$RUN/out/jobs_C.json" > "$RUN/logs/run_C.log" 2>&1
date '+%F %T' >> "$RUN/logs/run_parts.txt"; echo "C $(head -1 "$RUN/logs/run_C.log")" >> "$RUN/logs/run_parts.txt"
"$PY" mzK_calib.py restart_table "$RUN/out/restart.txt" "$RUN/out/res_C.json"
date '+%F %T' > "$RUN/logs/run_end.txt"
```

### 6. 결과 사본

```bash
cp "$RUN/out/table_A.txt" "$RUN/out/table_AB.txt" "$RUN/out/match.txt" "$RUN/out/match.txt.plants.json" "$RUN/out/pick.txt" "$RUN/out/restart.txt" "$RUN/out/res_AB.json" "$RUN/out/res_C.json" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$OUTF/"
du -sh "$RUN" "$OUTF"
```

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `match.txt`에 `PLANT` 7줄과 `CALIB_MATCH`·`CALIB_FALLBACK`·`CALIB_NONE` 중 한 줄이 있다.
- `pick.txt`에 `FIELD_PICK_NOCODE`, `FIELD_PICK_SC`, `QUALIFIED` 줄이 있다(B를 건너뛰었으면 그 사실).
- `restart.txt`에 `VARIANT` 5줄과 `RESTART_BEST` 줄이 있다.
- 오류 회차 수를 보고한다(0이 아니면 첫 오류의 끝 40줄).

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 60분을 넘으면 진행 중인 단계만 끝내고(또는 자기 프로세스만 멈추고) 그때까지의 결과로 보고한다. A는 반드시 먼저 낸다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만), 사용한 `WK`와 W013 상태
- `env_check.txt`, `jobs.txt`, `smoke.txt`, `model_sha.txt`, `run_parts.txt` 전문
- `match.txt`, `pick.txt`, `restart.txt` 전문, `table_AB.txt` 전문
- 벽시계, 안 된 것과 미검증 항목
- `W015b_files/`를 커밋한다(`early_A/`는 A 직후 먼저)

## 하지 않는 것

- W013과 다른 실행 폴더 수정·종료(읽기만 한다), 기존 모델 파일 덮어쓰기
- 결과를 보고 차량 모델 값, 변형 값, 상한, 시드, 판단 규칙을 바꾸는 것
- `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
