# W008 — 외곽 2대 판정(앞차 시나리오 11개 × 근접 정지 있음/없음)

| 항목 | 값 |
|---|---|
| 작업 ID | W008 |
| 상태 | **승인** — PLAN 3·4절(W008 행, 시나리오와 판정 기준은 결과 전에 고정) |
| 작성 | 노트북 Claude, 2026-12-16 00:20 KST. **02:39 KST 개정(시작 전): W005b2 `choice`·`choice_osc`가 모두 null이라 W007에 B가 없다. 2b단계(B 보충 판정)와 선택 규칙의 "최선" 단계를 추가했다. 시간 상한 100 → 130분** |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W007 계약을 통과한 B(W005b2)와 A2(W005c)를 앞차가 있는 판정 시나리오로 잰다. W007에 B가 없으면 2b단계에서 W005b2 학생 하나를 B로 보충 판정한다. |
| | 노드에 넣을 LiDAR 근접 정지(`mzK_closestop`, `stop=lidar`)를 켠 경우와 끈 경우(`none`)를 같은 시드로 비교한다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `48beeafb9b4250191c0d0417d4b39cdf72edc985`(W007과 같음) |
| 입력 | W007 `targets.txt`·`contract.json`·`judge.json`, W004b `osc_limit.json`, W005b2 `out/opp/dev_gate.json`·`out/dev/rank_d1.json`·`out/dagger/dOpp/ts/`(2b단계) |
| 시드 | 2대 판정 309941–309942(학습·선택에 쓴 적 없음), 3랩. 2b단계 단독 판정은 W007과 같은 `judge` 시드(D1 309901–05, D2 309911–13, TM6 309921–26) |
| 시간 상한 | 130분(벽시계). 2b단계 약 15분 포함 |
| 자원 상한 | 시뮬 워커 4, GPU 안 씀, 새 폴더 합계 ≤ 2GB |
| 결과 경로 | `~/projects/final_k9map_runs/W008/out/` |
| | 보고 `final_k9map/lab/reports/W008.md`, 결과 사본 `final_k9map/lab/reports/W008_files/` |

## 배경(노트북, 2026-12-16 00:20 KST)

- **근접 정지 `stop=lidar`:** 노드 사본과 같은 `mzK_closestop.CloseStop`을 우리 차의 최신 스캔에 적용한다.
  - 상자: 범퍼 앞 0.5m, 좌우 ±0.15m, 조향 원호를 따라 휜다. 빔 8개 이상이 3프레임 연속이고 속도 ≤ 2m/s이면 0으로 멈춘다. 0.2초 동안 비면 푼다.
  - 예선 트랙 실차 bag 재생에서 주행 중 거짓 정지 0회, 조교차 0.5m 뒷면에서 정지를 확인했다(`review/closestop_replay_20261216.md`).
  - 시뮬은 범퍼 0.13m(gym 치수)다.
- **학생 속도 출력 하한은 1.1m/s다.** 근접 정지가 없으면 멈춘 차 뒤에서 기어가 닿을 수 있다. 그래서 `none` 쪽의 정지 차 시나리오 실패는 예상되는 결과다. 비교용이다.
- **노트북 확인(시뮬 없음):** 작업 목록 88개 생성, `gate2`를 가짜 결과로 확인, 상자 단위 시험. **`wait` 앞차와 `stop=lidar`는 노트북에서 주행으로 돌려 보지 않았다.** 그래서 2단계 작동 확인이 먼저다.

## 02:39 개정 배경(노트북, W005b2 보고 02:32 KST를 보고)

- W005b2 앞차 학생 S_r7–S_r10은 단독 D1 3/3(10.35–10.42초)이지만, 2대 dev 관문(PF·TM × 7 시나리오 × 2시드 = 28회, 이상적 근접 정지 `priv`)을 아무도 다 통과하지 못했다. 그래서 `choice`·`choice_osc`가 null이고 W007은 B 없이 A2·X9f만 판정한다.
- 같은 관문에서 A2(앞차 학습 없음)는 완주 4/28·앞차 접촉 22회, W005b2 S_r7은 완주 22/28·접촉 5회였다. 앞차 학습이 접촉을 크게 줄였지만 0은 아니다.
- 이대로면 W008은 A2만 2대 판정하고, A2가 2대에서 떨어지면 실차 후보가 없다. 그래서 다음 두 가지를 넣었다(결과를 보기 전에 고정, 판정 시드 결과는 아직 아무도 보지 않았다).
  1. **2b단계 B 보충:** W007 `targets.txt`에 B가 없을 때만, W005b2 2대 dev 관문에서 완주가 가장 많은 `S_r`(같으면 앞차 접촉 적은 순, 벽 적은 순, 나중 회차 순, 단독 D1 3/3·여유 ≥ 4cm·감사 통과인 것만)을 B로 정한다. W007과 같은 계약 검사와 단독 판정(D1·D2·TM6, judge 시드)을 이 작업 안에서 한다. 지금 자료로는 S_r7이다.
  2. **선택 규칙 "최선" 단계:** B·A2 모두 `@lidar` 2대 관문을 통과하지 못하면, 단독 판정을 통과한 모델 중 `@lidar` 2대 완주가 많은 쪽(같으면 접촉 적은 쪽, 벽 적은 쪽, 그래도 같으면 B)을 `DEPLOY <모델> best_effort_2car_failed`로 낸다. 단독 판정 통과 모델이 없으면 `DEPLOY none`이다.

## 시나리오 (`mzK_opp.SETS['judge2']`, 2026-12-16 00:09 KST 고정)

- 위치는 외곽 중심선 호 길이다. 전체 50.9m, s 0 = (−8, 0.06)이다.

| 이름 | 앞차 | 무엇을 보나 |
|---|---|---|
| `none` | 없음 | 단독 3랩, 거짓 정지(`false_stop`), 랩 손실 |
| `slow2` / `slow3` / `slow4` | 0.3랩 앞, 중심선 순수추종 2 / 3 / 4m/s | 느린 앞차 추종(단독 평균 약 5m/s의 0.4 / 0.6 / 0.8배) |
| `opp5` | 0.5랩 앞(반대편), 5m/s | 비슷한 속도 |
| `w2str` / `w5str` | s 6.5(아래 직선 끝, 왼쪽 90° 코너 직전)에 서 있다가 우리 차가 4m 안에 오면 2 / 5초 뒤 3m/s로 출발 | 직선 끝 정지 차 |
| `w2cex` / `w5cex` | s 10.5(그 코너 출구, 오른쪽 벽. 코너를 돌아야 보임)에서 같은 방식 | 코너 뒤 정지 차 |
| `w5hp` | s 43.5(헤어핀 출구)에서 5초 | 헤어핀 뒤 정지 차 |
| `info_behind` | 0.08랩 뒤에서 6m/s, 우리 차가 바로 앞이면 우리 속도로 맞춤 | 뒤에서 오는 빠른 차. **판정 제외, 기록만** |

## 판정 규칙 (`mzK_opp.py gate2`, 2026-12-16 00:09 KST 고정)

라벨 `모델@모드`(예: `B@lidar`)마다 다음을 모두 만족하면 통과다.

- `info_` 를 뺀 모든 시나리오·plant(PF, TM)·시드에서 완주. 앞차 접촉 0(뒷면·옆면 모두), 벽 충돌 0, 정체·시간 초과 0
- `none` 시나리오에서 정지 작동 0회(거짓 정지)
- `@lidar`는 같은 모델 `@none`의 `none` 시나리오 중앙 랩(2랩부터) 대비 1% 이하로 느림

## 실차 후보 선택 규칙 (PLAN 4절, 2026-12-16 00:20 KST 고정)

- **B:** W007 `JUDGE_PASS`에 있고 `B@lidar`가 `JUDGE2_PASS`에 있으면 B를 고른다(노드 근접 정지 켬).
- 아니면 **A2:** 같은 조건이면 A2를 고른다(근접 정지 켬).
- B와 A2가 모두 조건을 만족하면 B를 고른다. 다만 W007 D1 랩이 A2보다 3% 이상 느리면 고르지 않고 둘 다 사용자에게 보인다.
- 둘 다 만족하지 않으면(02:39 개정) 단독 판정(W007 또는 2b단계)을 통과한 모델 중 `@lidar` 2대 완주가 많은 쪽을 고른다(같으면 앞차 접촉 적은 쪽, 벽 적은 쪽, 그래도 같으면 B). `DEPLOY <모델> best_effort_2car_failed`로 표시한다. 실차에서는 앞차 시험(FINAL_DAY 4.3)을 먼저 본 뒤 쓴다.
- 단독 판정을 통과한 모델이 없으면 고르지 않는다(`DEPLOY none`). W007 통과 모델과 2대 실패 내용을 보고하고, 사용자가 실차에서 정한다.
- 고른 모델의 `@lidar`가 거짓 정지나 랩 손실로만 떨어지고 `@none`이 통과하면, 근접 정지를 끄는 쪽을 따로 보고한다(사용자 결정).

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
git merge-base --is-ancestor 48beeafb9b4250191c0d0417d4b39cdf72edc985 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
export W7=~/projects/final_k9map_runs/W007
cat "$W7/out/targets.txt"
"$HOME/venv/final/bin/python" -c "import json; [print(r['file'], r.get('ok')) for r in json.load(open('$W7/out/contract.json'))]"
cat "$W7/logs/judge.txt" | tail -4
ls final_k9map/lab/reports/ | grep W007
uptime
nproc
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다.

- `COMMIT_OK`, 호스트 `[OK]`
- W007 보고가 커밋돼 있고, 계약 `ok`가 true인 TS가 1개 이상이다.
  - W007에 B가 없어도(`B none`) 시작한다. B는 2b단계에서 보충한다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W008 48beeafb9b4250191c0d0417d4b39cdf72edc985 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, 대상, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W008
export W7=~/projects/final_k9map_runs/W007
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/opp"
"$PY" -c "import mzK_opp as O, mzK_closestop as C; print([n for n, _ in O.SETS['judge2']], C.DEFAULT)" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" - "$W7/out/contract.json" "$W7/out/targets.txt" <<'EOF' | tee "$RUN/out/drivers.txt"
import json, sys
ok = {r['file'] for r in json.load(open(sys.argv[1])) if r.get('ok')}
for l in open(sys.argv[2]):
    p = l.split()
    if p[0] in ('B', 'A2') and len(p) > 1 and p[1] in ok: print(p[0] + '=' + p[1])
EOF
DRV=$(cat "$RUN/out/drivers.txt" | tr '\n' ' ')
echo "$DRV"
```

`env_check.txt` 기대 출력:

```text
['none', 'slow2', 'slow3', 'slow4', 'opp5', 'w2str', 'w5str', 'w2cex', 'w5cex', 'w5hp', 'info_behind'] {'gap': 0.5, 'half_w': 0.15, 'bumper': 0.13, 'min_beams': 8, 'frames': 3, 'release': 8, 'vmax': 2.0, 'fov_deg': 60.0, 'kappa_gain': 1.0, 'xr': 0.32, 'wheelbase': 0.33, 'steer_avg': 4}
```

### 2b. B 보충 판정(02:39 개정, W007에 B가 없을 때만)

- W007 `targets.txt`에 B 경로가 있으면 이 단계는 `BEXTRA none W007_has_B`만 찍고 끝난다.
- 보충 B는 `drivers.txt`가 아니라 `drivers_b.txt`에 적는다(2단계 블록을 다시 실행해도 지워지지 않게).

```bash
cd "$SRC"
export W6=~/projects/final_k9map_runs/W005b2
export W4=~/projects/final_k9map_runs/W004b
mkdir -p "$RUN/out/judgeB"
"$PY" - "$W7/out/targets.txt" "$W6/out/opp/dev_gate.json" "$W6/out/dev/rank_d1.json" "$W6/out/dagger/dOpp/ts" <<'EOF' 2>&1 | tee "$RUN/out/b_extra.txt"
import json, sys
from pathlib import Path
t = [l.split() for l in open(sys.argv[1]) if l.split()]
if any(p[0] == 'B' and len(p) > 1 and p[1] not in ('none', 'MISSING') for p in t):
    print('BEXTRA none W007_has_B'); raise SystemExit
G = json.load(open(sys.argv[2]))['drivers']
rk = {r['label']: r for r in json.load(open(sys.argv[3]))['rows']}
c = []
for lab, d in G.items():
    r = rk.get(lab, {}); p = Path(sys.argv[4]) / (lab + '.ts')
    if not lab.startswith('S_r') or r.get('d1') != '3/3' or (r.get('d1_clr') or 0.) < 4.0 or r.get('d1_audit') or not p.exists(): continue
    c.append((-d['done'], d['contact'], d['wall'], -int(lab.split('_r')[-1]), lab, str(p)))
c.sort()
for x in c: print('CAND', x[4], 'done', -x[0], 'n', G[x[4]]['n'], 'contact', x[1], 'wall', x[2])
print('BEXTRA', c[0][5] if c else 'none', c[0][4] if c else 'no_candidate')
EOF
BX=$(awk '$1=="BEXTRA" && $2!="none"{print $2}' "$RUN/out/b_extra.txt")
: > "$RUN/out/drivers_b.txt"
if [ -n "$BX" ]; then
  sha256sum "$BX" | tee "$RUN/out/judgeB/target_sha256.txt"
  env -u MZK_MAP "$PY" hj_contract99da.py "$RUN/out/judgeB/contract.json" K9 "$BX" 2>&1 | tee "$RUN/logs/contractB.txt"
  if "$PY" -c "import json, sys; R=json.load(open('$RUN/out/judgeB/contract.json')); sys.exit(0 if R and all(r.get('ok') for r in R) else 1)"; then
    date '+%F %T' > "$RUN/logs/judgeB_start.txt"
    "$PY" mzK_dev.py judge run "$RUN/out/judgeB/judge.jsonl" 4 K9 D1,D2,TM6 B="$BX" > "$RUN/logs/judgeB.log" 2>&1
    "$PY" mzK_select.py judge "$RUN/out/judgeB/judge.json" "$W4/out/dev/osc_limit.json" "$RUN/out/judgeB/judge.jsonl" 2>&1 | tee "$RUN/logs/judgeB.txt"
    date '+%F %T' > "$RUN/logs/judgeB_end.txt"
    echo "B=$BX" > "$RUN/out/drivers_b.txt"
  else
    echo "BEXTRA_CONTRACT_FAIL" | tee -a "$RUN/out/b_extra.txt"
  fi
fi
cat "$RUN/out/drivers_b.txt"
```

- 지금 자료로 기대하는 출력: `CAND S_r7 done 22 n 28 contact 5 wall 1` → `CAND S_r10 …` → … → `BEXTRA …/W005b2/out/dagger/dOpp/ts/S_r7.ts S_r7`
- 단독 판정은 35회(D1 5 + D2 24 + TM6 6)다. `judgeB.log`에 `Traceback`이 있으면 멈추고 끝 40줄을 보고한다.
- 계약이 false면 B 없이 계속한다(`BEXTRA_CONTRACT_FAIL`). 계약 전문을 보고한다.
- 2b단계 B는 2대 판정 전에 단독 판정 결과(`JUDGE_PASS`)를 보지 않고 그대로 2대 판정에 넣는다. 선택 규칙이 둘을 함께 본다.

작동 확인(시뮬 4개, 1랩)을 한다. 2b단계 B가 있으면 그것도 넣는다.

```bash
cd "$SRC"
DRV=$(cat "$RUN/out/drivers.txt" "$RUN/out/drivers_b.txt" 2>/dev/null | tr '\n' ' ')
echo "$DRV"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_all.json" judge2 K9 PF,TM $DRV STOP=lidar,none
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_all.json')); print(len(J)); L=sorted({j['label'].split('|')[1] for j in J}); print(L); S=[j for j in J if j['label'].startswith('PF|') and j['label'].split('|')[2] in ('w2cex','slow3') and j['label'].split('|')[1]==L[0].split('@')[0]+'@lidar' or (j['label'].startswith('PF|') and j['label'].split('|')[2] in ('none','w2str') and j['label'].split('|')[1]==L[0].split('@')[0]+'@none')]; print([j['label'] for j in S]); json.dump(S, open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_opp.py run "$RUN/out/opp/smoke.json" 4 1 309941 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke.txt"
```

- 작업 수는 모델 2개면 88, 1개면 44다.
- 작동 확인 결과 줄이 4개이고 `smoke.txt`에 `Traceback`이 없어야 계속한다. 아니면 멈추고 전문을 보고한다.
- 작동 확인 결과는 판정에 넣지 않는다. 결과(완주·접촉·`n_stop`)는 보고에 적는다.

### 3. 2대 판정(워커 4, 모델·모드별 4묶음)

- 시간 상한에 걸려도 앞 묶음 결과가 남도록, 묶음마다 따로 실행한다.
- 순서는 `B@lidar` → `A2@lidar` → `B@none` → `A2@none`이다. 없는 모델은 건너뛴다.

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/judge2_start.txt"
for G in B@lidar A2@lidar B@none A2@none; do
  "$PY" -c "import json, sys; J=[j for j in json.load(open('$RUN/out/opp/jobs_all.json')) if j['label'].split('|')[1]=='$G']; json.dump(J, open('$RUN/out/opp/jobs_$G.json','w')); print('$G', len(J))"
  if [ "$("$PY" -c "import json; print(len(json.load(open('$RUN/out/opp/jobs_$G.json'))))")" -gt 0 ]; then
    "$PY" mzK_opp.py run "$RUN/out/opp/res_$G.json" 4 3 309941,309942 "$RUN/out/opp/jobs_$G.json" > "$RUN/logs/judge2_$G.log" 2>&1
    date '+%F %T' >> "$RUN/logs/judge2_parts.txt"; echo "$G" >> "$RUN/logs/judge2_parts.txt"
  fi
done
"$PY" -c "import json, glob; R=[r for f in sorted(glob.glob('$RUN/out/opp/res_*@*.json')) for r in json.load(open(f))['results']]; json.dump(dict(results=R), open('$RUN/out/opp/res_all.json','w')); print(len(R))"
"$PY" mzK_opp.py gate2 "$RUN/out/opp/g2.json" "$RUN/out/opp/res_all.json" 2>&1 | tee "$RUN/logs/gate2.txt"
date '+%F %T' > "$RUN/logs/judge2_end.txt"
```

- 묶음 하나는 22작업 × 시드 2 = 44회다.
- 로그에 `Traceback`이나 `outcome: error`가 있으면 그 묶음 로그 끝 40줄을 보고한다. `gate2`는 오류 실행이 있으면 멈춘다.
- 130분에 가까워지면 진행 중인 묶음만 끝내고 남은 묶음은 돌리지 않는다. 그때까지의 결과로 `gate2`를 실행한다.

### 4. 실차 후보 선택

```bash
cd "$SRC"
"$PY" - "$W7/out/judge/judge.json" "$RUN/out/opp/g2.json" "$RUN/out/judgeB/judge.json" <<'EOF' 2>&1 | tee "$RUN/logs/deploy.txt"
import json, os, sys
j = {r['label']: r for r in json.load(open(sys.argv[1]))['rows']}
if 'B' not in j and os.path.exists(sys.argv[3]):
    for r in json.load(open(sys.argv[3]))['rows']:
        if r['label'] == 'B': j['B'] = r; print('B judge from W008 2b (judgeB/judge.json)')
g = json.load(open(sys.argv[2]))['drivers']
ok = {m: bool(j.get(m, {}).get('passed')) and bool(g.get(m + '@lidar', {}).get('passed')) for m in ('B', 'A2')}
for m in ('B', 'A2'):
    print(m, 'W007', j.get(m, {}).get('passed'), 'd1_lap', j.get(m, {}).get('d1_lap'), '| @lidar', g.get(m + '@lidar', {}).get('passed'), '| @none', g.get(m + '@none', {}).get('passed'))
if ok['B'] and ok['A2'] and j['B'].get('d1_lap') and j['A2'].get('d1_lap') and j['B']['d1_lap'] >= 1.03 * j['A2']['d1_lap']:
    print('DEPLOY user_choice B_slower_3pct')
elif ok['B']: print('DEPLOY B closestop_on')
elif ok['A2']: print('DEPLOY A2 closestop_on')
else:
    be = [m for m in ('B', 'A2') if j.get(m, {}).get('passed') and (m + '@lidar') in g]
    be.sort(key=lambda m: (-g[m + '@lidar']['done'], g[m + '@lidar']['contact'], g[m + '@lidar']['wall'], m != 'B'))
    for m in be: print('BEST_EFFORT', m, 'done', g[m + '@lidar']['done'], 'n', g[m + '@lidar']['n'], 'contact', g[m + '@lidar']['contact'], 'wall', g[m + '@lidar']['wall'])
    print(('DEPLOY %s best_effort_2car_failed' % be[0]) if be else 'DEPLOY none')
for m in ('B', 'A2'):
    L, N = g.get(m + '@lidar'), g.get(m + '@none')
    if L and N and not L['passed'] and N['passed'] and L['done'] == L['n']: print('NOTE', m, '@lidar fails only on false_stop/lap_loss; @none passes')
EOF
```

### 5. 결과 사본

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W008_files
mkdir -p "$D"
cp "$RUN/out/drivers.txt" "$RUN/out/drivers_b.txt" "$RUN/out/b_extra.txt" "$RUN/out/opp/g2.json" "$RUN/out/opp/smoke.json" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
BX=$(awk '$1=="BEXTRA" && $2!="none"{print $2}' "$RUN/out/b_extra.txt")
if [ -n "$BX" ] && [ -s "$RUN/out/drivers_b.txt" ]; then
  mkdir -p "$D/models" "$D/judgeB"
  cp "$BX" "$D/models/final_out_B_$(basename "$BX")"
  (cd "$D/models" && sha256sum *.ts | tee SHA256SUMS)
  cp "$RUN/out/judgeB/judge.json" "$RUN/out/judgeB/contract.json" "$RUN/out/judgeB/target_sha256.txt" "$D/judgeB/"
fi
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$D/summary_' + f.split('res_')[1], 'w'), indent=1) for f in glob.glob('$RUN/out/opp/res_*@*.json')]"
du -sh "$D"
```

- `res_*.json` 원본은 실행 폴더에 둔다. 사본에는 `summary`만 넣는다.

## 통과 기준

- 0–2단계 조건, `env_check.txt`, 작동 확인이 기대와 같다.
- 판정 묶음이 끝났고 `gate2.txt`, `deploy.txt`가 있다.
  - `DEPLOY none`이어도 끝까지 보고한다.
- `MANIFEST_OK`

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않는다. 작동 확인 오류는 로그 전문을 보고한다.
- 오류 실행이 나오면 다음과 같이 한다.
  - 자기 프로세스만 멈춘다.
  - 다시 돌리지 않는다.
  - 로그를 보고한다.
- 130분을 넘으면 3단계 마지막 항목대로 한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- `drivers.txt`, `drivers_b.txt`, `b_extra.txt`, `env_check.txt`, `smoke.txt` 전문
- 2b단계를 했으면 `contractB.txt`, `judgeB.txt` 전문과 W007 `judge.txt` 형식의 B 행(D1·D2·TM6, 랩, 여유, 실패 목록)
- `gate2.txt` 전문. 라벨별 실패 목록(plant, 시나리오, 시드, 결과, 위치 `cloc`), `false_stop`, `lap_none`, `lap_loss`, `t_stop`, `mingap`을 포함한다.
- 시나리오 × 라벨 표(완주/접촉/정지 횟수). 각 `res_*.json`의 `summary`에서 만든다.
- `info_behind` 결과(판정 제외)
- `deploy.txt` 전문
- 안 된 것과 미검증 항목(앞차가 사라진 뒤 속도 회복 시간은 이 하네스에서 재지 않는다)
- `W008_files/`를 커밋한다.

## 하지 않는 것

- 결과를 보고 시나리오·규칙·근접 정지 값·시드를 바꾸는 것
- 재학습, 실차 설정 변경, 패키지 설치
- W007 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
