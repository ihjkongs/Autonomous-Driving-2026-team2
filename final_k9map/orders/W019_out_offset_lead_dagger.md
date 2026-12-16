# W019 — 옆으로 비켜 달리는 앞차를 따라가도록 R17f·R17s를 4회차씩 이어 학습

| 항목 | 값 |
|---|---|
| 작업 ID | W019 |
| 상태 | 승인(사용자, 2026-12-16 18:1x KST: "나 밥먹고올테니까 알아서 성능올려놔라"). 사용자가 자리를 비우며 맡긴 범위 안에서 노트북이 설계했다. 세부 설계는 사용자가 아직 보지 않았다. 실차 사용·등록은 이 승인에 들어 있지 않다 |
| 작성 | 노트북 Claude, 2026-12-16 18:30 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차 2대 주행(12/16 17:51, R17f 상한 4, 상대차 상한 3–4)에서 접촉이 났다. 접촉 직전 상대차는 우리 진행선 오른쪽 약 0.4m에 있었고, 모델은 거리 2.5m에서 0.75m까지 3.1–3.7m/s 명령을 유지한 채 옆으로 지나가다 약 1cm 간격으로 스치고 벽에 닿았다. 정면(±20°)의 차에는 1.0–1.5m에서 2.05m/s로 줄였다. 시뮬의 앞차는 늘 중심선 위만 달려서 학생이 이런 장면을 배운 적이 없다. **앞차가 중심선에서 최대 0.35m 비켜 달리는 에피소드를 넣고, 교사가 자기 선에서 1.2m 안의 앞차는 모두 따라가도록 라벨을 바꿔(기존 0.7m) R17f·R17s를 각각 4회차 이어 학습한다.** 근거: `review/field_20261216/R17F_2CAR.md` |
| 코드 버전 | 오버레이·실행 스크립트 커밋 **`ad85a21f587e35ed3e9f470e3001beb17beef58a`**(`overlay_added` 31, 새 파일 없음. `mzK_opp.py`만 바뀜). `tools/w019.sh` SHA256 `b9d994755ed302ea1670a63add27404085bfcb3d92c56cab627c82c43a085eb4` |
| 지도 | `FinalIsland_20261216_out`(`_map.png` SHA256 `25d7091ab02d677c91c4bde9e645daa4a9b9fcd614289083293045f592ac2034`) |
| 입력(읽기만) | R17f: `~/projects/final_k9map_runs/W017/out/dagger/dM/`의 `students/S_r5.pt`, `ts/S_r5.ts`(SHA256 `4cc9f375…d21bf0ca`), `data/r1–r5`. 교사 `W017/out/w017/teach/T2.json`, 단독 평가 `W017/out/w017/res_e.json`. R17s: `~/projects/final_k9map_runs/W018/out/dagger/dP/`의 `students/S_r4.pt`, `ts/S_r4.ts`(SHA256 `bf3f7ee6…63a87f28`), `data/r1–r5`. 교사 `W018/out/w018/teach/T7.json`, 단독 평가 `W018/out/w018/res_e.json` |
| 학습 조합 / 노드 값 | W018과 같다: K9(8/4/4), 상한 8, 차량 무작위화 Ku [0.08, 0.15]. 바뀐 값: 2대 에피소드 `p_opp` 0.5 → 0.7, `opp_spec` `{"lat_run": 0.35}`, `follow` `{"lat_max": 1.2}`, `extra_dirs` = 부모의 `data/r1–r5`(같은 교사 라벨). 평가는 가속 4·감속 7 판정형 |
| 시드 | DAgger `seed_base` 301850000(f)·301860000(s), 빠른 점검 301801–02, 단독 dev 301951–53(5랩), 2대 301941–42(3랩). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 60분(벽시계). 예상: 부모 2대 평가 128회 약 2분, 가지마다 DAgger 4회차 약 9분 + 단독 평가 72회 약 2분 + 2대 평가 최대 128회 약 2분 |
| 자원 상한 | 다른 연구실 작업이 없을 때 시작. 시뮬 워커 `WK=4`, DAgger 수집 3 + GPU 학습 1, 새 폴더 합계 ≤ 5GB |
| 결과 경로 | `~/projects/final_k9map_runs/W019/out/w019/`, 보고 `final_k9map/lab/reports/W019.md`, 사본 `final_k9map/lab/reports/W019_files/`(고른 모델은 `models/`) |

## 바뀐 코드(`mzK_opp.py`, 노트북 확인: 주행 시뮬 없음)

- 앞차 설정에 `lat_run`이 있으면 앞차가 중심선에서 그만큼 옆으로 옮긴 선에서 출발해 그 선을 따라간다. 벽에서 0.30m 안으로 들어가는 곳은 옮기는 양을 줄인다(`_offset_line`).
  - 이 지도에서 0.30m 이동은 왼쪽 100%, 오른쪽 96% 구간에서 0.25m 이상 유지되고 차체 옆 여유는 최소 0.16m다.
- `sample_opp`의 `opp_spec`에 `lat_run`을 주면 움직이는 앞차는 ±`lat_run` 안에서 옆 위치를 뽑는다. 섰다 가는 차는 서 있던 옆 위치를 유지한다.
- `lat_run`이 없으면 이전과 같다: 표본(설정 4종 × 시드 300), 기존 세트 3개, 추종선이 모두 같음을 확인했다.
- 새 2대 세트 `off2`: 단독 1개 + 중심선 왼쪽·오른쪽 0.3m를 2.0·2.8·3.5m/s로 달리는 앞차 6개.

## 방법과 규칙(결과 전 고정, `tools/w019.sh`)

- 모든 단계는 `MZK_MAP=FinalIsland_20261216_out`에서 돈다.
- **A. 부모 2대 평가:** R17f·R17s를 `dev2`(W018과 같음)와 `off2`에서 PF·TM, 근접 정지 `lidar`, 3랩 × 시드 2로 돌린다(128회). 오류 회차가 있으면 멈춘다.
- **B. 가지 f(R17f, 교사 T2) → 가지 s(R17s, 교사 T7)** 순서로 각각:
  1. DAgger 4회차(위 표의 값).
  2. 3회차 이후, 빠른 점검 모두 완주한 후보를 C1–C4 × 상한 8·6·5, 5랩 × 시드 3으로 단독 평가한다.
  3. **단독 규칙:** C3·C4 모든 회차 완주, 최소 여유 8cm 이상, 랩 중앙값(C3·C4 중 느린 값, 상한 8)이 부모 + 0.20초 이내. 부모 값은 입력의 `res_e.json`에서 읽는다(R17f 11.12초, R17s 11.40초). 통과한 후보 중 빠른 순으로 2개까지 2대 평가(`dev2`·`off2`)에 보낸다.
  4. **선택(`pick_f.txt`, `pick_s.txt`):** 자격은 `off2` 완주 수 ≥ 부모, `off2` 접촉 수 ≤ 부모, `dev2` 완주 수 ≥ 부모, 벽 충돌 합 ≤ 부모. 자격을 얻고 두 세트 완주 합이 부모보다 **많은** 후보 중 완주 합이 가장 큰 것(같으면 접촉 합이 적은 것, 다시 같으면 단독 랩이 빠른 것). 없으면 `none`.
  5. 고른 모델을 `W019_files/models/final_out_R19f_<S_rN>.ts`, `final_out_R19s_<S_rN>.ts`로 복사한다.
- `GAP2` 줄(두 차 중심 거리 최소·중앙값, 앞차를 지나간 회차 수, 앞차가 벽에 닿은 회차 수)은 보고용이다. 선택에 쓰지 않는다.
- 실차 사용·등록은 노트북이 결과를 보고 사용자 승인을 받아서 한다. 연구실은 `deploy/`를 바꾸지 않는다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W019_out_offset_lead_dagger.md
git merge-base --is-ancestor ad85a21f587e35ed3e9f470e3001beb17beef58a HEAD && echo COMMIT_OK
git diff --quiet ad85a21f587e35ed3e9f470e3001beb17beef58a HEAD -- final_k9map/overlay final_k9map/tools/w019.sh && echo CODE_SAME
sha256sum final_k9map/tools/w019.sh
tail -1 final_k9map/lab/reports/W018_files/w018_progress.txt
bash final_k9map/tools/host_guard.sh
ls ~/projects/final_k9map_runs/W017/out/dagger/dM/students/S_r5.pt ~/projects/final_k9map_runs/W017/out/w017/teach/T2.json ~/projects/final_k9map_runs/W017/out/w017/res_e.json ~/projects/final_k9map_runs/W017/out/dagger/dM/data/r5/episodes.json
ls ~/projects/final_k9map_runs/W018/out/dagger/dP/students/S_r4.pt ~/projects/final_k9map_runs/W018/out/w018/teach/T7.json ~/projects/final_k9map_runs/W018/out/w018/res_e.json ~/projects/final_k9map_runs/W018/out/dagger/dP/data/r5/episodes.json
sha256sum ~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r5.ts ~/projects/final_k9map_runs/W018/out/dagger/dP/ts/S_r4.ts
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다. `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나와야 한다.
- `w019.sh` SHA256이 위 표의 값이어야 한다. W018 진행 파일의 마지막 줄에 `W018_END`가 있어야 한다.
- 모델 SHA256은 `4cc9f3752b9aab5dbe22b3a81ff6e3ebc0941c98472278e2d2e7ed68d21bf0ca`(S_r5), `bf3f7ee627fcf14023ccfc136aed9db77ec6c19362bc9ab80f57e95663a87f28`(S_r4)여야 한다. `ls`의 파일이 모두 있어야 한다.
- 다른 연구실 작업이 돌고 있으면 시작하지 않고 다음 `git pull`에 다시 확인한다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W019 ad85a21f587e35ed3e9f470e3001beb17beef58a ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **31**이어야 한다.

### 2. 환경과 작동 확인

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W019
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W019_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
"$PY" -c "import numpy as np; import hj_eval_qual86 as E86, mzK_dagger as A, mzK_w017 as W, mzK_patch as P, mzK_calib as C, mzK_opp as O; print(E86.MAP, W.NEW_MAP, W.PICK_CLR, P.WIN[E86.MAP], A.S98.COMBOS['K9'], sorted(C.PLANTS)[:4], [n for n, _ in O.SETS['off2']], O.sample_opp(np.random.RandomState(5), {'lat_run': 0.35}))" 2>&1 | tee "$RUN/logs/env_check.txt"
sha256sum "$SRC/installation/maps/FinalIsland_20261216_out/FinalIsland_20261216_out_map.png" | tee -a "$RUN/logs/env_check.txt"
echo '{"tag": "W019", "plants": ["C3", "C4"]}' > "$RUN/logs/plants_smoke.json"
"$PY" mzK_w017.py plant_dr "$RUN/logs/plants_smoke.json" 2>&1 | tee -a "$RUN/logs/env_check.txt"
```

- 첫 줄 끝이 `FinalIsland_20261216_out FinalIsland_20261216_out 8.0 ((43.3, 1000000000.0), (-1000000000.0, 5.2)) (8.0, 4.0, 4.0) ['C1', 'C2', 'C3', 'C4'] ['none', 'oL20', 'oR20', 'oL28', 'oR28', 'oL35', 'oR35'] {'kind': 'pp', 'v': 2.17, 'alat': 4.0, 'frac': 0.222, 'lat': -0.008, 'shape': 'dr', 'lat_run': -0.008}`이어야 한다(노트북 확인값).
- 지도 SHA256이 위 표의 값이어야 한다.
- 마지막 줄이 `{"Ku": [0.08, 0.15], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}`이어야 한다.
- 하나라도 다르면 멈추고 보고한다.

### 3. 실행(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/w019_start.txt"
nohup bash "$TOOLS/w019.sh" > "$RUN/logs/w019_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w019.pid"
```

- 같은 셸에서 실행한다(위 export 값을 쓴다).
- 진행은 `W019_files/w019_progress.txt`에서 본다(`PARENT2`, `DAGGER f/s start·end`, `EVAL`, `EVAL2`, `PICK`, `MODEL`, `W019_END`).
  - **`PARENT2` 줄이 나오면 `W019_files/`를 바로 커밋·push한다**(부모가 새 세트에서 어떻게 되는지가 첫 결과다).
  - `PICK f` 줄, `MODEL` 줄(모델 파일 포함), `W019_END`에서 커밋·push한다.
- `PARENT2` 뒤에 `W019_END STOP parent 2-car gate missing`이 나오면 새 코드 경로(`lat_run`)의 오류다. `p_off2_run.txt`의 오류 내용을 보고에 넣는다.
- DAgger 한 가지가 20분을 넘으면 `touch ~/projects/final_k9map_runs/W019/out/dagger/dTf/STOP`(가지 s는 `dTs`).
- 1회차에서 에피소드 절반 이상이 `error`이면 같은 STOP을 만들고 보고한다.

### 4. 보고 전 확인

```bash
cat "$OUTF/w019_progress.txt"
cat "$OUTF/p_dev2_gate.txt" "$OUTF/p_off2_gate.txt" | cut -c1-600
cat "$OUTF/pick_f.txt" "$OUTF/table_e_f.txt" "$OUTF/pick_s.txt" "$OUTF/table_e_s.txt" 2>/dev/null
cat "$OUTF/cf_dev2_gate.txt" "$OUTF/cf_off2_gate.txt" "$OUTF/cs_dev2_gate.txt" "$OUTF/cs_off2_gate.txt" 2>/dev/null | cut -c1-600
grep -h "\[r[0-9]*\]" "$OUTF/progress_dTf.txt" "$OUTF/progress_dTs.txt" | cut -c1-400
cat "$OUTF/models/SHA256SUMS" 2>/dev/null
du -sh "$RUN" "$OUTF"
```

- 참고(노트북 확인, 멈춤 기준 아님): W018의 `dev2`는 R17f 완주 20/36·접촉 16, R17s 17/36·접촉 18·벽 1이었다. `off2` 작업은 운전자 2 × 차량 모델 2 × 장면 7 = 28개(× 시드 2 = 56회)다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `w019_progress.txt`가 `W019_END`로 끝난다(`PICK_f none`, `PICK_s none`도 정상 종료다).
- `none`이 아닌 선택마다 `W019_files/models/`에 TS가 있고 `SHA256SUMS`에 적혀 있다.

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- OOM, GPU 오류, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다.
- 60분을 넘으면 STOP을 만들고, 그때까지의 결과로 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `w019_progress.txt`, `pick_f.txt`, `pick_s.txt`, `table_e_f.txt`, `table_e_s.txt` 전문
- 부모와 후보의 `dev2`·`off2` 게이트 요약(운전자별 n·done·contact·wall), `GAP2` 줄, `off2` 실패 목록(장면·위치·속도)
- DAgger 회차별 `collected`·`devq` 줄(400자까지), 내보낸 모델의 SHA256
- 벽시계, 안 된 것과 미검증 항목
