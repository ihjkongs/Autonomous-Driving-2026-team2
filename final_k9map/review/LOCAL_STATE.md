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
