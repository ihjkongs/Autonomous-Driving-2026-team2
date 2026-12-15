# W009 — B의 속도 상한별 앞차 접촉(dev 시드, 경기 상한 정하기용)

| 항목 | 값 |
|---|---|
| 작업 ID | W009 |
| 상태 | **초안 — 사용자 승인 대기. 연구실은 이 상태에서 실행하지 않는다.** 승인되면 노트북이 이 줄을 `승인(사용자, 시각)`으로 바꿔 push한다. |
| 작성 | 노트북 Claude, 2026-12-16 03:53 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 기본 모델 B(W005b2 S_r7)의 명령 속도 상한을 3·4·5·6·8m/s로 바꾸면 앞차 접촉(특히 서 있는 차)과 단독 랩이 어떻게 바뀌는지 잰다. 실차 경기 상한을 고를 때 참고한다. 학습·모델 선택은 하지 않는다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `48beeafb9b4250191c0d0417d4b39cdf72edc985`(W007·W008과 같음. 이후 오버레이 변경 없음) |
| 입력 | B TS: `~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts`, SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`(W008 2b단계와 같은 파일, 실차 등록 파일과 같음) |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 시뮬 근접 정지 `lidar`(노드 규칙) |
| 시드 | dev 301951–301953(아직 쓰지 않은 값), 3랩. 판정 시드 3099xx는 쓰지 않는다. |
| 시간 상한 | 60분(벽시계). 예상 10–20분(W008 2대 176회가 4분) |
| 자원 상한 | 시뮬 워커 4, GPU 안 씀, 새 폴더 합계 ≤ 2GB |
| 결과 경로 | `~/projects/final_k9map_runs/W009/out/`, 보고 `final_k9map/lab/reports/W009.md`, 결과 사본 `final_k9map/lab/reports/W009_files/` |

## 배경(노트북, 2026-12-16 03:53 KST)

- W008 2대 판정에서 B(상한 8)는 서 있는 차 5종 20회에서 모두 접촉했다(2–5m/s). TM 2m/s 앞차에서도 2회 접촉했다. 3·4m/s 앞차와 반대편 5m/s 차는 완주했다(`review/W008_review.md`).
- 노드 거리 상한 규칙은 녹화 재생에서 코너 벽에 너무 자주 걸려 쓰지 않기로 했다(`review/arc_cap_replay_20261216.md`).
- 남은 수단은 경기 속도 상한(`final.sh start --speed`)이다. 상한을 낮추면 접촉이 줄어드는지, 단독 랩은 얼마나 느려지는지를 시뮬로 먼저 본다.
- 하네스의 상한(`plant['cap']`)은 정책 출력 직후 속도 명령을 자르는 값이다. 노드의 `speed_limit`(가감속 제한 앞)과 같은 자리다.
  - W008은 정책 `limit` 8에 따라 상한 8이었다.
- 시뮬과 실차의 차이:
  - 시뮬 학습 조합은 가속 4·감속 4, 실차 기본은 가속 4·감속 7이다.
  - 시뮬 범퍼는 0.13m, 실차는 0.22m다.
  - 그래서 이 결과는 상한 사이의 **상대 비교**로만 쓴다. 실차 4.3 시험 결과가 우선한다.

## 결과를 보기 전에 정한 것

- 시나리오: W008 `judge2`에서 `info_behind`를 뺀 10종(`none`, `slow2/3/4`, `opp5`, `w2str/w5str`, `w2cex/w5cex`, `w5hp`). 위치·속도는 W008과 같다.
- plant: PF, TM. 근접 정지: `lidar`. 시드: 301951–301953, 3랩. 상한: 3, 4, 5, 6, 8.
- 라벨: `PLANT|B_c<상한>|시나리오`.
- 요약 규칙(참고용, 모델·상한을 자동으로 정하지 않는다): `CAP_SIM` = 접촉+벽+정체 합이 가장 적은 상한. 같으면 `none` 중앙 랩(2랩부터)이 빠른 쪽, 그래도 같으면 높은 상한.

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W009_out_cap_sweep.md
git merge-base --is-ancestor 48beeafb9b4250191c0d0417d4b39cdf72edc985 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
sha256sum ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
uptime
nproc
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다.

- 상태 줄이 `승인`으로 시작한다. **`초안`이면 시작하지 않는다.**
- `COMMIT_OK`, 호스트 `[OK]`
- `S_r7.ts`의 SHA256이 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.
- `ps`는 위처럼 `comm`만 쓴다(명령줄 전체 금지, AGENTS 자원 규칙).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W009 48beeafb9b4250191c0d0417d4b39cdf72edc985 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, 작업 목록, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W009
export PY=$HOME/venv/final/bin/python
export BX=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/opp"
"$PY" -c "import mzK_opp as O, mzK_closestop as C; print([n for n, _ in O.SETS['judge2']], C.DEFAULT)" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_base.json" judge2 K9 PF,TM B="$BX" STOP=lidar
"$PY" - "$RUN/out/opp/jobs_base.json" "$RUN/out/opp/jobs_cap.json" <<'EOF' 2>&1 | tee "$RUN/logs/jobs_cap.txt"
import json, sys
J = [j for j in json.load(open(sys.argv[1])) if j['label'].split('|')[2] != 'info_behind']
out = []
for c in (3, 4, 5, 6, 8):
    for j in J:
        pn, dn, sn = j['label'].split('|')
        out.append(dict(j, plant=dict(j['plant'], cap=float(c)), label='%s|%s_c%d|%s' % (pn, dn, c, sn)))
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print(len(out), 'jobs', sorted({j['label'].split('|')[1] for j in out}), sorted({j['label'].split('|')[2] for j in out}))
print('stop', sorted({str(j['stop']) for j in out}), 'caps', sorted({j['plant']['cap'] for j in out}))
EOF
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_cap.json')); S=[j for j in J if j['label'] in ('PF|B_c3|w2cex','PF|B_c8|none')]; print([j['label'] for j in S]); json.dump(S, open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_opp.py run "$RUN/out/opp/smoke.json" 2 1 301951 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke.txt"
```

- `env_check.txt`는 W008과 같아야 한다:

```text
['none', 'slow2', 'slow3', 'slow4', 'opp5', 'w2str', 'w5str', 'w2cex', 'w5cex', 'w5hp', 'info_behind'] {'gap': 0.5, 'half_w': 0.15, 'bumper': 0.13, 'min_beams': 8, 'frames': 3, 'release': 8, 'vmax': 2.0, 'fov_deg': 60.0, 'kappa_gain': 1.0, 'xr': 0.32, 'wheelbase': 0.33, 'steer_avg': 4}
```

- `jobs_cap.txt` 기대 출력(노트북에서 같은 명령으로 확인, 03:52 KST):

```text
100 jobs ['B_c3', 'B_c4', 'B_c5', 'B_c6', 'B_c8'] ['none', 'opp5', 'slow2', 'slow3', 'slow4', 'w2cex', 'w2str', 'w5cex', 'w5hp', 'w5str']
stop ['lidar'] caps [3.0, 4.0, 5.0, 6.0, 8.0]
```

- 작동 확인 결과 줄이 2개이고 `smoke.txt`에 `Traceback`이 없어야 계속한다. 아니면 멈추고 전문을 보고한다. 작동 확인 결과는 표에 넣지 않는다.

### 3. 상한별 실행(워커 4, 상한별 5묶음)

- 시간 상한에 걸려도 앞 묶음 결과가 남도록 묶음마다 따로 실행한다. 순서는 8 → 4 → 5 → 6 → 3이다.
- 묶음 하나는 20작업 × 시드 3 = 60회다.

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/cap_start.txt"
for C in 8 4 5 6 3; do
  "$PY" -c "import json; J=[j for j in json.load(open('$RUN/out/opp/jobs_cap.json')) if j['label'].split('|')[1]=='B_c$C']; json.dump(J, open('$RUN/out/opp/jobs_c$C.json','w')); print('c$C', len(J))"
  "$PY" mzK_opp.py run "$RUN/out/opp/res_c$C.json" 4 3 301951,301952,301953 "$RUN/out/opp/jobs_c$C.json" > "$RUN/logs/cap_c$C.log" 2>&1
  date '+%F %T' >> "$RUN/logs/cap_parts.txt"; echo "c$C" >> "$RUN/logs/cap_parts.txt"
done
"$PY" -c "import json, glob; R=[r for f in sorted(glob.glob('$RUN/out/opp/res_c*.json')) for r in json.load(open(f))['results']]; json.dump(dict(results=R), open('$RUN/out/opp/res_all.json','w')); print(len(R))"
date '+%F %T' > "$RUN/logs/cap_end.txt"
```

- 로그에 `Traceback`이나 `outcome: error`가 있으면 그 묶음 로그 끝 40줄을 보고한다. 4단계 표 스크립트는 오류 실행이 있으면 멈춘다.
- 60분에 가까워지면 진행 중인 묶음만 끝내고, 그때까지의 결과로 4단계를 한다.

### 4. 상한별 표

```bash
cd "$SRC"
"$PY" - "$RUN/out/opp/res_all.json" "$RUN/out/opp/cap_summary.json" <<'EOF' 2>&1 | tee "$RUN/logs/cap_table.txt"
import json, sys
import numpy as np
R = json.load(open(sys.argv[1]))['results']
err = [r for r in R if r.get('outcome') == 'error']
if err: raise SystemExit('[STOP] error runs: %d' % len(err))
D = {}
for r in R:
    pn, dn, sn = r['label'].split('|'); c = int(dn.rsplit('_c', 1)[1])
    d = D.setdefault(c, dict(n=0, done=0, contact=0, wall=0, stalled=0, stop_contact=0, lap_none=[], fails=[], scen={}))
    ok = r['outcome'] == 'complete'; ct = bool(r.get('contact'))
    d['n'] += 1; d['done'] += ok; d['contact'] += ct; d['wall'] += r['outcome'] == 'collision'; d['stalled'] += r['outcome'] in ('stalled', 'timeout')
    d['stop_contact'] += ct and sn[0] == 'w'
    if sn == 'none' and ok: d['lap_none'].extend(r['lap_times_s'][1:])
    s = d['scen'].setdefault(sn, [0, 0, 0]); s[0] += ok; s[1] += 1; s[2] += ct
    if not ok: d['fails'].append((pn, sn, r['seed'], r['outcome'], (r.get('cloc') or {}).get('s'), (r.get('cloc') or {}).get('v')))
for c, d in D.items(): d['lap_none'] = round(float(np.median(d['lap_none'])), 2) if d['lap_none'] else None
base = D.get(8, {}).get('lap_none')
scens = sorted({s for d in D.values() for s in d['scen']}, key=lambda x: (x != 'none', x))
print('cap | done/n | contact (stopped-car) | wall | stalled | lap_none | vs cap8')
for c in sorted(D):
    d = D[c]; lr = round(d['lap_none'] / base - 1., 3) if (base and d['lap_none']) else None
    print(c, '|', '%d/%d' % (d['done'], d['n']), '|', d['contact'], '(%d)' % d['stop_contact'], '|', d['wall'], '|', d['stalled'], '|', d['lap_none'], '|', lr)
print('scenario x cap: done/n contact')
print('scen | ' + ' | '.join('c%d' % c for c in sorted(D)))
for s in scens: print(s, '|', ' | '.join('%d/%d %d' % tuple(D[c]['scen'].get(s, [0, 0, 0])) for c in sorted(D)))
for c in sorted(D):
    for f in D[c]['fails']: print('FAIL c%d' % c, *f)
cand = sorted(D, key=lambda c: (D[c]['contact'] + D[c]['wall'] + D[c]['stalled'], D[c]['lap_none'] or 1e9, -c))
print('CAP_SIM', cand[0] if cand else 'none')
json.dump(dict(rows=D), open(sys.argv[2], 'w'), indent=1, default=str)
EOF
"$PY" mzK_opp.py gate2 "$RUN/out/opp/g2.json" "$RUN/out/opp/res_all.json" 2>&1 | tee "$RUN/logs/gate2.txt"
```

- `gate2.txt`는 `none` 시나리오의 거짓 정지(`false_stop`)와 `t_stop`을 보려고 남긴다. 라벨에 `@`가 없으므로 `lap_loss`는 비어 있다(정상).

### 5. 결과 사본

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W009_files
mkdir -p "$D"
cp "$RUN/out/opp/cap_summary.json" "$RUN/out/opp/g2.json" "$RUN/out/opp/smoke.json" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$D/summary_' + f.split('res_')[1], 'w'), indent=1) for f in glob.glob('$RUN/out/opp/res_c*.json')]"
du -sh "$D"
```

- `res_*.json` 원본은 실행 폴더에 둔다. 모델 파일은 복사하지 않는다(이미 `deploy/models/`에 있음).

## 통과 기준

- 0–2단계 조건, `env_check.txt`, `jobs_cap.txt`, 작동 확인이 기대와 같다.
- 5묶음(또는 시간 상한까지의 묶음)이 끝났고 `cap_table.txt`, `gate2.txt`가 있다.
- `MANIFEST_OK`
- 이 작업에는 모델 합격·불합격이 없다. 표를 그대로 보고한다.

## 중단 기준

- 상태가 `승인`이 아니면 시작하지 않는다.
- 0–2단계 조건이 하나라도 다르면 시작하지 않는다. 작동 확인 오류는 로그 전문을 보고한다.
- 오류 실행이 나오면 자기 프로세스만 멈추고, 다시 돌리지 않고, 로그를 보고한다.
- 60분을 넘으면 3단계 마지막 항목대로 한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `jobs_cap.txt`, `smoke.txt`, `cap_table.txt` 전문
- `gate2.txt`에서 라벨별 `false_stop`, `t_stop`, `mingap`
- 상한별 접촉의 위치·속도(`FAIL` 줄). W008 상한 8 결과(판정 시드)와 이번 상한 8(dev 시드)의 차이
- 안 된 것과 미검증 항목
- `W009_files/`를 커밋한다.

## 하지 않는 것

- 결과를 보고 시나리오·상한 목록·시드·근접 정지 값을 바꾸는 것
- 판정 시드(3099xx) 사용, 재학습, 새 모델 내보내기, `deploy/` 수정, 실차 설정 변경, 패키지 설치
- W005b2·W008 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
