# W015 — 실제 차 조향 모델(R16a·R16b)로 B·X9·A2 상한별 단독 5랩과 조향 연동 감속 평가

| 항목 | 값 |
|---|---|
| 작업 ID | W015 |
| 상태 | 승인(사용자, 2026-12-16 05:3x KST "오전 11시까지는 기존처럼 자동화로 계속 뭔가 작업하면서 높은 성능의 모델을 만들도록" + 10:2x 실차 녹화 "가져옴. 분석해봐"). 시뮬 평가만 한다. 배포 코드·Jetson·실차 설정은 바꾸지 않는다 |
| 작성 | 노트북 Claude, 2026-12-16 10:38 KST(W013 실행 중) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차(오늘 10:11·10:14)에서 B가 상한 3이면 헤어핀 출구에서 랩마다 2번 앞 모서리를 스쳤다. 상한 5에서는 박고 멈췄다. 노트북 분석(`review/field_20261216/ANALYSIS.md`)으로 확인한 원인: 실제 차는 관문 차량 모델 8개 모두보다 덜 돈다. 실제 차 모델을 시뮬에 넣어 (1) 코드 변경 없이 완주하는 상한, (2) 조향 연동 감속(`mzK_steercap`)으로 더 빠르게 완주하는 조합을 찾는다 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 **`2162a5dd9249bef9d5afe6dd1a6cce285a74ea01`**. a9231af(W014b)에 새 파일 `mzK_steercap.py` 하나만 더했다(`overlay_added` 24). 다른 시뮬 파일은 같다 |
| 입력 | 실행 폴더 사본 `$RUN/src/final_k9map/deploy/models/`의 B `final_out_B_S_r7.ts`(SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`), X9 `final_out_X9_X9.ts`(`02a3cf022bc43dca3caf03c6d2aa3d9abb294ecbbcf84b6e65b5add524458c02`), A2 `final_out_A2_S_r7.ts`(`f2510afb94b5614a2d0dd58401ae2c0e60955ee177ec777d6e337b5126011cdb`) |
| 학습 조합 / 노드 값 | K9(가속 4·감속 4) 판정형. 상한(`limit`)만 바꾼다. 근접 정지·사전 감속 없음(단독, `stop=None`) |
| 시드 | dev 301951–301953, 5랩. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 45분(벽시계). 예상: 198회, 워커 4면 약 12–15분, 워커 2면 약 25–30분 |
| 자원 상한 | **W013이 돌고 있으면 시뮬 워커 2**(W013은 멈추지 않는다), W013이 끝났으면 워커 4. GPU 안 씀, 새 폴더 합계 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W015/out/`, 보고 `final_k9map/lab/reports/W015.md`, 결과 사본 `final_k9map/lab/reports/W015_files/` |

## 배경(노트북, 2026-12-16 10:35 KST)

- 실차 녹화 5개(예선 K9 12/14, 838 12/15, 측량 12/15, B 상한 3·5 오늘)에서 LiDAR 프레임 정합으로 실제 회전율을 구했다. `κ·L = tan(k·u + b) / (1 + Ku·v²)`(v 지면 속도)를 맞췄다.

| 차량 모델 | k | b | Ku | 근거 |
|---|---|---|---|---|
| PF(지금 판정) | 1.30 | −0.025 | 0.09 | 관문 8개 모두 k ≥ 1.12, Ku ≤ 0.09 |
| **R16a** | 1.18 | −0.011 | 0.151 | 녹화 4개 합(측량·K9·838·B 상한 3) |
| **R16b** | 1.03 | +0.019 | 0.111 | 오늘 B 녹화 2개만 |

- 나머지 값(`steer_delay` 0, `steer_tau` 0.04, `s` 1.07)은 PF와 같다.
- 조향 끝 최소 반지름: 지면 2.0m/s에서 실제 0.81–0.85m, PF 0.66m. 헤어핀 중심선 반지름은 0.79–0.93m다. 실차 상한 3 접촉은 바퀴 2.16–2.47m/s에서 13회 났다.
- 조향 연동 감속 규칙(`mzK_steercap.SteerCap`): |조향| ≤ u0이면 그대로, u0–u1 사이는 vtop에서 vmin으로 직선, u1 이상은 vmin. 최근 `hold`초의 최소 상한을 쓴다. 정책 출력 뒤, 속도 제한기 앞에 둔다(`mzK_slow`와 같은 감싸기).

| 변형 | u0 | u1 | vtop | vmin | hold |
|---|---|---|---|---|---|
| `sc18` | 0.30 | 0.42 | 3.0 | 1.8 | 0.6 |
| `sc16` | 0.30 | 0.42 | 3.0 | 1.6 | 0.6 |
| `sc18n` | 0.36 | 0.45 | 3.0 | 1.8 | 0.6 |
| `sc20n` | 0.36 | 0.45 | 3.0 | 2.0 | 0.6 |

## 작업 묶음(결과 전 고정, 실행 순서대로)

| 묶음 | 운전자 | 차량 모델 | 상한 | 변형 | 작업 수 |
|---|---|---|---|---|---|
| c1 | B | R16a, R16b | 2.0, 2.2, 2.5, 3.0, 4.0, 5.0 | none | 12 |
| c2 | B | R16a, R16b | 3.0, 4.0, 5.0, 8.0 | sc18, sc18n, sc20n, sc16 | 32 |
| c4 | B | PF | 3.0, 8.0 | none, sc18n, sc20n | 6 |
| c3 | X9, A2 | R16a, R16b | 2.0, 2.5, 3.0, 4.0 | none | 16 |

- 작업 66개 × 시드 3 = 198회, 각 5랩.
- 판단 규칙은 `mzK_steercap.pick`(결과 전 고정)이다.
  - `PLANT_CHECK`: B 상한 3과 5(변형 없음)가 실제 차 모델에서 벽에 닿거나 여유 3cm 미만이면 `consistent`(실차와 맞음)다. 아니면 `too_good`(아직 낙관적)이다.
  - `REAL_PICK`: 두 실제 차 모델 모두에서 모든 회차 완주, 벽 0, 오류 0, 최소 여유 3cm 이상인 조합 가운데, 두 모델 랩 중앙값(2–5랩) 중 느린 값이 가장 짧은 순으로 3개를 고른다. 변형 없음(`NOCODE`)과 조향 연동 감속(`SC`)을 따로 낸다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W015_out_real_plant_eval.md
git merge-base --is-ancestor 2162a5dd9249bef9d5afe6dd1a6cce285a74ea01 HEAD && echo COMMIT_OK
git diff --quiet a9231af132846670519b2ffdd3f0dfa10283f7ab 2162a5dd9249bef9d5afe6dd1a6cce285a74ea01 -- final_k9map/overlay/files/src/f1tenth/mzK_opp.py final_k9map/overlay/files/src/f1tenth/mzK_slow.py final_k9map/overlay/files/src/f1tenth/mzK_closestop.py && echo SIM_SAME
bash final_k9map/tools/host_guard.sh
kill -0 "$(cat ~/projects/final_k9map_runs/W013/logs/r1.pid 2>/dev/null)" 2>/dev/null && echo W013_RUNNING || echo W013_NOT_RUNNING
ls final_k9map/lab/reports/W013.md 2>/dev/null
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `SIM_SAME`, 호스트 `[OK]`
- `W013_RUNNING`이면 `WK=2`, `W013_NOT_RUNNING`이면 `WK=4`로 한다. **W013은 멈추지 않는다.** W013 외의 다른 작업이 CPU 2코어 이상을 계속 쓰면 시작하지 않고 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W015 2162a5dd9249bef9d5afe6dd1a6cce285a74ea01 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **24**여야 한다.

### 2. 환경, 작업 목록, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다. `WK`는 0단계에서 정한 값이다.

```bash
export RUN=~/projects/final_k9map_runs/W015
export PY=$HOME/venv/final/bin/python
export WK=2
export MD=$RUN/src/final_k9map/deploy/models
export BX=$MD/final_out_B_S_r7.ts X9=$MD/final_out_X9_X9.ts A2=$MD/final_out_A2_S_r7.ts
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out"
sha256sum "$BX" "$X9" "$A2" | tee "$RUN/logs/model_sha.txt"
cd "$SRC"
"$PY" -c "import mzK_steercap as SC, mzK_opp as O; print(SC.DEFAULT, sorted(SC.VARIANTS), SC.REAL_PLANT_PARAMS, O.H.GATE['PF'])" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" mzK_steercap.py jobs "$RUN/out/jobs_c1.json" R16a,R16b 2.0,2.2,2.5,3.0,4.0,5.0 "B=$BX" 2>&1 | tee "$RUN/logs/jobs.txt"
"$PY" mzK_steercap.py jobs "$RUN/out/jobs_c2.json" R16a,R16b 3.0,4.0,5.0,8.0 "B=$BX" SC=sc18,sc18n,sc20n,sc16 2>&1 | tee -a "$RUN/logs/jobs.txt"
"$PY" mzK_steercap.py jobs "$RUN/out/jobs_c4.json" PF 3.0,8.0 "B=$BX" SC=none,sc18n,sc20n 2>&1 | tee -a "$RUN/logs/jobs.txt"
"$PY" mzK_steercap.py jobs "$RUN/out/jobs_c3.json" R16a,R16b 2.0,2.5,3.0,4.0 "X9=$X9" "A2=$A2" 2>&1 | tee -a "$RUN/logs/jobs.txt"
"$PY" -c "import json; J=[j for f in ('c1','c2') for j in json.load(open('$RUN/out/jobs_%s.json' % f)) if j['label'] in ('R16b|B@L3.0@none|none','R16b|B@L4.0@sc18n|none')]; print([j['label'] for j in J]); json.dump(J, open('$RUN/out/jobs_smoke.json','w'))"
"$PY" mzK_steercap.py run "$RUN/out/smoke.json" 2 1 301951 "$RUN/out/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke.txt"
```

- 모델 SHA256 3개가 위 표와 같아야 한다.
- `env_check.txt`에 `'R16a': {'k': 1.18, 'b': -0.011, 'Ku': 0.151}`, `'R16b': {'k': 1.03, 'b': 0.019, 'Ku': 0.111}`가 있고 변형 목록이 `['none', 'sc16', 'sc18', 'sc18h0', 'sc18n', 'sc18w', 'sc20', 'sc20n']`이다.
- `jobs.txt` 기대 출력(노트북에서 같은 코드로 작업 생성만 확인했다. 노트북에는 본선 지도 사본이 없어 `MZK_MAP` 없이 확인했다. 작업 내용은 지도와 무관하다):

```text
12 jobs ['R16a', 'R16b'] [2.0, 2.2, 2.5, 3.0, 4.0, 5.0] ['B'] ['none']
32 jobs ['R16a', 'R16b'] [3.0, 4.0, 5.0, 8.0] ['B'] ['sc18', 'sc18n', 'sc20n', 'sc16']
6 jobs ['PF'] [3.0, 8.0] ['B'] ['none', 'sc18n', 'sc20n']
16 jobs ['R16a', 'R16b'] [2.0, 2.5, 3.0, 4.0] ['X9', 'A2'] ['none']
```

- 작동 확인: `smoke.txt`가 `done 2 runs ... errors 0`이어야 계속한다. `Traceback`이나 `errors 1` 이상이면 멈추고 전문을 보고한다.

### 3. 실행(워커 `WK`, 198회)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/run_start.txt"
for C in c1 c2 c4 c3; do
  "$PY" mzK_steercap.py run "$RUN/out/res_$C.json" "$WK" 5 301951,301952,301953 "$RUN/out/jobs_$C.json" > "$RUN/logs/run_$C.log" 2>&1
  date '+%F %T' >> "$RUN/logs/run_parts.txt"; echo "$C $(head -1 "$RUN/logs/run_$C.log")" >> "$RUN/logs/run_parts.txt"
done
"$PY" -c "import json, glob; R=[r for f in sorted(glob.glob('$RUN/out/res_c*.json')) for r in json.load(open(f))['results']]; json.dump(dict(results=R), open('$RUN/out/res_all.json','w')); print(len(R))"
date '+%F %T' > "$RUN/logs/run_end.txt"
```

- 묶음 하나가 끝날 때마다 `run_parts.txt`를 확인한다. `errors`가 0이 아니면 그 로그 끝 40줄을 보고에 넣는다(멈추지 않는다).
- W013이 끝나도 진행 중인 묶음의 워커 수는 바꾸지 않는다. 남은 묶음은 `WK=4`로 바꿔도 된다(바꾼 시각을 보고).
- 45분에 가까워지면 진행 중인 묶음만 끝내고, 그때까지의 결과로 4단계를 한다.
- **`c1`이 끝나면 바로** 아래 4단계의 표·판단을 `res_c1.json`만으로 한 번 실행하고, `W015_files/early_c1/`로 커밋·push한다. 현장에서 기다리고 있다.

### 4. 표, 판단, 결과 사본

```bash
cd "$SRC"
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W015_files
mkdir -p "$OUTF"
"$PY" mzK_steercap.py table "$RUN/out/table.txt" "$RUN/out/res_all.json"
"$PY" mzK_steercap.py pick "$RUN/out/pick.txt" "$RUN/out/res_all.json"
cp "$RUN/out/table.txt" "$RUN/out/pick.txt" "$RUN/out/res_all.json" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$OUTF/"
du -sh "$RUN" "$OUTF"
```

- `c1`만 먼저 낼 때는 `res_all.json` 자리에 `res_c1.json`을 쓰고 결과를 `$OUTF/early_c1/`에 둔다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `res_all.json`에 198회가 있고 오류가 0이다(오류가 있으면 수를 보고).
- `pick.txt`에 `PLANT_CHECK` 4줄, `REAL_PICK_NOCODE`, `REAL_PICK_SC`, `QUALIFIED` 줄이 있다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 45분을 넘으면 자기 프로세스만 멈추고, 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만), 사용한 `WK`와 W013 상태
- `env_check.txt`, `jobs.txt`, `smoke.txt`, `model_sha.txt`, `run_parts.txt` 전문
- `table.txt`, `pick.txt` 전문
- `PLANT_CHECK`가 `too_good`이면 그 사실을 맨 위에 적는다
- 벽시계, 안 된 것과 미검증 항목
- `W015_files/`를 커밋한다

## 하지 않는 것

- W013과 다른 실행 폴더 수정·종료(읽기만 한다), 기존 모델 파일 덮어쓰기
- 결과를 보고 차량 모델 값, 변형 값, 상한, 시드, 판단 규칙을 바꾸는 것
- `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
