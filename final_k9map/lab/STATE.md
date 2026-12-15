# 연구실 현재 상태

갱신: 2026-12-15 22:59 KST, 연구실 WSL Claude

| 항목 | 값 |
|---|---|
| 호스트 | DESKTOP-G6LDQDH, WSL2 6.18.58.1-microsoft-standard-WSL2, i5-10400(6코어/12스레드), RAM 31GiB |
| GPU | RTX 2070 8GB, compute 프로세스 0개, torch 2.1.0+cu118 CUDA True |
| Python | `~/venv/final/bin/python` 3.10.22, W000 import 전부 성공 |
| 실행 중 작업 | 없음(W001 22:56 종료). 연구 브랜치 `lab_6h_20261214`는 12/14 21:15 finished. STOP 파일 없음 |
| 저장공간 | C:(VHDX 볼륨) 여유 111G(df). `final_k9map_runs` 521MB, `final_k9map_inputs` 191MB |
| 실행 폴더 | `~/projects/final_k9map_runs/W001`(커밋 `f56687e`, MANIFEST_OK) |
| push | **실패.** 이 셸에 GitHub HTTPS 인증이 없다(`could not read Username`). 커밋은 로컬에 있다 |
| 입력 | `~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz` SHA256 `a5d2c093…16c5` OK |
| 조정용 clone | `~/projects/Autonomous-Driving-final-k9map` (branch `research/final-k9map-20261215`) |

## 작업 상태

| 작업 | 상태 | 보고 |
|---|---|---|
| W000 | 완료 22:42 | `reports/W000.md` |
| W001 | 완료 22:56(중단 기준 해당 없음) | `reports/W001.md`, `reports/W001_files/` |

## W001 핵심 숫자

- Q 지도 전환 동일성:
  - `same_qbound`, `same_q_d1` 모두 IDENTICAL
  - K9 재내보내기 max_abs_diff 0.0
- Q 원본:
  - 8/3/4 B1 12.59초
  - D1 3/3, 12.18초, 여유 5.79cm(원 기록 5.47cm)
- 외곽 랩 하한 B1:
  - 8/4/4 8.89초, 8/3/4 9.095초, 6/2/3 10.181초
  - 경로 49.64m, 차체 여유 0.161m
- 지름길 랩 하한: 3조합 모두 ERROR. `best is None`, 통로 최소 0.09m.
- K9를 새 지도에 그대로 넣은 결과(참고):
  - 외곽 0/3, 약 23.9초에 (−9.5, 3.2)에서 충돌
  - 지름길 0/3, 4.9초에 (−1.9, 0.2)에서 충돌
- 다음 할 일: 노트북 검토와 다음 `승인` 지시서를 기다린다(예정 W004).
