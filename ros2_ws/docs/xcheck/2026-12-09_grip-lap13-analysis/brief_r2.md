# 단계: analysis (2라운드)

## 사용자 원 요청
"너가 실제 데이터 상에서 도출한 값들이 적절한지 교차검증하고 13초대를 기록하기 위한 방법도 적절한지 교차검증 해줘."

## Claude의 산출물
- 결과 문서(r2로 고침): `docs/xcheck/2026-12-09_grip-lap13-analysis/analysis.md`
- 1차 판정에 대한 응답: `docs/xcheck/2026-12-09_grip-lap13-analysis/response_r1.md`
- 코드 변경
  - `src/f1tenth/tools/mapping/raceline_ocp.py`의 `line_speed`
  - 수정 전 사본: `docs/xcheck/2026-12-09_grip-lap13-analysis/orig/`
  - diff: `docs/xcheck/2026-12-09_grip-lap13-analysis/changes_r2.diff`
- 근거 추가
  - `evidence/sim_lag.py`: 명령 시각 고침. `SMOOTH=1`이면 실차와 같은 평균
  - `evidence/raceline_alat9_fixed_profile.csv`: 고친 프로파일로 만든 a_lat 9 / 여유 0.30 라인

## 무엇을 고쳤고 무엇을 반박했나
- **I1 수용**
  - 시뮬 쪽에도 25 ms 오차가 있었다. 명령을 스텝 끝 시각으로 기록하고 있었다.
  - 고친 뒤 시뮬 시간차는 총 지연 50/75/100 ms에서 100/120/145 ms다.
  - 결론을 "실차(관측 기준 135 ms)는 총 지연 약 90 ms, 추가 1–2스텝 사이"로 바꿨다.
  - "1–3스텝으로 옮기자"는 제안은 철회했다.
- **I2 수용:** 9.5 ±7%를 "검증 전 가정"으로 표시했다. 좌우 비대칭과 4 m/s 이상 미측정도 적었다.
- **I3 수용, 고침**
  - `line_speed`의 이용률을 OCP와 같은 `max(v²κ/a_lat, κ/κmax(v))`로 바꿨다.
  - a_lat 9 / 0.30 라인은 14.16 s가 됐다. 결합 제약 잔차는 가속 쪽 1.009, 제동+회전 쪽 1.09다.
  - 민감도 표를 IPOPT 랩과 프로파일 랩으로 다시 썼다.
  - 결론을 "그립 9.5 / 0.30 / a_acc 5로는 14.1 s, 13초대에는 여유 0.28 이하나 a_acc 6 이상이 필요"로 바꿨다.
- **I4 수용, 미실행:** 종료 원인 구분과 교사 조향 상한의 그립 반영을 다음 할 일로 적었다.
- **I5 수용:** 13.7–14.1 s 기대를 지웠다.
- 반박한 이슈는 없다.

## 검증할 핵심 주장
1. 시뮬과 실차를 같은 기준(명령 = 관측 시각, 응답 = 각속도)으로 비교하면, 실차 135 ms는 시뮬 총 지연 75 ms(120)와 100 ms(145) 사이다. 따라서 지연 무작위화 0–2스텝은 실차를 덮는다.
2. 고친 `line_speed`는 OCP 결합 제약을 대부분 지킨다(가속 1.009, 제동+회전 1.09). 프로파일 랩은 a_lat 9 / 0.30 / a_acc 5에서 14.16 s다.
3. 13초대 프로파일 랩에는 벽 여유 0.28 이하(13.94 s), 또는 a_acc 6 이상(13.96 s)이 필요하다. 그립 한계의 영향은 작다(a_lat 제한 없음 14.06 s).
4. 2.3의 순서(실차 가속·그립 확인 → 고친 라인으로 교사 재시험 → 벽 여유 축소는 마지막 → BC/PPO)가 적절하다.

## 근거 파일
- `src/f1tenth/tools/mapping/raceline_ocp.py` (고친 `line_speed`)와 `changes_r2.diff`
- `evidence/sim_lag.py`, `evidence/real_lag.py`, `evidence/m24slam_dyn.npz`
- `evidence/raceline_alat9_fixed_profile.csv`
- `src/f1tenth/racing/env.py`의 `step` (`self.t` 증가 시점), `src/f1tenth/utils/env.py`

## Claude가 자신 없는 부분
- **주장 1**
  - 시뮬 `sim_lag.py`는 명령을 그 명령이 본 관측 시각(스텝 시작 시각)에 찍는다.
  - 실차는 명령 헤더(= 스캔 헤더)를 쓴다.
  - 스캔 헤더가 스캔의 시작 시각인지 끝 시각인지, 시뮬 관측이 그와 같은 의미인지 확신하지 못한다.
- **주장 2**
  - 제동+회전 쪽 1.09 잔차는 뒤로 가는 계산에서 다음 노드 속도로 이용률을 잰 이산화 탓이라고 봤다. 이것이 실행 가능성에 얼마나 문제인지는 확인하지 않았다.
  - IPOPT 랩(13.87)과 프로파일 랩(14.16)의 차이가 남는다. 경로 재샘플링과 곡률 평활화 때문이라고 추정할 뿐이다.
