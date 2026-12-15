# W010 — 서 있는 앞차를 배우는 DAgger(B에서 이어서) + dev 선택 + 판정 → C

| 항목 | 값 |
|---|---|
| 작업 ID | W010 |
| 상태 | 승인(사용자, 2026-12-16 05:21 KST: "다음 작업 진행. 승인. 이후 작업도 계속 진행. 오전 11시까지 자동으로 높은 성능의 모델을 만들도록") |
| 작성 | 노트북 Claude, 2026-12-16 05:26 KST(3단계 작업 수 기대값 9 → 18 정정 05:34 KST, 시작 전) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 기본 모델 B(W005b2 S_r7)가 시뮬에서 서 있는 차에 모두 닿은 원인을 학습 자료로 고친 학생 C를 만든다. 판정에서 B보다 나을 때만 실차 기본 모델을 C로 바꾼다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `3339450526842a6f884988427d99f4755e511958`(`mzK_opp`: `wait` 학습 앞차, `at_rel`, `dev2` 시나리오) |
| 입력 | W005c 교사 `out/teach/T_out.json`·`out/dev/osc_limit.json` |
| | W005b2 B 학생 `out/dagger/dOpp/students/S_r7.pt`·`ts/S_r7.ts`(TS SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`) |
| | W005b2 수집 데이터 `out/dagger/dOpp/data/r*` |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 근접 정지 켬(시뮬 `lidar`) |
| 시드 | 수집 301700000 + 1000 × 회차 + i(앞선 대역과 겹치지 않음) |
| | 작동 확인 301001·301799999, 회차별 빠른 점검 301801–02, dev D1 301901–03, 2대 dev 301941–42 |
| | 판정: 단독 D1 309901–05·D2 309911–13·TM6 309921–26, 2대 309941–42(W007·W008과 같음, C만 잰다) |
| 시간 상한 | 120분(벽시계). DAgger는 시작 후 45분이 지나면 다음 회차에 들어가지 않는다. 예상 60–75분 |
| 자원 상한 | 수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 시뮬 워커 ≤ 4, 새 폴더 합계 ≤ 20GB, Windows 여유 ≥ 20GB |
| 결과 경로 | `~/projects/final_k9map_runs/W010/out/`, 보고 `final_k9map/lab/reports/W010.md`, 결과 사본 `final_k9map/lab/reports/W010_files/` |

## 배경(노트북, 2026-12-16 05:26 KST)

- W008 판정에서 B가 앞차에 닿은 22회 중 20회는 서 있는 차(`wait`: 우리 차가 4m 안에 올 때까지 서 있다가 2·5초 뒤 출발)였다. 직선(s 6.5)에서도 2.5–3.4m/s로 닿았다. 코너에 가려진 차만의 문제가 아니다.
- **원인 가설:** W005b2 DAgger의 학습 앞차는 다음 두 종류뿐이었다(`mzK_opp.sample_opp`).
  - `pp`: 계속 달리는 차
  - `stopgo`: 0.15–0.5랩(7.6–25m) 앞에서 에피소드 시작부터 1–5초 서 있다 출발하는 차
  - 우리 차가 도착할 때 `stopgo` 차는 대개 이미 떠났다. 그래서 "서 있는 차 바로 뒤까지 줄여서 서는" 라벨이 거의 없었다. `wait`는 학습에 없었다.
- **바꾼 것(커밋 3339450):**
  - `sample_opp(spec)`에 `p_wait` 추가: 그 확률로 `wait` 차를 우리 차 출발 위치에서 중심선으로 7–40m 앞(`at_rel`)에 둔다.
    - `trig` 3–5m, 출발 후 정지 1–5초, 옆 위치 ±0.3m, 출발 뒤 속도 1.5–4.5m/s
    - `p_wait` 0(기본)이면 난수 흐름까지 기존과 같다(노트북에서 시드 2,500개 비교).
  - `drive_opp`: `opp['at_rel']`이면 우리 차 위치 + `at_rel`에 앞차를 둔다.
  - `SETS['dev2']`(2대 dev, 결과 전 고정): `none`, `pp2`, `pp3`, `pp45`, `sg3a`, 서 있는 차 4곳
    - 코너 출구 s 15.2(`w3c15`, 3초), s 21.6(`w5c21`, 5초), s 39.0(`w5c39`, 5초)
    - 위쪽 직선 s 27.5(`w2s27`, 2초)
    - 판정 위치(6.5, 10.5, 43.5)와 겹치지 않게 골랐다.
- 교사·`FollowT`·CFG의 나머지 값은 W005b2와 같다. 앞차 에피소드는 60%이고(W005b2 50%), 그중 절반이 `wait`다.
- **노트북 확인(시뮬 없음):**
  - 샘플러 동작(`p_wait` 0.5 → `wait` 49%, `at_rel` 7.0–40.0)
  - `dev2` 작업 생성(모델 2개 × PF·TM × 9 = 36)
  - 아래 파이썬 조각을 가짜 입력으로 확인했다.
  - **`wait`+`at_rel` 주행은 노트북에서 돌려 보지 않았다.** 그래서 3단계 작동 확인이 먼저다.

## 결과를 보기 전에 정한 규칙

- **후보:** 3회차 이후 빠른 점검을 모두 완주한 회차 중 마지막 4개(`mzK_select.py cands`)
- **단독 D1 자격:** W005b2와 같다(PF 10랩 × 301901–03, 3/3, 여유 4cm 이상, 감사 통과). 직선 진동은 X9의 1.5배가 기준이다. 자격 후보가 없으면 진동만 걸린 후보(2.5배 이하)로 순위를 만든다(`rank_used`, W005b2와 같은 코드).
- **C 고르기:** `rank_used`의 `S_r` 후보와 B를 `dev2` × PF·TM × 301941–42 × 3랩(근접 정지 `lidar`)으로 잰다.
  - 벽 충돌 0인 후보만 남기고, 다음 순서로 1등을 정한다: 완주 많은 순 → 앞차 접촉 적은 순 → 정체 적은 순 → D1 순위
  - 1등의 완주가 같은 시험의 B보다 **많을** 때만 C로 고른다. 아니면 C 없음으로 보고하고 판정하지 않는다.
- **C 판정:** W007·W008과 같은 계약 검사, 단독 판정(`mzK_select.py judge`), `judge2` 2대 판정(근접 정지 `lidar`, 309941–42, 3랩)
- **실차 기본 모델 규칙:**
  - `DEPLOY C gate2_pass`: C 단독 판정 통과, 2대 관문(`gate2`) 통과
  - `DEPLOY C better_than_B`: C 단독 판정 통과, 2대 40회 중 완주가 B(W008 `B@lidar` 18/40)보다 많음, 벽 0, 거짓 정지 0, D1 랩 ≤ 10.66초(B 10.35초의 103%)
  - 그 밖에는 `DEPLOY B keep`

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W010_out_dagger_wait.md
git merge-base --is-ancestor 3339450526842a6f884988427d99f4755e511958 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/ | grep -E 'W009' || echo W009_NO_REPORT
sha256sum ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
ls ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/students/S_r7.pt ~/projects/final_k9map_runs/W005c/out/teach/T_out.json ~/projects/final_k9map_runs/W005c/out/dev/osc_limit.json
uptime
nproc
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 하나라도 아니면 시작하지 않고 보고한다.

- 상태 줄이 `승인`으로 시작한다. `COMMIT_OK`, 호스트 `[OK]`
- W009가 실행 중이 아니다. W009를 실행했으면 보고를 먼저 커밋한다(W009와 W010을 동시에 돌리지 않는다).
- `S_r7.ts`의 SHA256이 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`이고, `S_r7.pt`·`T_out.json`·`osc_limit.json`이 있다.
- GPU 여유 메모리 3GB 이상, 여유 메모리 8GB 이상
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.
- `ps`는 `comm`만 쓴다(명령줄 전체 금지).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W010 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, 시작 학생(B), 이전 데이터

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W010
export W4=~/projects/final_k9map_runs/W005c
export W6=~/projects/final_k9map_runs/W005b2
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
export BPT=$W6/out/dagger/dOpp/students/S_r7.pt
export BTS=$W6/out/dagger/dOpp/ts/S_r7.ts
mkdir -p "$MZK_W" "$RUN/out/dev" "$RUN/out/opp" "$RUN/out/judgeC"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_opp as O, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], O.FOLLOW, Z.WIN[Z.MAP], [n for n, _ in O.SETS['dev2']])" 2>&1 | tee "$RUN/logs/env_check.txt"
sha256sum "$BPT" "$BTS" | tee "$RUN/out/b_src.txt"
ls -d "$W6"/out/dagger/dOpp/data/r* | tee "$RUN/out/extra_dirs.txt"
```

- `env_check.txt` 기대 출력:

```text
FinalIsland_20261215_out <RUN>/out/dagger (8.0, 4.0, 4.0) {'braking': 2.0, 'reaction': 0.6, 'standstill': 0.8, 'car_len': 0.57, 'horizon': 9.0, 'lat_max': 0.7, 'floor': 1.1} ((43.3, 1000000000.0), (-1000000000.0, 5.2)) ['none', 'pp2', 'pp3', 'pp45', 'sg3a', 'w3c15', 'w5c21', 'w2s27', 'w5c39']
```

- `extra_dirs.txt`는 10줄(`r1`–`r10`)이어야 한다.

### 3. 작동 확인(시뮬 3개)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/smoke_start.txt"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_dev2_T.json" dev2 K9 PF,TM "T=teacher:$W4/out/teach/T_out.json" STOP=lidar
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_dev2_T.json')); print(len(J)); json.dump([j for j in J if j['label'] in ('PF|T|w5c21','PF|T|w2s27')], open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_opp.py run "$RUN/out/opp/smoke.json" 2 1 301001 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke_opp.txt"
"$PY" - "$W4/out/teach/T_out.json" "$BTS" "$RUN/out/smoke_ep" <<'EOF' 2>&1 | tee "$RUN/logs/smoke_dagger_ep.txt"
import json, sys
from pathlib import Path
import mzK_dagger as A
tp = json.load(open(sys.argv[1]))['tp']; out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
A.CFG.update(combo='K9', tm_share=0.5, limits=[8.0], p_rand=0.0, p_opp=1.0, opp_stop='priv', follow={}, opp_spec={'p_wait': 1.0}, lon_wide_p=0.5, p_sd=0.3)
r = A._episode((0, 0, 301799999, sys.argv[2], 0.3, str(out), tp, 1))
print(json.dumps({k: r.get(k) for k in ('outcome', 'rows', 'opp', 'contact', 'n_stop', 'mingap', 'follow_lim_frac', 'progress_m', 'tb')}, default=str))
EOF
date '+%F %T' > "$RUN/logs/smoke_end.txt"
```

다음을 모두 만족해야 계속한다. 아니면 멈추고 해당 로그 전문을 보고한다.

- 작업 수 출력이 18이다(시나리오 9 × PF·TM). (노트북 05:34 KST 정정: 처음에 9로 잘못 적었다. 노트북에서 같은 명령으로 작업 목록만 만들어 18개를 확인했다.)
- `smoke_opp.txt`에 `Traceback`이 없고, 결과 줄이 2개다(`PF|T|w5c21`, `PF|T|w2s27`).
- `smoke_dagger_ep.txt`의 `outcome`이 `error`가 아니고, `rows`가 100 이상이며, `opp.kind`가 `wait`이고 `at_rel`이 있으며, `tb`가 null이다.

### 4. 교사 dev2 점검(워커 4, 참고 + 안전 확인)

```bash
cd "$SRC"
"$PY" mzK_opp.py run "$RUN/out/opp/t_dev2.json" 4 3 301941,301942 "$RUN/out/opp/jobs_dev2_T.json" > "$RUN/logs/t_dev2.log" 2>&1
"$PY" mzK_opp.py gate "$RUN/out/opp/t_gate.json" "$RUN/out/opp/t_dev2.json" 2>&1 | tee "$RUN/logs/t_gate.txt"
```

- 교사 `T`의 벽 충돌이나 정체가 1회라도 있으면 DAgger를 시작하지 않고 보고한다(교사가 이 시나리오에서 고장).
- 앞차 접촉은 DAgger를 막지 않는다. 시나리오·위치(`fails`)를 그대로 보고한다.

### 5. DAgger(백그라운드, 8회차)

```bash
cd "$SRC"
GPUFRAC=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
"$PY" - "$W4/out/teach/T_out.json" "$BPT" "$BTS" "$RUN/out/extra_dirs.txt" "$GPUFRAC" <<'EOF' > "$RUN/out/cfg_dWait.json"
import json, sys
t, pt, ts, xd, g = sys.argv[1:6]
cfg = {"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.5, "limits": [8.0], "laps": 3, "n_ep": 60,
       "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts, "rounds_used": None,
       "p_sd": 0.3, "sub": "dWait", "lon_wide_p": 0.5, "seed_base": 301700000, "workers": 3, "gpu_frac": float(g), "w_tc": 0.0,
       "devq_seeds": "301801,301802", "min_free_gb": 20, "p_opp": 0.6, "opp_stop": "priv", "follow": {}, "opp_spec": {"p_wait": 0.5},
       "extra_dirs": [l.strip() for l in open(xd) if l.strip()]}
print(json.dumps(cfg))
EOF
cat "$RUN/out/cfg_dWait.json"
date '+%F %T' > "$RUN/logs/dagger_start.txt"
nohup "$PY" mzK_dagger.py rounds 1 8 "$(cat "$RUN/out/cfg_dWait.json")" > "$RUN/logs/dagger.log" 2>&1 &
echo $! > "$RUN/logs/dagger.pid"
```

- 진행은 10분마다 확인한다(`tail -4 "$MZK_W/progress.log"`, `free -h | head -2`, `nvidia-smi --query-gpu=memory.used,memory.total --format=csv`).
- `[rN] collected` 줄의 `PF+opp:`·`TM+opp:` 결과에서 `collision_car` 수가 회차마다 어떻게 바뀌는지 보고에 적는다.
- DAgger 시작 후 45분이 지났는데 회차가 남았으면 `touch "$MZK_W/dWait/STOP"`. 진행 중인 회차는 끝까지 돈다.
- 첫 회차에서 `+opp` 에피소드의 절반 이상이 `error`이면 STOP을 만들고 `episodes.json`의 첫 `tb`를 보고한다.
- 프로세스가 끝날 때까지 기다린다(`kill -0 $(cat "$RUN/logs/dagger.pid")` 실패 = 끝).

### 6. dev 선택(워커 4)

```bash
cd "$SRC"
"$PY" mzK_select.py cands "$MZK_W/dWait/rounds.json" 4 | tee "$RUN/out/dev/cands.txt"
date '+%F %T' > "$RUN/logs/dev_start.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d1.jsonl" 4 K9 D1 $(cat "$RUN/out/dev/cands.txt") "B=$BTS" > "$RUN/logs/dev_d1.log" 2>&1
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
DRV=$("$PY" -c "import json, os; r=json.load(open('$RUN/out/dev/rank_used.json')); c=dict(l.strip().split('=',1) for l in open('$RUN/out/dev/cands.txt') if '=' in l); L=[l for l in r['d1_ranking'] if l.startswith('S_r') and l in c]; print(' '.join([l+'='+c[l] for l in L]+['B='+os.environ['BTS']]))")
echo "$DRV" | tee "$RUN/out/dev/opp_drivers.txt"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_dev2.json" dev2 K9 PF,TM $DRV STOP=lidar
"$PY" mzK_opp.py run "$RUN/out/opp/dev2.json" 4 3 301941,301942 "$RUN/out/opp/jobs_dev2.json" > "$RUN/logs/dev2.log" 2>&1
"$PY" mzK_opp.py gate "$RUN/out/opp/dev2_gate.json" "$RUN/out/opp/dev2.json" "$RUN/out/dev/rank_used.json" 2>&1 | tee "$RUN/logs/dev2_gate.txt"
"$PY" - "$RUN/out/opp/dev2_gate.json" "$RUN/out/dev/rank_used.json" "$RUN/out/dev/cands.txt" <<'EOF' 2>&1 | tee "$RUN/out/dev/pick.txt"
import json, sys
g = json.load(open(sys.argv[1]))['drivers']; u = json.load(open(sys.argv[2]))
c = dict(l.strip().split('=', 1) for l in open(sys.argv[3]) if '=' in l)
L = [l for l in u['d1_ranking'] if l.startswith('S_r') and l in g and l in c]
b = g.get('B')
for l in L: print('CAND', l, 'done', g[l]['done'], 'n', g[l]['n'], 'contact', g[l]['contact'], 'wall', g[l]['wall'], 'stalled', g[l]['stalled'])
if b: print('BREF done', b['done'], 'n', b['n'], 'contact', b['contact'], 'wall', b['wall'], 'stalled', b['stalled'])
best = sorted([l for l in L if g[l]['wall'] == 0], key=lambda l: (-g[l]['done'], g[l]['contact'], g[l]['stalled'], L.index(l)))
ok = [l for l in best[:1] if b is not None and g[l]['done'] > b['done']]
print('CPICK', (ok[0] + ' ' + c[ok[0]]) if ok else 'none')
EOF
date '+%F %T' > "$RUN/logs/dev_end.txt"
```

- `cands.txt`가 비어 있으면 마지막 2개 회차로 D1과 dev2만 하고 보고한다(C 없음).
- `CPICK none`이면 7·8단계를 건너뛰고 9단계(사본)와 보고만 한다.

### 7. C 판정(단독 + 2대)

```bash
cd "$SRC"
CL=$(awk '$1=="CPICK" && $2!="none"{print $2}' "$RUN/out/dev/pick.txt")
CX=$(awk '$1=="CPICK" && $2!="none"{print $3}' "$RUN/out/dev/pick.txt")
echo "C $CL $CX"
if [ -n "$CX" ]; then
  sha256sum "$CX" | tee "$RUN/out/judgeC/target_sha256.txt"
  env -u MZK_MAP "$PY" hj_contract99da.py "$RUN/out/judgeC/contract.json" K9 "$CX" 2>&1 | tee "$RUN/logs/contractC.txt"
  if "$PY" -c "import json, sys; R=json.load(open('$RUN/out/judgeC/contract.json')); sys.exit(0 if R and all(r.get('ok') for r in R) else 1)"; then
    date '+%F %T' > "$RUN/logs/judgeC_start.txt"
    "$PY" mzK_dev.py judge run "$RUN/out/judgeC/judge.jsonl" 4 K9 D1,D2,TM6 C="$CX" > "$RUN/logs/judgeC.log" 2>&1
    "$PY" mzK_select.py judge "$RUN/out/judgeC/judge.json" "$W4/out/dev/osc_limit.json" "$RUN/out/judgeC/judge.jsonl" 2>&1 | tee "$RUN/logs/judgeC.txt"
    "$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_j2C.json" judge2 K9 PF,TM C="$CX" STOP=lidar
    "$PY" mzK_opp.py run "$RUN/out/opp/j2C.json" 4 3 309941,309942 "$RUN/out/opp/jobs_j2C.json" > "$RUN/logs/judge2C.log" 2>&1
    "$PY" mzK_opp.py gate2 "$RUN/out/opp/g2C.json" "$RUN/out/opp/j2C.json" 2>&1 | tee "$RUN/logs/gate2C.txt"
    date '+%F %T' > "$RUN/logs/judgeC_end.txt"
  else
    echo CONTRACT_FAIL | tee -a "$RUN/logs/contractC.txt"
  fi
fi
```

- 판정 시드는 C에만, 이 단계에서 한 번 쓴다. 결과를 보고 다시 학습하거나 다른 회차를 판정하지 않는다.
- `judgeC.log`·`judge2C.log`에 `Traceback`이나 `outcome: error`가 있으면 끝 40줄을 보고한다.

### 8. 실차 기본 모델 규칙

```bash
cd "$SRC"
"$PY" - "$RUN/out/judgeC/judge.json" "$RUN/out/opp/g2C.json" <<'EOF' 2>&1 | tee "$RUN/logs/deploy.txt"
import json, os, sys
j = {r['label']: r for r in json.load(open(sys.argv[1]))['rows']}.get('C', {}) if os.path.exists(sys.argv[1]) else {}
g = json.load(open(sys.argv[2]))['drivers'].get('C', {}) if os.path.exists(sys.argv[2]) else {}
B_DONE, B_N = 18, 40      # W008 B@lidar judge2: same scenarios, seeds 309941-42, stop lidar
print('C judge', j.get('passed'), 'd1', j.get('d1'), 'd1_lap', j.get('d1_lap'), 'd1_clr', j.get('d1_clr'), 'd2', j.get('d2'), 'tm6', j.get('tm6'), 'hp', j.get('hp_rms'))
print('C judge2', g.get('done'), '/', g.get('n'), 'contact', g.get('contact'), 'wall', g.get('wall'), 'stalled', g.get('stalled'), 'false_stop', g.get('false_stop'), 'passed', g.get('passed'))
if j.get('passed') and g.get('passed'): print('DEPLOY C gate2_pass')
elif j.get('passed') and g.get('n') == B_N and g.get('done', 0) > B_DONE and g.get('wall', 1) == 0 and g.get('false_stop', 1) == 0 and (j.get('d1_lap') or 99.) <= 10.66:
    print('DEPLOY C better_than_B')
else: print('DEPLOY B keep')
EOF
```

### 9. 결과 사본

```bash
cd "$SRC"
"$PY" - "$MZK_W/dWait" "$RUN/out/dev/pick.txt" <<'EOF' 2>&1 | tee "$RUN/logs/chosen.txt"
import hashlib, sys
from pathlib import Path
d = Path(sys.argv[1]); p = [l.split() for l in open(sys.argv[2]) if l.startswith('CPICK')]
if not p or p[0][1] == 'none': print('CHOICE none'); sys.exit(0)
r = p[0][1].split('_r')[-1]
for f in (d / 'ts' / f'S_r{r}.ts', d / 'students' / f'S_r{r}.pt'): print(f, hashlib.sha256(f.read_bytes()).hexdigest())
EOF
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W/dWait/data"
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W010_files
mkdir -p "$D"
cp "$MZK_W/progress.log" "$MZK_W/dWait/rounds.json" "$RUN/out/cfg_dWait.json" "$RUN/out/b_src.txt" "$RUN/out/extra_dirs.txt" "$RUN/out/dev/"* "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
cp "$RUN/out/opp/t_gate.json" "$RUN/out/opp/dev2_gate.json" "$RUN/out/opp/g2C.json" "$D/" 2>/dev/null
CX=$(awk '$1=="CPICK" && $2!="none"{print $3}' "$RUN/out/dev/pick.txt")
CL=$(awk '$1=="CPICK" && $2!="none"{print $2}' "$RUN/out/dev/pick.txt")
if [ -n "$CX" ] && [ -f "$RUN/out/judgeC/judge.json" ]; then
  mkdir -p "$D/models" "$D/judgeC"
  cp "$CX" "$D/models/final_out_C_$CL.ts"
  (cd "$D/models" && sha256sum *.ts | tee SHA256SUMS)
  cp "$RUN/out/judgeC/judge.json" "$RUN/out/judgeC/contract.json" "$RUN/out/judgeC/target_sha256.txt" "$D/judgeC/"
fi
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$D/summary_' + f.split('/')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/opp/*.json') if f.split('/')[-1] in ('t_dev2.json','dev2.json','j2C.json')]"
du -sh "$D"
```

- 학생 pt와 수집 데이터는 실행 폴더에 둔다. 사본이 20MB를 넘으면 큰 json을 빼고 크기를 보고한다.

## 통과 기준

- 0–3단계 조건, `env_check.txt`, 작동 확인이 기대와 같다.
- 교사 dev2 점검에서 교사의 벽·정체 0
- 회차 3개 이상 끝남. 회차별 수집 결과(`+opp`, `collision_car`)와 빠른 점검을 보고한다.
- `pick.txt`, `deploy.txt`가 있다(`CPICK none`, `DEPLOY B keep`이어도 끝까지 보고).
- `MANIFEST_OK`

## 중단 기준

- 0–4단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- GPU 메모리 부족, 디스크 여유 부족, OOM: 자기 프로세스만 멈추고 보고한다. 다시 시작하지 않는다.
- 120분을 넘으면 자기 프로세스를 PID 파일로 멈추고, 저장된 회차와 그때까지의 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `b_src.txt`, `env_check.txt`, `smoke_opp.txt`, `smoke_dagger_ep.txt`, `t_gate.txt` 전문
- `progress.log` 전문(회차별 `+opp` 결과, `collision_car` 수, 손실, 빠른 점검, 벽시계), 최대 GPU 메모리·RAM
- `rank_d1.txt`, `rank_used.txt`, `dev2_gate.txt`, `pick.txt` 전문. dev2 시나리오 × (후보, B) 표(완주/접촉/정지 횟수)
- C를 판정했으면 `contractC.txt`, `judgeC.txt`, `gate2C.txt` 전문과 judge2 시나리오 × C 표, 접촉 위치·속도(`fails`의 `cloc`). 같은 표에 W008 B@lidar 값을 나란히 둔다.
- `deploy.txt`, `chosen.txt`(sha256) 전문
- 안 된 것과 미검증 항목
- `W010_files/`를 커밋한다.

## 하지 않는 것

- 결과를 보고 규칙·시나리오·시드·CFG를 바꾸는 것, 판정 시드로 다시 학습·선택하는 것
- SAC, 교사 변경, 실차 설정 변경, 패키지 설치, `deploy/` 수정
- W005b2·W005c·W008·W009 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
