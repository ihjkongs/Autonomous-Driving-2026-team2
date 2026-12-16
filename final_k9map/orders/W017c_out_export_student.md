# W017c — W017 학생 S_r5 내보내기(복사만, W018보다 먼저)

| 항목 | 값 |
|---|---|
| 작업 ID | W017c |
| 상태 | 승인(사용자, 2026-12-16 17:15 KST: "연구실에 승인 전달하고, 그럼 일단 w17 시험할 수 있다고 이해했으니까 이거 상한 8로 달려보자 바로.") |
| 작성 | 노트북 Claude, 2026-12-16 17:15 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 사용자가 W017 학생을 지금 실차에서 달려 보려 한다. 모델 파일이 연구실에만 있다. **W018보다 먼저** 이 파일 하나를 저장소로 복사해 push한다. 학습과 시뮬레이션은 하지 않는다 |
| 고른 모델 | `S_r5`. W018에 고정한 규칙(C3·C4 모든 회차 완주, 최소 여유 8cm 이상, 느린 쪽 랩이 가장 빠른 설정)을 W017 `res_e.json`에 적용한 결과다: `S_r5@L8.0` 11.12초, 여유 18.0cm |
| 입력(읽기만) | `~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r5.ts`, SHA256 `4cc9f3752b9aab5dbe22b3a81ff6e3ebc0941c98472278e2d2e7ed68d21bf0ca`(W017 보고 값) |
| 시간 상한 | 5분 |
| 결과 경로 | `final_k9map/lab/reports/W017c_files/models/final_out_R17f_S_r5.ts`, 보고 `final_k9map/lab/reports/W017c.md` |

## 실행 명령

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W017c_out_export_student.md
bash final_k9map/tools/host_guard.sh
tail -1 final_k9map/lab/reports/W017_files/w017_progress.txt
sha256sum ~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r5.ts
mkdir -p final_k9map/lab/reports/W017c_files/models
cp ~/projects/final_k9map_runs/W017/out/dagger/dM/ts/S_r5.ts final_k9map/lab/reports/W017c_files/models/final_out_R17f_S_r5.ts
(cd final_k9map/lab/reports/W017c_files/models && sha256sum -- *.ts > SHA256SUMS && cat SHA256SUMS)
ls -l final_k9map/lab/reports/W017c_files/models
```

- 상태 줄이 `승인`으로 시작해야 한다. 호스트 `[OK]`가 나와야 한다. W017 진행 파일의 마지막 줄에 `W017_END`가 있어야 한다.
- 원본과 사본의 SHA256이 모두 `4cc9f375…d21bf0ca`여야 한다.
- **복사가 끝나면 바로 커밋·push한다.** 보고 `W017c.md`에는 실행 시각(KST), SHA256, 파일 크기만 적는다. 보고를 쓰느라 push를 늦추지 않는다(모델 파일 push가 먼저다).
- 그 다음에 W018을 시작한다.

## 통과 기준

- `W017c_files/models/final_out_R17f_S_r5.ts`가 push되고 SHA256이 위 값과 같다.

## 중단 기준

- 파일이 없거나 SHA256이 다르면 복사하지 않고 보고한다. 이 경우에도 W018은 그대로 시작한다.

## 하지 않는 것

- 학습, 시뮬레이션, 다른 파일 변경. W018의 내보내기(`W018_files/models/`)는 그대로 둔다(같은 파일이 한 번 더 복사된다).
