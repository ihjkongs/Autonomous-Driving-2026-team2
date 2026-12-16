# W016 — 보정 차량 모델(W015b)로 교사를 다시 세우고 B에서 DAgger, 실차용 후보 선택

| 항목 | 값 |
|---|---|
| 작업 ID | W016 |
| 상태 | 승인(사용자, 2026-12-16 13:35 KST 확인. 노트북이 "W016 지시서를 '승인'으로 바꿔 연구실에서 재학습을 시작하게 할까요?"라고 물은 데 대한 답: "2.몇을 하는 이유는 없을거같고, 재학습 해야하는거아닌가?"). 시뮬 학습·평가만 하고 배포 코드·등록 파일·Jetson·실차 설정은 바꾸지 않는다. W015b는 11:54에 끝났으므로(`CALIB_MATCH C3 C4`) **바로 시작한다** |
| 작성 | 노트북 Claude, 2026-12-16 11:2x KST(W015b 실행 전). 11:34 KST 개정: W015b A단계 먼저 낸 결과(`CALIB_MATCH C3 C4`)로 아래 기대값을 고쳤다(초안 상태·명령·규칙은 그대로) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실제 차는 시뮬 관문 차량 모델보다 덜 돌아서, PF로 배운 B는 헤어핀을 상한 2 근처에서만 돈다. W015b가 실차 3결과(상한 2 통과, 3 스침, 5 충돌)를 재현하는 차량 모델을 고르면 그 모델로 (1) 교사 속도 계획을 다시 세우고 (2) B에서 DAgger를 돌려 "헤어핀 앞에서 스스로 감속하고 나머지는 빠른" 학생을 만든다. 실차 후보는 B의 W015b 최선(코드 변경 없음)보다 3% 이상 빨라야 한다 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 **`ffbe4fdaeb0a544995effad3494f6250748e7df4`** |
| 코드 변경(0be05e0 → ffbe4fd) | 시뮬 파일 두 개만 바뀌었다(`overlay_added` 25 그대로). 1) `mzK_dagger.py`: CFG `plant_dr`가 있을 때만 실제 차 계열 `R`을 뽑고 강한 조향 속도 손실(`mzK_calib.LossWrap`)을 건다. 없으면 이전과 같은 난수 순서다(노트북에서 900회 비교). 2) `mzK_calib.py`: W016 함수 추가(W015b 함수는 그대로). 실행 스크립트 `tools/w016_real.sh`(새 파일). `mzK_opp`·`mzK_closestop`·`mzK_select`·`mzK_dev`는 같다 |
| 입력(읽기만) | W015b 실행 폴더 `out/match.txt.plants.json`, `out/res_AB.json`. B 교사 `~/projects/final_k9map_runs/W005c/out/teach/T_out.json`. B `~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/students/S_r7.pt`, `…/ts/S_r7.ts`(SHA256 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`) |
| 학습 조합 / 노드 값 | DAgger는 B와 같은 K9(8/4/4), 상한 8, 2대 에피소드 `p_opp` 0.5(`opp_stop` priv). 평가는 W015b와 같은 가속 4·감속 7 판정형 |
| 시드 | DAgger 에피소드 `seed_base` 301800000(+1000·회차), 빠른 점검 301801–02, 평가 dev 301951–53(5랩), 2대 dev2 301941–42. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 120분(벽시계). 예상: 교사 점검 3–5분, DAgger 6회차 25–35분, 평가 10–15분, dev2 10분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 `WK=4`, DAgger 수집 워커 3 + GPU 학습 1(`gpu_frac` ≈ 0.28), 새 폴더 합계 ≤ 4GB |
| 결과 경로 | `~/projects/final_k9map_runs/W016/out/w016/`, 보고 `final_k9map/lab/reports/W016.md`, 결과 사본 `final_k9map/lab/reports/W016_files/`(통과 모델은 `models/`) |

## 방법과 규칙(결과 전 고정)

- **보정 차량 모델:** W015b `match.txt.plants.json`의 `plants`(`CALIB_MATCH` 또는 `CALIB_FALLBACK`). `CALIB_NONE`이면 시작하지 않는다.
- **교사(`mzK_calib.teacher_real`):** B의 교사 W005c `T_out`에서 `plan_plant`만 바꾼다. 경로, vmax 6, gamma, fdec 등은 그대로다.
  - `plan_plant`는 고른 모델 가운데 가장 덜 도는 것(2.5m/s 조향 끝 곡률이 가장 작은 것)의 k, b, Ku다.
  - Ku에 0, +0.03, +0.06을 더한 세 변형이 `T_R0`, `T_R1`, `T_R2`다.
  - 교사 조향은 원래처럼 에피소드 차량의 역모델(특권 정보)이다.
- **교사 점검(`tcheck`):** 고른 모델 모두에서 상한 8, 5랩, 시드 3개가 모두 완주하고 최소 여유 3cm 이상이면 통과다. `T_R0` → `T_R1` → `T_R2` 순으로 처음 통과한 것을 쓴다(`TCHOICE`). 없으면 멈춘다(`STOP no_teacher`).
- **DAgger:** B에서 시작해 6회차, 새 교사 라벨만 쓴다(옛 PF 라벨 데이터 안 씀).
  - 차량 무작위화 `plant_dr`(`mzK_calib.plant_dr_for`):
    - k: [고른 모델 최소 − 0.07, 최대 + 0.07]
    - Ku: [최소 − 0.03, 최대 + 0.03], [0.07, 0.18]로 자름
    - b [−0.03, 0.02], s [1.00, 1.07], 조향 시정수 [0.03, 0.07], 조향 지연 30%
    - 강한 조향 속도 손실 [0.94, 1.0](확률 0.7)
  - TM 계열 비중 0.1. 그 밖의 값은 B(W005b2 `dOpp`)와 같다: `beta` 1회차 0.3, `p_rand` 0.5, `lon_wide_p` 0.5, `p_opp` 0.5, `n_ep` 60, `upd` 5000.
- **후보(`mzK_select cands`):** 3회차 이후, 빠른 점검(PF·TM·PC, 상한 8, 3랩) 모두 완주한 마지막 4개
- **평가와 선택(`rpick`):**
  - 후보 × 고른 모델 × 상한 8·5·3, 5랩 × 시드 3, 가속 4·감속 7로 돌린다.
  - 자격: 모든 모델에서 모든 회차 완주, 최소 여유 3cm 이상. 순위는 모델별 랩 중앙값(2–5랩) 중 느린 값이다.
  - `REF`: W015b `res_AB.json`에서 같은 자격을 얻은 B(변형 없음) 가운데 가장 빠른 설정
  - `RPICK`: 랩 ≤ 0.97 × REF 랩인 가장 빠른 후보. 없으면 `RPICK none`. REF가 없으면 가장 빠른 자격 후보(`no_ref` 표시)
- **RPICK이 있으면:** 모델을 `W016_files/models/final_out_R16_<S_rN>.ts`로 복사한다. 2대 dev2(PF·TM, 근접 정지 `lidar`, B와 함께)도 돌리지만 **보고만 한다**(선택 기준 아님).
- 실차 사용·등록은 노트북이 결과를 보고 사용자 승인을 받아서 한다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W016_out_real_plant_dagger.md
git merge-base --is-ancestor ffbe4fdaeb0a544995effad3494f6250748e7df4 HEAD && echo COMMIT_OK
git diff --quiet 0be05e0d1245b5c0e35c3f4c334f2304f322d138 ffbe4fdaeb0a544995effad3494f6250748e7df4 -- final_k9map/overlay/files/src/f1tenth/mzK_opp.py final_k9map/overlay/files/src/f1tenth/mzK_closestop.py final_k9map/overlay/files/src/f1tenth/mzK_select.py final_k9map/overlay/files/src/f1tenth/mzK_dev.py final_k9map/overlay/files/src/f1tenth/mzK_steercap.py && echo SIM_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W015b.md && echo W015B_DONE
cat ~/projects/final_k9map_runs/W015b/out/match.txt.plants.json
ls ~/projects/final_k9map_runs/W015b/out/res_AB.json ~/projects/final_k9map_runs/W005c/out/teach/T_out.json ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/students/S_r7.pt
sha256sum ~/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `SIM_SAME`, 호스트 `[OK]`, `W015B_DONE`이 나와야 한다.
- `match.txt.plants.json`의 `tag`가 `CALIB_MATCH`나 `CALIB_FALLBACK`이고 `plants`가 비어 있지 않아야 한다.
  - `CALIB_NONE`이거나 파일이 없으면 시작하지 않는다. "W016 해당 없음"으로 짧게 보고한다.
- B SHA256이 위 값이어야 한다.
- 다른 연구실 작업이 돌고 있으면 시작하지 않고 다음 `git pull`(약 10분 뒤)에 다시 확인한다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W016 ffbe4fdaeb0a544995effad3494f6250748e7df4 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **25**여야 한다.

### 2. 환경과 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W016
export W15B=~/projects/final_k9map_runs/W015b
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W016_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import hj_eval_qual86 as E86, mzK_dagger as A, mzK_calib as C, inspect; print(E86.MAP, A.W, A.S98.COMBOS['K9'], C.TEACHER_DKU, C.EVAL_LIMITS, C.RPICK_GAIN, '_sample_real' in dir(A), 'LossWrap' in inspect.getsource(A._episode))" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" mzK_calib.py plant_dr "$W15B/out/match.txt.plants.json" 2>&1 | tee "$RUN/logs/plant_dr.txt"
"$PY" mzK_calib.py teacher_real "$RUN/out/teach_preview" ~/projects/final_k9map_runs/W005c/out/teach/T_out.json "$W15B/out/match.txt.plants.json" 2>&1 | tee "$RUN/logs/teachers_preview.txt"
"$PY" - "$W15B/out/match.txt.plants.json" <<'EOF' 2>&1 | tee "$RUN/logs/smoke_cond.txt"
import json, sys, numpy as np, mzK_dagger as A, mzK_calib as C
dr = C.plant_dr_for(sys.argv[1]); A.CFG.update(dict(tm_share=0.1, limits=[8.0], lon_wide_p=0.5, plant_dr=dr))
cs = [A.sample_cond(np.random.RandomState(s)) for s in range(1000)]
R = [c for c in cs if c['fam'] == 'R']
print('SMOKE_COND R', len(R), 'TM', len(cs) - len(R), 'loss', round(np.mean([c['loss'] is not None for c in R]), 2), 'k', round(min(c['plant']['k'] for c in R), 3), round(max(c['plant']['k'] for c in R), 3), 'Ku', round(min(c['plant']['Ku'] for c in R), 3), round(max(c['plant']['Ku'] for c in R), 3))
EOF
```

- `env_check.txt` 끝이 `… (0.0, 0.03, 0.06) (8.0, 5.0, 3.0) 0.97 True True`이어야 한다.
- `plant_dr.txt`는 위 규칙대로여야 한다. W015b A 결과가 C3·C4이므로 `{"Ku": [0.09, 0.15], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}`이어야 한다(노트북에서 `early_A/match.txt.plants.json`으로 계산). 최종 `match.txt.plants.json`이 C3·C4가 아니면 멈추고 보고한다
- `teachers_preview.txt`: 3줄, plan_plant가 차례로 `{"Ku": 0.12, "b": -0.011, "k": 1.18}`, `{"Ku": 0.15, …}`, `{"Ku": 0.18, …}`, 모두 `vmax 6.0`이어야 한다(노트북 확인값. B 교사의 plan_plant는 k 1.3, b −0.025, Ku 0.12였다).
- `smoke_cond.txt`: R 약 900, TM 약 100, loss 약 0.7이어야 한다.
- 하나라도 다르면 멈추고 보고한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w016_start.txt"
nohup bash "$TOOLS/w016_real.sh" > "$RUN/logs/w016_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w016.pid"
```

- 같은 셸에서 실행한다(위 export 값을 쓴다).
- 첫 줄 확인(1분 안): `head -2 "$RUN/logs/w016.log"`. 첫 줄은 `W016 start rounds 6 seed0 301800000 wk 4 gpu_frac … plants {...}`이다.
- 진행은 `W016_files/w016_progress.txt`에서 본다(`TEACHER`, `DAGGER start/end`, `EVAL`, `W016_END`).
  - `TEACHER … TCHOICE` 줄이 나오면 `W016_files/`를 커밋·push한다(노트북이 교사 결과를 먼저 본다).
  - `W016_END`가 나오면 다시 커밋·push한다.
- DAgger가 60분을 넘으면 `touch ~/projects/final_k9map_runs/W016/out/dagger/dR/STOP`
- 1회차에서 에피소드 절반 이상이 `error`이면 같은 STOP을 만들고 보고한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w016_progress.txt"
cat "$OUTF/tcheck.txt" "$OUTF/rpick.txt" "$OUTF/table_e.txt" "$OUTF/dev2_gate.txt" 2>/dev/null
grep -h "\[r[0-9]*\]" "$OUTF/progress_dR.txt" | cut -c1-400
du -sh "$RUN" "$OUTF"
```

- 참고 비교(선택 규칙 아님, 보고에 한 줄로 적는다): W015b의 B 상한 5 + `sc20n`은 느린 쪽 랩 15.31초, 최소 여유 13.4/7.4cm다. 후보의 랩·여유를 이 값과도 나란히 적는다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `w016_progress.txt`가 `W016_END`로 끝난다(`STOP no_teacher`, `STOP no_cands`, `RPICK none`도 정상 종료다).
- `RPICK`이 있으면 `W016_files/models/`에 TS 하나와 `SHA256SUMS`가 있다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, GPU 오류, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 120분을 넘으면 STOP을 만들고, 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `plant_dr.txt`, `teachers_preview.txt`, `smoke_cond.txt` 전문
- `w016_progress.txt`, `tcheck.txt`, `rpick.txt`, `table_e.txt` 전문
- DAgger 회차별 `collected`·`devq` 줄(400자까지)
- `dev2_gate.txt`(있으면), RPICK 모델 SHA256
- 벽시계, 안 된 것과 미검증 항목

## 하지 않는 것

- 다른 실행 폴더 수정·종료(읽기만 한다), 기존 모델 파일 덮어쓰기
- 결과를 보고 차량 모델, 교사 변형, 무작위화 범위, 시드, 선택 규칙을 바꾸는 것
- 판정 시드 3099xx 사용, `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
