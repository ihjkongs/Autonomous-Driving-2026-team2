# W011c — 6.5 단계 다시: W011 S_r4에서 이어서 DAgger, W011 데이터 재사용, TM 비중 0.7, Ku 0.12 교사만

| 항목 | 값 |
|---|---|
| 작업 ID | W011c |
| 상태 | 승인(사용자, 2026-12-16 05:21 KST "오전 11시까지 자동으로 높은 성능의 모델을 만들도록" + 05:35–05:41 KST "학생이 따라갈 수 있는 가장 빠른 교사로 DAgger … 11시까지 이 방식으로 계속 지시서를 내" + 반복 지시 "연구실이 중단 기준에 걸려 멈췄으면 원인을 고친 새 지시서를 push해"). **W012가 끝난 뒤(`W012.md`가 있을 때)에만 시작한다. W013보다 먼저 한다**(사용자: "자원이 겹치면 사다리를 먼저 끝내") |
| 작성 | 노트북 Claude, 2026-12-16 06:43 KST(W011 보고 06:32를 본 뒤, W011b·W012 시작 전) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W011 6.5 단계의 학생 S_r4는 dev D1 10.05초(B 10.35초)였다. 그러나 2대 dev의 TM 플랜트에서 같은 곳(−10.0, 4.5), s ≈ 25.7m의 벽에 4번 닿아 탈락했다. 그 학생에서 DAgger를 이어 가 TM 실패 상태를 더 모으고, 6.5 단계를 다시 판정한다. 통과하면 7.0 → 7.5 → 8.0으로 W011과 같은 규칙으로 올라간다 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `3339450526842a6f884988427d99f4755e511958`(시뮬 코드, W011과 같다) |
| | 사다리 도구: `final_k9map/tools/ladder.py`(W011과 같다, `e3c372d`), **`final_k9map/tools/ladder_level.sh`(새 파일, 이 지시서 커밋)**. `w011_ladder.sh`의 사본에 아래 환경 변수만 더했다. 기본값은 W011과 같다 |
| 입력(읽기만) | W011 실행 폴더 `~/projects/final_k9map_runs/W011/out/`: `ref.json`, `ladder/state.json`, `teach/lad/ladder.json`, `teach/lad/T_Ku12v*.json` |
| | `dagger/dL65/students/S_r4.pt`, `dagger/dL65/ts/S_r4.ts`, `dagger/dL65/data/r1` … `r6`(각 `episodes.json`과 `ep*.npz`) |
| 학습 조합 / 노드 값 | W011과 같다(학습 8/4/4(K9), 시뮬 근접 정지 `lidar`, DAgger 설정은 `ladder_level.sh`). W011과 다른 것은 아래 "W011과 다른 점" 4가지뿐이다 |
| 시드 | 수집 시드 `seed_base` = 301500000 + 10000 × 단계 순번(1부터) → 6.5 단계 301510000(W011은 301410000) |
| | 빠른 점검 301801–02, 교사 2대 점검·2대 dev 301941–42, dev D1 301901–03, 판정 3099xx(W011과 같다. 단계마다 그 단계 모델 하나만 잰다) |
| 시간 상한 | 200분(벽시계). **09:00 KST가 지나면 새 단계를 시작하지 않는다**(`STOP_AFTER=0900`. W013(약 80분)이 11:00 전후에 끝나게 하려는 것이다) |
| 자원 상한 | W011과 같다(수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 시뮬 워커 ≤ 4, 새 폴더 합계 ≤ 30GB). 6.5 단계 학습은 W011 데이터(약 39만 행)를 더 읽는다. RAM이 W011 최대 3.5GB보다 2–3GB 더 들 수 있다(31GB 중) |
| 결과 경로 | `~/projects/final_k9map_runs/W011c/out/`, 보고 `final_k9map/lab/reports/W011c.md`, 결과 사본 `final_k9map/lab/reports/W011c_files/`(단계마다 `stage_D<v>/`를 바로 push) |

## 배경(노트북, 2026-12-16 06:43 KST)

- W011 6.5 단계(연구실 보고 06:32):
  - 교사: Ku11v65는 2대 점검 벽 3/36으로 넘어갔다. Ku12v65(벽 2, 모두 PF `w5c21`)를 썼다.
  - DAgger 6회차(B에서 시작): 빠른 점검 PF·TM·PC를 모두 완주한 회차는 r4뿐이었다. TM은 r3 0/2, r5 0/2, r6 1/2였다.
  - S_r4:
    - dev D1 10.05초(B 10.35초), 벽 여유 14.72cm
    - 2대 dev 완주 14/36, 벽 4. B는 16/36, 벽 0
    - 벽 4회가 모두 TM 플랜트, (−10.0 ~ −10.1, 4.5), s ≈ 25.7m다. `none`(앞차 없음) 1회, `sg3a` 1회, `w5c39` 2회
  - 결과: `STAGE_FAIL 6.5 no_dev_pick` → `DEPLOY B keep`. 판정 시드는 쓰지 않았다.
- 노트북 판단:
  - 교사 Ku12v65는 2대 점검에서 TM 벽이 0이었다. 학생이 TM 동역학의 그 코너에서 교사를 아직 따라가지 못한 것이다. 교사가 너무 빨라서가 아니다.
  - 그래서 같은 교사·같은 단계에서 두 가지를 바꾼다:
    - DAgger를 실패하는 학생(S_r4)에서 이어 가, 그 학생이 벽으로 가는 상태를 더 모은다.
    - TM 비중을 높인다.
  - 6회차 W011 데이터는 같은 교사의 정답이라 그대로 더한다.
  - 7.0 단계 이상도 Ku 0.12 교사만 쓴다. Ku 0.11 교사는 벽 여유가 4.5–6.4cm라 학생 TM 벽 위험이 더 크다(W005a2도 Ku 0.11 8.0에서 바깥 벽).
- 단계 통과 규칙과 선택 규칙은 W011과 같다(`ladder.py`).
  - 직전 통과 모델(PREV)은 W011 `state.json`에서 이어받는다(B, D1 10.35초).
  - 시작 학생 S_r4는 PREV가 아니다. 학습 시작점일 뿐이다.

### W011과 다른 점(이것 말고는 같다)

| 항목 | W011 | W011c |
|---|---|---|
| 교사 목록 | 단계마다 Ku11 먼저, 2대 점검 실패 시 Ku12 | 단계마다 **Ku12만**(`mkladder.py`) |
| 첫 단계(6.5) DAgger 시작 학생 | `state.json`의 `prev`(B) | **W011 `dL65` S_r4**(`INIT0_*`). 7.0 이상은 W011과 같이 직전 통과 모델 |
| 첫 단계 추가 데이터 | 없음 | **W011 `dL65/data/r1`–`r6`**(`EXTRA0`, 가중 1. 이번 회차 데이터는 W011과 같이 최근 2회차 가중 2) |
| TM 비중 `tm_share` | 0.5 | **0.7**(모든 단계) |
| 수집 시드 | 301400000 + 10000k | 301500000 + 10000k |

- 노트북 확인(06:43 KST, 가짜 시뮬 결과, 실제 시뮬 아님):
  - 전부 통과: 6.5는 W011 S_r4에서 시작했다(추가 데이터 6개 폴더, `tm_share` 0.7, `seed_base` 301510000). 7.0은 W011c `dL65` 학생에서 시작했고 추가 데이터는 없었다. 결과 `DEPLOY D80 faster`
  - 7.0 판정 실패: `DEPLOY D65 faster`
  - `STOP_AFTER` 지남: 단계를 시작하지 않고 `DEPLOY B keep`
  - W011 `state.json` 기록(6.5 실패)이 W011c `state.json`의 `history`에 남았다. W011 실행 폴더는 바뀌지 않았다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W011c_out_ladder_tm.md
git merge-base --is-ancestor 3339450526842a6f884988427d99f4755e511958 HEAD && echo COMMIT_OK
git diff --quiet e3c372d HEAD -- final_k9map/tools/ladder.py final_k9map/tools/w011_ladder.sh && echo TOOLS_SAME
sha256sum final_k9map/tools/ladder_level.sh
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W011.md final_k9map/lab/reports/W011b.md final_k9map/lab/reports/W012.md
for J in W011 W011b; do kill -0 "$(cat ~/projects/final_k9map_runs/$J/logs/ladder.pid 2>/dev/null)" 2>/dev/null && echo "$J RUNNING" || echo "$J NOT_RUNNING"; done
ls ~/projects/final_k9map_runs/W011/out/ladder/state.json ~/projects/final_k9map_runs/W011/out/teach/lad/ladder.json ~/projects/final_k9map_runs/W011/out/ref.json
ls ~/projects/final_k9map_runs/W011/out/dagger/dL65/students/S_r4.pt ~/projects/final_k9map_runs/W011/out/dagger/dL65/ts/S_r4.ts
ls ~/projects/final_k9map_runs/W011/out/dagger/dL65/data/r{1,2,3,4,5,6}/episodes.json
date +%H:%M
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다.
- `COMMIT_OK`, `TOOLS_SAME`, 호스트 `[OK]`
- `ladder_level.sh`의 SHA256이 `8373b0ec98c1a26d2def5306ad77516a3150017e37178fd5c2409a7a710722a8`이어야 한다.
- **`W011.md`, `W011b.md`, `W012.md`가 모두 있고, W011·W011b가 `NOT_RUNNING`이다.** 하나라도 아니면 시작하지 않는다. 보고도 쓰지 않고, 다음 `git pull`(약 10분 뒤)에 다시 확인한다. W012가 돌고 있으면 기다린다.
- W011 파일 `ls`가 모두 있어야 한다. 없으면 멈추고 보고한다.
- **`date`가 09:00을 지났으면 시작하지 않는다.** 짧은 보고 `W011c.md`를 쓴다. 상태는 `해당 없음(09:00 이후)`이다. push하고 끝낸다(W013은 이 보고를 보고 시작한다).
- GPU 사용 중인 프로세스가 없다. 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W011c 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, W011에서 이어받기, 사다리 설정

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W011c
export W11=~/projects/final_k9map_runs/W011
export W5C=~/projects/final_k9map_runs/W005c
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011c_files
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
mkdir -p "$RUN/out/teach/lad" "$RUN/out/ladder" "$MZK_W" "$OUTF" ~/projects/final_k9map_inputs/w011c
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_opp as O, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], O.FOLLOW, Z.WIN[Z.MAP], [n for n, _ in O.SETS['dev2']])" 2>&1 | tee "$RUN/logs/env_check.txt"
cat > ~/projects/final_k9map_inputs/w011c/mkladder.py <<'EOF'
import json, sys
lad = json.load(open(sys.argv[1])); out = sys.argv[2]
L = [dict(vmax=l['vmax'], teachers=[v for v in l['teachers'] if v.startswith('Ku12')]) for l in lad['levels']]
L = [l for l in L if l['teachers']]
json.dump(dict(lad, rule=lad['rule'] + '; W011c: Ku 0.12 teachers only (W011 6.5 student hit the TM wall at s 25.7 with 4-15 cm teachers)', levels=L), open(out, 'w'), indent=1, ensure_ascii=False)
print('W011C_LADDER', ' '.join('%s:%s' % (l['vmax'], ','.join(l['teachers'])) for l in L))
EOF
"$PY" ~/projects/final_k9map_inputs/w011c/mkladder.py "$W11/out/teach/lad/ladder.json" "$RUN/out/teach/lad/ladder.json" | tee "$RUN/logs/w011c_ladder.txt"
cp ~/projects/final_k9map_inputs/w011c/mkladder.py "$RUN/logs/"
cp "$W11/out/ref.json" "$RUN/out/ref.json"
cp "$W11/out/ladder/state.json" "$RUN/out/ladder/state.json"
export RNAME=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['name'])")
export RTS=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['ts'])")
export LADDER_JSON=$RUN/out/teach/lad/ladder.json
export TEACH_DIR=$W11/out/teach/lad
export SEED0=301500000 TM_SHARE=0.7 TM_W=1.0 STOP_AFTER=0900
export INIT0_PT=$W11/out/dagger/dL65/students/S_r4.pt
export INIT0_TS=$W11/out/dagger/dL65/ts/S_r4.ts
export INIT0_LABEL=W011_S_r4
export EXTRA0=$("$PY" -c "import json; print(json.dumps(['$W11/out/dagger/dL65/data/r%d' % r for r in range(1, 7)]))")
"$PY" -c "import json; s=json.load(open('$RUN/out/ladder/state.json')); p=s['prev']; print('REF', s['ref']['name'], 'PREV', p['label'], p['level'], p.get('d1_lap'), p['ts'])" | tee "$RUN/logs/inherit.txt"
sha256sum "$RTS" "$INIT0_TS" "$INIT0_PT" | tee -a "$RUN/logs/inherit.txt"
"$PY" -c "import json, sys; n = [len(json.load(open(d + '/episodes.json'))) for d in json.loads(sys.argv[1])]; print('EXTRA0', len(n), 'dirs', n, 'episodes')" "$EXTRA0" | tee -a "$RUN/logs/inherit.txt"
env | grep -E '^(LADDER_JSON|TEACH_DIR|SEED0|TM_SHARE|TM_W|STOP_AFTER|INIT0_LABEL|OUTF)=' | sort | tee "$RUN/logs/overrides.txt"
```

- `env_check.txt`는 W011의 `env_check.txt`와 같아야 한다. `A.W` 경로만 `W011c`로 다르다.
- `w011c_ladder.txt` 기대 출력:

```text
W011C_LADDER 6.5:Ku12v65 7.0:Ku12v70 7.5:Ku12v75 8.0:Ku12v80
```

- `inherit.txt`:
  - `REF B PREV B None 10.35 …`(W011 `deploy.txt`가 `DEPLOY B keep`이다)
  - B의 SHA256은 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`
  - `EXTRA0 6 dirs [60, 60, 60, 60, 60, 60] episodes` 정도(W011 회차마다 60개 수집)
- `overrides.txt`의 `OUTF`가 `W011c_files`여야 한다(W011 사본에 쓰면 안 된다).
- 하나라도 다르면 멈추고 보고한다.

### 3. 사다리(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/ladder_start.txt"
nohup bash "$TOOLS/ladder_level.sh" > "$RUN/logs/ladder_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/ladder.pid"
```

- 스크립트는 위에서 export한 값을 쓴다. 같은 셸에서 실행한다.
- 첫 줄 확인(1분 안):

```bash
head -2 "$RUN/logs/ladder.log"
```

  - `LADDER start levels [6.5 7.0 7.5 8.0] rounds 6 stop_after 0900 gpu_frac … seed0 301500000 tm_share 0.7 tm_w 1.0 init0 …/W011/out/dagger/dL65/ts/S_r4.ts extra0 [...6개...]`
- 감시, push, STOP 규칙은 W011 5단계와 같다. 경로만 `W011` → `W011c`로 바꾼다.
  - `ladder_progress.txt`에 새 `STAGE_PASS`나 `STAGE_FAIL` 줄이 생기면 바로 `W011c_files`를 커밋하고 push한다. 노트북이 15분마다 받아서 통과 모델을 등록한다.
  - 한 단계의 DAgger가 45분을 넘으면 `touch ~/projects/final_k9map_runs/W011c/out/dagger/dL<v>/STOP`
  - 사다리 전체를 멈추려면 `touch ~/projects/final_k9map_runs/W011c/out/ladder/STOP`
  - 첫 단계 첫 회차에서 에피소드의 절반 이상이 `error`이면 사다리 STOP과 DAgger STOP을 만들고 보고한다.
- 6.5 단계 첫 회차 `[r1] collected` 줄의 `outcomes`에서 TM 에피소드(`TM:`·`TM+opp:`) 합이 약 42/60(0.7)인지 본다. 크게 다르면(30 미만) 보고에 적는다. 멈추지는 않는다.
- 끝은 `W011c_files/ladder_progress.txt`의 `LADDER_END` 줄이다.

### 4. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W"
cp "$RUN/logs/"*.txt "$RUN/logs/mkladder.py" "$RUN/out/teach/lad/ladder.json" "$RUN/job_manifest.json" "$MZK_W/progress.log" "$OUTF/"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$OUTF/summary_' + f.split('/')[-2] + '_' + f.split('/')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/ladder/L*/*.json') if f.split('/')[-1] in ('dev2.json', 'j2.json')]"
for L in "$RUN"/out/ladder/L*; do N=$(basename "$L"); [ -d "$OUTF/stage_D${N#L}" ] && continue; mkdir -p "$OUTF/$N"; cp "$L"/cfg.json "$L"/cands.txt "$L"/rank_d1.txt "$L"/rank_used.txt "$L"/dev2_gate.txt "$L"/pick.txt "$L"/t_gate_*.txt "$MZK_W/d$N/rounds.json" "$OUTF/$N/" 2>/dev/null; done
du -sh "$OUTF"
```

- 마지막 `for`는 판정 전에 실패한 단계(사다리가 `stage_D<v>/`를 만들지 않는다)의 근거 파일을 `W011c_files/L<v>/`에 남긴다. W011 보고에서 연구실이 손으로 한 것과 같다.

## 통과 기준

- 0–2단계 조건이 기대와 같다.
- `W011c_files/ladder_progress.txt`가 `LADDER_END`로 끝나고 `deploy.txt`가 있다(`keep`이어도 끝까지 보고한다).
- `MANIFEST_OK`
- 단계 통과 규칙은 W011과 같다(`ladder.py stage`). 단독 판정 통과, 2대 판정 완주 ≥ REF 18/40, 벽 0, 오정지 0, 판정 D1 < PREV.

## 중단 기준

- W011과 같다. 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- 200분을 넘으면 자기 프로세스를 PID 파일로 멈추고, 그때까지의 단계 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `w011c_ladder.txt`, `inherit.txt`, `overrides.txt`, `env_check.txt` 전문
- 단계별 표: W011과 같은 항목. 쓴 교사, 시작 학생, 회차별 빠른 점검(PF / TM / PC), 회차별 수집 `outcomes`의 TM 개수, 후보, dev D1, dev2, 고른 학생, 판정, 2대 판정, 통과 여부와 이유
- 6.5 단계 dev2의 TM 벽 위치(s, x, y). W011 S_r4의 s ≈ 25.7과 같은 곳인지 적는다
- `ladder_progress.txt`, `deploy.txt`, `ladder.log` 끝 40줄 전문
- 최대 GPU 메모리·RAM, 단계별 벽시계
- 안 된 것과 미검증 항목
- `W011c_files/`를 커밋한다.

## 하지 않는 것

- W011·W011b 실행 폴더와 `W011_files/`·`W011b_files/` 수정(읽기만 한다)
- 결과를 보고 교사 목록, 단계, 통과 규칙, 시드, `tm_share`를 바꾸는 것
- `tools/ladder.py`, `tools/w011_ladder.sh`, `tools/ladder_level.sh` 수정
- 판정 시드를 단계 모델 이외에 쓰는 것, `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
