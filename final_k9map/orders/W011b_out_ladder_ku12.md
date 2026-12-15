# W011b — W011이 Ku 0.11 교사 단계에서 실패했을 때: 같은 단계부터 Ku 0.12 교사로 사다리 이어 가기

| 항목 | 값 |
|---|---|
| 작업 ID | W011b |
| 상태 | 승인(사용자, 2026-12-16 05:21 KST "오전 11시까지 자동으로 높은 성능의 모델을 만들도록" + 05:35–05:41 KST "학생이 따라갈 수 있는 가장 빠른 교사로 DAgger를 해 … 11시까지 이 방식으로 계속 지시서를 내"). **W011이 끝난 뒤, 0단계 판단이 `W011B_RUN`일 때만 실행한다** |
| 작성 | 노트북 Claude, 2026-12-16 06:13 KST(W011 실행 중, 결과를 보기 전) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W011 사다리는 단계마다 랩이 빠른 Ku 0.11 교사를 먼저 쓴다. 그 교사의 단계가 실패하면, 같은 단계부터 Ku 0.12 교사(벽 여유 14–15cm)만으로 사다리를 다시 올린다. 시작 학생은 W011의 마지막 통과 모델이고, 없으면 B다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `3339450526842a6f884988427d99f4755e511958`(시뮬 코드, W011과 같다) |
| | 사다리 도구: `final_k9map/tools/ladder.py`, `final_k9map/tools/w011_ladder.sh`. W011이 쓴 것(커밋 `e3c372d`)과 같아야 한다(0단계 `TOOLS_SAME`) |
| 입력(읽기만) | W011 실행 폴더 `~/projects/final_k9map_runs/W011/out/`: `ref.json`, `ladder/state.json`, `teach/lad/ladder.json`, `teach/lad/T_Ku12v*.json` |
| | `final_k9map/lab/reports/W011_files/ladder_progress.txt` |
| 학습 조합 / 노드 값 | W011과 같다(학습 8/4/4(K9), 시뮬 근접 정지 `lidar`, DAgger 설정은 `w011_ladder.sh` 그대로) |
| 시드 | W011과 같은 규칙이다. 수집 시드는 301400000 + 10000 × 단계 순번(W011b 안에서 1부터) + 1000 × 회차 + i라서 W011 수집 시드와 겹칠 수 있다. 교사가 달라 같은 데이터가 아니다 |
| | 빠른 점검 301801–02, dev D1 301901–03, 2대 dev 301941–42, 판정 3099xx(W011과 같다. 단계마다 그 단계 모델 하나만 잰다) |
| 시간 상한 | 240분(벽시계). **10:15 KST가 지나면 새 단계를 시작하지 않는다**(W011과 같다) |
| 자원 상한 | W011과 같다(수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 시뮬 워커 ≤ 4, 새 폴더 합계 ≤ 30GB) |
| 결과 경로 | `~/projects/final_k9map_runs/W011b/out/`, 보고 `final_k9map/lab/reports/W011b.md`, 결과 사본 `final_k9map/lab/reports/W011b_files/`(단계마다 `stage_D<v>/`를 바로 push) |

## 배경(노트북, 2026-12-16 06:13 KST)

- W011 3단계(05:59 연구실 보고): 교사 8종이 모두 관문 16/16, PF 10랩 2/2를 통과했다.

  | vmax | Ku 0.11 PF10 랩(벽 여유) | Ku 0.12 PF10 랩(벽 여유) |
  |---|---|---|
  | 6.5 | 9.82초(4.46cm) | 9.97초 |
  | 7.0 | 9.62초(6.39cm) | 9.80초 |
  | 7.5 | 9.47초(6.39cm) | 9.70초 |
  | 8.0 | 9.40초(6.39cm) | 9.63초 |

  - Ku 0.12의 벽 여유는 14.4–15.2cm다.
- W011은 단계마다 Ku 0.11을 먼저 쓴다. 차이가 0.03초보다 크기 때문이고, 결과 전에 정한 규칙이다. Ku 0.12는 Ku 0.11이 교사 2대 점검(벽 3회 이상)에서 떨어질 때만 쓴다.
- W005a2에서 학생은 Ku 0.11 교사(vmax 8.0, 여유 6.39cm)를 따라가지 못했다. 빠른 오른쪽 굽이에서 바깥 벽에 닿았다.
- 사용자 지시는 "학생이 따라갈 수 있는 가장 빠른 교사"다. 그래서 Ku 0.11 단계가 실패하면, 같은 vmax에서 다음으로 빠른 Ku 0.12로 다시 시도하는 것이 지시에 맞다.
- 이 지시서는 같은 사다리 스크립트를 새 실행 폴더에서 돌린다.
  - 바뀌는 것: 교사 목록(Ku 0.12만, 실패한 단계부터)
  - 이어받는 것: W011의 `state.json`(REF, 직전 통과 모델, 기록)
- 노트북 확인(06:12 KST, 가짜 시뮬 결과, 실제 시뮬 아님):
  - W011이 6.5 Ku 0.11에서 실패 → W011b가 6.5 Ku 0.12부터 B에서 시작
  - W011이 7.0 Ku 0.11에서 실패 → W011b가 7.0 Ku 0.12부터 D65에서 시작
  - W011 모두 통과 → 건너뜀
  - 이미 Ku 0.12였음, 교사 없음, 10:15 뒤 → 건너뜀
  - 단계 모델 사본과 `deploy.txt`가 `W011b_files/`에 생겼다.

## 실행 명령

### 0. 선행 조건과 판단

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W011b_out_ladder_ku12.md
git merge-base --is-ancestor 3339450526842a6f884988427d99f4755e511958 HEAD && echo COMMIT_OK
git diff --quiet e3c372d HEAD -- final_k9map/tools/ladder.py final_k9map/tools/w011_ladder.sh && echo TOOLS_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W011.md
kill -0 "$(cat ~/projects/final_k9map_runs/W011/logs/ladder.pid)" 2>/dev/null && echo LADDER_RUNNING || echo LADDER_NOT_RUNNING
tail -3 final_k9map/lab/reports/W011_files/ladder_progress.txt
ls ~/projects/final_k9map_runs/W011/out/ladder/state.json ~/projects/final_k9map_runs/W011/out/teach/lad/ladder.json ~/projects/final_k9map_runs/W011/out/ref.json
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다.
- `COMMIT_OK`, `TOOLS_SAME`, 호스트 `[OK]`
- **W011이 끝났다:** `W011.md`가 있고 `LADDER_NOT_RUNNING`이다. **W011이 돌고 있으면 시작하지 않는다.** 보고도 쓰지 않고, 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- `ps`는 `comm`만 쓴다.

같은 셸에서 판단한다(아래 코드는 노트북에서 가짜 진행 기록 6가지로 확인했다).

```bash
mkdir -p ~/projects/final_k9map_inputs/w011b
cat > ~/projects/final_k9map_inputs/w011b/decide.py <<'EOF'
import json, sys, time
prog = [l.split() for l in open(sys.argv[1]).read().splitlines()]
lad = json.load(open(sys.argv[2])); out = sys.argv[3]; now = sys.argv[4] if len(sys.argv) > 4 else time.strftime('%H%M')
tch = {}; fail = None; stop = None
for w in prog:
    if len(w) < 4: continue
    if w[2] == 'LEVEL' and len(w) > 5 and w[4] == 'teacher': tch[w[3]] = w[5]
    elif w[2] == 'STAGE_FAIL': fail = (w[3], ' '.join(w[4:])[:160])
    elif w[2] == 'LADDER_STOP': stop = ' '.join(w[3:])
why = None
if int(now) > 1015: why = 'time %s after 10:15 (no new level, W011 rule)' % now
elif fail is None: why = 'W011 had no STAGE_FAIL (%s)' % ('LADDER_STOP ' + stop if stop else 'every level passed')
elif fail[0] not in tch: why = 'W011 level %s failed before DAgger: %s' % fail
elif not tch[fail[0]].startswith('Ku11'): why = 'W011 level %s already used %s' % (fail[0], tch[fail[0]])
L = []
if why is None:
    fv = float(fail[0])
    for l in lad['levels']:
        if l['vmax'] < fv - 1e-6: continue
        t = [v for v in l['teachers'] if v.startswith('Ku12')]
        if not t: break
        L.append(dict(vmax=l['vmax'], teachers=t))
    if not L: why = 'no passed Ku12 teacher at level %s' % fail[0]
if why:
    print('W011B_SKIP', why)
else:
    json.dump(dict(lad, rule=lad['rule'] + '; W011b: Ku 0.12 teachers only, from the failed W011 level %s (W011 teacher %s: %s)' % (fail[0], tch[fail[0]], fail[1]),
                   levels=L), open(out, 'w'), indent=1, ensure_ascii=False)
    print('W011B_RUN', 'from', fail[0], 'after', tch[fail[0]], 'levels', ' '.join('%s:%s' % (l['vmax'], ','.join(l['teachers'])) for l in L))
EOF
$HOME/venv/final/bin/python ~/projects/final_k9map_inputs/w011b/decide.py final_k9map/lab/reports/W011_files/ladder_progress.txt ~/projects/final_k9map_runs/W011/out/teach/lad/ladder.json /dev/null | tee ~/projects/final_k9map_inputs/w011b/decide0.txt
```

- **`W011B_SKIP …`이면 여기서 끝낸다.** 실행 폴더를 만들지 않는다.
  - 짧은 보고 `final_k9map/lab/reports/W011b.md`를 쓴다. 상태 `해당 없음`, 판단 줄 전문, 0단계 출력을 넣는다.
  - 커밋하고 push한다. W012는 이 보고를 보고 시작한다.
- `W011B_RUN …`이면 1단계로 간다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W011b 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, W011에서 이어받기

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W011b
export W11=~/projects/final_k9map_runs/W011
export W5C=~/projects/final_k9map_runs/W005c
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export F11=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011_files
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011b_files
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
mkdir -p "$RUN/out/teach/lad" "$RUN/out/ladder" "$MZK_W" "$OUTF"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_opp as O, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], O.FOLLOW, Z.WIN[Z.MAP], [n for n, _ in O.SETS['dev2']])" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" ~/projects/final_k9map_inputs/w011b/decide.py "$F11/ladder_progress.txt" "$W11/out/teach/lad/ladder.json" "$RUN/out/teach/lad/ladder.json" | tee "$RUN/logs/w011b_decide.txt"
cp "$W11/out/ref.json" "$RUN/out/ref.json"
cp "$W11/out/ladder/state.json" "$RUN/out/ladder/state.json"
cp "$W11/out/teach/lad/"T_Ku12*.json "$RUN/out/teach/lad/"
cp ~/projects/final_k9map_inputs/w011b/decide.py ~/projects/final_k9map_inputs/w011b/decide0.txt "$RUN/logs/"
export RNAME=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['name'])")
export RTS=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['ts'])")
"$PY" -c "import json; s=json.load(open('$RUN/out/ladder/state.json')); p=s['prev']; print('REF', s['ref']['name'], 'PREV', p['label'], p['level'], p.get('d1_lap'), p['ts'])" | tee "$RUN/logs/inherit.txt"
sha256sum "$RTS" "$("$PY" -c "import json; print(json.load(open('$RUN/out/ladder/state.json'))['prev']['ts'])")" | tee -a "$RUN/logs/inherit.txt"
ls "$RUN/out/teach/lad/"
```

- `env_check.txt`는 W011의 `env_check.txt`와 같아야 한다. `A.W` 경로만 `W011b`로 다르다.
- `w011b_decide.txt`가 0단계 `decide0.txt`와 같은 `W011B_RUN` 줄이어야 한다. 다르면 멈추고 둘 다 보고한다.
- `inherit.txt`의 REF는 W011과 같다(B). PREV는 W011 `deploy.txt`의 모델이다(`keep`이면 B).
- `ls` 출력에는 `ladder.json`과, 판단 줄에 나온 Ku12 교사 파일이 있어야 한다.

### 3. 사다리(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/ladder_start.txt"
nohup bash "$TOOLS/w011_ladder.sh" > "$RUN/logs/ladder_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/ladder.pid"
```

- 스크립트는 위에서 export한 `RUN PY SRC MZK_W MZK_MAP W5C RTS RNAME OUTF`를 쓴다. 같은 셸에서 실행한다. **`OUTF`가 `W011b_files`인지 꼭 확인한다**(W011 사본에 쓰면 안 된다).
- 감시, push, STOP 규칙은 W011 5단계와 같다. 경로만 `W011` → `W011b`로 바꾼다.
  - `ladder_progress.txt`에 새 `STAGE_PASS`나 `STAGE_FAIL` 줄이 생기면 바로 `W011b_files`를 커밋하고 push한다.
  - 한 단계의 DAgger가 45분을 넘으면 `touch ~/projects/final_k9map_runs/W011b/out/dagger/dL<v>/STOP`
  - 사다리 전체를 멈추려면 `touch ~/projects/final_k9map_runs/W011b/out/ladder/STOP`
- 끝은 `W011b_files/ladder_progress.txt`의 `LADDER_END` 줄이다.

### 4. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W"
cp "$RUN/logs/"*.txt "$RUN/out/teach/lad/ladder.json" "$RUN/job_manifest.json" "$MZK_W/progress.log" "$OUTF/"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$OUTF/summary_' + f.split('/')[-3] + '_' + f.split('/')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/ladder/L*/*.json') if f.split('/')[-1] in ('dev2.json', 'j2.json')]"
du -sh "$OUTF"
```

## 통과 기준

- 0–2단계 조건이 기대와 같다.
- `W011b_files/ladder_progress.txt`가 `LADDER_END`로 끝나고 `deploy.txt`가 있다(`keep`이어도 끝까지 보고한다).
- `MANIFEST_OK`
- 단계 통과 규칙은 W011과 같다(`ladder.py stage`). 직전 통과 모델은 W011에서 이어받는다.

## 중단 기준

- W011과 같다. 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- 240분을 넘으면 자기 프로세스를 PID 파일로 멈추고, 그때까지의 단계 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `decide0.txt`, `w011b_decide.txt`, `inherit.txt`, `env_check.txt` 전문
- 단계별 표: W011과 같은 항목. 쓴 교사, 시작 학생, 회차별 빠른 점검, 후보, dev D1, dev2, 고른 학생, 판정, 2대 판정, 통과 여부와 이유
- 단계 실패가 "학생이 못 따라감"이면 빠른 점검 실패 위치
- `ladder_progress.txt`, `deploy.txt`, `ladder.log` 끝 40줄 전문
- 최대 GPU 메모리·RAM, 단계별 벽시계
- 안 된 것과 미검증 항목
- `W011b_files/`를 커밋한다.

## 하지 않는 것

- W011 실행 폴더와 `W011_files/` 수정(읽기만 한다)
- 결과를 보고 교사 목록, 단계, 통과 규칙, 시드를 바꾸는 것
- `tools/ladder.py`, `tools/w011_ladder.sh` 수정
- 판정 시드를 단계 모델 이외에 쓰는 것, `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
