# 단계: design (round 2)

## 사용자 원 요청
"지금 제안한 고칠 방향이 적절한지 교차 검증해줘"

## Claude의 산출물
- design.md 끝의 "개정 2" 절이 검증 대상.
- round 1 응답: response_r1.md (I1 반박, I2–I6 수용)
- 새 근거: changes_numpy_policy.diff (res_gain), car_sim_test_bc_vs_g05.txt, gate_posthoc_fresh41000.txt (짝 비교 포함)
- 후보 파일: src/f1tenth/runs/bc_QUAL1201_v8/cand_it1300_g05/policy.npz

## 무엇을 고쳤고 무엇을 반박했나
- I1 반박: 정책이 QUAL1201 라인·지도 전용이고 배포 코스가 학습 코스 자체이므로, 미학습 맵이 아니라 같은 코스의 미사용
  시드로 분리했다. 개발 시드 40000에서 배율을 고르고 41000에서 확인. 결선 코스가 다르면 재학습(사용자 확인 보류).
- I2: 결론을 "시험한 게이트 제외, 일정 축소 우선"으로 한정.
- I3: 선택 규칙에 loc 1/0 각각 접촉·실패 ≤ BC, 도달 ≥ BC 조건과 시드 분리 추가. 0.5가 확인 시드에서 통과.
- I4: res_gain 구현, 동치 검사(최대 차 0, 포화 포함), car_sim_test 정책·라인 명시 24판 (BC 0/24 14.42 s, 후보 0/24 14.18 s).
- I5: 워커 합 24 이하로 v9 설정. I6: v9 중단 기준.

## 검증할 핵심 주장
1. cand_it1300_g05가 예선 후보로 적절하다 (두 시드 묶음, loc 1/0, 실차 파이프라인 검사 통과).
2. I1 반박이 타당하다: 이 정책에 미학습 맵 평가는 정의되지 않으며, 같은 코스의 시드 분리가 맞는 평가다.
3. res_gain 구현이 학습 쪽 잔차 정의(a = clip(a_bc + scale * clip(u)))와 일관되고 이전 정책에 영향이 없다.

## 근거 파일
- docs/xcheck/2026-12-10_ppo-fix-design/ 전체, src/f1tenth/racing/numpy_policy.py, car_sim_test.py, obs.py, car_driver.py

## Claude가 자신 없는 부분
- 41000 확인 시드의 짝 검정 p≈0.065 (Codex 계산): 개선의 유의성은 약하다. 다만 채택 기준은 "BC보다 나쁘지 않음"이다.
- car_sim_test 24판은 로컬라이저 오류 모델이 꺼진 조건(실제 로컬라이저를 시뮬 스캔에 돌림)이라 stale 지도 상황은 안 들어간다.
- 사후 축소 정책이 수업의 RL 요건을 충족하는지는 해석 문제다.
