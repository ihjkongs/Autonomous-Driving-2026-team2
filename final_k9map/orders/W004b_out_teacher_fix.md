# W004b — 외곽 교사 수정(조향 여유), 직선 진동 구간 축소, W005a 조기 중단

| 항목 | 값 |
|---|---|
| 작업 ID | W004b |
| 상태 | **승인** — 사용자 계획(외곽만, 앞차 DAgger)의 교사 단계 재시도. 2026-12-15 밤 KST |
| 작성 | 노트북 Claude, 2026-12-15 23:50 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 학습은 하지 않는다. 다음 세 가지를 한다. |
| | (1) 실행 중인 W005a를 STOP 파일로 멈춘다. W004 교사가 결함이 있기 때문이다(아래 배경). |
| | (2) 코너에서 조향 여유를 남기는 교사 변형 12개를 W004와 같은 규칙으로 점검·관문·선택한다. 결과는 `T_out.json`이다. |
| | (3) 좁힌 직선 구간으로 X9 진동 기준(`osc_limit.json`)을 다시 잰다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `c91e04379e5d6a91f7931b1ce4316c79d2963751` |
| 입력 | 묶음 A(W001과 같은 파일) |
| | W004 교사선 `~/projects/final_k9map_runs/W004/out/tline/out_vm02_v07.npz`, `out_vm03_v07.npz`(읽기만) |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 해당 없음 |
| 시드 | 교사 점검·관문 301001–301002, dev D1 301901–301903. 판정 3099xx는 쓰지 않는다. |
| 시간 상한 | 45분(벽시계) |
| 자원 상한 | 동시 워커 ≤ 5(W005a가 끝나기 전에는 W005a 워커 3과 함께 돈다). 학습 0, GPU 사용 없음, 새 폴더 ≤ 3GB |
| 결과 경로 | `~/projects/final_k9map_runs/W004b/out/` |
| | 보고 `final_k9map/lab/reports/W004b.md`, 작은 결과 사본 `final_k9map/lab/reports/W004b_files/` |

## 배경(노트북 분석, 2026-12-15 23:40 KST, 주행 시뮬 없음)

- **충돌 위치:** W004 교사는 아래 직선 끝의 왼쪽 코너를 빠져나와 오른쪽 벽을 따라가는 구간에서 부딪혔다.
  - 위치는 중심선 s 8.5–9.8m, (x 1.3–1.5, y 1.2–2.3)이다. 두 번째 통과, 즉 첫 플라잉 랩이다.
  - 교사선은 이 구간을 6.4–7.1m/s, 곡률 0.31–0.42로 지나고, 벽까지 여유는 0.24m다.
- **원인:** 교사 속도 계획이 `gamma` × (그 plant의 조향 한계 속도)다. `T_K9da`는 `gamma` 1.0이다.
  - PF에서 이 코너의 계획 곡률은 조향 한계의 100%다. 피드포워드만으로 조향이 끝까지 꺾인다(`sat` 0.2–0.27).
  - 바깥으로 밀려도 보정할 조향이 남지 않는다.
  - PCtau.06만 완주했다. 이 plant는 `steer_margin` 때문에 실효 `gamma`가 0.955이고, 사용률이 94%였다. 그래도 여유는 0cm였다.
  - TM은 조향 한계가 높아 8m/s로 코너를 계획한다. `sat`가 0인데도 같은 곳에서 부딪혔다.
- **수정:** 계획 곡률이 조향 한계의 약 80–87%가 되도록 낮춘다. 노트북에서 속도 계획만 계산했다.
  - `gamma`만 낮추면 직선 최고 속도도 같이 줄어든다(0.9 → 7.2m/s).
  - 그래서 계획용 plant의 언더스티어를 키우는 방식도 넣었다(`plan_plant` PF + Ku 0.11–0.13). 이 방식은 직선 8m/s를 유지하고, 속도가 높을수록 여유가 커진다.
- **변형 6개 × 교사선 2개** — PF 계획 랩(이상적 값), 직선 최고 속도, 빠른 코너(4.5m/s 이상)의 조향 사용률:

| 이름 | gamma | plan_plant | PF 계획 랩 | 직선 최고 | 빠른 코너 사용률(PF) |
|---|---:|---|---:|---:|---:|
| (W004) | 1.0 | 각 plant | 9.24 | 8.0 | 1.00 |
| g90ep | 0.9 | 각 plant | 9.92 | 7.2 | 0.86 |
| g85ep | 0.85 | 각 plant | 10.37 | 6.8 | 0.80 |
| g90PF | 0.9 | PF 고정 | 9.92 | 7.2 | 0.86 |
| Ku11 | 1.0 | PF, Ku 0.11 | 9.79 | 8.0 | 0.87 |
| Ku12 | 1.0 | PF, Ku 0.12 | 10.07 | 8.0 | 0.82 |
| Ku13 | 1.0 | PF, Ku 0.13 | 10.34 | 8.0 | 0.78 |

- "PF 고정"과 "Ku" 변형은 모든 plant에서 같은 속도 계획을 쓴다. 조향 역변환은 그 plant 값을 그대로 쓴다. LiDAR 학생은 plant를 모르므로 라벨이 plant마다 달라지지 않게 하려는 것이다.
- 나머지 값은 W004 선택값(fdec0 0.8, facc 1.5)과 `T_K9da`(Th 0.25, tpv 0.05, lag_adapt tpv, ffw_v 0.2, vmax 8)와 같다.
- **직선 진동 구간:** 외곽 직선 구간을 중심선 s ≥ 43.3 또는 ≤ 5.2(약 12.8m)로 좁혔다. 기존은 42.2 / 6.8이었다(`mzK_patch.WIN`).
  - 기존 구간 양 끝에 헤어핀 출구(곡률 0.48 → 0.16)와 코너 입구(0.18 → 0.33)가 들어 있었다. 그래서 X9 hp_rms가 0.066으로 컸다. Q의 K9는 0.011이다.
  - Q 구간(2–13)은 그대로다.
  - 교사 계획 속도로 그린 합성 궤적에서, 한 번 지날 때 샘플이 69–85개였다. 60개 이상이면 된다.

## 실행 명령

### 0. 선행 조건, 자원, W005a 중단

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only
git merge-base --is-ancestor c91e04379e5d6a91f7931b1ce4316c79d2963751 HEAD && echo COMMIT_OK
bash final_k9map/tools/host_guard.sh
export W4=~/projects/final_k9map_runs/W004
export W5=~/projects/final_k9map_runs/W005a
ls -l "$W4/out/tline/out_vm02_v07.npz" "$W4/out/tline/out_vm03_v07.npz"
tail -1 "$W4/logs/same_q_d1_patch.txt"
cat "$W5/logs/dagger.pid"
kill -0 "$(cat "$W5/logs/dagger.pid")" && echo W005A_RUNNING
tail -6 "$W5/out/dagger/progress.log"
uptime
nproc
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,cmd --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 하나라도 아니면 시작하지 않고 보고한다.

- `COMMIT_OK`, 호스트 `[OK]`
- 교사선 두 파일이 있다.
- W004 `IDENTICAL`

W005a가 아직 돌고 있으면(`W005A_RUNNING`) STOP 파일을 만든다. 진행 중인 회차는 끝까지 돌고, 다음 회차에 들어가지 않는다. **프로세스는 죽이지 않는다.**

```bash
touch "$W5/out/dagger/dOut/STOP"
date '+%F %T' | tee "$W5/logs/stop_by_W004b.txt"
```

- **W005a의 4–5단계(dev 선택, 결과 사본)는 하지 않는다.**
  - W005a 프로세스가 끝나면 `W005a.md`를 짧게 쓴다. 내용은 0–3단계 결과, 끝난 회차 수, `progress.log` 전문이다.
  - 그리고 "W004b 지시로 교사 결함 때문에 조기 중단, 4–5단계 생략"이라고 적는다.
  - `W005a_files/`에는 `progress.log`, `rounds.json`, `cfg_dOut.json`, `logs/*.txt`만 넣는다.
- W005a 실행 폴더는 지우지 않는다(참고용).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W004b c91e04379e5d6a91f7931b1ce4316c79d2963751 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 19여야 한다.

### 2. 환경과 패치 확인(시뮬 없음)

이후 모든 블록은 아래 변수 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W004b
export W4=~/projects/final_k9map_runs/W004
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
export MZK_W=$RUN/out/unused
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/teach" "$RUN/out/dev"
pwd
```

```bash
"$PY" -c "import os, hj_tsim99da as T, sim, hj_sim97b as H7, hj_sim99da as S, hj_gate97j as G, hj_dev99da as D, mzK_dagger as A, mzK_dev, mzK_tsweep, mzK_select, mzK_patch as Z, hj_eval_qual86 as E86; print(os.environ['MZK_MAP'], E86.MAP, round(S.TL,2), [m._MZK_PATCHED['objects'] for m in (sim, H7, S, G)], G.MAPD.name, S.COMBOS['K9'], Z.WIN[Z.MAP])" 2>&1 | tee "$RUN/logs/patch_check.txt"
```

기대 출력은 아래와 같다(노트북 임시 실행 폴더, 2026-12-15 23:40 KST). 다르면 멈추고 보고한다.

```text
FinalIsland_20261215_out FinalIsland_20261215_out 50.9 [['metrics'], ['osc_metrics'], ['metrics'], ['wobble', 'Geo']] FinalIsland_20261215_out (8.0, 4.0, 4.0) ((43.3, 1000000000.0), (-1000000000.0, 5.2))
```

- Q 지도 쪽 코드는 바뀌지 않았다(`WIN`의 외곽 줄만 바뀜). 그래서 Q 동일성은 다시 재지 않는다.

### 3. 교사 1차 점검(워커 4)

변형 12개 × plant 3개(PF, TM, PCtau.06) × 시드 2개 × 3랩. X9도 같은 조건으로 함께 돈다.

```bash
cd "$SRC"
G="{\"path\":{\"vm02\":\"$W4/out/tline/out_vm02_v07.npz\",\"vm03\":\"$W4/out/tline/out_vm03_v07.npz\"},\"fdec0\":[0.8],\"facc\":[1.5],\"var\":{\"g90ep\":{\"gamma\":0.9,\"plan\":\"ep\"},\"g85ep\":{\"gamma\":0.85,\"plan\":\"ep\"},\"g90PF\":{\"gamma\":0.9,\"plan\":\"PF\"},\"Ku11\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.11\"},\"Ku12\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.12\"},\"Ku13\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.13\"}}}"
echo "$G" > "$RUN/out/teach/grid.json"
date '+%F %T' > "$RUN/logs/phase1_start.txt"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_s1.json" K9 PF,TM,PCtau.06 "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" hj_tsim99da.py "$RUN/out/teach/s1.json" 4 3 301001,301002 "$RUN/out/teach/jobs_s1.json" > "$RUN/logs/teach_s1.log" 2>&1
"$PY" mzK_tsweep.py pick "$RUN/out/teach/rank_s1.json" "$RUN/out/teach/s1.json" 2>&1 | tee "$RUN/logs/teach_rank_s1.txt"
date '+%F %T' > "$RUN/logs/phase1_end.txt"
```

- `jobs` 출력은 `39 jobs combo K9 plants ['PF', 'TM', 'PCtau.06']`여야 한다(변형 12 × 3 + X9 3).
- 라벨 예: `PF|vm02_fdec00.8_facc1.5_varKu12`

### 4. 교사 관문: 1차 상위 6개

- 상위 6개와 X9를 8 plant × 시드 2개 × 3랩으로 잰다(워커 3).
- PF 10랩 × 시드 2개도 잰다(워커 2).
- 선택 규칙은 W004와 같다(`mzK_tsweep.py pick`, 결과 전 고정).
  - 통과 조건(모두 만족):
    - 16/16 완주
    - PF 10랩 2/2 완주
    - 최소 여유 3cm 이상
    - PF 10랩 `osc_rms`가 X9의 1.5배 이하
  - 통과한 것 중 PF 10랩이 가장 빠른 것을 고른다.
  - 통과한 것이 없으면 완주 수 → 여유 3cm 이상 → PF 랩 순으로 고르고, `teacher_rule_not_met`로 표시한다.

```bash
cd "$SRC"
G=$(cat "$RUN/out/teach/grid.json")
date '+%F %T' > "$RUN/logs/phase2_start.txt"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_all.json" K9 all "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" mzK_tsweep.py filter "$RUN/out/teach/jobs_all.json" "$RUN/out/teach/jobs_gate.json" "$RUN/out/teach/rank_s1.json" 6
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_pfall.json" K9 PF "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" mzK_tsweep.py filter "$RUN/out/teach/jobs_pfall.json" "$RUN/out/teach/jobs_pf10.json" "$RUN/out/teach/rank_s1.json" 6
"$PY" hj_tsim99da.py "$RUN/out/teach/gate.json" 3 3 301001,301002 "$RUN/out/teach/jobs_gate.json" > "$RUN/logs/teach_gate.log" 2>&1 &
echo $! > "$RUN/logs/teach_gate.pid"
"$PY" hj_tsim99da.py "$RUN/out/teach/pf10.json" 2 10 301001,301002 "$RUN/out/teach/jobs_pf10.json" > "$RUN/logs/teach_pf10.log" 2>&1 &
echo $! > "$RUN/logs/teach_pf10.pid"
wait
"$PY" mzK_tsweep.py pick "$RUN/out/teach/pick.json" "$RUN/out/teach/gate.json" "$RUN/out/teach/pf10.json" "$RUN/out/teach/pf10.json" 2>&1 | tee "$RUN/logs/teach_pick.txt"
"$PY" mzK_tsweep.py teacher "$RUN/out/teach/T_out.json" "$RUN/out/teach/jobs_pfall.json" "$RUN/out/teach/pick.json" 2>&1 | tee -a "$RUN/logs/teach_pick.txt"
date '+%F %T' > "$RUN/logs/phase2_end.txt"
```

### 5. 외곽 dev 기준 다시 재기(워커 4): 좁힌 직선 구간의 X9 진동 기준

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/phase3_start.txt"
"$PY" mzK_dev.py dev run "$RUN/out/dev/base_d1.jsonl" 4 K9 D1 "X9=$X9TS" > "$RUN/logs/dev_base.log" 2>&1
"$PY" hj_dev99da.py table "$RUN/out/dev/base_d1.jsonl" --md "$RUN/out/dev/base_d1.md"
"$PY" mzK_select.py osc "$RUN/out/dev/base_d1.jsonl" "$RUN/out/dev/osc_limit.json" X9 2>&1 | tee "$RUN/logs/osc_limit.txt"
date '+%F %T' > "$RUN/logs/phase3_end.txt"
```

- X9 진동 값이 없으면(`[STOP]`) W005a2를 시작하지 않고 보고한다.

### 6. 마무리와 결과 사본

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN"
D=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W004b_files
mkdir -p "$D"
cp "$RUN/out/teach/"*.json "$RUN/out/dev/"* "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$D/"
du -sh "$D"
```

`W004b_files`가 20MB를 넘으면 `s1.json`·`gate.json`·`pf10.json`은 빼고 크기를 보고한다.

## 통과 기준(W005a2 시작 조건)

- 0–2단계 조건과 `patch_check.txt`가 기대 출력과 같다.
- `T_out.json`과 `osc_limit.json`이 생겼다.
- 다음 중 하나를 만족한다.
  - `pick.json`의 `choice.rule`이 `passed`로 시작한다.
  - `teacher_rule_not_met`이지만, 고른 교사가 관문 14/16 이상이고 PF 10랩 2/2다.
- `MANIFEST_OK`

모두 만족하면 W005a2(`orders/W005a2_out_dagger_solo.md`)를 이어서 시작한다. 아니면 멈추고 보고한다. 노트북이 다음 교사안을 낸다.

## 중단 기준

- 0단계 조건이나 `patch_check.txt`가 다르면 즉시 멈춘다.
- 1차 점검에서 12개 변형의 완주가 모두 0이면 멈추고 보고한다.
- 45분을 넘으면 다음 순서를 따른다.
  1. 실행 중인 자기 프로세스만 PID 파일로 멈춘다.
  2. 결과를 보고한다.
  3. 멈춘 단계는 다시 하지 않는다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목
- 0단계 자원 출력 전문, W005a STOP 시각과 W005a 프로세스가 끝난 시각
- `patch_check.txt`, `teach_rank_s1.txt`, `teach_pick.txt`, `osc_limit.txt` 전문
- 교사 표: 변형별 완주 수, 최소 여유, PF 랩, osc, 실패(plant·시드·end_s·`min_clearance_at`)
  - 1차는 `rank_s1.json`, 관문은 `pick.json`에서 가져온다.
- 고른 교사(`T_out.json`의 name과 tp)
- `base_d1.md` 표. W004 X9 값(hp_rms 0.06583, 반전율 6.661)과 나란히 적는다.
- 단계별 시작·종료 시각
- `W004b_files/`와 `W005a.md`·`W005a_files/`를 커밋한다.

## 하지 않는 것

- 학습(DAgger·SAC), 패키지 설치, 실행 폴더 `src/` 수정
- 교사 변형 추가, 선택 규칙 변경
- W004 실행 폴더 수정(읽기만 한다)
- W005a 프로세스 강제 종료(STOP 파일만 쓴다), 다른 프로세스 종료
