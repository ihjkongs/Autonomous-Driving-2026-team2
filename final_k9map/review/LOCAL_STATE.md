# 노트북 쪽 상태 (노트북 Claude 소유)

## 2026-12-15 KST — 작업 분리 준비

- 브랜치 `research/final-k9map-20261215`를 `trial/k9-20261213`(7c19f23)에서 만들었다.
- 노트북 worktree `/home/jiwon/projects/Autonomous-Driving-final-k9map`. 기존 worktree 7개와 main의 미커밋 변경은 그대로다.
- 준비한 것: AGENTS, PLAN, TRANSFER, 지시서 양식, W000(상태 확인, 승인 대기), W001(초안), `tools/stage_job.sh`, `tools/host_guard.sh`, K 패키지 SHA256 목록.
- 노트북이 직접 확인한 사실:
  - K 패키지 원본 tar SHA256 `a5d2c093…16c5`, 200,016,044B. 노트북 해제본은 MANIFEST 1,910개 통과.
  - 12/14 연구실 전송 묶음 `final_training_assets_20261214.tar.gz`(891개)에는 K9 학습 출발 자료(A7, X9, dK3B, T_K9da, vprof)가 없다.
  - K9 기반 학생 `dK3B_S_r6`는 `.ts`만 있고 `.pt`가 없다 → DAgger 시작점은 X9.pt로 계획.
  - SAC 재현 버퍼는 384차원 특징 float16(200만 개 기준 약 3GB).
  - GitHub `git ls-remote`: `research/final-recovery-lab-20261214` = `fbeecde`. 노트북이 마지막으로 fetch한 `dc6e2aa`보다 뒤의 커밋이다. 연구실의 실행 상태는 W000으로 확인한다.
- 모르는 것: 연구실 실행 중 작업·저장공간·K 패키지 보유 여부(W000), 본선 지도 완성 시각, 모델 동결·대회 시각, 학습 조합 결정(PLAN 5절).
- 2026-12-15 저녁 KST: GitHub에 새 브랜치만 push했다. `research/final-k9map-20261215` = `72d443e`(e8cc97a 다음 커밋, `stage_job.sh` 실패 표시 `STAGING_FAILED` 추가). 다른 원격 브랜치는 그대로다(`trial/k9-20261213` 7c19f23, `research/final-recovery-lab-20261214` fbeecde).
- `stage_job.sh`는 노트북 scratchpad에서 시험했다(정상, 재사용 거부, 패키지 해시 불일치, 잘못된 ID, overlay 새 파일 추가, overlay 충돌 거부와 실패 표시, 노트북에서 host_guard 거부). 시험 폴더는 지웠다.
- 다음: 사용자가 W000을 연구실 Claude에 붙여 넣는다 → 결과 기록을 받아 W001 승인본(커밋 SHA 기입)을 만든다.

## 2026-12-15 22:30 KST — 본선 아일랜드 지도, 경로별 중심선, 지도 전환, W001 통합본

- 사용자 결정(계획 승인):
  - 정방향 고정, 마감 12/16 오후
  - 키보드 모델 전환은 없다(L/S만 가능)
  - 앞차 인식 시 노드가 자동으로 속도만 낮춘다(1단계)
  - 추월 학습은 하지 않는다
- 경기 규칙(사용자):
  - 정해진 랩 수를 먼저 끝낸 쪽이 이긴다.
  - 추월 시도 중 옆면 접촉은 세지 않는다. 추월 시도로 보이지 않는 옆면 접촉은 센다(심판 판단).
  - 그래서 모든 앞차 접촉을 패널티 후보로 센다.
- 커밋 `f56687e`(코드·지도):
  - 경로 정의
  - `route_centerline.py`, 경로별 지도 두 개
  - `sitecustomize.py` + `mzK_eval_qual86.py` + `mzK_bound97b.py` + `mzK_boundK.py`
  - `same_results.py`, 지도 ZIP SHA256
- 노트북 확인(학습·주행 시뮬 없음):
  - 경로 지도 `_map.png`는 원본 `map_sim.png`와 바이트 동일하다(`9bf74304…`).
  - Q에서 원본·mzK의 기준점 통로 계산이 같다(중심선 57.99m, 통로 최소 0.28m).
  - 외곽 통로 최소 0.595m, 지름길 통로 최소 0.09m((−2.59, 4.05)).
  - `stage_job.sh W001 f56687e`를 scratchpad에서 시험했다. overlay 14개, 원본과 겹침 없음.
  - 그 실행 폴더에서 import 검사를 했다. MZK_MAP 없음/Q/out/sc 각각 모듈·지도 이름·중심선 점 수·길이가 W001 기대 출력과 같다.
  - 경로 이탈 판정은 가짜 시뮬 객체로 확인했다. 외곽 경로에서 지름길 통로 점만 충돌로 처리됐다.
- W001을 통합본으로 다시 썼다(승인). 이전 계획의 W002(Q 동일성)와 W003(두 경로 랩 하한)을 합쳤고, K9를 새 지도에 그대로 넣은 참고 실행을 더했다.
- PLAN.md 전면 개정, TRANSFER.md 묶음 B 변경(지도는 Git overlay로 보내고, 원본 ZIP은 선택).
- 모르는 것:
  - 연구실 상태(W000 결과)와 묶음 A 보유 여부
  - 연구실 시뮬 속도(10랩 에피소드 시간)
  - 지름길 실측 폭, 경기 랩 수, 정지 차 처리 규칙
  - 교사·DAgger·SAC·판정 스크립트가 `hj_eval_qual86.MAP`을 모두 따라가는지(W004 지시서 전에 확인)
