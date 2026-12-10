# 단계: design (독자안 요청)

## 사용자 원 요청
"지금 제안한 고칠 방향이 적절한지 교차 검증해줘"
(대상: v8 잔차 PPO가 BC보다 충돌이 많아진 문제를 고치는 방향. 이 독자안 단계에서는 Claude 안을 보여주지 않는다.
문제 진단과 근거만 주니, 어떻게 고칠지 독립적으로 제안해 달라.)

## 배경과 제약
- F1TENTH 1/10 RC카 수업 프로젝트. RL 사용이 필수다. 예선 12/15, 결선 12/17 (오늘 12/10).
- 구조: MPC 교사(특권 정보) → BC(DAgger) → 고정된 BC 위에 잔차 PPO: a = clip(a_bc + scale * clip(u, -1, 1)).
- 정책은 실차(car_driver.py)에서 numpy로 돈다. 실차에는 IMU가 없고, 위치는 LiDAR 스캔 매칭 로컬라이저(품질 q 0..1 출력)로 얻는다.
- 학습 시간: BC 약 100분, 잔차 PPO 12M 스텝 약 45분, 96판 평가 약 10–20분. 남은 날이 적어 큰 재설계는 어렵다.
- PC는 병렬 작업 시 BLAS 스레드를 1로 고정하고 워커 24개 이하로 써야 한다.

## 문제와 진단 (Claude가 측정한 사실)
- 진단 문서: src/f1tenth/runs/bc_QUAL1201_v8/analysis/ppo_crash_cause.md (스크립트 같은 폴더)
- 평가 결과: src/f1tenth/runs/bc_QUAL1201_v8/cand_eval_loc1_96.txt (로컬라이저 오류 켬), ckpt_eval_96.txt (끔)
- 학습 로그: src/f1tenth/runs/bc_QUAL1201_v8/ppo_priv.log, bc.log, run.sh

## 참고 코드
- src/f1tenth/racing/residual_ppo.py (보상, 점수, 저장 기준, 인자)
- src/f1tenth/racing/env.py (보상 항: turn_penalty, alat_penalty, crash; 로컬라이저 오류 모델 연결; priv)
- src/f1tenth/racing/locnoise.py (stale/lost/glitch 오류 모델)
- src/f1tenth/racing/obs.py (관측 119), src/f1tenth/racing/numpy_policy.py, src/f1tenth/racing/nets.py
- src/f1tenth/racing/car_driver.py (실차 쪽 관측과 정책 실행)
- src/f1tenth/racing/vec.py (평가, summarize)

## 요청
위 진단을 먼저 직접 확인하고(맞는지, 빠진 원인이 있는지), 남은 기간 안에 할 수 있는 수정 방향을 우선순위와 함께 제안해 달라.
각 방향의 예상 효과, 위험(특히 실차 전이), 확인 방법을 적어 달라.
