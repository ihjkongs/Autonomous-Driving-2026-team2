# W005c — 외곽 교사 최고 속도 6m/s + 단독 DAgger(X9 시작) + dev 선택

| 항목 | 값 |
|---|---|
| 작업 ID | W005c (W005a2 재시도. W005a2는 학생이 빠른 굽이에서 모두 충돌, `choice null`) |
| 상태 | **승인** — 사용자 /loop 지시("연구실이 중단 기준에 걸려 멈췄으면 원인을 고친 새 지시서를 push", 2026-12-16 00:22 KST) |
| 작성 | 노트북 Claude, 2026-12-16 01:01 KST(W005a2 보고 00:53 검토 뒤) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 학생이 흉내 낼 수 있는 여유가 있는 교사로 단독 학생 A2를 다시 만든다. 결과는 W005b2(앞차 DAgger)의 시작점이고 단독 대체 모델이다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `c91e04379e5d6a91f7931b1ce4316c79d2963751`(W004b·W005a2와 같다) |
| 입력 | 묶음 A, W004 교사선 `~/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz`, W004b `out/dev/osc_limit.json` |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 미정 |
| 시드 | 교사 관문 301001–301002, 수집 301500000 + 1000 × 회차 + i, 빠른 점검 301801–301802, dev 301901–301926. 판정 3099xx 안 씀 |
| 시간 상한 | 75분(벽시계). DAgger는 시작 후 40분이 지나면 다음 회차에 들어가지 않는다. |
| 자원 상한 | 시뮬 워커 ≤ 4, 수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 새 폴더 합계 ≤ 15GB, Windows 여유 ≥ 20GB |
| 결과 경로 | `~/projects/final_k9map_runs/W005c/out/`(폴더 구조는 W005a2와 같다: `out/teach`, `out/dagger/dOut`, `out/dev`, `logs`) |
| | 보고 `final_k9map/lab/reports/W005c.md`, 작은 결과 사본 `final_k9map/lab/reports/W005c_files/` |

## 배경(노트북, 2026-12-16 01:01 KST)

- **W005a2 결과:** DAgger 10회차를 했지만 빠른 점검을 다 통과한 회차가 없었다. D1(PF 10랩)은 S_r9·S_r10 모두 0/3이었다.
- **충돌 위치:** 6개 모두 (x −8.9 ~ −9.2, y 2.8 ~ 3.0), 중심선 23m 근처다.
  - 노트북에서 W004 교사선 `out_vm03_v07.npz`와 비교했다. 충돌 지점은 교사선(같은 곳 y 3.44–3.57)에서 **바깥(남쪽)으로 약 0.7m** 벗어나 있다.
  - 바로 앞(선 s 19–22)은 빠른 오른쪽 굽이다. 곡률 0.24–0.35 1/m를 교사가 7.4–8.0m/s로 지난다. 횡가속으로 15–21m/s²다.
  - 학생(최고 7.8–7.9m/s)은 여기서 덜 돌아 바깥 벽에 부딪힌다.
  - 예선 K9를 이 지도에 그대로 넣었을 때도 같은 곳(−9.5, 3.2)에서 충돌했다(W001). X9(최고 5.0m/s)는 같은 시뮬에서 16/16을 완주한다.
- **W004b 교사 수치:** PF 횡가속 p99 22–24m/s²(X9 11, 예선 K9 14.65), 직선 진동 0.097(X9 0.048). 교사 자신은 완주하지만, LiDAR만 보는 학생이 따라 할 여유가 없다고 판단한다.
- **이번 변경:** 교사 최고 속도 `vmax`만 8 → **6.0m/s**로 낮춘다.
  - 굽이 횡가속이 약 11–12m/s²(X9 수준)로 내려간다.
  - 코너 여유가 가장 큰 계획 plant(PF, Ku 0.12; W004b 관문 16/16, 여유 15.2cm)를 쓴다.
  - 교사선, `fdec0` 0.8, `facc` 1.5, `gamma` 1.0, `T_K9da` 나머지 값은 W004b와 같다.
  - `Teacher97`의 속도 계획은 `min(gamma × 조향 한계 속도, vmax)`다(`hj_teacher97b.py` 93·105행). 패키지 교사의 기본 `vmax`도 6.0이다.
- **DAgger CFG와 선택 규칙:** W005a2와 같다. 다른 점은 교사 파일, 수집 시드 대역, 빠른 점검 후보가 없을 때의 처리(4단계)뿐이다.

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
git log --oneline -3
git merge-base --is-ancestor c91e04379e5d6a91f7931b1ce4316c79d2963751 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
ls -l ~/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz ~/projects/final_k9map_runs/W004b/out/dev/osc_limit.json
sha256sum ~/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz
for d in W005a2 W005b; do [ -f ~/projects/final_k9map_runs/$d/logs/dagger.pid ] && kill -0 "$(cat ~/projects/final_k9map_runs/$d/logs/dagger.pid)" 2>/dev/null && echo "${d}_STILL_RUNNING"; done
uptime
nproc
free -h
df -h ~ /mnt/c
nvidia-smi
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 아니면 시작하지 않고 보고한다.

- `COMMIT_OK`, 호스트 `[OK]`
- `out_vm03_v07.npz`의 sha256이 `cba39c1ab29bd499a5262ffd89a46b9f7cd1d95fda75c906e63dd08907ad824d`다(W004b 보고 값).
- `osc_limit.json`이 있다.
- `W005a2_STILL_RUNNING`, `W005b_STILL_RUNNING`이 나오지 않는다.
  - W005b가 2단계(`[STOP] no W005a2 student`)에서 멈췄으면 그 보고를 먼저 커밋한다.
  - W005b가 DAgger를 돌리고 있으면 시작하지 않고 보고한다. 노트북이 판단한다.
- GPU 여유 3GB 이상, 여유 메모리 8GB 이상, 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W005c c91e04379e5d6a91f7931b1ce4316c79d2963751 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 19여야 한다.

### 2. 환경

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W005c
export W4=~/projects/final_k9map_runs/W004
export W4B=~/projects/final_k9map_runs/W004b
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
mkdir -p "$RUN/out/teach" "$RUN/out/dev" "$MZK_W"
cp "$W4B/out/dev/osc_limit.json" "$RUN/out/dev/osc_limit.json"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], A.S98._MZK_PATCHED['map'], Z.WIN[Z.MAP])" 2>&1 | tee "$RUN/logs/env_check.txt"
```

기대 출력: `FinalIsland_20261215_out <RUN>/out/dagger (8.0, 4.0, 4.0) FinalIsland_20261215_out ((43.3, 1000000000.0), (-1000000000.0, 5.2))`

- `osc_limit.json`은 W004b 것을 그대로 복사한다(X9 hp 0.0402 → 한계 0.0603). W005b2가 `$W4/out/dev/osc_limit.json` 경로로 읽는다.

### 3. 교사 관문(워커 3 + 2, 약 8분)

변형 1개(`Ku12v6`) × 8 plant × 시드 2 × 3랩, 그리고 PF 10랩 × 시드 2. X9는 PF 10랩에만 같이 돈다(진동 기준).

```bash
cd "$SRC"
G="{\"path\":{\"vm03\":\"$W4/out/tline/out_vm03_v07.npz\"},\"fdec0\":[0.8],\"facc\":[1.5],\"var\":{\"Ku12v6\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.12\",\"vmax\":6.0}}}"
echo "$G" > "$RUN/out/teach/grid.json"
date '+%F %T' > "$RUN/logs/teach_start.txt"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_gate.json" K9 all "$REPO/../models/T_K9da.json" "$G"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_pf10.json" K9 PF "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" -c "import json; J=json.load(open('$RUN/out/teach/jobs_pf10.json')); print([(j['label'], j['pol'].get('tp', {}).get('vmax'), j['pol'].get('tp', {}).get('plan_plant')) for j in J])" | tee "$RUN/logs/teach_jobs_check.txt"
"$PY" hj_tsim99da.py "$RUN/out/teach/gate.json" 3 3 301001,301002 "$RUN/out/teach/jobs_gate.json" > "$RUN/logs/teach_gate.log" 2>&1 &
echo $! > "$RUN/logs/teach_gate.pid"
"$PY" hj_tsim99da.py "$RUN/out/teach/pf10.json" 1 10 301001,301002 "$RUN/out/teach/jobs_pf10.json" > "$RUN/logs/teach_pf10.log" 2>&1 &
echo $! > "$RUN/logs/teach_pf10.pid"
wait
"$PY" mzK_tsweep.py pick "$RUN/out/teach/pick.json" "$RUN/out/teach/gate.json" "$RUN/out/teach/pf10.json" "$RUN/out/teach/pf10.json" 2>&1 | tee "$RUN/logs/teach_pick.txt"
"$PY" mzK_tsweep.py teacher "$RUN/out/teach/T_out.json" "$RUN/out/teach/jobs_pf10.json" "$RUN/out/teach/pick.json" 2>&1 | tee -a "$RUN/logs/teach_pick.txt"
"$PY" -c "import json; r={x['label']: x for x in json.load(open('$RUN/out/teach/pf10.json'))['results']}; [print(l, r[l]['outcome'], r[l].get('lap_times_s', [None])[-1], r[l].get('v_max'), r[l].get('alat_p99'), r[l].get('osc_rms'), r[l].get('min_clearance_m'), r[l].get('min_clearance_at')) for l in sorted(r)]" | tee "$RUN/logs/teach_pf10_rows.txt"
date '+%F %T' > "$RUN/logs/teach_end.txt"
```

- `jobs` 출력은 `8 jobs combo K9 plants ['PF', 'Ku.08', 's1.08', 's1.04', 'PC', 'PCtau.06', 'k1.35', 'TM']`와 `2 jobs combo K9 plants ['PF']`다.
- `teach_jobs_check.txt` 기대 출력(노트북에서 같은 명령으로 작업 목록만 만들어 확인, 시뮬 없음):

```text
[('PF|vm03_fdec00.8_facc1.5_varKu12v6', 6.0, {'k': 1.3, 'b': -0.025, 'Ku': 0.12}), ('PF|X9', None, None)]
```

  - 노트북 확인: 이 교사 tp는 W004b `T_out.json`과 `plan_plant.Ku`(0.11 → 0.12), `vmax`(8.0 → 6.0)만 다르다.
  - 다르면 멈추고 보고한다.
- **교사 통과 조건**(결과 전 고정):
  - 관문 14/16 이상, PF 10랩 2/2, 최소 여유 3cm 이상
  - 진동(`osc_rms`)은 기록만 하고 조건에 넣지 않는다. 판단은 학생 dev 기준이 한다.
- 통과하지 못하면 4단계로 가지 않고 보고한다.

### 4. DAgger(백그라운드, 10회차)

CFG는 W005a2와 같다. 다른 것은 `teacher_file`과 `seed_base`(301500000)뿐이다.

```bash
cd "$SRC"
GPUFRAC=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
CFG="{\"combo\":\"K9\",\"upd\":5000,\"lr\":0.0001,\"bs\":256,\"teacher_file\":\"$RUN/out/teach/T_out.json\",\"tm_share\":0.5,\"limits\":[8.0],\"laps\":3,\"n_ep\":60,\"recent_w\":2.0,\"p_rand\":0.5,\"beta\":{\"1\":0.5,\"2\":0.3,\"default\":0.0},\"init\":\"X9\",\"init_path\":null,\"rounds_used\":null,\"p_sd\":0.3,\"sub\":\"dOut\",\"lon_wide_p\":0.5,\"seed_base\":301500000,\"workers\":3,\"gpu_frac\":$GPUFRAC,\"w_tc\":0.0,\"devq_seeds\":\"301801,301802\",\"min_free_gb\":20}"
echo "$CFG" | tee "$RUN/out/cfg_dOut.json"
date '+%F %T' > "$RUN/logs/dagger_start.txt"
nohup "$PY" mzK_dagger.py rounds 1 10 "$CFG" > "$RUN/logs/dagger.log" 2>&1 &
echo $! > "$RUN/logs/dagger.pid"
```

- W005a2에서 회차당 약 2–3분이었다. 10분마다 `tail -4 "$MZK_W/progress.log"`로 확인한다.
- DAgger 시작 후 40분이 지났는데 회차가 남았다면 `touch "$MZK_W/dOut/STOP"`을 실행한다. 진행 중인 회차는 끝까지 돈다.
- 끝날 때까지 기다린다(`kill -0 $(cat "$RUN/logs/dagger.pid")`가 실패하면 끝난 것이다). 예외로 끝났으면 `dagger.log` 끝 40줄을 보고하고, 저장된 회차로 5단계를 계속한다.

### 5. dev 선택(워커 4)

**선택 규칙**(결과 전 고정, W005a2와 같고 후보 대체만 추가):

- **후보:** 3회차 이후, 빠른 점검을 모두 완주한 회차 중 마지막 4개(`mzK_select.py cands`)
  - **후보가 없으면(새 규칙):** 3회차 이후 마지막 4개 회차를 후보로 하고 아래 규칙을 그대로 적용한다. W005a2처럼 선택 없음으로 끝내지 않는다.
- **D1 자격**(PF 10랩 × 301901–03):
  - 3/3 완주
  - 여유 4cm 이상(하네스와 감사 스윕 중 작은 값)
  - 감사 실패 0
  - 직선 진동 hp_rms와 부호 반전율이 W004b X9 값의 1.5배 이하
- **순위:** D1 랩이 빠른 순. 0.02초 안이면 나중 회차가 앞선다.
- **최종:** 순위대로 D2(8 plant × 301911 × 10랩) 7/8 이상, TM6(301921–26 × 3랩) 5/6 이상인 첫 후보. D2·TM6는 D1 상위 2개만 잰다.

```bash
cd "$SRC"
"$PY" mzK_select.py cands "$MZK_W/dOut/rounds.json" 4 | tee "$RUN/out/dev/cands.txt"
if [ ! -s "$RUN/out/dev/cands.txt" ]; then
  "$PY" -c "import json; from pathlib import Path; d=Path('$MZK_W/dOut'); R=[t['round'] for t in json.load(open(d/'rounds.json')) if t['round']>=3 and (d/'ts'/('S_r%d.ts'%t['round'])).is_file()][-4:]; print('\n'.join('S_r%d=%s'%(r, d/'ts'/('S_r%d.ts'%r)) for r in R))" | tee "$RUN/out/dev/cands.txt"
  echo CANDS_FALLBACK_LAST4 | tee "$RUN/logs/cands_fallback.txt"
fi
date '+%F %T' > "$RUN/logs/dev_start.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d1.jsonl" 4 K9 D1 $(cat "$RUN/out/dev/cands.txt") > "$RUN/logs/dev_d1.log" 2>&1
"$PY" mzK_select.py choose "$RUN/out/dev/rank_d1.json" "$RUN/out/dev/osc_limit.json" "$RUN/out/dev/d1.jsonl" 2>&1 | tee "$RUN/logs/rank_d1.txt"
TOP=$("$PY" -c "import json; r=json.load(open('$RUN/out/dev/rank_d1.json')); c=dict(l.strip().split('=',1) for l in open('$RUN/out/dev/cands.txt') if '=' in l); print(' '.join(l+'='+c[l] for l in r['d1_ranking'][:2]))")
echo "$TOP" | tee "$RUN/out/dev/top2.txt"
```

- `TOP`이 비어 있으면 D2·TM6를 건너뛰고, `rank_d1.json`을 `choice.json`으로 복사한다(`choice` 키 없음 = 선택 없음).

```bash
cp "$RUN/out/dev/rank_d1.json" "$RUN/out/dev/choice.json"
```

- 비어 있지 않으면 D2·TM6를 잰다.

```bash
cd "$SRC"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d2tm6.jsonl" 4 K9 D2,TM6 $TOP > "$RUN/logs/dev_d2tm6.log" 2>&1
"$PY" mzK_select.py choose "$RUN/out/dev/choice.json" "$RUN/out/dev/osc_limit.json" "$RUN/out/dev/d1.jsonl" "$RUN/out/dev/d2tm6.jsonl" 2>&1 | tee "$RUN/logs/choice.txt"
```

- 두 경우 모두 표를 만든다.

```bash
cd "$SRC"
"$PY" hj_dev99da.py table "$RUN/out/dev/d1.jsonl" $( [ -f "$RUN/out/dev/d2tm6.jsonl" ] && echo "$RUN/out/dev/d2tm6.jsonl" ) --md "$RUN/out/dev/dev_table.md"
"$PY" -c "import json; [print(json.dumps({k: r.get(k) for k in ('label', 'seed', 'outcome', 'laps_done', 'end_s', 'min_clearance_m', 'min_clearance_at', 'v_max')})) for r in map(json.loads, open('$RUN/out/dev/d1.jsonl')) if r.get('outcome') != 'complete']" | tee "$RUN/logs/d1_fails.txt"
date '+%F %T' > "$RUN/logs/dev_end.txt"
```

### 6. 고른 학생 기록과 결과 사본

```bash
cd "$SRC"
"$PY" - "$RUN/out/dev/choice.json" "$MZK_W/dOut" <<'EOF' 2>&1 | tee "$RUN/logs/chosen.txt"
import hashlib, json, sys
from pathlib import Path
c = json.load(open(sys.argv[1])).get('choice'); d = Path(sys.argv[2])
if not c:
    print('CHOICE none'); sys.exit(0)
r = c['label'].split('_r')[-1]
for p in (d / 'ts' / f'S_r{r}.ts', d / 'students' / f'S_r{r}.pt'):
    print(p, hashlib.sha256(p.read_bytes()).hexdigest())
EOF
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W/dOut/data"
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W005c_files
mkdir -p "$D"
cp "$MZK_W/progress.log" "$MZK_W/dOut/rounds.json" "$RUN/out/cfg_dOut.json" "$RUN/out/teach/"*.json "$RUN/out/dev/"* "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
du -sh "$D"
```

- 학생 TS·pt와 수집 데이터는 실행 폴더에 그대로 둔다. W005b2가 절대 경로로 읽는다.
- `W005c_files`가 20MB를 넘으면 `gate.json`·`pf10.json`·`jobs_*.json`을 빼고 크기를 보고한다.

## 통과 기준

- 0–2단계 조건과 `env_check.txt`가 기대와 같다.
- 교사가 3단계 통과 조건을 만족했다.
- 회차가 3개 이상 끝났다.
- **W005c 모델 자격:** `choice.json`의 `choice`가 null이 아니다.
  - null이어도 끝까지 보고한다. W005b2는 시작한다(시작 학생 규칙은 W005b2 2단계).
- `MANIFEST_OK`

**통과하든 아니든** 보고를 커밋한 뒤 `orders/W005b2_out_dagger_opp.md` → `orders/W007_out_judge.md` → `orders/W008_out_judge2.md` 순서로 이어 간다. 각 지시서의 0단계 조건을 따른다.

## 중단 기준

- 0단계 조건이 하나라도 다르면 시작하지 않는다.
- 교사가 3단계 통과 조건을 만족하지 못하면 4단계로 가지 않고 보고한다. 노트북이 다음 교사안을 낸다.
- GPU 메모리 부족, 디스크 여유 20GB 미만, 메모리 부족(OOM)이 나면 자기 프로세스만 멈추고 보고한다. 다시 시작하지 않는다.
- 75분을 넘으면 실행 중인 자기 프로세스를 PID 파일로 멈추고, 저장된 회차와 그때까지의 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- 0단계 자원 출력 전문(`git log --oneline -3` 포함)
- `teach_jobs_check.txt`, `teach_pick.txt`, `teach_pf10_rows.txt` 전문
- 교사 표: 관문 완주, 최소 여유와 위치, PF 10랩 랩·최고 속도·횡가속 p99·osc. W004b 교사(vm03 Ku11: 9.40초, 6.39cm, osc 0.097, 횡가속 22.6)와 나란히 적는다.
- `progress.log` 전문, 회차별 벽시계, 최대 GPU 메모리와 RAM
- `cands.txt`(대체 여부), `rank_d1.txt`, `choice.txt`, `dev_table.md`, `d1_fails.txt`, `chosen.txt`(sha256)
- X9 기준선(W004b `base_d1.md`)과 W005a2 S_r9·S_r10 대비 표: D1, 랩, 여유, hp_rms, 반전율, 최고 속도
- 안 된 것과 미검증 항목
- `W005c_files/`를 커밋한다.

## 하지 않는 것

- SAC, 앞차 에피소드, 교사 변형 추가, CFG·선택 규칙 변경
- 판정 시드 3099xx 사용, 실차 설정 변경, 패키지 설치
- W004·W004b·W005a2·W005b 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
