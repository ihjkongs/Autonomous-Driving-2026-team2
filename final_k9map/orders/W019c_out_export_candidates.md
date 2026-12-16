# W019c — W019 후보 모델 파일 복사(복사만, W019가 끝난 뒤)

| 항목 | 값 |
|---|---|
| 작업 ID | W019c |
| 상태 | 승인(사용자, 2026-12-16 18:1x KST: "나 밥먹고올테니까 알아서 성능올려놔라"). W019와 같은 범위다. 복사만 한다. 실차 사용·등록은 들어 있지 않다 |
| 작성 | 노트북 Claude, 2026-12-16 18:33 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W019의 시뮬 선택(`PICK_f`, `PICK_s`)이 `none`이어도, 단독 규칙을 통과한 후보를 노트북에서 **실제 2대 주행 스캔으로 재생**해 보려 한다(`review/field_20261216/scripts/opp_replay.py`). 그 후보 파일을 저장소로 복사해 push한다. 학습과 시뮬레이션은 하지 않는다 |
| 시작 조건 | `W019_files/w019_progress.txt`의 마지막 줄이 `W019_END`로 시작한다. W019가 돌고 있으면 기다린다 |
| 입력(읽기만) | `final_k9map/lab/reports/W019_files/solo_f.txt`, `solo_s.txt`의 `TWO` 줄(가지마다 후보 0–2개, `이름=경로`) |
| 시간 상한 | 5분 |
| 결과 경로 | `final_k9map/lab/reports/W019c_files/models/final_out_<이름>.ts`, 보고 `final_k9map/lab/reports/W019c.md` |

## 실행 명령

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W019c_out_export_candidates.md
bash final_k9map/tools/host_guard.sh
tail -1 final_k9map/lab/reports/W019_files/w019_progress.txt
grep -h '^TWO' final_k9map/lab/reports/W019_files/solo_f.txt final_k9map/lab/reports/W019_files/solo_s.txt
mkdir -p final_k9map/lab/reports/W019c_files/models
for b in f s; do for x in $(awk '$1=="TWO"{$1=""; print}' final_k9map/lab/reports/W019_files/solo_$b.txt 2>/dev/null); do n=${x%%=*}; p=${x#*=}; [ -s "$p" ] && cp "$p" final_k9map/lab/reports/W019c_files/models/final_out_$n.ts; done; done
(cd final_k9map/lab/reports/W019c_files/models && sha256sum -- *.ts > SHA256SUMS && cat SHA256SUMS)
ls -l final_k9map/lab/reports/W019c_files/models
```

- 상태 줄이 `승인`으로 시작해야 한다. 호스트 `[OK]`가 나와야 한다. W019 진행 파일의 마지막 줄이 `W019_END`로 시작해야 한다.
- 파일 이름은 `final_out_R19f_S_r3.ts`처럼 `TWO` 줄의 이름 그대로다. 파일 하나는 약 2.5MB다.
- **복사가 끝나면 바로 커밋·push한다.** 보고 `W019c.md`에는 실행 시각(KST), 파일별 SHA256과 크기만 적는다.

## 통과 기준

- `TWO` 줄에 있는 후보가 모두 `W019c_files/models/`에 push되고 `SHA256SUMS`에 적혀 있다.

## 중단 기준

- `solo_f.txt`와 `solo_s.txt`가 모두 없거나 `TWO` 줄에 후보가 하나도 없으면 복사하지 않고 그 사실만 보고한다.
- W019가 `W019_END STOP …`으로 끝났으면 복사하지 않고 보고한다.

## 하지 않는 것

- 학습, 시뮬레이션, 다른 파일 변경. W019의 내보내기(`W019_files/models/`)는 그대로 둔다(같은 파일이 한 번 더 복사될 수 있다).
