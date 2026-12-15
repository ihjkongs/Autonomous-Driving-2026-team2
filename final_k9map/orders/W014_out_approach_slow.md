# W014 — 서 있는 차 앞 사전 감속(차 모양 검출) + 근접 정지: B 2대 시뮬 검증(W012와 같은 시나리오·시드)

| 항목 | 값 |
|---|---|
| 작업 ID | W014 |
| 상태 | 승인(사용자, 2026-12-16 07:3x KST "서 있는 차 접촉을 근본적으로 고치는 작업을 W013(잔차 SAC)보다 먼저 해. ① 노드에 차 모양 검출(폭·빔 수·여러 프레임 확인) 기반 사전 감속을 넣어 … B에 붙여 검증하는 지시서를 내 … 배포 코드 변경과 Jetson 적용은 결과를 보고 내가 따로 승인한다"). **W011c가 끝난 뒤 시작한다. W013은 이 보고를 기다린다** |
| 작성 | 노트북 Claude, 2026-12-16 07:45 KST(W011c 끝 07:41 확인 뒤) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 근접 정지 앞에 "차 모양이 진로에 보이면 거리에 맞춰 속도 상한을 낮추는" 사전 감속 규칙(`mzK_approach.ApproachSlow`)을 붙여 B를 W012와 같은 2대 시나리오·시드로 잰다. 서 있는 차 접촉, 빈 트랙 거짓 감속·거짓 정지, 랩 손실을 근접 정지만 쓸 때와 비교한다. 노드·`deploy/`는 바꾸지 않는다 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 **`2e313b9abe0be3d18ef1b58e3b001cae6f634edb`**. 3339450에 overlay 새 파일 2개(`mzK_approach.py` 규칙, `mzK_slow.py` 2대 실행 래퍼)만 더했다. 기존 overlay 21개는 그대로다(`overlay_added` 23) |
| 입력 | B: `~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts`, SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b` |
| | 비교용(읽기만): W012 결과 `~/projects/final_k9map_runs/W012/out/opp/res_all.json` |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9). 근접 정지는 `CloseStop` 기본값(작동 상한 2.0m/s, 상자 폭 0.15, 빔 8, 3프레임)에서 `gap`만 0.5 또는 1.0. 사전 감속은 `ApproachSlow` 기본값(시뮬 범퍼 0.13)에서 `v_floor`만 1.5 또는 1.0 |
| 시드 | dev 301951–301952, 3랩(W012와 같다. `B@g05`·`B@g10`은 W012를 다시 만든 것과 같아야 한다). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 40분(벽시계). 예상 12–15분(280회. W012 448회가 15.5분) |
| 자원 상한 | 시뮬 워커 4, GPU 안 씀, 새 폴더 합계 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W014/out/`, 보고 `final_k9map/lab/reports/W014.md`, 결과 사본 `final_k9map/lab/reports/W014_files/` |

## 배경(노트북, 2026-12-16 07:45 KST)

- W012: 근접 정지 거리를 늘려도 B의 서 있는 차 접촉은 38회(서 있는 차 36) 그대로였다. 36회 중 28회가 2.0m/s보다 빠르게 닿았다. 근접 정지는 2.0m/s 이하에서만 작동하므로 거리로는 고칠 수 없다.
  - 대표: 아래 직선 s 5.9에 선 차 2.7–3.7m/s, s 10.0 4.4m/s
  - 교사(0.2–1.2m/s로 접근)는 거리 1.0m에서 접촉이 30 → 10회로 줄었다.
- 그래서 근접 정지 앞에 사전 감속을 둔다. 차 모양이 진로에 보이면 속도 상한을 낮춰 2m/s 아래로 들어오게 한다. 마지막 정지는 근접 정지가 맡는다.
- **규칙**(`overlay/files/src/f1tenth/mzK_approach.py`, 순수 numpy, 근접 정지와 같은 빔·좌표):
  - 진로: 평균 조향의 원호. 원호에서 0.25m 안, 범퍼에서 5.0m 안의 빔이 후보다.
  - 무리: 이웃 빔 거리 차이가 0.15m + 0.03 × 거리 이하인 연속 빔.
  - 차 모양: 진로 빔이 하나 이상 있고, 폭 0.10–0.50m, 빔 4개 이상. **양쪽 끝 바깥 빔 3개 중 2개 이상이 무반사이거나 0.30m 이상 멀다**(떨어져 선 물체). 벽, 벽 돌출부, 제동 때 보이는 바닥은 넓거나 벽에 붙어 있어 걸러진다.
  - 작동: 3프레임 연속 검출, 거리 변화 0.35m 이하
  - 상한: `sqrt(v_floor² + 2 × 3.0 × max(0, d − 1.0))`(d = 범퍼에서 거리). 예: v_floor 1.5에서 d 5m는 5.1, 3m는 3.8, 2m는 2.9, 1m 이하는 1.5m/s
  - 검출이 끊기면 8프레임 동안 마지막 거리를 유지한다. 그 뒤 풀린다. 차를 세우지는 않는다.
- **시뮬 연결**(`mzK_slow.py`): `mzK_opp.drive_opp`는 바꾸지 않았다. 정책 속도 출력에 상한을 씌우고 정책 내부 속도 제한기 상태도 같이 낮춘다(노드에서 속도 제한기 앞에 두는 것과 같은 효과).
- **실차 녹화 재생**(노트북 07:40, `tools/approach_bag_replay.py`, 범퍼 0.22, 결과 `review/approach_replay/`):

| 녹화 | 초 | 최고 속도 | 작동(움직이는 중, 1–5m) | 감속(상한 < 속도) |
|---|---|---|---|---|
| 예선 트랙 K9 단독 5개(12/14–12/15) | 664 | 6.9–7.1m/s | **0** | **0** |
| 예선 트랙 K9 224201(앞차 있음, /drive 속도) | 285 | 7.6 | 0 | 0 |
| 본선 섬 측량(Model5, 12/15 20:34) | 445 | 1.45 | 0 | 0 |
| 예선 트랙 재측량(Model5, 12/15 10:39) | 260 | 1.44 | 2(같은 곳, 1.0m, 왼쪽 38°) | 0 |
| G3 3개(12/14, 앞차·상자 있음) | 1013 | 4.1–4.3 | 40 | 20(정답 미확인) |

  - 멈춰 있을 때의 작동(사람·손이 LiDAR 0.1–0.3m 앞)은 표에서 뺐다. 속도가 0이라 상한이 뜻이 없다.
  - 조교차 정지 실측(`tacar_scans`): 뒷면 0.5·1·2·3m, 45°, 옆면, 앞면 1m 모두 전 프레임 검출. 좌로 0.3m 비킨 차는 37%, 우로 0.3m 비킨 차는 0%. 진로 폭 0.25m 밖이다.
- 노트북 가짜 입력 시험: 6m 앞 서 있는 차에 4.5m/s로 다가가면 4.9m에서 작동하고 1m에서 1.5m/s. 빈 직선, 3m 앞 가로 벽, 벽에 붙은 돌출부, 0.45m 비킨 차는 작동 0.
- 결과 표의 판단 규칙은 결과 전에 정했다(`mzK_slow.table`의 `SLOW_BEST`): 사전 감속 변형 중 빈 트랙 거짓 정지·거짓 감속 0, 오류 0, 빈 트랙 랩 ≤ `B@g05`의 1.01배, 벽 ≤ `B@g05`인 것 가운데 서 있는 차 접촉이 가장 적은 것.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W014_out_approach_slow.md
git merge-base --is-ancestor 2e313b9abe0be3d18ef1b58e3b001cae6f634edb HEAD && echo COMMIT_OK
git diff --quiet 3339450526842a6f884988427d99f4755e511958 2e313b9abe0be3d18ef1b58e3b001cae6f634edb -- final_k9map/overlay/files/src/f1tenth/mzK_opp.py final_k9map/overlay/files/src/f1tenth/mzK_closestop.py && echo OPP_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W011c.md
kill -0 "$(cat ~/projects/final_k9map_runs/W011c/logs/ladder.pid 2>/dev/null)" 2>/dev/null && echo W011C_RUNNING || echo W011C_NOT_RUNNING
ls ~/projects/final_k9map_runs/W012/out/opp/res_all.json
sha256sum ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다.
- `COMMIT_OK`, `OPP_SAME`, 호스트 `[OK]`
- **`W011c.md`가 있고 `W011C_NOT_RUNNING`이다.** 아니면 시작하지 않는다. 보고도 쓰지 않고 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- W012 `res_all.json`이 있다. B SHA256이 위 값과 같다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W014 2e313b9abe0be3d18ef1b58e3b001cae6f634edb ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **23**이어야 한다(W012까지 21 + 새 파일 2).

### 2. 환경, 작업 목록, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W014
export PY=$HOME/venv/final/bin/python
export BX=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
export W12=$HOME/projects/final_k9map_runs/W012/out/opp/res_all.json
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
V = [('g05', 0.5, None), ('g10', 1.0, None), ('a15g05', 0.5, dict(v_floor=1.5)), ('a15g10', 1.0, dict(v_floor=1.5)), ('a10g05', 0.5, dict(v_floor=1.0))]
out = []
for tag, g, sl in V:
    for j in J:
        pn, dn, sn = j['label'].split('|')
        out.append(dict(j, stop=dict(gap=g), slow=sl, label='%s|%s@%s|%s' % (pn, dn, tag, sn)))
json.dump(out, open(sys.argv[3], 'w'), indent=1)
print(len(out), 'jobs', sorted({j['label'].split('|')[1] for j in out}))
print(sorted({j['label'].split('|')[2] for j in out}), 'stop', sorted({json.dumps(j['stop']) for j in out}), 'slow', sorted({json.dumps(j['slow']) for j in out}))
EOF
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_slow.json')); S=[j for j in J if j['label'] in ('PF|B@a15g10|w2str','PF|B@a15g10|none')]; print([j['label'] for j in S]); json.dump(S, open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_slow.py run "$RUN/out/opp/smoke.json" 2 1 301951 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke.txt"
```

- `jobs_slow.txt` 기대 출력(노트북에서 같은 코드로 확인, 07:47 KST). 작업 140개 × 시드 2 = 280회:

```text
140 jobs ['B@a10g05', 'B@a15g05', 'B@a15g10', 'B@g05', 'B@g10']
['none', 'opp5', 'slow2', 'slow3', 'slow4', 'w2cex', 'w2s27', 'w2str', 'w3c15', 'w5c21', 'w5c39', 'w5cex', 'w5hp', 'w5str'] stop ['{"gap": 0.5}', '{"gap": 1.0}'] slow ['null', '{"v_floor": 1.0}', '{"v_floor": 1.5}']
```

- 작동 확인 결과 줄이 2개이고 `smoke.txt`에 `Traceback`이 없어야 계속한다. 아니면 멈추고 전문을 보고한다. 작동 확인 결과는 표에 넣지 않는다.

### 3. 실행(워커 4, 280회)

- 시간 상한에 걸려도 앞 묶음 결과가 남도록 묶음마다 따로 실행한다. 순서: `a15g10` → `g05` → `a15g05` → `a10g05` → `g10`

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/run_start.txt"
for T in a15g10 g05 a15g05 a10g05 g10; do
  "$PY" -c "import json; J=[j for j in json.load(open('$RUN/out/opp/jobs_slow.json')) if j['label'].split('|')[1].endswith('@$T')]; json.dump(J, open('$RUN/out/opp/jobs_$T.json','w')); print('$T', len(J))"
  "$PY" mzK_slow.py run "$RUN/out/opp/res_$T.json" 4 3 301951,301952 "$RUN/out/opp/jobs_$T.json" > "$RUN/logs/run_$T.log" 2>&1
  date '+%F %T' >> "$RUN/logs/run_parts.txt"; echo "$T" >> "$RUN/logs/run_parts.txt"
done
"$PY" -c "import json, glob; R=[r for f in sorted(glob.glob('$RUN/out/opp/res_*.json')) for r in json.load(open(f))['results']]; json.dump(dict(results=R), open('$RUN/out/opp/res_all.json','w')); print(len(R))"
date '+%F %T' > "$RUN/logs/run_end.txt"
```

- 로그에 `Traceback`이나 `outcome: error`가 있으면 그 묶음 로그 끝 40줄을 보고한다.
- 40분에 가까워지면 진행 중인 묶음만 끝내고, 그때까지의 결과로 4단계를 한다.

### 4. 표와 비교

```bash
cd "$SRC"
"$PY" mzK_slow.py table "$RUN/out/opp/slow_table.txt" "$RUN/out/opp/res_all.json" | tee "$RUN/logs/table_head.txt"
grep -E '^(CHECK|SLOW_BEST)' "$RUN/out/opp/slow_table.txt"
"$PY" mzK_opp.py gate2 "$RUN/out/opp/g2.json" "$RUN/out/opp/res_all.json" > "$RUN/out/opp/gate2.txt" 2>&1
"$PY" - "$RUN/out/opp/res_all.json" "$W12" <<'EOF' 2>&1 | tee "$RUN/logs/repro_w012.txt"
import json, sys
A = json.load(open(sys.argv[1]))['results']; B = json.load(open(sys.argv[2]))['results']
def key(r, tag): p = r['label'].split('|'); return (p[0], p[2], r['seed'], r['outcome'], round(float((r.get('cloc') or {}).get('s', -1)), 1))
for tag in ('g05', 'g10'):
    a = sorted(key(r, tag) for r in A if r['label'].split('|')[1] == 'B@' + tag)
    b = sorted(key(r, tag) for r in B if r['label'].split('|')[1] == 'B@' + tag)
    print('REPRO_W012', tag, 'same' if a == b else 'DIFF', len(a), len(b), [x for x in a if x not in b][:4], [x for x in b if x not in a][:4])
EOF
```

- `REPRO_W012 g05 same 56 56`, `REPRO_W012 g10 same 56 56`이 기대다. `DIFF`면 차이 목록을 보고에 넣는다(멈추지 않는다).
- 표 스크립트는 노트북에서 가짜 결과 280회로 확인했다(`SLOW_BEST`, `CHECK`, 시나리오 표, `FAIL` 줄).

### 5. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN"
mkdir -p ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014_files
cp "$RUN/logs/"*.txt "$RUN/out/opp/slow_table.txt" "$RUN/out/opp/gate2.txt" "$RUN/out/opp/g2.json" "$RUN/out/opp/smoke.json" "$RUN/job_manifest.json" ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014_files/
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014_files/summary_' + f.split('res_')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/opp/res_[ag]*.json')]"
"$PY" -c "import json; R=json.load(open('$RUN/out/opp/res_all.json'))['results']; json.dump([dict(label=r['label'], seed=r['seed'], outcome=r['outcome'], cloc=r.get('cloc'), n_stop=r.get('n_stop'), n_slow=r.get('n_slow'), t_slow=r.get('t_slow'), slow_ev=r.get('slow_ev'), lap=r.get('lap_times_s')) for r in R], open('$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014_files/runs_brief.json', 'w'), indent=0)"
du -sh ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W014_files
```

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- 5묶음 280회가 끝나고(오류 0) `slow_table.txt`·`gate2.txt`가 있다.
- `MANIFEST_OK`
- 이 작업에는 모델 합격·불합격이 없다. 표와 `SLOW_BEST` 줄을 그대로 보고한다. 노드·`deploy/` 변경은 사용자가 결과를 보고 따로 정한다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- 작동 확인에서 `Traceback`이 나오면 멈추고 전문을 보고한다.
- 40분을 넘으면 자기 프로세스만 멈추고 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `jobs_slow.txt`, `smoke.txt`, `repro_w012.txt` 전문
- `slow_table.txt`의 머리 표, `CHECK`·`SLOW_BEST` 줄, 시나리오 표 전문
- 라벨별 서 있는 차 접촉 수와 접촉 속도(2.0m/s 초과 / 이하), 사전 감속 작동 수(`n_slow`)와 감속 시간(`t_slow`)
- 빈 트랙(`none`)에서 사전 감속 작동(거짓 감속)과 근접 정지 작동(거짓 정지), 랩
- 접촉이 남은 경우 `FAIL` 줄(시나리오, s, 접촉 속도, `n_slow`): 사전 감속이 작동했는데도 닿았는지, 작동하지 않았는지 구분한다
- 벽시계, 최대 RAM
- 안 된 것과 미검증 항목
- `W014_files/`를 커밋한다.

## 하지 않는 것

- `deploy/`·노드 사본 수정, 실차 설정 변경, Jetson 관련 작업
- 결과를 보고 규칙 값(`ApproachSlow` 기본값), 변형, 시나리오, 시드를 바꾸는 것
- 학습, 모델 내보내기, 판정 시드 사용
- `mzK_opp.py`·`mzK_closestop.py`·`mzK_approach.py`·`mzK_slow.py` 수정, 패키지 설치, 다른 프로세스 종료
