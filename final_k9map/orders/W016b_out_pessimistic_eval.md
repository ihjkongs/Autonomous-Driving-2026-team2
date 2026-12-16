# W016b — W016 학생을 덜 도는 차량 모델(C1·C2, Ku 0.148)에서 추가 평가

| 항목 | 값 |
|---|---|
| 작업 ID | W016b |
| 상태 | 승인(사용자, 2026-12-16 14:13 KST 확인: "연구실에서 돌고있는동안 추가평가 해보자"). W016은 14:12에 끝났으므로(`W016_END RPICK S_r6@L8.0@none`) **바로 시작한다.** 시뮬 평가만 한다. 배포 코드·등록 파일·Jetson·실차 설정은 바꾸지 않는다 |
| 작성 | 노트북 Claude, 2026-12-16 13:5x KST(W016 학습 중, 학생 결과를 보기 전) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차 B 상한 5는 s≈10과 15.8(4.4–4.6m/s)에서 먼저 닿았다. W016의 평가 모델 C3·C4(Ku 0.12)는 여기를 통과해 고속에서 낙관적이다. C1·C2(Ku 0.148)는 이곳을 재현한다. 다만 저속 헤어핀에서는 실차보다 비관적이다(B 상한 2가 실차에서는 접촉 0, C1·C2에서는 충돌). 둘을 함께 봐서 실차 후보를 고른다. 근거: `review/field_20261216/CONTACT_PLACE_CAP_COST.md` |
| 코드 버전 | W016과 같은 커밋 `ffbe4fdaeb0a544995effad3494f6250748e7df4`. 판정 도구 `tools/w016b_pick.py`는 조정용 clone의 것을 쓴다 |
| 입력(읽기만) | `~/projects/final_k9map_runs/W016/out/w016/cands.txt`(후보 TS 경로), `…/res_e.json`(C3·C4 결과) |
| 노드 값 / 시드 | W016 평가와 같다: 가속 4·감속 7, 단독, 5랩, dev 301951–301953. 판정 시드 3099xx는 쓰지 않는다 |
| 작업량 | 후보(최대 4) × C1·C2 × 상한 8·5·3 × 시드 3 = 최대 72회. W015b가 워커 4로 105회에 407초였다 |
| 시간 상한 / 자원 | 40분(벽시계). 시뮬 워커 4, GPU 안 씀, 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W016b/out/`, 보고 `final_k9map/lab/reports/W016b.md`, 사본 `final_k9map/lab/reports/W016b_files/` |

## 판정 규칙(결과 전 고정, `tools/w016b_pick.py`)

- `FULL`: C1–C4 모두에서 모든 회차 완주, 최소 여유 3cm 이상
- `HAIRPIN`: C3·C4는 위와 같고, C1·C2의 실패가 모두 s 31–45(헤어핀) 충돌
- `RISK`: 나머지(C3·C4 실패, 헤어핀 밖 충돌, 오류·누락). 실차 후보로 올리지 않는다.
- `FULL` → `HAIRPIN` 순, 그 안에서 느린 쪽 랩이 빠른 순으로 `FIELD_CAND` 하나를 고른다.
- 노트북 확인: 이 규칙은 B 상한 2를 `HAIRPIN`, B 상한 3·5를 `RISK`로 나눈다(실차: 통과, 스침, 충돌).
- W016의 `RPICK`은 바꾸지 않는다. 실차 등록은 사용자가 따로 승인한다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W016b_out_pessimistic_eval.md
bash final_k9map/tools/host_guard.sh
tail -1 final_k9map/lab/reports/W016_files/w016_progress.txt
cat ~/projects/final_k9map_runs/W016/out/w016/cands.txt
ls ~/projects/final_k9map_runs/W016/out/w016/res_e.json
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
df -h ~ /mnt/c
```

- 상태 줄이 `승인`으로 시작해야 한다. W016이 `W016_END`로 끝났고 다른 작업이 없어야 한다.
- `cands.txt`가 비었거나 `res_e.json`이 없으면 시작하지 않고 "W016b 해당 없음"으로 짧게 보고한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W016b ffbe4fdaeb0a544995effad3494f6250748e7df4 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **25**여야 한다.

### 2. 평가

```bash
export RUN=~/projects/final_k9map_runs/W016b
export W16=~/projects/final_k9map_runs/W016/out/w016
export CLONE=~/projects/Autonomous-Driving-final-k9map/final_k9map
export OUTF=$CLONE/lab/reports/W016b_files
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out" "$OUTF"
cd "$SRC"
echo '{"tag": "W016B_PESSIMISTIC", "plants": ["C1", "C2"]}' > "$RUN/out/plants.json"
"$PY" mzK_calib.py jobs_eval "$RUN/out/jobs_h.json" "$RUN/out/plants.json" 8.0,5.0,3.0 $(cat "$W16/cands.txt") 2>&1 | tee "$RUN/logs/jobs.txt"
date '+%F %T' > "$RUN/logs/run_start.txt"
"$PY" mzK_calib.py run "$RUN/out/res_h.json" 4 5 301951,301952,301953 "$RUN/out/jobs_h.json" > "$RUN/logs/run_h.txt" 2>&1
date '+%F %T' > "$RUN/logs/run_end.txt"
head -1 "$RUN/logs/run_h.txt"
"$PY" mzK_calib.py table "$RUN/out/table_h.txt" "$RUN/out/res_h.json"
"$PY" "$CLONE/tools/w016b_pick.py" "$RUN/out/field_cand.txt" "$W16/res_e.json" "$RUN/out/res_h.json"
cp "$RUN/out/"*.txt "$RUN/out/res_h.json" "$RUN/logs/"*.txt "$RUN/job_manifest.json" "$OUTF/"
```

- `jobs.txt`: 후보가 4개면 `24 jobs ['C1', 'C2'] [8.0, 5.0, 3.0] [...]`(후보 수 × 6)
- `run_h.txt` 첫 줄의 `errors`가 0이어야 한다. 아니면 전문을 보고한다.
- `FIELD_CAND`가 나온 모델 TS가 `W016_files/models/`에 없으면 `W016b_files/models/`에 복사하고 `SHA256SUMS`를 만든다.

## 통과·중단 기준

- 통과: 오류 0, `field_cand.txt` 마지막 줄이 `FIELD_CAND …`(`none`도 정상 종료)
- 중단: 0–1단계 조건이 다름, 오류 회차, 디스크 부족, 40분 초과. 자기 프로세스만 멈추고 그때까지의 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만), `field_cand.txt`·`table_h.txt` 전문, 실제 벽시계, 미검증 항목

## 하지 않는 것

- W016 폴더 수정, `deploy/` 수정, 결과를 본 뒤 규칙·시드·상한·차량 모델 변경, 다른 프로세스 종료
