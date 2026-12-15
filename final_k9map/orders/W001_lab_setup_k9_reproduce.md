# W001 — 연구실 준비, K9·지도 전환 동일성, 본선 두 경로 랩 하한

| 항목 | 값 |
|---|---|
| 작업 ID | W001 (재시도는 W001b …) |
| 상태 | **승인** — 사용자 계획 승인(2026-12-15 밤 KST)에 포함 |
| 작성 | 노트북 Claude, 2026-12-15 22:20 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 학습은 하지 않는다. 다음 네 가지를 확인한다. |
| | (1) 연구실 환경에서 K 패키지와 K9가 원래 결과를 재현하는가. |
| | (2) 지도 이름만 바꾸는 `mzK` 전환이 예선 지도 Q에서 원본과 같은 결과를 내는가. |
| | (3) 본선 아일랜드 지도의 외곽(out)·지름길(sc) 두 경로에서 랩 하한과 레이스라인은 얼마인가. |
| | (4) 참고: K9를 그대로 새 지도에 넣으면 어떻게 달리는가. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `f56687ed9ef8caa3b7ba5c6dc129c0a1a5dd172a` |
| 입력 | 묶음 A `k9_knowhow_pkg_261210.tar.gz`(SHA256 `a5d2c093…16c5`, `transfer/` 참조). |
| | 본선 지도는 위 커밋의 overlay에 들어 있어 따로 보낼 필요가 없다. 원본 ZIP의 SHA256은 `transfer/final_island_20261215_203419.zip.sha256`에 있다. |
| 학습 조합 / 노드 값 | K9 재현: 학습 8/4/4 · 노드 해당 없음 |
| | 랩 하한 계산 조합: 8/4/4(K9 학습), 8/3/4(K9 교사선 K3), 6/2/3(실측 차량 모델 범위) |
| 시드 | dev D1: `hj_dev99da.py`에 고정된 원 99d 시드 993901–993903. 재현·참고용이며 선택에 쓰지 않는다. |
| | 랩 하한 계산: 시드 없음 |
| 시간 상한 | 120분(벽시계). 넘으면 실행 중인 자기 프로세스를 PID 파일로 멈추고, 그때까지의 결과를 보고한다. |
| 자원 상한 | 동시 워커 ≤ 4, 학습 0, GPU 사용 없음, 새 폴더 합계 ≤ 3GB |
| 결과 경로 | 실행 결과 `~/projects/final_k9map_runs/W001/out/` |
| | 보고 `final_k9map/lab/reports/W001.md` |
| | 작은 결과 사본 `final_k9map/lab/reports/W001_files/` |

## 실행 명령

### 0. clone과 호스트 확인

```bash
cd ~/projects
test ! -e Autonomous-Driving-final-k9map
git clone --single-branch --branch research/final-k9map-20261215 https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git Autonomous-Driving-final-k9map
cd ~/projects/Autonomous-Driving-final-k9map
git log -1 --format='%H %s'
git merge-base --is-ancestor f56687ed9ef8caa3b7ba5c6dc129c0a1a5dd172a HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
```

`COMMIT_OK`와 `[OK] 연구실 WSL`이 모두 나와야 한다. 하나라도 없으면 멈춘다.

```bash
uptime
nproc
free -h
df -h ~ /mnt/c
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다른 작업이 CPU 2코어 이상을 계속 쓰고 있으면 시작하지 않고 보고한다. 그 작업을 종료하지 않는다.

### 1. 패키지 확인과 실행 폴더 준비

```bash
cd ~/projects/final_k9map_inputs
sha256sum -c ~/projects/Autonomous-Driving-final-k9map/final_k9map/transfer/k9_knowhow_pkg_261210.tar.gz.sha256
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W001 f56687ed9ef8caa3b7ba5c6dc129c0a1a5dd172a ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`[OK]`로 끝나고 `overlay_added`가 14여야 한다.

### 2. 환경과 지도 전환 확인(설치·시뮬 없음)

이후의 모든 블록은 아래 변수 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W001
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export K9TS=$REPO/.local/hj/261208/deploy_1208K/driving_policy_99d_K9_A7_0039m_off.ts
unset MZK_MAP
pwd
```

`pwd`는 `$RUN/pkg/k9_knowhow_pkg/files/src/f1tenth`여야 한다.

```bash
"$PY" -c "import torch,numpy,scipy,numba,gymnasium,shapely,yaml,ruamel.yaml,easydict,cv2,PIL,matplotlib;print(torch.__version__,torch.cuda.is_available(),numpy.__version__,numba.__version__,gymnasium.__version__)" 2>&1 | tee "$RUN/logs/env.txt"
```

import가 실패하면 멈추고 실패한 모듈을 보고한다. 설치하지 않는다.

```bash
{
"$PY" -c "import sitecustomize as s; print('sitecustomize', s.__file__)"
env -u MZK_MAP "$PY" -c "import os, hj_dev99da as D, hj_sim99da as S, hj_eval_qual86 as E86, hj_eval_qual88 as E88, hj_bound98g as G; print(os.environ.get('MZK_MAP','-'), E86.__file__.rsplit('/',1)[1], E86.MAP, E88.MAP, len(E88._cl), round(S.TL,2), G.B.__file__.rsplit('/',1)[1], hasattr(E86,'MZK_ROUTE'))"
for M in Qualifying_20261201 FinalIsland_20261215_out FinalIsland_20261215_sc; do MZK_MAP=$M "$PY" -c "import os, hj_dev99da as D, hj_sim99da as S, hj_eval_qual86 as E86, hj_eval_qual88 as E88, hj_bound98g as G; print(os.environ.get('MZK_MAP','-'), E86.__file__.rsplit('/',1)[1], E86.MAP, E88.MAP, len(E88._cl), round(S.TL,2), G.B.__file__.rsplit('/',1)[1], E86.MZK_ROUTE is not None)"; done
} 2>&1 | tee "$RUN/logs/redirect.txt"
```

기대 출력은 아래와 같다. 노트북 임시 실행 폴더에서 같은 명령으로 확인했다(2026-12-15 22:10 KST).

```text
sitecustomize <RUN>/pkg/k9_knowhow_pkg/files/src/f1tenth/sitecustomize.py
- hj_eval_qual86.py Qualifying_20261201 Qualifying_20261201 386 57.99 hj_bound97b.py False
Qualifying_20261201 mzK_eval_qual86.py Qualifying_20261201 Qualifying_20261201 386 57.99 mzK_bound97b.py False
FinalIsland_20261215_out mzK_eval_qual86.py FinalIsland_20261215_out FinalIsland_20261215_out 340 50.9 mzK_bound97b.py True
FinalIsland_20261215_sc mzK_eval_qual86.py FinalIsland_20261215_sc FinalIsland_20261215_sc 284 42.73 mzK_bound97b.py True
```

한 줄이라도 다르면 3단계 이후를 실행하지 않고 보고한다.

### 3. K9 재내보내기 동일성(CPU, 학습 아님)

```bash
"$PY" - <<'EOF' 2>&1 | tee "$RUN/logs/reexport.txt"
import os, hashlib, torch
import hj_sac99da as H
repo = os.environ['REPO']; run = os.environ['RUN']
ck = repo + '/.local/hj/disposable/261207/99d/sac/A7/ck_0039m.pt'
ref = repo + '/.local/hj/261208/deploy_1208K/driving_policy_99d_K9_A7_0039m_off.ts'
out = run + '/out/K9_A7_reexport_torch' + torch.__version__.split('+')[0] + '.ts'
H.export(ck, out)
a = torch.jit.load(out, map_location='cpu').eval()
b = torch.jit.load(ref, map_location='cpu').eval()
g = torch.Generator().manual_seed(20261215)
x = torch.rand(512, 4320, generator=g) * 10.0
with torch.inference_mode():
    ya, yb = a(x), b(x)
print('out_sha256', hashlib.sha256(open(out, 'rb').read()).hexdigest())
print('ref_sha256', hashlib.sha256(open(ref, 'rb').read()).hexdigest())
print('max_abs_diff', float((ya - yb).abs().max()))
EOF
```

### 4. 1차 병렬(워커 4): Q 랩 하한 원본·mzK, 외곽 경로 랩 하한

- 4·5·6단계의 블록은 각각 한 셸에서 통째로 실행한다. 백그라운드로 실행해도 된다.
- 각 블록은 `wait`에서 모든 프로세스가 끝날 때까지 기다린다.

```bash
bash "$RUN/src/final_k9map/tools/host_guard.sh"
cd "$SRC"
date '+%F %T' > "$RUN/logs/phase4_start.txt"
env -u MZK_MAP "$PY" mzK_boundK.py "$RUN/out/qbound_orig" 1 g_c8_a3_d4 > "$RUN/logs/qbound_orig.log" 2>&1 &
echo $! > "$RUN/logs/qbound_orig.pid"
MZK_MAP=Qualifying_20261201 "$PY" mzK_boundK.py "$RUN/out/qbound_mzk" 1 g_c8_a3_d4 > "$RUN/logs/qbound_mzk.log" 2>&1 &
echo $! > "$RUN/logs/qbound_mzk.pid"
MZK_MAP=FinalIsland_20261215_out "$PY" mzK_boundK.py "$RUN/out/bound_out" 2 g_c8_a4_d4,g_c8_a3_d4,g_c6_a2_d3 > "$RUN/logs/bound_out.log" 2>&1 &
echo $! > "$RUN/logs/bound_out.pid"
wait
date '+%F %T' > "$RUN/logs/phase4_end.txt"
tail -n 4 "$RUN/logs/qbound_orig.log" "$RUN/logs/qbound_mzk.log" "$RUN/logs/bound_out.log"
```

### 5. 2차 병렬(워커 4): Q dev D1 원본, 지름길 경로 랩 하한

```bash
bash "$RUN/src/final_k9map/tools/host_guard.sh"
cd "$SRC"
date '+%F %T' > "$RUN/logs/phase5_start.txt"
env -u MZK_MAP "$PY" hj_dev99da.py run "$RUN/out/q_d1_orig.jsonl" 2 K9 D1 "K9A7=$K9TS" > "$RUN/logs/q_d1_orig.log" 2>&1 &
echo $! > "$RUN/logs/q_d1_orig.pid"
MZK_MAP=FinalIsland_20261215_sc "$PY" mzK_boundK.py "$RUN/out/bound_sc" 2 g_c8_a4_d4,g_c8_a3_d4,g_c6_a2_d3 > "$RUN/logs/bound_sc.log" 2>&1 &
echo $! > "$RUN/logs/bound_sc.pid"
wait
date '+%F %T' > "$RUN/logs/phase5_end.txt"
tail -n 4 "$RUN/logs/q_d1_orig.log" "$RUN/logs/bound_sc.log"
```

### 6. 3차 병렬(워커 4): Q dev D1 mzK, 새 지도 두 경로에 K9 그대로(참고)

- Q 원본과 mzK는 같은 이름(`K9A7`)의 trace 파일을 쓴다. 그래서 이 단계는 5단계가 끝난 뒤에만 실행한다.
- 새 지도 실행은 이름(`K9out`, `K9sc`)이 달라서 trace 파일이 겹치지 않는다.

```bash
bash "$RUN/src/final_k9map/tools/host_guard.sh"
cd "$SRC"
date '+%F %T' > "$RUN/logs/phase6_start.txt"
MZK_MAP=Qualifying_20261201 "$PY" hj_dev99da.py run "$RUN/out/q_d1_mzk.jsonl" 2 K9 D1 "K9A7=$K9TS" > "$RUN/logs/q_d1_mzk.log" 2>&1 &
echo $! > "$RUN/logs/q_d1_mzk.pid"
MZK_MAP=FinalIsland_20261215_out "$PY" hj_dev99da.py run "$RUN/out/out_d1_k9.jsonl" 1 K9 D1 "K9out=$K9TS" > "$RUN/logs/out_d1_k9.log" 2>&1 &
echo $! > "$RUN/logs/out_d1_k9.pid"
MZK_MAP=FinalIsland_20261215_sc "$PY" hj_dev99da.py run "$RUN/out/sc_d1_k9.jsonl" 1 K9 D1 "K9sc=$K9TS" > "$RUN/logs/sc_d1_k9.log" 2>&1 &
echo $! > "$RUN/logs/sc_d1_k9.pid"
wait
date '+%F %T' > "$RUN/logs/phase6_end.txt"
```

### 7. 비교·표·정리

```bash
cd "$SRC"
"$PY" "$RUN/src/final_k9map/tools/same_results.py" "$RUN/out/qbound_orig" "$RUN/out/qbound_mzk" 2>&1 | tee "$RUN/logs/same_qbound.txt"
"$PY" "$RUN/src/final_k9map/tools/same_results.py" "$RUN/out/q_d1_orig.jsonl" "$RUN/out/q_d1_mzk.jsonl" 2>&1 | tee "$RUN/logs/same_q_d1.txt"
for f in q_d1_orig q_d1_mzk out_d1_k9 sc_d1_k9; do "$PY" hj_dev99da.py table "$RUN/out/$f.jsonl" --md "$RUN/out/$f.md"; done
"$PY" - "$RUN/out/bound_out/bound_raw.json" "$RUN/out/bound_sc/bound_raw.json" "$RUN/out/qbound_orig/bound_raw.json" <<'EOF' 2>&1 | tee "$RUN/logs/bounds_summary.txt"
import json, sys
for f in sys.argv[1:]:
    d = json.load(open(f))
    print(d['map'], 'track', d['track'], 'wall_s', d['wall_s'])
    for c in d['cases']:
        if 'error' in c:
            print('  ', c['name'], 'ERROR', c['error'].strip().splitlines()[-1]); continue
        b1 = c['B1']
        print('  ', c['name'], 'B0', c['B0'].get('lap_s'), 'B1', b1.get('lap_s'), 'path_m', b1.get('path_m'),
              'body_clr_min', b1.get('body_clearance_min_m'), 'refpoint_edge_min', b1.get('refpoint_edge_min_m'), 'wall_s', c.get('wall_s'))
EOF
"$PY" - "$RUN/out/out_d1_k9.jsonl" "$RUN/out/sc_d1_k9.jsonl" <<'EOF' 2>&1 | tee "$RUN/logs/newmap_k9_ends.txt"
import json, os, sys
import numpy as np
for f in sys.argv[1:]:
    for l in open(f):
        r = json.loads(l)
        p = None
        if r.get('trace'):
            p = [round(float(v), 2) for v in np.load(os.path.join(os.environ['REPO'], r['trace']))['pose'][-1]]
        print(os.path.basename(f), r.get('seed'), r.get('outcome'), 'laps', r.get('laps_done'), 'lap_times', r.get('lap_times_s'), 'end_s', r.get('end_s'), 'last_pose', p, 'clr', r.get('clr'))
EOF
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN"
```

노트북 검토용 작은 결과 사본을 만든다. 합계는 수 MB 이하다.

```bash
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W001_files
mkdir -p "$D"
for r in out sc; do mkdir -p "$D/bound_$r"; cp "$RUN/out/bound_$r/bound_raw.json" "$RUN/out/bound_$r/corridor_main.npz" "$RUN/out/bound_$r/path_g_c8_a4_d4.npz" "$RUN/out/bound_$r/path_g_c8_a3_d4.npz" "$D/bound_$r/"; done
cp "$RUN/out/qbound_orig/bound_raw.json" "$D/qbound_orig_bound_raw.json"
cp "$RUN/out"/*.jsonl "$RUN/out"/*.md "$RUN/logs"/*.txt "$RUN/job_manifest.json" "$D/"
du -sh "$D"
```

## 통과 기준

- **0–2단계:**
  - `COMMIT_OK`, 호스트 `[OK]`, 패키지 SHA256 `OK`
  - `stage_job` `[OK]`, overlay 14개
  - import 성공
  - `redirect.txt`가 기대 출력과 같다.
- **3단계:** `max_abs_diff` = 0이어야 한다.
  - 0이 아니면 값을 보고한다.
  - 1e-5를 넘으면 다음 학습 지시서를 보류한다.
- **Q 전환 동일성(가장 중요):**
  - `same_qbound.txt`와 `same_q_d1.txt`가 모두 `IDENTICAL`이다.
  - Q 원본의 8/3/4 B1 랩 하한이 98g 기록 12.596초 근처(±0.05초)다. 벗어나면 값을 보고한다. 연구실 환경 차이의 신호다.
  - Q 원본 D1: 3/3 완주, D1 랩 12.20±0.05초, 여유 4cm 이상. 비교할 원 기록은 `results/hj/261206/99d_build/dev_table_K9.md`의 A7_0039m(3/3, 12.2초, 5.47cm, 감사 ok)이다.
- **새 지도 랩 하한:** 두 경로 × 3개 조합이 모두 `ERROR` 없이 끝나야 한다. 각각 B1 랩, 경로 길이, 차체 최소 여유가 나와야 한다.
  - 경로 선택은 노트북이 `PLAN.md`의 규칙으로 한다. 연구실은 판단하지 않고 숫자만 보고한다.
- **새 지도의 K9(6단계 `out_d1_k9`, `sc_d1_k9`):** 참고용이다. 통과·실패 판정에 쓰지 않는다.
  - sc 경로에서 K9가 외곽 오른쪽 구간으로 가면, 경로 이탈로 충돌 처리되는 것이 정상 동작이다. 멈춘 위치(`last_pose`)를 보고한다.
  - out 경로에서 K9가 지름길로 들어가도 경로 이탈 충돌이 정상이다.
- **실행 후:** `MANIFEST_OK`가 나와야 한다.

## 중단 기준

- 커밋·SHA256·MANIFEST·`redirect.txt` 중 하나라도 다르면 즉시 멈춘다.
- 시작 전 다른 작업이 CPU 2코어 이상을 계속 쓰고 있으면 시작하지 않는다.
- 120분을 넘으면 다음 순서를 따른다.
  1. 실행 중인 자기 프로세스만 PID 파일로 멈춘다(`kill $(cat "$RUN/logs/<이름>.pid")`).
  2. 그때까지의 로그와 결과를 보고한다.
  3. 멈춘 단계는 다시 하지 않는다. 남은 작업은 노트북이 새 작업 ID로 낸다.
- `same_*` 결과가 `IDENTICAL`이 아니어도 나머지 단계는 끝까지 실행하고, 차이 목록 전체를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- 0단계 자원 출력 전문: uptime, nproc, free, df, nvidia-smi, ps
- 로그 전문: `env.txt`, `redirect.txt`, `reexport.txt`, `same_qbound.txt`, `same_q_d1.txt`, `bounds_summary.txt`, `newmap_k9_ends.txt`
- D1 표 네 개(`*.md`)
- 단계별 시작·종료 시각(`phase*_start/end.txt`)과 최대 메모리. 메모리는 단계 중간에 `free -h`로 한 번 잰다.
- 10랩 에피소드 하나의 벽시계 시간(`wall` 값 범위). 다음 지시서의 시간 계획에 쓴다.
- `W001_files/` 폴더를 커밋한다. 원본 npz와 trace는 실행 폴더에 그대로 둔다.
- W000 기록이 아직 저장소에 없으면 `final_k9map/lab/reports/W000.md`로 내용을 고치지 않고 함께 커밋한다.

## 하지 않는 것

- 학습(DAgger·SAC), 패키지 설치, 실행 폴더의 `src/` 수정
- 연구 브랜치 저장소(`Autonomous-Driving-final-training`) 변경, 다른 프로세스 종료
- 경로 선택이나 다음 단계 실행. 결과를 push한 뒤 노트북의 검토를 기다린다.
