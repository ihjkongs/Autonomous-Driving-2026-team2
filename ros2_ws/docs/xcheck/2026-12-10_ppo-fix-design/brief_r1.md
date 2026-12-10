# 단계: design

## 사용자 원 요청
"지금 제안한 고칠 방향이 적절한지 교차 검증해줘"
(대상: v8 잔차 PPO가 v8 BC보다 충돌이 많은 문제의 수정 방향.)

## Claude의 산출물
- 설계 문서: docs/xcheck/2026-12-10_ppo-fix-design/design.md — 원안(위)과 개정(아래 "개정" 절). 검증 대상은 개정안이다.
- 원래 사용자에게 제안한 4가지(품질 게이트, 벌점 여유, 잔차 축소, 선택 기준)는 design.md 위쪽 절.
- 사후 대조 실험: gate_posthoc.py, gate_posthoc_loc1.txt, gate_posthoc_loc0.txt (같은 폴더)
- 분포 측정: over_dist.py (BC 48판의 한계 초과율, 모드별 품질)
- 진단: src/f1tenth/runs/bc_QUAL1201_v8/analysis/ (ppo_crash_cause.md, crash_cause.py, cc_an.py, oracle_cf.py)
- 독자안: blind.md (Codex)

## 검증할 핵심 주장
1. 같은 평균 개입량(0.85)에서 품질 게이트(충돌 11/96)가 일정 배율(8/96)보다 낫지 않으므로, 품질 게이트는 이번 문제의 해법이 아니다.
2. v8 it1300 잔차를 일정 배율 0.5로 줄이면 loc 1.0에서 충돌 5/96(BC 7), loc 0에서 1/96(BC 1), 2랩은 BC와 같거나 빠르다
   (공통 시드 −0.008 / −0.152 s), 한계 초과율은 BC보다 낮다. 재학습 없는 즉시 후보로 적절하다.
3. 벌점(turn 10, alat 10)은 완화하지 않는다. 배율 0.5에서 속도가 BC 수준이라 완화할 근거가 없다.
4. 재학습 v9는 scale 0.15, init_std 0.1, 최종 선택은 고정 시드 loc 1/0 각 96판에서 충돌 ≤ BC 중 공통 시드 2랩 최소.
5. 원 진단 중 "잔차가 틀린 위치를 따라가 stale 판에서 충돌"은 민감도로는 맞지만, 충돌의 주원인은 잔차 전체 크기다.

## 근거 파일 (원자료 우선)
- docs/xcheck/2026-12-10_ppo-fix-design/gate_posthoc*.py/txt, over_dist.py
- src/f1tenth/racing/residual_ppo.py, env.py, vec.py, numpy_policy.py, obs.py, locnoise.py, car_driver.py
- src/f1tenth/runs/bc_QUAL1201_v8/ (ppo_priv.log, cand_eval_loc1_96.txt, ckpt_eval_96.txt, residual_priv/ckpt/)

## Claude가 자신 없는 부분
- 96판에서 5 vs 7, 8 vs 11 차이는 통계적으로 약하다. 시드별 짝 비교(PPO만/BC만 충돌)는 아직 저장하지 않았다.
- 배율 0.5가 고정 시드에 과적합된 선택일 수 있다 (0.2–0.7이 모두 5–6이라 평평한 편이지만).
- 배율을 사후로 줄인 정책은 PPO가 학습한 분포 밖이다(잔차 0.5배 상태에서의 상태 분포를 critic/actor가 본 적 없음).
- 실차에서 q가 높은데 위치가 틀린 경우(독자안 위험 1)는 확인하지 않았다. 게이트를 빼면 이 위험은 설계에 영향이 적다고 본다.
- 일정 배율로 줄인 정책이 RL 필수 요건을 만족하는지(잔차 PPO 결과물을 축소해 쓰는 것)는 수업 기준 해석 문제다.
