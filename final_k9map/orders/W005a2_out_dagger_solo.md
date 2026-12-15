# W005a2 — 외곽 경로 단독 DAgger(X9 시작, W004b 교사) + dev 선택

| 항목 | 값 |
|---|---|
| 작업 ID | W005a2 (W005a 재시도. W005a는 W004 교사 결함으로 W004b가 조기 중단) |
| 상태 | **승인** — 사용자 계획 개정(외곽만, 앞차 DAgger, 2026-12-15 밤 KST)에 포함 |
| 작성 | 노트북 Claude, 2026-12-15 23:55 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W004b 교사(코너 조향 여유)를 X9에서 시작한 LiDAR 학생에게 DAgger로 가르친다. 앞차는 없다. |
| | 결과 학생은 단독 대체 모델이고, W005b(앞차 DAgger)의 시작점이다. |
| | W005a와 교사 파일·진동 기준만 다르고 CFG·선택 규칙은 같다. 방식은 K9의 기반 학생 dK3B(98a)와 같다. 회차당 60에피소드 × 3랩, 절반은 무작위 시작, 5000 업데이트, TM 비중 0.5, 넓은 LON 0.5, 속도 라벨 [1, 8]. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `c91e04379e5d6a91f7931b1ce4316c79d2963751` |
| 입력 | 묶음 A(W001과 같은 파일) |
| | W004b 결과: `~/projects/final_k9map_runs/W004b/out/teach/T_out.json`, `out/dev/osc_limit.json` |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 미정 |
| 시드 | 수집 에피소드 301200000 + 1000 × 회차 + i(학습 대역 3012로 시작), 회차별 빠른 점검 301801–301802, dev 301901–301926. 판정 3099xx 안 씀 |
| 시간 상한 | 100분(벽시계). 학습 회차는 시작 후 75분이 지나면 다음 회차에 들어가지 않는다. |
| 자원 상한 | 수집 워커 3 + GPU 학습 1(같은 프로세스, 번갈아 실행), GPU ≤ 2.4GB, 새 폴더 합계 ≤ 15GB, Windows 여유 ≥ 20GB |
| 결과 경로 | `~/projects/final_k9map_runs/W005a2/out/` |
| | 보고 `final_k9map/lab/reports/W005a2.md`, 작은 결과 사본 `final_k9map/lab/reports/W005a2_files/` |

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only
git merge-base --is-ancestor c91e04379e5d6a91f7931b1ce4316c79d2963751 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
export W4=~/projects/final_k9map_runs/W004b
export W5=~/projects/final_k9map_runs/W005a
cat "$W4/logs/patch_check.txt"
cat "$W4/out/teach/T_out.json"
grep -h CHOICE "$W4/logs/teach_pick.txt"
cat "$W4/out/dev/osc_limit.json"
kill -0 "$(cat "$W5/logs/dagger.pid")" && echo W005A_STILL_RUNNING
grep -i cuda ~/projects/final_k9map_runs/W001/logs/env.txt
uptime
nproc
free -h
df -h ~ /mnt/c
nvidia-smi
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 아니면 시작하지 않고 보고한다.

- `COMMIT_OK`, 호스트 `[OK]`
- W004b 통과 기준(W004b 지시서 "통과 기준")을 만족했다.
- `T_out.json`과 `osc_limit.json`이 있다.
- `W005A_STILL_RUNNING`이 나오지 않는다. 나오면 W005a 프로세스가 끝날 때까지 기다린다(최대 15분). STOP 파일은 W004b가 이미 만들었다. 15분이 지나도 돌고 있으면 시작하지 않고 보고한다.
- W001 `env.txt`에서 `torch.cuda.is_available()`가 True다.
- GPU 여유 메모리가 3GB 이상이다.
- 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.
- 여유 메모리가 8GB 이상이다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W005a2 c91e04379e5d6a91f7931b1ce4316c79d2963751 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 19여야 한다.

### 2. 환경

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W005a2
export W4=~/projects/final_k9map_runs/W004b
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
mkdir -p "$MZK_W" "$RUN/out/dev"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A; print(E86.MAP, A.W, A.S98.COMBOS['K9'], A.S98._MZK_PATCHED['map'])" 2>&1 | tee "$RUN/logs/env_check.txt"
```

기대 출력: `FinalIsland_20261215_out <RUN>/out/dagger (8.0, 4.0, 4.0) FinalIsland_20261215_out`

### 3. DAgger 시작(백그라운드)

```bash
cd "$SRC"
GPUFRAC=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
CFG="{\"combo\":\"K9\",\"upd\":5000,\"lr\":0.0001,\"bs\":256,\"teacher_file\":\"$W4/out/teach/T_out.json\",\"tm_share\":0.5,\"limits\":[8.0],\"laps\":3,\"n_ep\":60,\"recent_w\":2.0,\"p_rand\":0.5,\"beta\":{\"1\":0.5,\"2\":0.3,\"default\":0.0},\"init\":\"X9\",\"init_path\":null,\"rounds_used\":null,\"p_sd\":0.3,\"sub\":\"dOut\",\"lon_wide_p\":0.5,\"seed_base\":301200000,\"workers\":3,\"gpu_frac\":$GPUFRAC,\"w_tc\":0.0,\"devq_seeds\":\"301801,301802\",\"min_free_gb\":20}"
echo "$CFG" | tee "$RUN/out/cfg_dOut.json"
date '+%F %T' > "$RUN/logs/dagger_start.txt"
nohup "$PY" mzK_dagger.py rounds 1 10 "$CFG" > "$RUN/logs/dagger.log" 2>&1 &
echo $! > "$RUN/logs/dagger.pid"
```

- 회차당 걸리는 시간은 노트북 추정으로 5–9분이다. 98a 기록은 워커 4에서 5–6분이었다.
- 진행은 10분마다 확인한다.

```bash
tail -4 "$MZK_W/progress.log"
free -h | head -2
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
```

- `progress.log`의 `[rN] devq(...)` 줄에 회차별 빠른 점검 결과가 나온다(PF·TM·PC × 2시드 × 3랩).
- 시작 후 75분이 지났는데 회차가 남았다면 STOP 파일을 만든다. 진행 중인 회차는 끝까지 돌고, 다음 회차에 들어가지 않는다.

```bash
touch "$MZK_W/dOut/STOP"
```

- DAgger 프로세스가 끝날 때까지 기다린다(`kill -0 $(cat "$RUN/logs/dagger.pid")`가 실패하면 끝난 것이다).
- 예외로 끝났으면 `dagger.log` 끝 40줄을 보고한다. 이미 저장된 회차로 4단계를 계속한다.

### 4. dev 선택(워커 4)

**선택 규칙**(결과 전 고정, `mzK_select.py`):

- **후보:** 3회차 이후, 빠른 점검을 모두 완주한 회차 중 마지막 4개
- **D1 자격**(PF 10랩 × 301901–03):
  - 3/3 완주
  - 여유 4cm 이상(하네스와 감사 스윕 중 작은 값)
  - 감사 실패 0
  - 직선 진동 hp_rms와 부호 반전율이 모두 W004b X9 값(좁힌 직선 구간)의 1.5배 이하
- **순위:** D1 랩이 빠른 순. 0.02초 안이면 나중 회차가 앞선다.
- **최종:** 순위대로 D2(8 plant × 301911 × 10랩) 7/8 이상, TM6(301921–26 × 3랩) 5/6 이상인 첫 후보
  - D2·TM6는 D1 상위 2개만 잰다.

```bash
cd "$SRC"
"$PY" mzK_select.py cands "$MZK_W/dOut/rounds.json" 4 | tee "$RUN/out/dev/cands.txt"
date '+%F %T' > "$RUN/logs/dev_start.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d1.jsonl" 4 K9 D1 $(cat "$RUN/out/dev/cands.txt") > "$RUN/logs/dev_d1.log" 2>&1
"$PY" mzK_select.py choose "$RUN/out/dev/rank_d1.json" "$W4/out/dev/osc_limit.json" "$RUN/out/dev/d1.jsonl" 2>&1 | tee "$RUN/logs/rank_d1.txt"
```

- `cands.txt`가 비어 있으면(빠른 점검을 모두 완주한 회차가 없으면) 다음과 같이 한다.
  - 마지막 2개 회차를 후보로 D1만 재고 보고한다.
  - 최종 선택은 없음(`choice: null`)으로 둔다.
- `rank_d1.txt`의 `D1_RANKING` 상위 2개 라벨로 D2·TM6를 잰다. 라벨이 하나면 하나만 잰다. 없으면 이 단계를 건너뛴다.

```bash
cd "$SRC"
TOP=$("$PY" -c "import json; r=json.load(open('$RUN/out/dev/rank_d1.json')); c=dict(l.strip().split('=',1) for l in open('$RUN/out/dev/cands.txt') if '=' in l); print(' '.join(l+'='+c[l] for l in r['d1_ranking'][:2]))")
echo "$TOP" | tee "$RUN/out/dev/top2.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/d2tm6.jsonl" 4 K9 D2,TM6 $TOP > "$RUN/logs/dev_d2tm6.log" 2>&1
"$PY" mzK_select.py choose "$RUN/out/dev/choice.json" "$W4/out/dev/osc_limit.json" "$RUN/out/dev/d1.jsonl" "$RUN/out/dev/d2tm6.jsonl" 2>&1 | tee "$RUN/logs/choice.txt"
"$PY" hj_dev99da.py table "$RUN/out/dev/d1.jsonl" "$RUN/out/dev/d2tm6.jsonl" --md "$RUN/out/dev/dev_table.md"
date '+%F %T' > "$RUN/logs/dev_end.txt"
```

### 5. 고른 학생 기록과 결과 사본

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
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W005a2_files
mkdir -p "$D"
cp "$MZK_W/progress.log" "$MZK_W/dOut/rounds.json" "$RUN/out/cfg_dOut.json" "$RUN/out/dev/"* "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
du -sh "$D"
```

- 학생 TS·pt와 수집 데이터는 실행 폴더에 그대로 둔다. W005b가 절대 경로로 읽는다.
- `W005a2_files`에는 TS를 넣지 않는다(크기 3MB대, 커밋하지 않음).

## 통과 기준

- 0–2단계 조건과 `env_check.txt`가 기대와 같다.
- 회차가 3개 이상 끝났다. 회차별 빠른 점검 결과를 보고한다.
- **W005a2 모델 자격:** `choice.json`의 `choice`가 null이 아니다.
  - null이어도 작업은 끝까지 보고한다.
  - W005b는 그래도 시작한다. 시작점은 W005b 지시서의 규칙을 따른다.
- `MANIFEST_OK`

## 중단 기준

- 0단계 조건이 하나라도 다르면 시작하지 않는다.
- GPU 메모리 부족, 디스크 여유 20GB 미만(DAgger가 스스로 멈춤), 메모리 부족(OOM)이 나면 다음과 같이 한다.
  - 자기 프로세스만 멈추고 보고한다.
  - 다시 시작하지 않는다.
- 100분을 넘으면 다음과 같이 한다.
  - 실행 중인 자기 프로세스를 PID 파일로 멈춘다.
  - 저장된 회차와 그때까지의 dev 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- 0단계 자원 출력 전문
- `progress.log` 전문: 회차별 수집 결과, 손실, 빠른 점검
- 회차별 벽시계 시간
- 최대 GPU 메모리와 RAM
- `rank_d1.txt`, `choice.txt`, `dev_table.md`, `chosen.txt`(sha256)
- X9 기준선 대비 표. 기준선은 W004b `base_d1.md`의 같은 dev 시드 값이다. W005a가 남긴 회차별 빠른 점검도 나란히 적는다(W005a `progress.log`).
- 안 된 것과 미검증 항목
- `W005a2_files/`를 커밋한다.

## 하지 않는 것

- SAC, 앞차 에피소드, 교사·CFG·선택 규칙 변경
- 판정 시드 3099xx 사용, 실차 설정 변경, 패키지 설치
- 다른 프로세스 종료
