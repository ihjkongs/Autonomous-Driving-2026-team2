# 단계: analysis

## 사용자 원 요청
"너가 실제 데이터 상에서 도출한 값들이 적절한지 교차검증하고 13초대를 기록하기 위한 방법도 적절한지 교차검증 해줘."

배경: F1TENTH 실차 RC카 예선(12/15)에서 랩타임 13초대를 목표로 한다. 시뮬(f1tenth_gym 단일 트랙 모델, 선형 타이어)에서 정책을 학습한다. 실차 데이터로 시뮬 한계(횡가속, 지연, 가속)를 정했다.

## Claude의 산출물
- 결과 문서: `docs/xcheck/2026-12-09_grip-lap13-analysis/analysis.md`
- 근거 스크립트·데이터 사본: `docs/xcheck/2026-12-09_grip-lap13-analysis/evidence/`
  - `real_alat.py`, `real_lag.py`: 실차 데이터 분석
  - `sim_lag.py`, `alat_diag.py`, `pol_alat.py`, `mpc_try.py`: 시뮬 시험 (작업 폴더 `src/f1tenth`, `PYTHONPATH=.`에서 실행)
  - `m24slam_dyn.npz`, `m24l8_dyn.npz`: 실차 데이터 추출본
  - `wallclear.py`: 벽 여유 분석. 입력 npz(LiDAR 추출본)는 사본이 없다.
- 시뮬 변경: `src/f1tenth/utils/env.py`(`steady_curvature_gain`, `steer_limit`), `src/f1tenth/configs/task/f1tenth.yaml`(`real_grip` 9.5, `real_grip_rand` 0.07), `src/f1tenth/racing/mpc_expert.py`(`a_lat_track`, grip_scale 파라미터)

## 검증할 핵심 주장
1. m24slam bag에서 바퀴 속도 × SLAM 각속도(0.1–0.2 s 평균)로 잰 횡가속은 p99 9.3–9.5, 최대 9.9–10.1이다. 큰 값은 3–4 m/s에서 조향 명령을 끝까지(0.41–0.48 rad) 꺾었을 때 나온다. 4 m/s 이상에서 세게 돈 기록은 없다.
2. m24l8 bag의 큰 값(p99 11.4–13)은 SLAM 튐(|w| > 5 rad/s가 39샘플) 때문에 믿기 어렵다.
3. 위 두 가지를 근거로 시뮬 접지 한계 `real_grip` 9.5 ±7%(8.8–10.2)는 실측과 맞고, 다소 보수적이다.
4. `steady_curvature_gain`은 gym `vehicle_dynamics_st`(가속 0)의 정상 상태 곡률/조향을 바르게 풀고, `steer_limit`의 그립 제한은 약 3.1 m/s부터 조향표보다 작아진다.
5. 조향 명령 → SLAM 각속도의 최대 상관 시간차는 실차 135 ms이고, 시뮬은 총 지연 50/75/100 ms에서 각각 75/95/125 ms다. 따라서 실차의 실효 지연은 시뮬 무작위화의 최악값(추가 지연 2스텝, 총 100 ms) 이상에 해당한다.
6. 스캔 수신 → 명령 수신 소프트웨어 지연은 중앙값 12–14 ms다(bag 125412).
7. OCP 민감도(analysis.md 2.1 표)로 보면 그립 한계 9.5에서도 계획 랩은 13.86–13.95 s다. 가장 큰 변수는 벽 여유(0.30 → 0.25에서 −0.43 s)와 a_acc(4에서 +0.28 s)다.
8. 접지 한계 시뮬에서 13초대 라인의 MPC 교사 충돌은 거의 모두 추가 지연 2스텝 판이다(22/96 중 22). a_lat 8.5 라인도 같다(21/96 중 18). 따라서 병목은 그립이 아니라 지연에 대한 강건성이다.
9. 2.3의 우선순위(실차 가속·그립 측정 → 지연 무작위화를 실측에 맞춤 → 지연에 강한 교사·라인 → 벽 여유 축소는 마지막)가 13초대 달성에 적절하다.

## 근거 파일 (원자료 우선)
- `exportrosbag/drive_model24_decel6_limit6_20261207_125412/` (db3, SQLite, 읽기 전용 `file:...?mode=ro`)
- `exportrosbag/drive_model24_decel6_straight35_limit8_20261207_135705/`
- `src/f1tenth/tools/mapping/calib_from_slam.py`, `src/f1tenth/tools/mapping/bagdec.py`
- `src/f1tenth/tools/mapping/raceline_ocp.py`
- `src/f1tenth/utils/env.py`, `src/f1tenth/racing/env.py`, `src/f1tenth/configs/task/f1tenth.yaml`, `src/f1tenth/configs/task/dynamic.yaml`
- `src/f1tenth/installation/f1tenth_gym/envs/dynamic_models.py` (`vehicle_dynamics_st`)
- `src/f1tenth/racing/mpc_expert.py`
- `src/f1tenth/runs/eval_v6/` (v6 평가 기록)

## Claude가 자신 없는 부분
- **주장 5:** 실차 시간차에는 SLAM 각속도의 7샘플 중심 이동평균, 조향 명령(측정값이 아님), 실제 서보 속도(시뮬은 2.65 rad/s 가정)가 섞여 있다. 135 ms를 "시뮬 총 지연 100 ms 이상"으로 옮기는 것이 타당한지 가장 자신 없다. 시뮬은 각속도를 평균하지 않았다.
- **주장 1, 3:** SLAM 기반 v·w가 실제 횡가속을 얼마나 정확히 재는지. 조향 끝까지에서 나온 9.5–10이 그립 한계인지 조향 각 한계인지 구분하지 못했다.
- **analysis.md 1.3–1.5:** 이전 세션 결과를 옮겼다. 영상 원본과 wallclear 입력 npz는 사본이 없다.
- **a_acc 5:** 실측 가속 3.5–3.9가 명령 제한(bag 이름 `straight35`) 때문이라는 해석은 추정이다.
- **2.3의 "13.7–14.1 s 기대"**: v6에서 PPO가 교사보다 0.9 s 빨랐던 실적을 옮긴 추정이다. v6 때는 시뮬에 접지 한계가 없었다.
