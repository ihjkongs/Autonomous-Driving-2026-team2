# W007 — 외곽 모델 내보내기·계약·단독 판정(B = W005b2, A2 = W005c)

| 항목 | 값 |
|---|---|
| 작업 ID | W007 |
| 상태 | **승인** — PLAN 3·4절(W007 행, 판정 기준은 결과 전에 고정) |
| 작성 | 노트북 Claude, 2026-12-16 00:12 KST. 00:25 KST 개정: 비상 대체 X9f 판정 추가(시작 전 개정). 00:40 KST 개정: W005b `choice`가 없으면 `choice_osc`(진동 대체)를 B로 판정, A2 대체 규칙에 진동 대체 순위 추가(시작 전 개정). **2026-12-16 01:01 KST 개정(시작 전): 입력을 W005a2·W005b → W005c·W005b2로 바꿈**(W005a2 학생 실패, 교사 최고 속도 6m/s로 다시 학습. 판정 규칙은 같다) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차 후보 두 개를 판정 시드(3099xx)로 처음 잰다. |
| | B = W005b2 `choice`(앞차 DAgger 학생), A2 = W005b2가 시작점으로 쓴 W005c 학생(단독 대체 모델) |
| | 계약 검사를 통과한 TS만 판정하고, 실차로 보낼 TS를 보고 사본에 넣는다. |
| | X9f = 패키지 X9(B·A2의 시작 모델, 메타데이터 상한 6m/s)도 같은 시드로 판정한다. B·A2가 모두 떨어질 때의 비상 대체 후보다. 99d 계약(상한 8 기준)은 X9에 맞지 않아 하지 않는다. 노트북에 같은 파일이 이미 등록돼 있다(sha256 `02a3cf02…`). |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `48beeafb9b4250191c0d0417d4b39cdf72edc985` |
| 입력 | 묶음 A, W004b `osc_limit.json`, W005c·W005b2 결과 |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 미정 |
| 시드 | 판정 D1 309901–05(PF 10랩), D2 309911–13(8 plant × 10랩, 24회), TM6 309921–26(TM 3랩) |
| | 이 시드는 학습·선택에 쓴 적이 없다. 결과를 보고 다시 학습하거나 다른 회차를 고르지 않는다. |
| 시간 상한 | 60분(벽시계) |
| 자원 상한 | 시뮬 워커 4, GPU 안 씀, 새 폴더 합계 ≤ 2GB |
| 결과 경로 | `~/projects/final_k9map_runs/W007/out/` |
| | 보고 `final_k9map/lab/reports/W007.md`, 결과 사본 `final_k9map/lab/reports/W007_files/`(TS 포함) |

## 판정 규칙 (2026-12-15 23:59 KST 고정, PLAN 4절 단독 판정 행)

`mzK_select.py judge`가 계산한다.

- **G1:** D1 5/5 완주, 스윕 여유 4cm 이상, 감사 실패 0
- **G2:** D2 24회 중 21회 이상 완주
- **TM:** TM6 6회 중 5회 이상 완주
- 통과 = G1 그리고 G2 그리고 TM
- 직선 진동은 W004b `osc_limit.json` 대비 `osc_within_limit`로만 적는다. 판정에 넣지 않는다.
- 최종 사용 모델은 W008(2대 판정)까지 본 뒤 PLAN 4절 선택 규칙으로 정한다. 이 작업에서는 고르지 않는다.

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
git merge-base --is-ancestor 48beeafb9b4250191c0d0417d4b39cdf72edc985 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
export W4=~/projects/final_k9map_runs/W004b
export W5=~/projects/final_k9map_runs/W005c
export W6=~/projects/final_k9map_runs/W005b2
cat "$W4/out/dev/osc_limit.json"
cat "$W6/out/dev/choice.json" 2>/dev/null | head -30
cat "$W6/out/a2.txt" 2>/dev/null
kill -0 "$(cat "$W6/logs/dagger.pid")" 2>/dev/null && echo W005B2_STILL_RUNNING
ls final_k9map/lab/reports/ | grep -E "W005c|W005b2"
uptime
nproc
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 하나라도 아니면 시작하지 않고 보고한다.

- `COMMIT_OK`, 호스트 `[OK]`
- `W005B2_STILL_RUNNING`이 나오지 않는다. W005b2 보고(`W005b2.md`)가 커밋돼 있다.
  - W005b2가 중단 기준으로 끝났어도 보고가 있으면 시작한다.
  - W005c 교사가 W005c 3단계에서 떨어져 W005b2가 시작하지 않았으면 W007도 시작하지 않고 보고한다.
- `osc_limit.json`이 있다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W007 48beeafb9b4250191c0d0417d4b39cdf72edc985 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다(`mzK_closestop.py`가 추가됨).

### 2. 환경과 판정 대상

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W007
export W4=~/projects/final_k9map_runs/W004b
export W5=~/projects/final_k9map_runs/W005c
export W6=~/projects/final_k9map_runs/W005b2
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/judge" "$RUN/out/models"
"$PY" -c "import hj_eval_qual86 as E86, mzK_dev as V, mzK_select as S, mzK_patch as Z; print(E86.MAP, V.SEEDSETS['judge'], Z.WIN[Z.MAP])" 2>&1 | tee "$RUN/logs/env_check.txt"
```

기대 출력: `FinalIsland_20261215_out {'D1': [309901, 309902, 309903, 309904, 309905], 'D2': [309911, 309912, 309913], 'TM6': [309921, 309922, 309923, 309924, 309925, 309926]} ((43.3, 1000000000.0), (-1000000000.0, 5.2))`

- 출력이 다르면 멈추고 보고한다(노트북에서 같은 명령으로 위 출력을 확인했다).

판정 대상을 정한다.

- **B:** W005b2 `choice.json`의 `choice` 라벨(`S_rN`) → `$W6/out/dagger/dOpp/ts/S_rN.ts`.
  - `choice`가 null이면 `choice_osc`(진동 대체, W005b2 6단계)를 쓴다. `targets.txt` 셋째 칸에 `choice_osc`가 찍힌다.
  - 둘 다 없거나 파일이 없으면 B는 없다.
- **A2:** W005b2 `a2.txt`의 `A2TS`
  - `a2.txt`가 없으면(W005b2가 2단계 전에 멈춤) W005b2 2단계와 같은 규칙으로 W005c에서 고른다: `choice` → `rank_d1.json`의 첫 `S_r` → 진동 대체 순위의 첫 `S_r` → `cands.txt` 마지막 줄.

```bash
cd "$SRC"
"$PY" - "$W6" "$W5" <<'EOF' 2>&1 | tee "$RUN/out/targets.txt"
import json, sys
from pathlib import Path
w6, w5 = Path(sys.argv[1]), Path(sys.argv[2])
c6 = w6 / 'out/dev/choice.json'
j6 = json.load(open(c6)) if c6.exists() else {}
c, cw = (j6.get('choice'), 'choice') if j6.get('choice') else (j6.get('choice_osc'), 'choice_osc')
if c:
    p = w6 / 'out/dagger/dOpp/ts' / ('S_r%s.ts' % c['label'].split('_r')[-1])
    print('B', p if p.exists() else 'MISSING', cw, c['label'])
else: print('B none')
a2 = [l.split()[1] for l in open(w6 / 'out/a2.txt') if l.startswith('A2TS')] if (w6 / 'out/a2.txt').exists() else []
if a2: print('A2', a2[0], 'from_W005b2_a2.txt')
else:
    dev = w5 / 'out/dev'; d = w5 / 'out/dagger/dOut'; lab = why = None
    ch = json.load(open(dev / 'choice.json')).get('choice') if (dev / 'choice.json').exists() else None
    rk = [l for l in (json.load(open(dev / 'rank_d1.json')).get('d1_ranking', []) if (dev / 'rank_d1.json').exists() else []) if l.startswith('S_r')]
    cl = [l.split('=')[0] for l in open(dev / 'cands.txt') if '=' in l] if (dev / 'cands.txt').exists() else []
    ro = []
    if (dev / 'rank_d1.json').exists():
        R = json.load(open(dev / 'rank_d1.json')); cap = round(2.5 * R['osc']['x9_hp_rms'], 5)
        x = [w for w in R['rows'] if w['label'].startswith('S_r') and w.get('d1_why') and all(s.startswith('hp ') for s in w['d1_why']) and w.get('hp_rms') is not None and w['hp_rms'] <= cap]
        ro = [w['label'] for w in sorted(x, key=lambda w: (w['d1_lap'], -int(w['label'].split('_r')[-1])))]
    if ch: lab, why = ch['label'], 'choice'
    elif rk: lab, why = rk[0], 'd1_rank_first'
    elif ro: lab, why = ro[0], 'd1_osc_only_first'
    elif cl: lab, why = cl[-1], 'last_cand'
    print('A2', (d / 'ts' / ('S_r%s.ts' % lab.split('_r')[-1])) if lab else 'none', why)
EOF
export BTS=$(awk '$1=="B" && $2!="none" && $2!="MISSING"{print $2}' "$RUN/out/targets.txt")
export A2TS=$(awk '$1=="A2" && $2!="none"{print $2}' "$RUN/out/targets.txt")
echo "B=$BTS"
echo "A2=$A2TS"
ls -l $BTS $A2TS
sha256sum $BTS $A2TS | tee "$RUN/out/targets_sha256.txt"
```

- B와 A2가 둘 다 없으면 X9f만 판정하고 보고한다.
- 하나만 있으면 그것과 X9f를 판정한다. 이후 명령의 `${BTS:+…}` 형태는 빈 항목을 자동으로 뺀다.

X9f를 확인한다.

```bash
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
sha256sum "$X9TS" | tee -a "$RUN/out/targets_sha256.txt"
```

- sha256이 `02a3cf022bc43dca3caf03c6d2aa3d9abb294ecbbcf84b6e65b5add524458c02`가 아니면 X9f는 빼고 보고한다.

### 3. 계약 검사

- PLAN 4절 계약: 4320 입력, 상태 없음, 10m clamp, 속도 1.1 이상, 조향 ±0.48, `max_speed` = 8(학습 상한)
- 99d 원형 그대로 실행한다. 입력 관측은 예선 지도 X9 주행에서 만든다. 그래서 `MZK_MAP`을 빼고 실행한다.

```bash
cd "$SRC"
[ -n "$BTS$A2TS" ] && env -u MZK_MAP "$PY" hj_contract99da.py "$RUN/out/contract.json" K9 $BTS $A2TS 2>&1 | tee "$RUN/logs/contract.txt"
"$PY" -c "import json; [print(r['file'], 'ok' if r.get('ok') else 'FAIL', r.get('loader')) for r in json.load(open('$RUN/out/contract.json'))]"
```

- `ok`가 false인 TS는 판정하지 않는다. 어느 항목이 틀렸는지 `contract.json` 전문을 보고한다.
- B·A2가 둘 다 false면 X9f만 판정한다.
- `standalone_policy`를 찾지 못하는 등 검사기 자체가 실패하면 멈추고 출력 전문을 보고한다.

### 4. 단독 판정(워커 4)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/judge_start.txt"
"$PY" mzK_dev.py judge run "$RUN/out/judge/judge.jsonl" 4 K9 D1,D2,TM6 ${BTS:+B=$BTS} ${A2TS:+A2=$A2TS} X9f=$X9TS > "$RUN/logs/judge.log" 2>&1
"$PY" mzK_select.py judge "$RUN/out/judge/judge.json" "$W4/out/dev/osc_limit.json" "$RUN/out/judge/judge.jsonl" 2>&1 | tee "$RUN/logs/judge.txt"
"$PY" hj_dev99da.py table "$RUN/out/judge/judge.jsonl" --md "$RUN/out/judge/judge_table.md"
date '+%F %T' > "$RUN/logs/judge_end.txt"
```

- 실행은 모델 하나당 35회(D1 5 + D2 24 + TM6 6)다. 3개면 105회다(W004 기준 외곽 10랩 1회 약 43초, 워커 4로 약 20분).
- 라벨을 `X9`로 쓰지 않는다(`mzK_select judge`가 `X9` 라벨을 기준선으로 보고 뺀다).
- 계약에서 빠진 TS는 위 명령의 `B=`/`A2=`에서 뺀다.
- `judge.log`에 `Traceback`이 있으면 멈추고 끝 40줄을 보고한다.

### 5. 실차로 보낼 TS와 결과 사본

```bash
cd "$SRC"
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W007_files
mkdir -p "$D/models"
[ -n "$BTS" ] && cp "$BTS" "$D/models/final_out_B_$(basename "$BTS")"
[ -n "$A2TS" ] && cp "$A2TS" "$D/models/final_out_A2_$(basename "$A2TS")"
cd "$D/models" && sha256sum *.ts | tee "$D/models/SHA256SUMS"
cd "$SRC"
"$PY" - "$D/models" <<'EOF' 2>&1 | tee "$D/models/metadata.txt"
import json, sys, torch
from pathlib import Path
for p in sorted(Path(sys.argv[1]).glob('*.ts')):
    ex = {'metadata.json': ''}; torch.jit.load(str(p), map_location='cpu', _extra_files=ex); m = json.loads(ex['metadata.json'])
    print(p.name, json.dumps(m, ensure_ascii=False))
EOF
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
cp "$RUN/out/targets.txt" "$RUN/out/targets_sha256.txt" "$RUN/out/contract.json" "$RUN/out/judge/"* "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
du -sh "$D"
```

- `models/`의 sha256은 2단계 `targets_sha256.txt`와 같아야 한다.
- TS는 각각 약 3MB다. `W007_files`가 30MB를 넘으면 `judge.jsonl`을 빼고 크기를 보고한다.

## 통과 기준

- 0–3단계 조건과 `env_check.txt`가 기대와 같다. 계약 `ok`가 true인 TS가 1개 이상이다.
- 판정 실행이 모델마다 35회 끝났다(오류 0). X9f 포함.
- `JUDGE_PASS` 줄과 모델별 G1·G2·TM을 보고한다.
  - 통과 모델이 없어도 끝까지 보고한다. 실차 후보 결정은 W008과 사용자에게 넘긴다.
- `MANIFEST_OK`

## 중단 기준

- 0–3단계 조건이 하나라도 다르면 시작하지 않는다.
- 판정 중 오류가 나면 다음과 같이 한다.
  - 자기 프로세스만 멈춘다.
  - 다시 돌리지 않는다.
  - 로그를 보고한다.
- 60분을 넘으면 실행 중인 자기 프로세스를 멈추고, 그때까지의 `judge.jsonl`로 `mzK_select.py judge`를 실행해 보고한다(미완 표시).

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- `targets.txt`, `targets_sha256.txt`, `env_check.txt`, `contract.txt` 전문
- `judge.txt` 전문과 `judge_table.md`
  - 모델별(B, A2, X9f) D1 랩(중앙값)·여유, D2 완주 수와 실패 plant·위치, TM6 완주 수, 진동 값과 `osc_within_limit`
- `models/SHA256SUMS`, `metadata.txt`(`max_speed` 8 확인)
- 안 된 것과 미검증 항목
- `W007_files/`(TS 포함)를 커밋한다.

## 하지 않는 것

- 판정 결과를 보고 다시 학습하거나 다른 회차를 판정하는 것(판정 시드는 한 번만 쓴다)
- 규칙·시드·CFG 변경, 실차 설정 변경, 패키지 설치
- W005a2·W005b·W005c·W005b2 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
