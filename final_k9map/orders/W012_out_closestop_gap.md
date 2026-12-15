# W012 — 근접 정지 거리별 2대 시뮬(서 있는 차 접촉·거짓 정지, W011 다음)

| 항목 | 값 |
|---|---|
| 작업 ID | W012 |
| 상태 | 승인(사용자, 2026-12-16 05:21·05:53–05:56 KST: "사다리와 자원이 겹치지 않으면 지시서로 내도 된다". 그래서 W011과 W011b(보고가 `해당 없음`이어도)가 끝난 뒤에만 시작한다) |
| 작성 | 노트북 Claude, 2026-12-16 06:06 KST(06:13 수정, 시작 전: W011b 지시서 추가에 따라 W011b가 끝난 뒤 시작, LAD는 W011b `deploy.txt`가 있으면 그것) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 근접 정지(`mzK_closestop.CloseStop`) 거리를 0.5·0.8·1.0·1.2m로 바꿔 2대 시뮬에서 잰다. 볼 것은 서 있는 차 접촉, 빈 트랙 거짓 정지, 단독 랩 손실, 느린 앞차 뒤에서 멈췄다 가기다. 노드 값을 바꿀지 사용자가 정할 근거로 쓴다. 학습, 모델 선택, `deploy/` 변경은 하지 않는다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `3339450526842a6f884988427d99f4755e511958`(W010·W011과 같다. 이후 `final_k9map/overlay/` 변경 없음, 노트북 06:03 `git diff` 확인) |
| 입력 | T: W005c 교사 `~/projects/final_k9map_runs/W005c/out/teach/T_out.json`(vmax 6.0, W010과 같다) |
| | B: `~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts`, SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b` |
| | LAD: 사다리 마지막 `deploy.txt`(`W011b_files/deploy.txt`가 있으면 그것, 없으면 `W011_files/deploy.txt`)가 `DEPLOY <이름> faster`이면 그 폴더의 `stage_<이름>/models/*.ts`(SHA256SUMS 확인). `keep`이거나 없으면 LAD 없이 T·B만 잰다 |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9). 근접 정지는 `CloseStop` 기본값에서 `gap`만 바꾼다(작동 상한 `vmax` 2.0, 상자 폭 0.15, 빔 8, 3프레임 그대로) |
| 시드 | dev 301951–301952, 3랩(W009와 같은 시드: `B@g05`는 W009 `B_c8`을 다시 만든 것과 같아야 한다). 판정 시드 3099xx는 쓰지 않는다. |
| 시간 상한 | 60분(벽시계). 예상 25–35분(W009 300회가 11분, 이번에 LAD가 있으면 672회) |
| 자원 상한 | 시뮬 워커 4, GPU 안 씀, 새 폴더 합계 ≤ 2GB |
| 결과 경로 | `~/projects/final_k9map_runs/W012/out/`, 보고 `final_k9map/lab/reports/W012.md`, 결과 사본 `final_k9map/lab/reports/W012_files/` |

## 배경(노트북, 2026-12-16 06:06 KST)

- 서 있는 차 접촉은 W008·W009에서 모든 상한 30/30이었다. W010에서는 교사도 12회 닿았다(0.58–1.06m/s, 간격 0.56–0.60m).
- 원인은 두 가지가 겹친 것으로 본다.
  - 학생 속도 출력 하한 1.1m/s와 추종 라벨 하한이 같아서, 서 있는 차 뒤에서 스스로 0까지 서지 못한다.
  - 근접 정지 거리 0.5m는 1.1m/s로 기어 올 때만 겨우 맞는다. 정지 거리 추정(검출·지연·응답 0.33초 + v²/2a)은 시뮬 감속 4m/s²에서 1.1m/s → 0.51m, 2.0m/s → 1.16m다.
- 노트북 bag 재생(`review/closestop_gap_replay_20261216.md`, 예선 트랙 K9 단독 948초, 실차 범퍼 0.22m) 결과:
  - 앞차 없는 주행의 거짓 정지(작동 상한 2.0m/s): 0.5m 0회, 0.8m 1회, 1.0m 1회, 1.2m 2회
  - 작동 상한을 2.5m/s로 올리면 1.0m에서 17회로 는다. 그래서 이 작업에서 작동 상한은 2.0m/s로 고정한다.
  - 정지한 조교차 뒷면(범퍼 약 0.91m)은 1.0m부터 잡힌다.
- 본선 지도에서 거짓 정지·랩 손실과 2대 접촉이 어떻게 되는지는 시뮬로만 볼 수 있다. 이 작업이 그것을 잰다.
- 노드는 지금 거리를 인자로 받지 않는다. 바꾸려면 사용자 승인, `deploy/closestop_assist.py` 수정과 재등록, 실차 시험이 필요하다. **이 작업은 시뮬 측정만 한다.**

## 결과를 보기 전에 정한 것

- 시나리오 14종:
  - W008 `judge2`에서 `info_behind`를 뺀 10종: `none`, `slow2/3/4`, `opp5`, `w2str/w5str`, `w2cex/w5cex`, `w5hp`
  - W010 `dev2`의 서 있는 차 4종: `w3c15`, `w5c21`, `w2s27`, `w5c39`
- 운전자: T, B, LAD(있을 때). plant: PF, TM. 거리: 0.5, 0.8, 1.0, 1.2m. 시드 301951–52, 3랩.
- 라벨: `PLANT|<운전자>@g<거리×10>|시나리오`(예: `PF|B@g10|w5c21`).
- 요약 규칙(참고용, 노드 값을 자동으로 정하지 않는다):
  - `GAP_OK`: T를 뺀 모든 운전자(B, LAD)가 `none` 거짓 정지 0이고, 같은 운전자 `@g05` 대비 `none` 중앙 랩(2랩부터) 손실이 1% 이하인 거리
  - `GAP_SIM`: `GAP_OK` 중 B·LAD의 접촉+벽+정체 합이 가장 적은 거리. 같으면 작은 거리

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W012_out_closestop_gap.md
git merge-base --is-ancestor 3339450526842a6f884988427d99f4755e511958 HEAD && echo COMMIT_OK
git diff --quiet 3339450526842a6f884988427d99f4755e511958 HEAD -- final_k9map/overlay && echo OVERLAY_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W011.md
grep -c 'LADDER_END' final_k9map/lab/reports/W011_files/ladder_progress.txt
kill -0 "$(cat ~/projects/final_k9map_runs/W011/logs/ladder.pid)" 2>/dev/null && echo LADDER_RUNNING || echo LADDER_NOT_RUNNING
grep '^DEPLOY' final_k9map/lab/reports/W011_files/deploy.txt
ls final_k9map/lab/reports/W011b.md
kill -0 "$(cat ~/projects/final_k9map_runs/W011b/logs/ladder.pid 2>/dev/null)" 2>/dev/null && echo W011B_RUNNING || echo W011B_NOT_RUNNING
grep '^DEPLOY' final_k9map/lab/reports/W011b_files/deploy.txt
sha256sum ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
uptime
nproc
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다.

- 상태 줄이 `승인`으로 시작한다. **`초안`이면 시작하지 않는다.**
- `COMMIT_OK`, `OVERLAY_SAME`, 호스트 `[OK]`
- **W011이 끝났다:** `W011.md`가 있고 `LADDER_NOT_RUNNING`이다. 사다리가 `LADDER_END`로 끝났으면 그 줄이 1개 이상이다.
  - W011이 다른 이유로 멈췄어도 `W011.md`가 있고 사다리 프로세스가 없으면 시작한다. 이때 `deploy.txt`가 없으면 LAD 없이 한다.
  - **W011이 아직 돌고 있으면 시작하지 않는다.** 보고도 쓰지 않는다. 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- **W011b도 끝났다:** `W011b.md`가 있고(`해당 없음` 보고여도 된다) `W011B_NOT_RUNNING`이다. W011b는 W011 다음에 먼저 판단한다(사다리가 이 작업보다 먼저다). `W011b.md`가 없으면 기다린다.
- `S_r7.ts`의 SHA256이 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.
- `ps`는 위처럼 `comm`만 쓴다(명령줄 전체 금지, AGENTS 자원 규칙).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W012 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, 입력, 작업 목록, 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W012
export PY=$HOME/venv/final/bin/python
export BX=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
export TJ=$HOME/projects/final_k9map_runs/W005c/out/teach/T_out.json
export F11=$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011_files
if [ -f "$F11/../W011b_files/deploy.txt" ]; then F11=$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011b_files; fi
echo "F11 $F11"
export F9=$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W009_files
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/opp"
"$PY" -c "import mzK_opp as O, mzK_closestop as C; print([n for n, _ in O.SETS['judge2']], [n for n, _ in O.SETS['dev2']], C.DEFAULT, C.CloseStop(gap=1.0).p['gap'])" 2>&1 | tee "$RUN/logs/env_check.txt"
```

- `env_check.txt` 기대 출력(한 줄):

```text
['none', 'slow2', 'slow3', 'slow4', 'opp5', 'w2str', 'w5str', 'w2cex', 'w5cex', 'w5hp', 'info_behind'] ['none', 'pp2', 'pp3', 'pp45', 'sg3a', 'w3c15', 'w5c21', 'w2s27', 'w5c39'] {'gap': 0.5, 'half_w': 0.15, 'bumper': 0.13, 'min_beams': 8, 'frames': 3, 'release': 8, 'vmax': 2.0, 'fov_deg': 60.0, 'kappa_gain': 1.0, 'xr': 0.32, 'wheelbase': 0.33, 'steer_avg': 4} 1.0
```

같은 셸에서 LAD를 정한다(노트북에서 `faster`·`keep`·없음·SHA 불일치 4경우로 확인, 06:06 KST).

```bash
L=$(grep '^DEPLOY' "$F11/deploy.txt" 2>/dev/null | tail -1 | awk '$3=="faster"{print $2}')
LX=""
if [ -n "$L" ]; then
  if (cd "$F11/stage_$L/models" && sha256sum -c --quiet SHA256SUMS); then
    cp "$(ls "$F11/stage_$L/models/"*.ts | head -1)" "$RUN/out/LAD_$L.ts" && LX=$RUN/out/LAD_$L.ts
  else
    echo LAD_SHA_BAD
  fi
fi
DRV="T=teacher:$TJ B=$BX"
if [ -n "$LX" ]; then DRV="$DRV LAD=$LX"; fi
echo "LAD ${L:-none} ${LX:-no_file}" | tee "$RUN/logs/lad.txt"
sha256sum "$BX" "$TJ" ${LX:+"$LX"} | tee "$RUN/out/inputs_sha.txt"
```

- `LAD_SHA_BAD`가 나오면 멈추고 보고한다.

```bash
cd "$SRC"
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_j2.json" judge2 K9 PF,TM $DRV STOP=lidar
"$PY" mzK_opp.py jobs "$RUN/out/opp/jobs_d2.json" dev2 K9 PF,TM $DRV STOP=lidar
"$PY" - "$RUN/out/opp/jobs_j2.json" "$RUN/out/opp/jobs_d2.json" "$RUN/out/opp/jobs_gap.json" <<'EOF' 2>&1 | tee "$RUN/logs/jobs_gap.txt"
import json, sys
J = [j for j in json.load(open(sys.argv[1])) if j['label'].split('|')[2] != 'info_behind']
J += [j for j in json.load(open(sys.argv[2])) if j['label'].split('|')[2] in ('w3c15', 'w5c21', 'w2s27', 'w5c39')]
out = []
for g in (0.5, 0.8, 1.0, 1.2):
    for j in J:
        pn, dn, sn = j['label'].split('|')
        out.append(dict(j, stop=dict(gap=g), label='%s|%s@g%02d|%s' % (pn, dn, round(g * 10), sn)))
json.dump(out, open(sys.argv[3], 'w'), indent=1)
print(len(out), 'jobs', sorted({j['label'].split('|')[1] for j in out}))
print(sorted({j['label'].split('|')[2] for j in out}), 'stop', sorted({json.dumps(j['stop']) for j in out}))
EOF
"$PY" -c "import json; J=json.load(open('$RUN/out/opp/jobs_gap.json')); S=[j for j in J if j['label'] in ('PF|B@g10|w5c21','PF|B@g10|none')]; print([j['label'] for j in S]); json.dump(S, open('$RUN/out/opp/jobs_smoke.json','w'))"
"$PY" mzK_opp.py run "$RUN/out/opp/smoke.json" 2 1 301951 "$RUN/out/opp/jobs_smoke.json" 2>&1 | tee "$RUN/logs/smoke.txt"
```

- `jobs_gap.txt` 기대 출력(노트북에서 같은 코드로 확인, 06:06 KST). LAD가 있을 때:

```text
336 jobs ['B@g05', 'B@g08', 'B@g10', 'B@g12', 'LAD@g05', 'LAD@g08', 'LAD@g10', 'LAD@g12', 'T@g05', 'T@g08', 'T@g10', 'T@g12']
['none', 'opp5', 'slow2', 'slow3', 'slow4', 'w2cex', 'w2s27', 'w2str', 'w3c15', 'w5c21', 'w5c39', 'w5cex', 'w5hp', 'w5str'] stop ['{"gap": 0.5}', '{"gap": 0.8}', '{"gap": 1.0}', '{"gap": 1.2}']
```

- LAD가 없으면 첫 줄이 `224 jobs ['B@g05', 'B@g08', 'B@g10', 'B@g12', 'T@g05', 'T@g08', 'T@g10', 'T@g12']`이고 둘째 줄은 같다.
- 작동 확인 결과 줄이 2개이고 `smoke.txt`에 `Traceback`이 없어야 계속한다. 아니면 멈추고 전문을 보고한다. 작동 확인 결과는 표에 넣지 않는다.

### 3. 거리별 실행(워커 4, 4묶음)

- 시간 상한에 걸려도 앞 묶음 결과가 남도록 묶음마다 따로 실행한다. 순서는 1.0 → 0.5 → 0.8 → 1.2다.
- 묶음 하나는 (운전자 수 × 28)작업 × 시드 2회다. LAD가 있으면 168회다.

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/gap_start.txt"
for G in 10 05 08 12; do
  "$PY" -c "import json; J=[j for j in json.load(open('$RUN/out/opp/jobs_gap.json')) if j['label'].split('|')[1].endswith('@g$G')]; json.dump(J, open('$RUN/out/opp/jobs_g$G.json','w')); print('g$G', len(J))"
  "$PY" mzK_opp.py run "$RUN/out/opp/res_g$G.json" 4 3 301951,301952 "$RUN/out/opp/jobs_g$G.json" > "$RUN/logs/gap_g$G.log" 2>&1
  date '+%F %T' >> "$RUN/logs/gap_parts.txt"; echo "g$G" >> "$RUN/logs/gap_parts.txt"
done
"$PY" -c "import json, glob; R=[r for f in sorted(glob.glob('$RUN/out/opp/res_g*.json')) for r in json.load(open(f))['results']]; json.dump(dict(results=R), open('$RUN/out/opp/res_all.json','w')); print(len(R))"
date '+%F %T' > "$RUN/logs/gap_end.txt"
```

- 로그에 `Traceback`이나 `outcome: error`가 있으면 그 묶음 로그 끝 40줄을 보고한다. 4단계 표 스크립트는 오류 실행이 있으면 멈춘다.
- 60분에 가까워지면 진행 중인 묶음만 끝내고, 그때까지의 결과로 4단계를 한다.

### 4. 거리별 표(노트북에서 가짜 결과 672회로 확인, 06:06 KST)

```bash
cd "$SRC"
"$PY" - "$RUN/out/opp/res_all.json" "$RUN/out/opp/gap_summary.json" "$F9/cap_summary.json" <<'EOF' 2>&1 | tee "$RUN/logs/gap_table.txt"
import json, sys
import numpy as np
R = json.load(open(sys.argv[1]))['results']
err = [r for r in R if r.get('outcome') == 'error']
if err: raise SystemExit('[STOP] error runs: %d' % len(err))
D = {}
for r in R:
    pn, dl, sn = r['label'].split('|'); dn, g = dl.split('@g'); g = int(g)
    d = D.setdefault((dn, g), dict(n=0, done=0, contact=0, stop_contact=0, wall=0, stalled=0, false_stop=0, lap_none=[], mingap=9.,
                                   slow_stop=0, slow_t=0., fails=[], scen={}))
    ok = r['outcome'] == 'complete'; ct = bool(r.get('contact'))
    d['n'] += 1; d['done'] += ok; d['contact'] += ct; d['stop_contact'] += ct and sn[0] == 'w'
    d['wall'] += r['outcome'] == 'collision'; d['stalled'] += r['outcome'] in ('stalled', 'timeout')
    if r.get('mingap') is not None: d['mingap'] = min(d['mingap'], float(r['mingap']))
    if sn == 'none':
        d['false_stop'] += int(r.get('n_stop', 0))
        if ok: d['lap_none'].extend(r['lap_times_s'][1:])
    if sn.startswith('slow'): d['slow_stop'] += int(r.get('n_stop', 0)); d['slow_t'] += float(r.get('t_stop', 0.))
    s = d['scen'].setdefault(sn, [0, 0, 0, 0]); s[0] += ok; s[1] += 1; s[2] += ct; s[3] += int(r.get('n_stop', 0))
    if not ok:
        c = r.get('cloc') or {}
        d['fails'].append((pn, sn, r['seed'], r['outcome'], c.get('s'), c.get('v'), c.get('gap')))
for d in D.values(): d['lap_none'] = round(float(np.median(d['lap_none'])), 3) if d['lap_none'] else None
drivers = sorted({k[0] for k in D}, key=lambda x: ['T', 'B', 'LAD'].index(x) if x in ('T', 'B', 'LAD') else 9)
gaps = sorted({k[1] for k in D})
print('driver@gap | done/n | contact (stopped-car) | wall | stalled | false_stop(none) | lap_none | vs g05 | mingap | slow n_stop/t_stop')
for dn in drivers:
    for g in gaps:
        d = D.get((dn, g))
        if not d: continue
        b = D.get((dn, 5), {}).get('lap_none'); d['lap_loss'] = round(d['lap_none'] / b - 1., 4) if (b and d['lap_none']) else None
        print('%s@g%02d' % (dn, g), '|', '%d/%d' % (d['done'], d['n']), '|', d['contact'], '(%d)' % d['stop_contact'], '|', d['wall'], '|',
              d['stalled'], '|', d['false_stop'], '|', d['lap_none'], '|', d['lap_loss'], '|', round(d['mingap'], 3), '|',
              '%d/%.1f' % (d['slow_stop'], d['slow_t']))
scens = sorted({s for d in D.values() for s in d['scen']}, key=lambda x: (x != 'none', x))
for dn in drivers:
    print('scenario x gap, driver %s: done/n contact n_stop' % dn)
    print('scen | ' + ' | '.join('g%02d' % g for g in gaps))
    for s in scens: print(s, '|', ' | '.join('%d/%d %d %d' % tuple(D[(dn, g)]['scen'].get(s, [0, 0, 0, 0])) for g in gaps if (dn, g) in D))
for (dn, g), d in sorted(D.items()):
    for f in d['fails']: print('FAIL %s@g%02d' % (dn, g), *f)
M = [x for x in drivers if x != 'T']
ok = [g for g in gaps if all((m, g) in D and D[(m, g)]['false_stop'] == 0 and (D[(m, g)]['lap_loss'] is None or D[(m, g)]['lap_loss'] <= .01) for m in M)]
key = lambda g: (sum(D[(m, g)]['contact'] + D[(m, g)]['wall'] + D[(m, g)]['stalled'] for m in M), g)
print('GAP_OK', ' '.join('g%02d' % g for g in ok))
print('GAP_SIM', ('g%02d' % min(ok, key=key)) if ok else 'none')
W9 = json.load(open(sys.argv[3]))['rows'].get('8') if len(sys.argv) > 3 else None
if W9 is not None and ('B', 5) in D:
    seeds = {r['seed'] for r in R}; j2 = {s for s in scens if s[0] != 'w' or s in ('w2str', 'w5str', 'w2cex', 'w5cex', 'w5hp')}
    a = sorted(tuple(f[:4]) for f in W9['fails'] if f[2] in seeds and f[1] in j2)
    b = sorted(tuple(f[:4]) for f in D[('B', 5)]['fails'] if f[1] in j2)
    print('REPRO_W009', 'same' if a == b else 'diff', len(a), len(b))
json.dump({'%s@g%02d' % k: v for k, v in D.items()}, open(sys.argv[2], 'w'), indent=1, default=str)
EOF
"$PY" mzK_opp.py gate2 "$RUN/out/opp/g2.json" "$RUN/out/opp/res_all.json" 2>&1 | tee "$RUN/logs/gate2.txt"
```

- `REPRO_W009`는 `B@g05`의 실패 목록이 같은 시드·시나리오의 W009 `B_c8`과 같은지 본다. `diff`여도 멈추지 않는다. 두 개수를 보고한다.
- `gate2.txt`는 라벨별 `false_stop`, `t_stop`, `mingap`을 보려고 남긴다. 라벨이 `@lidar`로 끝나지 않으므로 `lap_loss`는 비어 있다(정상).

### 5. 결과 사본

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W012_files
mkdir -p "$D"
cp "$RUN/out/opp/gap_summary.json" "$RUN/out/opp/g2.json" "$RUN/out/opp/smoke.json" "$RUN/out/inputs_sha.txt" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$D/summary_' + f.split('res_')[1], 'w'), indent=1) for f in glob.glob('$RUN/out/opp/res_g*.json')]"
du -sh "$D"
```

- `res_*.json` 원본과 `LAD_*.ts`는 실행 폴더에 둔다. 모델 파일은 복사하지 않는다(W011·W011b 사본이 있다).

## 통과 기준

- 0–2단계 조건, `env_check.txt`, `jobs_gap.txt`, 작동 확인이 기대와 같다.
- 4묶음(또는 시간 상한까지의 묶음)이 끝났고 `gap_table.txt`, `gate2.txt`가 있다.
- `MANIFEST_OK`
- 이 작업에는 모델 합격·불합격이 없다. 표를 그대로 보고한다.

## 중단 기준

- 상태가 `승인`이 아니면 시작하지 않는다. W011이나 W011b가 돌고 있거나 `W011b.md`가 없으면 시작하지 않고 기다린다(보고 없음).
- 0–2단계 조건이 하나라도 다르거나 `LAD_SHA_BAD`이면 시작하지 않고 보고한다. 작동 확인 오류는 로그 전문을 보고한다.
- 오류 실행이 나오면 자기 프로세스만 멈추고, 다시 돌리지 않고, 로그를 보고한다.
- 60분을 넘으면 3단계 마지막 항목대로 한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `lad.txt`, `inputs_sha.txt`, `jobs_gap.txt`, `smoke.txt`, `gap_table.txt` 전문
- `gate2.txt`에서 라벨별 `false_stop`, `t_stop`, `mingap`
- 거리별 접촉의 위치·속도(`FAIL` 줄). 접촉 때 속도가 2.0m/s보다 큰 것(근접 정지가 작동하지 않는 속도)과 작은 것의 개수
- `REPRO_W009` 줄
- 안 된 것과 미검증 항목
- `W012_files/`를 커밋한다.

## 하지 않는 것

- 결과를 보고 시나리오·거리 목록·시드·작동 상한을 바꾸는 것
- 판정 시드(3099xx) 사용, 재학습, 새 모델 내보내기, `deploy/` 수정, `mzK_closestop.py` 수정, 실차 설정 변경, 패키지 설치
- W011·W011b가 돌고 있을 때 시작하는 것, W005b2·W005c·W009·W011·W011b 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
