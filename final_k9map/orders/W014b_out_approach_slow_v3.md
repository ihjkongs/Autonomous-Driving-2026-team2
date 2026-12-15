# W014b — 사전 감속 개선(직진 원호 합집합·거리별 진로 폭·폭 0.6): B 2대 시뮬(W014와 같은 시나리오·시드)

| 항목 | 값 |
|---|---|
| 작업 ID | W014b |
| 상태 | 승인(사용자, 2026-12-16 07:3x KST "서 있는 차 접촉을 근본적으로 고치는 작업을 W013(잔차 SAC)보다 먼저 해 … 배포 코드 변경과 Jetson 적용은 결과를 보고 내가 따로 승인한다" + 05:53–05:56 KST "자원이 겹치면 사다리를 먼저 끝내"). **W011d가 끝난 뒤(`W011d.md`가 있고 W011d가 돌지 않을 때)에만 시작한다. W013은 이 보고를 기다린다** |
| 작성 | 노트북 Claude, 2026-12-16 08:32 KST(W014 보고 08:04를 본 뒤, W011d 실행 중) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W014에서 사전 감속(기본값)은 서 있는 차 접촉을 줄이지 못했다(36 → 36). 노트북 원인 분석 결과, 차가 보이는데도 규칙이 늦게 잡았다. 직선에서는 조향 원호가 차를 비켜 갔고, 코너 출구에서는 가려지거나 진로·폭 조건에서 빠졌다. 그래서 진로 판정을 넓힌 두 변형(V1·V3)을 같은 시나리오·시드로 잰다. 실차 녹화 재생에서는 둘 다 예선 K9 단독 주행 중 거짓 감속이 0이었다 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 **`a9231af132846670519b2ffdd3f0dfa10283f7ab`**. 2e313b9에서 `mzK_approach.py`에 선택 항목 3개만 더했다(`arcs_extra`, `corr_k`, `iso_sides`). 기본값은 W014와 같다. `mzK_opp.py`·`mzK_closestop.py`·`mzK_slow.py`는 2e313b9와 같다(`overlay_added` 23) |
| 입력 | B: `~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts`, SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b` |
| | 비교용(읽기만): W014 결과 `~/projects/final_k9map_runs/W014/out/opp/res_all.json` |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9). 근접 정지 `CloseStop` 기본값에서 `gap`만 0.5 또는 1.0. 사전 감속 `ApproachSlow`(시뮬 범퍼 0.13)는 아래 변형 값 |
| 시드 | dev 301951–301952, 3랩(W012·W014와 같다). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 40분(벽시계). 예상 11–13분(336회. W014 280회가 7분 10초) |
| 자원 상한 | 시뮬 워커 4, GPU 안 씀, 새 폴더 합계 ≤ 1GB. **W011d가 돌고 있으면 시작하지 않는다**(사다리 dev·판정이 시뮬 워커 4를 쓴다) |
| 결과 경로 | `~/projects/final_k9map_runs/W014b/out/`, 보고 `final_k9map/lab/reports/W014b.md`, 결과 사본 `final_k9map/lab/reports/W014b_files/` |

## 배경(노트북, 2026-12-16 08:32 KST)

- W014(연구실 보고 08:04): 사전 감속 세 변형 모두 서 있는 차 접촉 36회 그대로였다. 거짓 감속·거짓 정지는 0이고 빈 트랙 랩은 같았다(10.47초). `SLOW_BEST a10g05`(접촉 38 → 37, 움직이는 앞차 `slow2` 1회만 줄어듦)
  - 처음 작동 거리(범퍼에서)가 짧았다: 1m 미만 14회, 1–2m 15회, 2–3m 4회, 3m 이상 2회, 작동 없음 1회
  - 2.4m에서 작동해도(`w2s27`) 접촉 속도가 같았다. B가 이미 그보다 낮게 명령하고 있었다. 시뮬 차의 제동(감속 4m/s², 지연 0.075초 + 시정수 0.18초)으로는 4.5m/s에서 약 3.6m가 필요하다.
- **노트북 원인 분석**(`tools/approach_static_scan.py`, 결과 `review/approach_static/`): 주행 시뮬이 아니다. 지도 광선 추적에 조교차 LiDAR 상자를 넣었다. 자기 차를 중심선(옆으로 −0.2/0/+0.2m) 위에 두고 차 뒤 0.6–6m에서 `detect()`를 돌렸다.

| 시나리오 | 차가 보이기 시작(중심 거리) | 기본값 처음 검출(범퍼 d) | 막힌 조건 | V1 | V3 |
|---|---|---|---|---|---|
| `w2str`·`w5str`(아래 직선) | 6m 이상 | 3.4–4.8 | 진로(조향 원호가 비켜 감) | 5.6 | 5.6 |
| `w2s27` | 6m 이상 | 3.5–3.6 | 진로 | 5.5–5.7 | 5.5–5.7 |
| `w2cex`·`w5cex`(첫 코너 출구) | 3.3–3.6 | 1.3–1.7 | 가려짐, 진로, 오른쪽 빈 공간 | 1.3–1.7 | 1.3–1.7 |
| `w3c15` | 3.4–3.9 | 1.4–1.6 | 가려짐, 진로, 폭 0.51, 오른쪽 빈 공간 | 1.3–1.5 | 1.8–2.5 |
| `w5c21` | 2.7–6 | 1.3–2.2 | 진로, 왼쪽 빈 공간 | 1.3–2.2 | 1.3–2.2 |
| `w5c39` | 2.4–2.5 | 0.9–1.3 | 가려짐, 왼쪽 빈 공간 | 0.9–1.2 | 0.9–1.2 |
| `w5hp`(왼쪽 끝 회전부) | 2.4–2.5 | 1.5–1.7 | 가려짐, 진로 | 1.5–1.7 | 1.5–1.7 |

  - V1 = 지금 조향 원호 + **직진 원호(조향 0) 합집합**, 진로 폭 0.25 + **0.06 × 거리**, 탐지 거리 5 → **6m**
  - V3 = V1 + 무리 폭 상한 0.50 → **0.60m**(비스듬히 본 차가 0.51–0.52m로 잡힘)
  - V2(V3 + 한쪽 빈 공간만 요구)는 코너 출구를 2.1–3.0m에서 잡았다. 그러나 녹화 재생에서 예선 K9 단독 주행 중 거짓 감속이 129회라 뺐다.
  - **코너 출구는 차가 2.4–3.9m(중심 거리)까지 가려진다.** 진로 판정을 넓혀도 그 안쪽에서만 잡힌다. 시뮬 제동으로는 4.5m/s 접근을 다 막을 수 없다. 이번 변형은 직선의 접촉을 없애고 코너 출구의 접촉 속도를 낮추는 것이 목표다.
- **실차 녹화 재생**(노트북, 범퍼 0.22, `review/approach_replay/drives_w014b_v*.json`):

| 녹화 | 초 | 기본값 감속 | V1 감속 | V3 감속 | V2 감속 |
|---|---|---|---|---|---|
| 예선 K9 단독 5개(≤ 7.1m/s) | 664 | 0 | **0** | **0** | 129 |
| 예선 K9 224201(앞차 있음) | 285 | 0 | 1(0.25초) | 1(0.25초) | 28 |
| 본선 섬 측량 + 예선 재측량(≤ 1.45m/s) | 705 | 0 | 0 | 0 | 0 |
| G3 3개(앞차·상자) | 1013 | 20 | 24 | 24 | 62 |

- 규칙 값 기본값은 바꾸지 않았다. 녹화 재생 사건과 노트북 자체시험이 W014와 같은 것을 확인했다(08:28). 그래서 `g05`·`a10g05`는 W014와 같아야 한다.

## 변형(결과 전 고정)

| 라벨 | 근접 정지 `gap` | 사전 감속 |
|---|---|---|
| `B@g05` | 0.5 | 없음(지금 노드) |
| `B@a10g05` | 0.5 | W014 기본 + `v_floor` 1.0(W014 `SLOW_BEST`) |
| `B@ab1g05` | 0.5 | V1 + `v_floor` 1.0 |
| `B@ab3g05` | 0.5 | V3 + `v_floor` 1.0 |
| `B@ab3d15g05` | 0.5 | V3 + `v_floor` 1.0 + `d_stop` 1.5(1.5m 앞에서 이미 `v_floor`) |
| `B@ab3g10` | 1.0 | V3 + `v_floor` 1.0 |

- 판단 규칙은 W014와 같은 `mzK_slow.table`의 `SLOW_BEST`다. `@a*` 변형 중 빈 트랙 거짓 정지·거짓 감속 0, 오류 0, 빈 트랙 랩 ≤ `B@g05`의 1.01배, 벽 ≤ `B@g05`인 것 가운데 서 있는 차 접촉 → 접촉 → 랩 순으로 가장 좋은 것

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W014b_out_approach_slow_v3.md
git merge-base --is-ancestor a9231af132846670519b2ffdd3f0dfa10283f7ab HEAD && echo COMMIT_OK
git diff --quiet 2e313b9abe0be3d18ef1b58e3b001cae6f634edb a9231af132846670519b2ffdd3f0dfa10283f7ab -- final_k9map/overlay/files/src/f1tenth/mzK_opp.py final_k9map/overlay/files/src/f1tenth/mzK_closestop.py final_k9map/overlay/files/src/f1tenth/mzK_slow.py && echo SIM_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W014.md final_k9map/lab/reports/W011d.md
kill -0 "$(cat ~/projects/final_k9map_runs/W011d/logs/ladder.pid 2>/dev/null)" 2>/dev/null && echo W011D_RUNNING || echo W011D_NOT_RUNNING
ls ~/projects/final_k9map_runs/W014/out/opp/res_all.json
sha256sum ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다.
- `COMMIT_OK`, `SIM_SAME`, 호스트 `[OK]`
- **`W014.md`와 `W011d.md`가 있고 `W011D_NOT_RUNNING`이다.** 아니면 시작하지 않는다. 보고도 쓰지 않고 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- W014 `res_all.json`이 있다. B SHA256이 위 값과 같다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W014b a9231af132846670519b2ffdd3f0dfa10283f7ab ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **23**이어야 한다(W014와 같은 파일 수).

### 2. 환경, 작업 목록, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W014b
export PY=$HOME/venv/final/bin/python
export BX=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
export W14=$HOME/projects/final_k9map_runs/W014/out/opp/res_all.json
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/opp"
"$PY" -c "import mzK_opp as O, mzK_closestop as C, mzK_approach as A, mzK_slow as M; print([n for n, _ in O.SETS['judge2']], [n for n, _ in O.SETS['dev2']], C.DEFAULT['gap'], C.DEFAULT['vmax'], A.DEFAULT)" 2>&1 | tee "$RUN/logs/env_check.txt"
cd "$SRC"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_j2.json" judge2 K9 PF,TM "B=$BX" STOP=lidar
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_d2.json" dev2 K9 PF,TM "B=$BX" STOP=lidar
"$PY" - "$RUN/out/opp/jobs_j2.json" "$RUN/out/opp/jobs_d2.json" "$RUN/out/opp/jobs_slow.json" <<'EOF' 2>&1 | tee "$RUN/logs/jobs_slow.txt"
import json, sys
J = [j for j in json.load(open(sys.argv[1])) if j['label'].split('|')[2] != 'info_behind']
J += [j for j in json.load(open(sys.argv[2])) if j['label'].split('|')[2] in ('w3c15', 'w5c21', 'w2s27', 'w5c39')]
V1 = dict(v_floor=1.0, arcs_extra=[0.0], corr_k=0.06, reach=6.0)
V3 = dict(V1, wmax=0.6)
V = [('g05', 0.5, None), ('a10g05', 0.5, dict(v_floor=1.0)), ('ab1g05', 0.5, V1), ('ab3g05', 0.5, V3), ('ab3d15g05', 0.5, dict(V3, d_stop=1.5)), ('ab3g10', 1.0, V3)]
out = []
for tag, g, sl in V:
    for j in J:
        pn, dn, sn = j['label'].split('|')
        out.append(dict(j, stop=dict(gap=g), slow=sl, label='%s|%s@%s|%s' % (pn, dn, tag, sn)))
json.dump(out, open(sys.argv[3], 'w'), indent=1)
print(len(out), 'jobs', sorted({j['label'].split('|')[1] for j in out}))
print(sorted({j['label'].split('|')[2] for j in out}), 'stop', sorted({json.dumps(j['stop']) for j in out}))
print('slow', sorted({json.dumps(j['slow'], sort_keys=True) for j in out}))
EOF
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_slow.json')); S=[j for j in J if j['label'] in ('PF|B@ab3g05|w2str','PF|B@ab3g05|none')]; print([j['label'] for j in S]); json.dump(S, open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_slow.py run "$RUN/out/opp/smoke.json" 2 1 301951 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke.txt"
```

- `env_check.txt`의 `A.DEFAULT` 끝에 `'arcs_extra': (), 'corr_k': 0.0, 'iso_sides': 2`가 붙는다. 나머지는 W014 `env_check.txt`와 같아야 한다.
- `jobs_slow.txt` 기대 출력(노트북에서 같은 코드로 확인). 작업 168개 × 시드 2 = 336회:

```text
168 jobs ['B@a10g05', 'B@ab1g05', 'B@ab3d15g05', 'B@ab3g05', 'B@ab3g10', 'B@g05']
['none', 'opp5', 'slow2', 'slow3', 'slow4', 'w2cex', 'w2s27', 'w2str', 'w3c15', 'w5c21', 'w5c39', 'w5cex', 'w5hp', 'w5str'] stop ['{"gap": 0.5}', '{"gap": 1.0}']
slow ['null', '{"arcs_extra": [0.0], "corr_k": 0.06, "d_stop": 1.5, "reach": 6.0, "v_floor": 1.0, "wmax": 0.6}', '{"arcs_extra": [0.0], "corr_k": 0.06, "reach": 6.0, "v_floor": 1.0, "wmax": 0.6}', '{"arcs_extra": [0.0], "corr_k": 0.06, "reach": 6.0, "v_floor": 1.0}', '{"v_floor": 1.0}']
```

- 작동 확인 결과 줄이 2개이고 `smoke.txt`에 `Traceback`이 없어야 계속한다. 아니면 멈추고 전문을 보고한다.

### 3. 실행(워커 4, 336회)

- 시간 상한에 걸려도 앞 묶음 결과가 남도록 묶음마다 따로 실행한다. 순서: `ab3g05` → `ab1g05` → `g05` → `ab3d15g05` → `ab3g10` → `a10g05`

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/run_start.txt"
for T in ab3g05 ab1g05 g05 ab3d15g05 ab3g10 a10g05; do
  "$PY" -c "import json; J=[j for j in json.load(open('$RUN/out/opp/jobs_slow.json')) if j['label'].split('|')[1].endswith('@$T')]; json.dump(J, open('$RUN/out/opp/jobs_$T.json','w')); print('$T', len(J))"
  "$PY" mzK_slow.py run "$RUN/out/opp/res_$T.json" 4 3 301951,301952 "$RUN/out/opp/jobs_$T.json" > "$RUN/logs/run_$T.log" 2>&1
  date '+%F %T' >> "$RUN/logs/run_parts.txt"; echo "$T" >> "$RUN/logs/run_parts.txt"
done
"$PY" -c "import json, glob; R=[r for f in sorted(glob.glob('$RUN/out/opp/res_*.json')) for r in json.load(open(f))['results']]; json.dump(dict(results=R), open('$RUN/out/opp/res_all.json','w')); print(len(R))"
date '+%F %T' > "$RUN/logs/run_end.txt"
```

- 로그에 `Traceback`이나 `outcome: error`가 있으면 그 묶음 로그 끝 40줄을 보고한다.
- 40분에 가까워지면 진행 중인 묶음만 끝내고, 그때까지의 결과로 4단계를 한다.

### 4. 표, W014 재현, 처음 작동 거리

```bash
cd "$SRC"
"$PY" mzK_slow.py table "$RUN/out/opp/slow_table.txt" "$RUN/out/opp/res_all.json" | tee "$RUN/logs/table_head.txt"
grep -E '^(CHECK|SLOW_BEST)' "$RUN/out/opp/slow_table.txt"
"$PY" mzK_opp.py gate2 "$RUN/out/opp/g2.json" "$RUN/out/opp/res_all.json" > "$RUN/out/opp/gate2.txt" 2>&1
"$PY" - "$RUN/out/opp/res_all.json" "$W14" <<'EOF' 2>&1 | tee "$RUN/logs/repro_w014.txt"
import json, sys
A = json.load(open(sys.argv[1]))['results']; B = json.load(open(sys.argv[2]))['results']
def key(r): p = r['label'].split('|'); return (p[0], p[2], r['seed'], r['outcome'], round(float((r.get('cloc') or {}).get('s', -1)), 1), round(float((r.get('cloc') or {}).get('v', -1)), 2))
for tag in ('g05', 'a10g05'):
    a = sorted(key(r) for r in A if r['label'].split('|')[1] == 'B@' + tag)
    b = sorted(key(r) for r in B if r['label'].split('|')[1] == 'B@' + tag)
    print('REPRO_W014', tag, 'same' if a == b else 'DIFF', len(a), len(b), [x for x in a if x not in b][:4], [x for x in b if x not in a][:4])
EOF
"$PY" - "$RUN/out/opp/res_all.json" <<'EOF' 2>&1 | tee "$RUN/logs/first_slow.txt"
import json, sys
R = json.load(open(sys.argv[1]))['results']; ST = ('w2str', 'w5str', 'w2cex', 'w5cex', 'w5hp', 'w3c15', 'w5c21', 'w2s27', 'w5c39')
tags = ['g05', 'a10g05', 'ab1g05', 'ab3g05', 'ab3d15g05', 'ab3g10']; D = {}
for r in R:
    p, dn, sn = r['label'].split('|'); tag = dn.split('@')[1]
    if sn not in ST: continue
    ev = (r.get('slow_ev') or [None])[0]; c = r.get('cloc') or {}
    D.setdefault((p, sn, r['seed']), {})[tag] = '%s%s' % ('done' if r['outcome'] == 'complete' else 'cv%.2f' % c.get('v', -1), '' if ev is None else ' d%.2f v%.2f' % (ev['d'], ev['v']))
print('plant scen seed | ' + ' | '.join(tags))
for k in sorted(D): print('%s %s %s | ' % k + ' | '.join(D[k].get(t, '-') for t in tags))
EOF
```

- `REPRO_W014 g05 same 56 56`, `REPRO_W014 a10g05 same 56 56`이 기대다. `DIFF`면 차이 목록을 보고에 넣는다(멈추지 않는다).
- `first_slow.txt`: 서 있는 차 시나리오마다 변형별 결과(`done` 또는 접촉 속도 `cv`)와 처음 사전 감속 거리·속도

### 5. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN"
mkdir -p ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014b_files
cp "$RUN/logs/"*.txt "$RUN/out/opp/slow_table.txt" "$RUN/out/opp/gate2.txt" "$RUN/out/opp/g2.json" "$RUN/out/opp/smoke.json" "$RUN/job_manifest.json" ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014b_files/
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014b_files/summary_' + f.split('res_')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/opp/res_[ag]*.json')]"
"$PY" -c "import json; R=json.load(open('$RUN/out/opp/res_all.json'))['results']; json.dump([dict(label=r['label'], seed=r['seed'], outcome=r['outcome'], cloc=r.get('cloc'), n_stop=r.get('n_stop'), n_slow=r.get('n_slow'), t_slow=r.get('t_slow'), slow_ev=r.get('slow_ev'), lap=r.get('lap_times_s')) for r in R], open('$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014b_files/runs_brief.json', 'w'), indent=0)"
du -sh ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014b_files
```

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- 6묶음 336회가 끝나고(오류 0) `slow_table.txt`·`gate2.txt`·`first_slow.txt`가 있다.
- `MANIFEST_OK`
- 이 작업에는 모델 합격·불합격이 없다. 표와 `SLOW_BEST` 줄을 그대로 보고한다. 노드·`deploy/` 변경은 사용자가 결과를 보고 따로 정한다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- 작동 확인에서 `Traceback`이 나오면 멈추고 전문을 보고한다.
- 40분을 넘으면 자기 프로세스만 멈추고 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `jobs_slow.txt`, `smoke.txt`, `repro_w014.txt`, `first_slow.txt` 전문
- `slow_table.txt`의 머리 표, `CHECK`·`SLOW_BEST` 줄, 시나리오 표 전문
- 라벨별 서 있는 차 접촉 수와 접촉 속도(2.0m/s 초과 / 이하), 사전 감속 작동 수(`n_slow`)와 감속 시간(`t_slow`)
- 빈 트랙(`none`)에서 사전 감속 작동(거짓 감속)과 근접 정지 작동(거짓 정지), 랩. 움직이는 앞차(`slow2`–`slow4`, `opp5`)의 완주·접촉·랩
- 벽시계, 최대 RAM
- 안 된 것과 미검증 항목
- `W014b_files/`를 커밋한다.

## 하지 않는 것

- `deploy/`·노드 사본 수정, 실차 설정 변경, Jetson 관련 작업
- 결과를 보고 규칙 값, 변형, 시나리오, 시드를 바꾸는 것
- 학습, 모델 내보내기, 판정 시드 사용
- W011d가 돌고 있을 때 시작하는 것, W014 실행 폴더 수정
- `mzK_opp.py`·`mzK_closestop.py`·`mzK_approach.py`·`mzK_slow.py` 수정, 패키지 설치, 다른 프로세스 종료
