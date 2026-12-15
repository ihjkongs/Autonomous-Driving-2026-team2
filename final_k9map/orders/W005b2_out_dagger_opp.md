# W005b2 — 외곽 앞차 DAgger(W005c 학생에서 이어서, 교사 최고 6m/s) + 단독·2대 dev 선택

| 항목 | 값 |
|---|---|
| 작업 ID | W005b2 (W005b 재실행. W005b는 W005a2 학생이 없어 2단계 `[STOP] no W005a2 student`로 멈출 예정) |
| 상태 | **승인** — 사용자 계획(외곽만, 앞차를 인지하고 박지 않기, 추월 없음, 2026-12-15 밤 KST) |
| 작성 | 노트북 Claude, 2026-12-16 01:01 KST. W005b(23:55 작성, 00:40 개정: 진동 대체 `choice_osc`)를 그대로 옮기고 다음만 바꿨다. |
| | 입력: W004b 교사·W005a2 학생 → **W005c 교사(`vmax` 6.0, Ku 0.12)와 W005c 학생**(`W4`, `W5`가 둘 다 `~/projects/final_k9map_runs/W005c`) |
| | 실행 폴더·보고: W005b → W005b2. 수집 시드 대역: 301300000 → 301600000 |
| | 선택 규칙, 시나리오, CFG의 나머지 값, 코드 커밋(db6a0d4)은 같다. |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W005c 학생에게 앞차 뒤에서 속도를 낮추는 것을 DAgger로 가르친다. 결과는 본선 주 후보(PLAN D4)다. |
| | 순서: (1) 2대 코드 작동 확인 → (2) 교사 2대 점검 → (3) 앞차 DAgger → (4) 단독 D1 + 2대 점검 + D2·TM6로 선택 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `db6a0d413c4f3fa351226b2eced9cedbb011c343` |
| 입력 | 묶음 A, W005c `out/teach/T_out.json`·`out/dev/osc_limit.json`(W004b 값 복사), W005c 결과(학생 pt/TS, 수집 데이터 `data/r*`, dev 결과) |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 미정 |
| 시드 | 수집 301600000 + 1000 × 회차 + i(W005a2 3012…, W005c 3015… 대역과 겹치지 않음) |
| | 교사 2대 점검 301001–301002, 회차별 빠른 점검 301801–301802 |
| | dev D1·D2·TM6 301901–301926, 2대 dev 301941–301942 |
| | 판정 3099xx는 쓰지 않는다. |
| 시간 상한 | 120분(벽시계). 학습 회차는 DAgger 시작 후 75분이 지나면 다음 회차에 들어가지 않는다. |
| 자원 상한 | 수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 새 폴더 합계 ≤ 20GB, Windows 여유 ≥ 20GB, 시뮬 워커 ≤ 4 |
| 결과 경로 | `~/projects/final_k9map_runs/W005b2/out/` |
| | 보고 `final_k9map/lab/reports/W005b2.md`, 작은 결과 사본 `final_k9map/lab/reports/W005b2_files/` |

## 배경(노트북, 2026-12-15 23:55 KST)

- **새 파일 `mzK_opp.py`:** `hj_sim99da.drive98`을 2대로 복사했다.
  - 우리 차(0번)는 drive98과 같다. 앞차(1번)는 중심선 순수추종(fd2.PP 사본)이고, 시뮬 기본 구동이다.
  - 우리 차 관측은 자기 LiDAR 1080빔 × 4프레임이다. 앞차 LiDAR 모양은 `hj_tacar`(조교차 실측)다.
- **교사 추종 속도(`FollowT`):**
  - 간격은 교사선을 따라 잰 앞차까지의 거리(9m 이내, 교사선에서 0.7m 이내)다.
  - 속도 라벨 = min(교사, max(1.1, safe_following_speed(간격 − 0.57, 앞차 속도, 제동 2, 반응 0.6, 정지 간격 0.8) / 속도 배율))
- **근접 정지(시뮬 하네스, `stop='priv'`):**
  - 앞차가 우리 차 기준 앞쪽, 범퍼 간격 0.8m 이하, 옆으로 0.35m 이내이면 속도 명령을 0으로 한다. 간격이 0.9m를 넘으면 푼다.
  - 노드 근접 정지(PLAN 1.2)를 대신하는 이상적인 규칙이다. LiDAR만으로 하는 규칙은 노드 사본(L-D)과 W008에서 따로 잰다.
- **DAgger 앞차 에피소드(`mzK_dagger` CFG `p_opp` 0.5):**
  - PP 앞차(1.5–4.5m/s, 횡가속 3/4/5) 60%
  - 1–5초 서 있다 출발하는 차(옆 위치 −0.3–0.3m) 40%
  - 0.15–0.5랩 앞에 둔다. 차 모양은 `hj_tacar.TA_DR`에서 무작위로 뽑는다.
  - 앞차가 없는 에피소드는 W005a2·W005c와 같은 코드 경로다.
- **노트북 확인(시뮬 없음):**
  - import, 합성 자세에서 교사 라벨(간격 9 / 6 / 3m, 정지 앞차 → 4.16 / 3.05 / 1.52, 1.5m 이하 → 1.10)
  - 작업 목록 생성, 2대 관문(`gate`)을 가짜 결과로 확인했다.
  - **2대 주행은 노트북에서 돌려 보지 않았다.** 그래서 3단계 작동 확인이 먼저다.

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
git merge-base --is-ancestor db6a0d413c4f3fa351226b2eced9cedbb011c343 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
export W4=~/projects/final_k9map_runs/W005c
export W5=~/projects/final_k9map_runs/W005c
cat "$W4/out/teach/T_out.json"
cat "$W4/out/dev/osc_limit.json"
cat "$W5/out/dev/choice.json" 2>/dev/null | head -30
tail -12 "$W5/out/dagger/progress.log"
kill -0 "$(cat "$W5/logs/dagger.pid")" && echo W005C_STILL_RUNNING
uptime
nproc
free -h
df -h ~ /mnt/c
nvidia-smi
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 하나라도 아니면 시작하지 않고 보고한다.

- `COMMIT_OK`, 호스트 `[OK]`
- W005c가 끝났다. `W005C_STILL_RUNNING`이 나오지 않고, W005c 보고가 커밋돼 있다.
- W005c 교사가 W005c 3단계 통과 조건을 만족했다(아니면 시작하지 않고 보고한다).
- `T_out.json`과 `osc_limit.json`이 있다.
- GPU 여유 메모리가 3GB 이상이고, 여유 메모리가 8GB 이상이다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W005b2 db6a0d413c4f3fa351226b2eced9cedbb011c343 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 20이어야 한다(`mzK_opp.py`가 추가됨).

### 2. 환경, 시작 학생(A2), 이전 데이터

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W005b2
export W4=~/projects/final_k9map_runs/W005c
export W5=~/projects/final_k9map_runs/W005c
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
mkdir -p "$MZK_W" "$RUN/out/dev" "$RUN/out/opp"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_opp as O, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], O.FOLLOW, Z.WIN[Z.MAP])" 2>&1 | tee "$RUN/logs/env_check.txt"
```

기대 출력: `FinalIsland_20261215_out <RUN>/out/dagger (8.0, 4.0, 4.0) {'braking': 2.0, 'reaction': 0.6, 'standstill': 0.8, 'car_len': 0.57, 'horizon': 9.0, 'lat_max': 0.7, 'floor': 1.1} ((43.3, 1000000000.0), (-1000000000.0, 5.2))`

시작 학생 A2를 정한다.

- W005c `choice.json`의 `choice`가 있으면 그것을 쓴다.
- 없으면 `rank_d1.json`의 첫 번째를 쓴다.
- 그것도 없으면 **진동 대체 순위**의 첫 번째를 쓴다(00:40 개정).
  - 대상: `rank_d1.json`의 `rows` 중 D1 탈락 이유(`d1_why`)가 직선 진동 hp_rms 하나뿐이고, hp_rms가 X9의 2.5배 이하인 `S_r`
  - 3/3 완주, 여유 4cm 이상, 감사 통과, 반전율 기준은 모두 만족한 후보다.
  - 순서: D1 랩이 빠른 순, 같으면 나중 회차가 앞선다.
- 그것도 없으면 `cands.txt`의 마지막 줄을 쓴다.

```bash
cd "$SRC"
"$PY" - "$W5/out/dev" "$W5/out/dagger/dOut" <<'EOF' 2>&1 | tee "$RUN/out/a2.txt"
import json, sys
from pathlib import Path
dev = Path(sys.argv[1]); d = Path(sys.argv[2]); lab = why = None
c = json.load(open(dev / 'choice.json')).get('choice') if (dev / 'choice.json').exists() else None
rk = json.load(open(dev / 'rank_d1.json')).get('d1_ranking', []) if (dev / 'rank_d1.json').exists() else []
cl = [l.split('=')[0] for l in open(dev / 'cands.txt') if '=' in l] if (dev / 'cands.txt').exists() else []
rk = [l for l in rk if l.startswith('S_r')]
ro = []
if (dev / 'rank_d1.json').exists():
    R = json.load(open(dev / 'rank_d1.json')); cap = round(2.5 * R['osc']['x9_hp_rms'], 5)
    x = [w for w in R['rows'] if w['label'].startswith('S_r') and w.get('d1_why') and all(s.startswith('hp ') for s in w['d1_why']) and w.get('hp_rms') is not None and w['hp_rms'] <= cap]
    ro = [w['label'] for w in sorted(x, key=lambda w: (w['d1_lap'], -int(w['label'].split('_r')[-1])))]
if c: lab, why = c['label'], 'choice'
elif rk: lab, why = rk[0], 'd1_rank_first'
elif ro: lab, why = ro[0], 'd1_osc_only_first'
elif cl: lab, why = cl[-1], 'last_cand'
if not lab: sys.exit('[STOP] no W005c student')
r = lab.split('_r')[-1]
print('A2LABEL', lab, why)
print('A2PT', d / 'students' / f'S_r{r}.pt')
print('A2TS', d / 'ts' / f'S_r{r}.ts')
EOF
export A2PT=$(awk '/^A2PT/{print $2}' "$RUN/out/a2.txt")
export A2TS=$(awk '/^A2TS/{print $2}' "$RUN/out/a2.txt")
ls -l "$A2PT" "$A2TS"
sha256sum "$A2PT" "$A2TS" | tee -a "$RUN/out/a2.txt"
ls -d "$W5"/out/dagger/dOut/data/r* | tee "$RUN/out/extra_dirs.txt"
```

- `A2PT`와 `A2TS`가 없으면 멈추고 보고한다.

### 3. 2대 코드 작동 확인(짧게, 시뮬 3개)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/smoke_start.txt"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_all_T.json" check K9 PF "T=teacher:$W4/out/teach/T_out.json" "A2=$A2TS"
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_all_T.json')); json.dump([j for j in J if j['label'] in ('PF|T|sg3a','PF|A2|pp3')], open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_opp.py run "$RUN/out/opp/smoke.json" 2 1 301001 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke_opp.txt"
"$PY" - "$W4/out/teach/T_out.json" "$A2TS" "$RUN/out/smoke_ep" <<'EOF' 2>&1 | tee "$RUN/logs/smoke_dagger_ep.txt"
import json, sys
from pathlib import Path
import mzK_dagger as A
tp = json.load(open(sys.argv[1]))['tp']; out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
A.CFG.update(combo='K9', tm_share=0.5, limits=[8.0], p_rand=0.0, p_opp=1.0, opp_stop='priv', follow={}, lon_wide_p=0.5, p_sd=0.3)
r = A._episode((0, 0, 301299999, sys.argv[2], 0.3, str(out), tp, 1))
print(json.dumps({k: r.get(k) for k in ('outcome', 'rows', 'opp', 'contact', 'n_stop', 'mingap', 'follow_lim_frac', 'progress_m', 'tb')}, default=str))
EOF
date '+%F %T' > "$RUN/logs/smoke_end.txt"
```

다음을 모두 만족해야 계속한다. 아니면 멈추고 해당 로그 전문을 보고한다. 노트북이 고친다.

- `smoke_opp.txt`에 `Traceback`이 없다.
- 결과 줄이 2개다(`PF|T|sg3a`, `PF|A2|pp3`).
- `smoke_dagger_ep.txt`의 `outcome`이 `error`가 아니고, `rows`가 100 이상이며, `tb`가 null이다.

### 4. 교사 2대 점검(워커 4) + A2 2대 기준

- 교사(추종 포함)와 A2를 PF·TM × 7개 시나리오 × 시드 2개 × 3랩으로 잰다.
- 시나리오: `none`, `pp2`, `pp3`, `pp45`, `sg3a`, `sg3b`, `sg5w`(`mzK_opp.SETS['check']`)
- 근접 정지는 `priv`다.

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/phase1_start.txt"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_t.json" check K9 PF,TM "T=teacher:$W4/out/teach/T_out.json" "A2=$A2TS"
"$PY" mzK_opp.py run "$RUN/out/opp/t_check.json" 4 3 301001,301002 "$RUN/out/opp/jobs_t.json" > "$RUN/logs/t_check.log" 2>&1
"$PY" mzK_opp.py gate "$RUN/out/opp/t_gate.json" "$RUN/out/opp/t_check.json" 2>&1 | tee "$RUN/logs/t_gate.txt"
date '+%F %T' > "$RUN/logs/phase1_end.txt"
```

- `t_gate.txt`의 `OPP_PASS`에 `T`가 있어야 DAgger를 시작한다. 없으면 멈추고 보고한다. 교사의 앞차 접촉·벽 충돌·정체 위치(`fails`)를 그대로 적는다.
- A2의 결과는 기준값이다. 통과 여부와 관계없이 보고한다.

### 5. 앞차 DAgger(백그라운드)

```bash
cd "$SRC"
GPUFRAC=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
"$PY" - "$W4/out/teach/T_out.json" "$A2PT" "$A2TS" "$RUN/out/extra_dirs.txt" "$GPUFRAC" <<'EOF' > "$RUN/out/cfg_dOpp.json"
import json, sys
t, pt, ts, xd, g = sys.argv[1:6]
cfg = {"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.5, "limits": [8.0], "laps": 3, "n_ep": 60,
       "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts, "rounds_used": None,
       "p_sd": 0.3, "sub": "dOpp", "lon_wide_p": 0.5, "seed_base": 301600000, "workers": 3, "gpu_frac": float(g), "w_tc": 0.0,
       "devq_seeds": "301801,301802", "min_free_gb": 20, "p_opp": 0.5, "opp_stop": "priv", "follow": {},
       "extra_dirs": [l.strip() for l in open(xd) if l.strip()]}
print(json.dumps(cfg))
EOF
cat "$RUN/out/cfg_dOpp.json"
date '+%F %T' > "$RUN/logs/dagger_start.txt"
nohup "$PY" mzK_dagger.py rounds 1 10 "$(cat "$RUN/out/cfg_dOpp.json")" > "$RUN/logs/dagger.log" 2>&1 &
echo $! > "$RUN/logs/dagger.pid"
```

- 이전 데이터(W005c `data/r*`)는 가중치 1로 함께 학습한다. 새 회차 중 최근 두 회차는 2배다.
- 진행은 10분마다 확인한다.

```bash
tail -4 "$MZK_W/progress.log"
free -h | head -2
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
```

- `[rN] collected` 줄에서 `PF+opp:`·`TM+opp:` 결과를 본다. `collision_car` 비율이 회차가 지나며 줄어드는지 보고에 적는다.
- DAgger 시작 후 75분이 지났는데 회차가 남았다면 STOP 파일을 만든다. 진행 중인 회차는 끝까지 돈다.

```bash
touch "$MZK_W/dOpp/STOP"
```

- DAgger 프로세스가 끝날 때까지 기다린다(`kill -0 $(cat "$RUN/logs/dagger.pid")`가 실패하면 끝난 것이다).
- 예외로 끝났으면 `dagger.log` 끝 40줄을 보고한다. 이미 저장된 회차로 6단계를 계속한다.
- 첫 회차 수집에서 `+opp` 에피소드의 절반 이상이 `error`이면 STOP을 만들고, `episodes.json`의 첫 `tb`를 보고한다.

### 6. dev 선택(워커 4)

**선택 규칙**(결과 전 고정):

- **후보:** 3회차 이후, 빠른 점검을 모두 완주한 회차 중 마지막 4개(`mzK_select.py cands`)
- **단독 D1 자격**(W005a·W005a2·W005c와 같다):
  - PF 10랩 × 301901–03, 3/3 완주
  - 여유 4cm 이상, 감사 실패 0
  - 직선 진동이 W004b X9 값의 1.5배 이하
- **2대 관문**(`mzK_opp.py gate`): 대상은 D1 자격을 얻은 후보와 A2다.
  - PF·TM × 7개 시나리오 × 301941–42 × 3랩을 모두 완주해야 한다.
  - 앞차 접촉 0, 벽 충돌 0, 정체 0이다.
- **최종:** D1 순위(빠른 순, 0.02초 안이면 나중 회차가 앞섬)대로 2대 관문을 통과한 `S_r` 후보 상위 2개의 D2·TM6를 잰다.
  - D2(8 plant × 301911 × 10랩)가 7/8 이상이고 TM6(301921–26 × 3랩)가 5/6 이상인 첫 후보를 고른다.
- A2는 기준값으로만 잰다. 최종 후보가 아니다.
- **진동 대체 단계 `choice_osc`**(2026-12-16 00:40 KST 추가, W005b 결과 전):
  - **이유:** W004b 교사(vm03 Ku11)의 PF 직선 진동이 0.097로 X9(0.048)의 약 2배다. 교사를 흉내 낸 학생이 위 D1 진동 기준(X9 × 1.5)에서 모두 떨어지면 B가 없어진다.
  - **쓰는 때:** D1 자격을 얻은 `S_r` 후보가 하나도 없을 때만 쓴다. 자격 후보가 하나라도 있으면 원래 규칙 그대로이고 `choice_osc`는 만들지 않는다.
  - **대상:** D1 탈락 이유가 hp_rms 하나뿐이고 hp_rms ≤ 2.5 × X9(`rank_used.json`의 `hp_fallback_cap`)인 `S_r`
    - 3/3 완주, 여유 4cm 이상, 감사 통과, 반전율 ≤ 1.5 × X9는 그대로 요구한다.
  - **순서:** D1 랩이 빠른 순, 같으면 나중 회차가 앞선다.
  - **이후 절차:** 같은 2대 관문, 같은 D2·TM6 기준을 거친다. 통과한 첫 후보를 `choice.json`의 `choice_osc`에 적는다. `choice`는 null로 남는다.
  - 실차에서는 직선 흔들림을 단계 시험으로 확인할 대상이라는 표시다.

```bash
cd "$SRC"
"$PY" mzK_select.py cands "$MZK_W/dOpp/rounds.json" 4 | tee "$RUN/out/dev/cands.txt"
date '+%F %T' > "$RUN/logs/dev_start.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d1.jsonl" 4 K9 D1 $(cat "$RUN/out/dev/cands.txt") "A2=$A2TS" > "$RUN/logs/dev_d1.log" 2>&1
"$PY" mzK_select.py choose "$RUN/out/dev/rank_d1.json" "$W4/out/dev/osc_limit.json" "$RUN/out/dev/d1.jsonl" 2>&1 | tee "$RUN/logs/rank_d1.txt"
"$PY" - "$RUN/out/dev/rank_d1.json" "$RUN/out/dev/rank_used.json" <<'EOF' 2>&1 | tee "$RUN/logs/rank_used.txt"
import json, sys
r = json.load(open(sys.argv[1])); cap = round(2.5 * r['osc']['x9_hp_rms'], 5)
L = [l for l in r['d1_ranking'] if l.startswith('S_r')]; mode = 'strict'
if not L:
    x = [w for w in r['rows'] if w['label'].startswith('S_r') and w.get('d1_why') and all(s.startswith('hp ') for s in w['d1_why']) and w.get('hp_rms') is not None and w['hp_rms'] <= cap]
    L = [w['label'] for w in sorted(x, key=lambda w: (w['d1_lap'], -int(w['label'].split('_r')[-1])))]
    mode = 'osc_fallback' if L else 'none'
json.dump(dict(r, d1_ranking=L + [l for l in r['d1_ranking'] if not l.startswith('S_r')], mode=mode, hp_fallback_cap=cap), open(sys.argv[2], 'w'), indent=1, ensure_ascii=False)
print('RANK_MODE', mode, 'hp_fallback_cap', cap, L)
EOF
DRV=$("$PY" -c "import json, os; r=json.load(open('$RUN/out/dev/rank_used.json')); c=dict(l.strip().split('=',1) for l in open('$RUN/out/dev/cands.txt') if '=' in l); c['A2']=os.environ['A2TS']; L=[l for l in r['d1_ranking'] if l in c]; L=L+(['A2'] if 'A2' not in L else []); print(' '.join(l+'='+c[l] for l in L))")
echo "$DRV" | tee "$RUN/out/dev/opp_drivers.txt"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_dev.json" check K9 PF,TM $DRV
"$PY" mzK_opp.py run "$RUN/out/opp/dev_check.json" 4 3 301941,301942 "$RUN/out/opp/jobs_dev.json" > "$RUN/logs/dev_opp.log" 2>&1
"$PY" mzK_opp.py gate "$RUN/out/opp/dev_gate.json" "$RUN/out/opp/dev_check.json" "$RUN/out/dev/rank_used.json" 2>&1 | tee "$RUN/logs/dev_gate.txt"
TOP=$("$PY" -c "import json; g=json.load(open('$RUN/out/opp/dev_gate.json')); c=dict(l.strip().split('=',1) for l in open('$RUN/out/dev/cands.txt') if '=' in l); print(' '.join(l+'='+c[l] for l in [x for x in g['opp_pass'] if x.startswith('S_r')][:2]))")
echo "$TOP" | tee "$RUN/out/dev/top2.txt"
```

- `cands.txt`가 비어 있으면(빠른 점검을 모두 완주한 회차가 없으면) 다음과 같이 한다.
  - 마지막 2개 회차로 D1과 2대 점검만 하고 보고한다.
  - 최종 선택은 없음(`choice: null`)으로 둔다.
- `TOP`이 비어 있으면 D2·TM6를 건너뛰고 `choice: null`로 보고한다.
- 비어 있지 않으면 계속한다.

```bash
cd "$SRC"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d2tm6.jsonl" 4 K9 D2,TM6 $TOP > "$RUN/logs/dev_d2tm6.log" 2>&1
"$PY" mzK_select.py choose "$RUN/out/dev/choice.json" "$W4/out/dev/osc_limit.json" "$RUN/out/dev/d1.jsonl" "$RUN/out/dev/d2tm6.jsonl" 2>&1 | tee "$RUN/logs/choice.txt"
"$PY" - "$RUN/out/dev/choice.json" "$RUN/out/dev/rank_used.json" "$RUN/out/opp/dev_gate.json" <<'EOF' 2>&1 | tee "$RUN/logs/choice_osc.txt"
import json, sys
c = json.load(open(sys.argv[1])); u = json.load(open(sys.argv[2])); g = json.load(open(sys.argv[3]))
if c.get('choice') or u.get('mode') != 'osc_fallback':
    print('CHOICE_OSC not_used', u.get('mode')); sys.exit(0)
rows = {x['label']: x for x in c['rows']}; c['choice_osc'] = None
for l in [x for x in g['opp_pass'] if x.startswith('S_r')]:
    x = rows.get(l, {}); d2 = x.get('d2'); tm = x.get('tm6')
    if not d2 or not tm: continue
    n2, m2 = map(int, d2.split('/')); nt, mt = map(int, tm.split('/'))
    if m2 == 8 and n2 >= 7 and mt == 6 and nt >= 5:
        c['choice_osc'] = dict(label=l, d1_lap=x['d1_lap'], d1_clr=x['d1_clr'], hp_rms=x['hp_rms'], sign_rate=x['sign_rate'], d2=d2, d2_clr=x.get('d2_clr'),
                               tm6=tm, tm6_clr=x.get('tm6_clr'), hp_limit=c['osc']['hp_limit'], hp_fallback_cap=u['hp_fallback_cap'],
                               note='only D1 item failed: straight-line hp_rms above 1.5 x X9 (<= 2.5 x X9)')
        break
json.dump(c, open(sys.argv[1], 'w'), indent=1, ensure_ascii=False)
print('CHOICE_OSC', json.dumps(c['choice_osc'], ensure_ascii=False))
EOF
"$PY" hj_dev99da.py table "$RUN/out/dev/d1.jsonl" "$RUN/out/dev/d2tm6.jsonl" --md "$RUN/out/dev/dev_table.md"
date '+%F %T' > "$RUN/logs/dev_end.txt"
```

- `choice.json`의 `choice`는 D2·TM6를 잰 후보(2대 관문 통과)만 될 수 있다.
- `choice_osc`는 `rank_used.txt`의 `RANK_MODE`가 `osc_fallback`일 때만 생긴다. 같은 2대 관문과 D2·TM6 기준을 통과한 후보만 될 수 있다.

### 7. 고른 학생 기록과 결과 사본

```bash
cd "$SRC"
"$PY" - "$RUN/out/dev/choice.json" "$MZK_W/dOpp" <<'EOF' 2>&1 | tee "$RUN/logs/chosen.txt"
import hashlib, json, sys
from pathlib import Path
j = json.load(open(sys.argv[1])); d = Path(sys.argv[2])
c = j.get('choice') or j.get('choice_osc')
if not c:
    print('CHOICE none'); sys.exit(0)
print('CHOSEN_FROM', 'choice' if j.get('choice') else 'choice_osc', c['label'])
r = c['label'].split('_r')[-1]
for p in (d / 'ts' / f'S_r{r}.ts', d / 'students' / f'S_r{r}.pt'):
    print(p, hashlib.sha256(p.read_bytes()).hexdigest())
EOF
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W/dOpp/data"
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W005b2_files
mkdir -p "$D"
cp "$MZK_W/progress.log" "$MZK_W/dOpp/rounds.json" "$RUN/out/cfg_dOpp.json" "$RUN/out/a2.txt" "$RUN/out/dev/"* "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
cp "$RUN/out/opp/t_gate.json" "$RUN/out/opp/dev_gate.json" "$D/" 2>/dev/null
du -sh "$D"
```

- 학생 TS·pt와 수집 데이터는 실행 폴더에 그대로 둔다.
- `W005b2_files`에는 TS를 넣지 않는다. 20MB를 넘으면 큰 json을 빼고 크기를 보고한다.

## 통과 기준

- 0–3단계 조건, `env_check.txt`와 작동 확인이 기대와 같다.
- 교사 2대 점검에서 `T`가 `OPP_PASS`에 있다.
- 회차가 3개 이상 끝났다. 회차별 수집 결과(`+opp` 포함)와 빠른 점검을 보고한다.
- **W005b2 모델 자격:** `choice.json`의 `choice`가 null이 아니다.
  - `choice`가 null이고 `choice_osc`가 있으면 **진동 대체 자격**이다. W007은 그것을 B로 판정한다. 보고 첫 요약에 "진동 대체"라고 쓴다.
  - 둘 다 null이어도 끝까지 보고한다.
  - 그때 본선 후보는 PLAN D5(W005c 학생 A2 + 근접 정지)가 된다.
- `MANIFEST_OK`

## 중단 기준

- 0–3단계 조건이 하나라도 다르면 시작하지 않는다. 작동 확인 오류는 로그 전문을 보고한다.
- 교사 2대 점검에서 `T`가 통과하지 못하면 DAgger를 시작하지 않는다.
- GPU 메모리 부족, 디스크 여유 부족, 메모리 부족(OOM)이 나면 다음과 같이 한다.
  - 자기 프로세스만 멈추고 보고한다.
  - 다시 시작하지 않는다.
- 120분을 넘으면 다음과 같이 한다.
  - 실행 중인 자기 프로세스를 PID 파일로 멈춘다.
  - 저장된 회차와 그때까지의 dev 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- 0단계 자원 출력 전문, `a2.txt`, `env_check.txt`, `smoke_opp.txt`, `smoke_dagger_ep.txt`
- `t_gate.txt` 전문. 교사와 A2의 시나리오별 실패 위치를 포함한다.
- `progress.log` 전문: 회차별 수집 결과(`+opp`별 결과 수), 손실, 빠른 점검, 회차별 벽시계
- 최대 GPU 메모리와 RAM
- `rank_d1.txt`, `rank_used.txt`, `dev_gate.txt`, `choice.txt`, `choice_osc.txt`, `dev_table.md`, `chosen.txt`(sha256)
- A2 대비 표:
  - 단독: D1 랩, 여유, 진동
  - 2대: 시나리오별 완주, 접촉, `n_stop`, `t_stop`
  - 2대 결과 json의 `summary` 행에서 가져온다.
- 안 된 것과 미검증 항목
- `W005b2_files/`를 커밋한다.
- 보고를 커밋한 뒤 `orders/W007_out_judge.md`로 이어 간다.

## 하지 않는 것

- SAC, 교사·CFG·선택 규칙·시나리오 변경
- 판정 시드 3099xx 사용, 실차 설정 변경, 패키지 설치
- W005a2·W005b·W005c 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
