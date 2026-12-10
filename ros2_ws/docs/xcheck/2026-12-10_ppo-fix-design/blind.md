## 1. 핵심 아이디어

**예선 전 첫 후보는 v8 BC를 고정하고, 기존 `it1300`의 PPO 잔차를 위치 품질이 낮을 때 줄이는 정책**이다. 재학습 없이 일정하게 줄인 잔차와 먼저 비교한다.  
96판 기록에서 `it1300`은 BC보다 둘째 랩이 빨라지지 않았고 실패가 7건에서 17건으로 늘었다. 반면 횡가속은 낮아졌다. 살릴 이점은 이 횡가속 감소다.  
체크포인트는 **실패 수와 둘째 랩 도달 수를 먼저**, 통과한 후보끼리 랩타임과 물리 한계 초과를 비교해 고른다. [위치 오류를 켠 96판 결과](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/cand_eval_loc1_96.txt:3)

## 2. 구조와 수정 우선순위

**P0 — 평가와 저장 기준부터 고친다.** `residual_priv/log.json`의 `evals`를 Python 표준 라이브러리로 다시 집계했다. 내부 평가에서 BC는 **4/96**, PPO 30회의 최저 실패 수는 **8/96**이었다. 그런데 **30회 중 28회**가 BC보다 높은 저장 점수를 받았다. BC의 선회·그립 항을 다시 곱하면 **0.5960**이다. `iter 50`에서 진행 속도가 3.62→2.94 m/s로 떨어지고 실패가 4→9건으로 늘어도 점수는 2.069→2.643으로 올랐다. 저장 기준이 실제로 어떤 후보를 선호했는지 확인할 수 있는 사례다. 개별 체크포인트 저장은 유지하고, 최종 후보는 고정된 시드별 결과로 다시 고른다. [학습 로그](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/ppo_priv.log:65) · [점수식](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/residual_ppo.py:119) · [저장 코드](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/residual_ppo.py:202)

**P1 — 재학습 없이 잔차 크기와 위치 품질의 효과를 분리한다.** `it1300` 하나에서 다음 세 후보를 비교한다. BC와 원본 PPO가 양 끝의 대조군이다.

| 후보 | 변경 | 확인할 질문 |
|---|---|---|
| 일정 축소 | 기존 조향·속도 잔차에 항상 `0.5`를 곱함 | PPO가 전반적으로 BC를 너무 크게 수정했는가? |
| 품질별 축소 | 원시 `q=obs[87]`로 잔차를 조절. 첫 실험값은 `q≤0.4`에서 0, `q≥0.7`에서 1, 사이는 선형 | 정상 구간의 횡가속 이점을 살리면서 위치 오류 구간의 실패를 줄이는가? |
| 평균 크기를 맞춘 일정 축소 | 개발 세트에서 측정한 품질별 배율 평균을 모든 스캔에 동일 적용 | 개선이 발생한 이유가 **품질에 맞춘 시점**인지, 평균 개입량 감소인지? |

배율은 최종 클립 **전**에 적용한다. `a = clip(a_bc + g × scale × clip(u, -1, 1), -1, 1)`이다. 기존 `parts()`가 반환하는 최종 행동을 사후 보간하면 포화 구간에서 다른 정책이 된다. BC 가중치·관측 정규화·로컬라이저·레이싱라인은 고정한다. `zipfile`로 NPZ 내부 배열을 비교한 결과, BC 배열 **9/9개**가 저장된 최선 PPO에 그대로 들어 있었고 그 PPO의 모든 배열이 `it1300`과 일치했다. [NumPy 추론](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/numpy_policy.py:23) · [고정 정규화와 잔차 네트워크](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/nets.py:17) · [품질 관측 위치](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/obs.py:13)

**P2 — P1이 판정선을 넘지 못할 때만 PPO를 한 번 다시 학습한다.** 고품질 오매칭에서도 조향 잔차가 실패를 만드는 것으로 확인되면, 다음 후보는 **조향을 BC에 맡기고 속도만 보정하는 잔차 PPO**다. 동일한 고정 BC 위에서 속도 잔차 actor와 기존 특권 critic을 학습한다. 첫 재학습에서는 보상 계수를 유지해 행동 범위를 줄인 효과를 판별한다. `turn_penalty`·`alat_penalty`를 동시에 낮추는 것은 후순위다. 두 항의 충돌 시점별 누적 비용을 먼저 분해해야 하며, 선회 한계를 완화하면 시뮬레이터에서만 가능한 제동 중 회전을 다시 선택할 위험이 있다. 과거 실행은 32개 학습 환경에 평가 풀도 별도로 띄웠다. 새 실행은 BLAS 스레드 1, **동시 워커 합계 24 이하**로 맞춘다. [학습 인자](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/residual_priv/log.json:6) · [두 워커 풀 생성](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/residual_ppo.py:115) · [실측 선회 한계의 용도](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/env.py:60)

**실차 입출력과 주기.** `/scan`마다 1회 결정하며 시뮬레이터 기준은 25 ms다. 119차원 관측에는 LiDAR 54구간, `/sensors/core`의 ERPM에서 환산한 속도, 이전 행동, 추정 자세 기준 라인·곡률·계획속도, `q`, 이력이 들어간다. 요 각속도는 추정 yaw의 시간차다. 출력은 정규화 조향·목표속도 2개이며, `CarDriver`가 조향 rad와 보정된 속도 명령으로 변환해 `/drive`로 보낸다. 실차가 알 수 없는 참자세·위치오차·고장 모드는 진단과 학습 critic에만 쓴다. [관측 정의](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/obs.py:4) · [실차 변환](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/car_driver.py:103) · [ROS 토픽](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth_ros/f1tenth_stack/f1tenth_stack/race_node.py:49)

## 3. 가장 큰 위험 3가지와 사전 검사

1. **`q`가 높아도 위치가 틀릴 수 있다.** 시뮬레이터의 stale 구간은 낮은 `q`가 나오도록 생성되지만, 실제 로컬라이저는 초기 매칭이나 위치 재설정 때 inlier 기준을 넘으면 `q=1`을 줄 수 있다. 학습 전에 동일 LiDAR·속도·행동 이력에서 추정 자세만 바꾸고, **낮은 `q`의 정상 자세와 높은 `q`의 잘못된 자세**를 둘 다 넣어 조향·속도 변화량을 비교한다. 이어 12/07 bag을 현재 로컬라이저로 재생해 오프라인 기준 궤적 대비 `오차>1.5 m`인데 `q≥0.7`인 시간 비율과 최장 연속 시간을 잰다. 이 구간에서 잔차가 원본처럼 크게 틀어지면 품질별 축소만으로는 부족하다. [오류 생성](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/locnoise.py:75) · [실제 품질 계산](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/tools/mapping/loc_filter.py:406) · [오프라인 오차 평가](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/tools/mapping/loc_eval.py:1)

2. **현재 평가로는 충돌 원인과 일반화 성능을 과대해석하기 쉽다.** `crash`는 실제 접촉 **또는** `|lat_err|>1.5 m` 종료다. `loc_level=0`에서도 v4의 `wrong_start` 추첨과 기본 자세 bias·noise가 남는다. 내부 평가는 워커가 먼저 끝낸 96개를 취하고 같은 평가 환경을 재사용하므로, BC와 각 체크포인트에 같은 96판을 보장하지 않는다. 다음 평가부터 시드마다 `collision`, 횡이탈, 시간 제한, 둘째 랩 도달, delay, 실제 stale 노출을 따로 저장한다. 기존 96개 시드는 개발용으로 사용한다. BC와 PPO 모두 `QUAL1201/alat9b`로 학습했으므로 **기존 기록을 미학습 맵 평가로 판정하면 FAIL(critical)**이다. 같은 코스에서의 회귀 진단은 가능하고, 독립 맵 성능에는 별도 보류 맵이 필요하다. [종료 조건](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/env.py:301) · [위치 난수와 시작 오류](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/env.py:194) · [내부 평가 수집](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/racing/vec.py:78) · [BC 학습 맵](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/log.json:3) · [PPO 학습 맵](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/residual_priv/log.json:4)

3. **실차에 다른 라인이나 다른 행동 배율을 연결할 수 있다.** 현재 `race.yaml` 기본값은 **v6 정책 + 기본 CSV**이고, v8은 `QUAL1201_raceline_alat9b.csv`로 학습했다. CSV를 직접 읽으면 기본 라인은 557행·최고 계획속도 7.7269 m/s, v8 라인은 554행·8.0 m/s다. 출발 전 오프라인 검사에서 정책·라인을 한 쌍으로 지정하고, `g=0`이면 BC, `g=1`이면 원본 PPO와 정규화 행동 차이 `≤10⁻⁵`인지 확인한다. 좌·우 조향과 포화 입력도 포함한다. 현재 설정상 조향은 `±0.48 rad`, 서보는 `1.0×steer+0.512`, 목표속도 상한은 8.0 m/s다. 실속도 1 m/s의 명령은 `2950/3350`, 최종 2950 ERPM이어야 한다. `/race_enable=false`의 영 명령, `/teleop` 우선순위 100과 `/drive` 10도 검사한다. `lost_stop_time` 기본값은 0이므로 자동 정지를 안전 근거로 계산할 수 없다. [배포 설정](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth_ros/f1tenth_stack/config/race.yaml:4) · [시뮬레이터 단위](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/configs/task/f1tenth.yaml:9) · [VESC 계수](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml:4) · [mux 설정](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth_ros/f1tenth_stack/config/mux.yaml:4)

## 4. 성공·실패 판정선

아래 숫자는 **예선 후보를 줄이기 위한 제안 기준**이다. 기존 96판과 같은 시드 `40000–40095`, v4, 1,500스텝, 랜덤 시작, `alat9b`, 동일 속도 상한으로 개발 후보를 비교한다. 기존 표의 둘째 랩 평균에는 두 바퀴를 기록한 주행만 들어가므로, 후보·BC가 **모두** 둘째 랩을 기록한 시드의 시간 차이도 계산한다. [위치 오류 켬 평가 스크립트](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/cand_eval_loc.py:12) · [위치 오류 수준 0 평가 스크립트](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/ckpt_eval.py:11)

| 항목 | 계속하는 기준 |
|---|---|
| 기존 96판, `loc_level=1` | 실패 **≤7/96**, 둘째 랩 도달 **≥91/96** |
| 기존 96판, `loc_level=0` | 실패 **≤1/96**, 둘째 랩 도달 **≥95/96** |
| 속도와 물리 한계 | 공통 완주 시드의 평균 둘째 랩이 BC보다 **0.15초 이상 느려지지 않음**. `over_turn`, `over_alat` 모두 동일 평가 BC 이하 |
| RL 개입의 실익 | 위 조건에 더해 실패 **1건 이상 감소**, 공통 둘째 랩 **0.10초 이상 단축**, 또는 `loc_level=1`의 에피소드별 `alat99` 평균 **0.5 m/s² 이상 감소** 중 하나 |
| 후보 확정 | 후보 하나와 임계값을 고정한 뒤 새 96개 시드로 BC와 재대조. 실패·접촉·둘째 랩 도달이 BC보다 악화되지 않고 위 실익이 재현돼야 함. 미학습 맵 평가도 같은 맵·라인·시드끼리 BC와 비교 |

한 조건이라도 어기면 해당 후보의 실차 진입을 중단한다. 시드별로 **PPO만 실패한 수와 BC만 실패한 수**를 함께 보고한다. 96판에서 한두 건 차이는 후보 선별에 쓸 수 있지만 실제 충돌률 개선을 확정할 근거로는 약하다. 모든 v8 후보가 탈락하면 기존 RL 정책도 같은 기준으로 재평가한다. 잔차 배율 0은 BC 대조군으로만 사용한다.

## 5. 기존 기록과의 관계

평가 파일 두 개를 `python -B`로 다시 파싱한 결과다. 모두 **시뮬레이터 기록**이며, 표의 실패는 위에서 정의한 `done`이다. [오류 수준 1 원표](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/cand_eval_loc1_96.txt:3) · [오류 수준 0 원표](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/ckpt_eval_96.txt:2)

| v8 정책 | 실패/96, `loc=1` | 둘째 랩 평균·도달 수, `loc=1` | `alat99` 평균, `loc=1` | 실패/96, `loc=0` |
|---|---:|---:|---:|---:|
| BC | 7 | 14.67초 · 91 | 9.9 m/s² | 1 |
| `it1100` | 21 | 14.77초 · 77 | 8.2 m/s² | 4 |
| `it1300` | 17 | 14.67초 · 80 | 8.1 m/s² | 3 |
| `it1464` | 14 | 14.86초 · 83 | 8.0 m/s² | 3 |

- **v8과의 공통점과 차이.** 기존 v8은 MPC 교사, DAgger 599,928표본, 119차원 관측, 고정 BC, 특권 critic을 이미 사용했다. 첫 후보에서 새로 시험하는 것은 **어떤 스캔에서 PPO에 얼마의 수정 권한을 줄지**다. 과거 실측 시간은 BC 저장까지 5,696초, PPO 2,430초였다. 예선까지는 BC를 다시 만드는 것보다 저장된 정책으로 이 가설부터 판별하는 편이 낫다. [v8 실행 설정](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/run.sh:10) · [BC 표본 수](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/bc.log:54) · [BC 소요 시간](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/bc.log:153) · [PPO 소요 시간](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/ppo_priv.log:457)
- **이전 RL과의 관계.** 같은 `loc=1` 표에서 v6 final은 9/96·14.72초, v7 `it1300`은 17/96·14.32초였다. v7은 빠른 랩과 실패 증가가 함께 나타난 대조군이다. v6은 기본 라인을 사용했고 평가된 파일도 `v6/residual_priv/policy.npz`라서, 현재 `race.yaml`의 `v6/residual/policy.npz`에 그 숫자를 붙일 수 없다. [이전 결과](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/cand_eval_loc1_96.txt:1) · [후보 파일과 라인](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/cand_eval_loc.py:7)
- **실차 기록의 용도.** `exportrosbag/drive_model24_decel6_straight35_limit6_20261207_134354`와 `...limit8_20261207_135705`의 SQLite를 `SELECT count(*) FROM messages WHERE topic_id=?`로 집계했다. `/scan`은 각각 **17,315건, 9,062건**이고 두 bag 모두 `/race/quality` 토픽이 없다. 현재 로컬라이저를 재생해 `q`와 명령 변화를 검토할 수 있다. v8을 적용했을 때의 폐루프 충돌률·랩타임은 이 기록으로 측정할 수 없다. [limit6 메타데이터](C:/Users/Yun/Desktop/ros2_ws/exportrosbag/drive_model24_decel6_straight35_limit6_20261207_134354/metadata.yaml:25) · [limit8 메타데이터](C:/Users/Yun/Desktop/ros2_ws/exportrosbag/drive_model24_decel6_straight35_limit8_20261207_135705/metadata.yaml:109)

## 6. 확신이 낮은 부분

**stale이 유력하지만, 추가 실패 10건의 인과 원인까지 독립 확인되지는 않았다.** 진단 문서의 stale 50판에서 `5→15→13`이라는 수치는 전체 집계와 양립한다. 다만 `rg --files --hidden --no-ignore`로 확인한 `analysis/`에는 문서와 스크립트 3개만 있었고 원시 궤적은 없었다. 특히 `crash_cause.py`는 `perr`와 행동을 `step` **전**에, `mode`, `q`, `wobs`를 **후**에 저장한다. 위치 오류 진입·복구 순간에는 한 스캔이 어긋난다. “yaw-rate 급변에 과민하지 않았다”는 판단은 시각을 맞춰 재집계할 때까지 보류한다. [진단 문서](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/analysis/ppo_crash_cause.md:6) · [기록 순서](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/analysis/crash_cause.py:15)

참자세 대입 실험은 같은 스캔에서 라인 특징 변화에 대한 **행동 민감도**를 검사하는 설계로 적절하다. 다만 각 정책이 자기 궤적을 생성했고, 바꾼 행동을 다음 스텝에 적용하지 않았다. 문서의 `0.044/0.060`은 정규화 조향·속도 변화이며 충돌 감소량이 아니다. 원시 표본 부재로 이 수치, DAgger가 LiDAR 의존을 높였다는 해석, 제안한 `q` 임계값의 실차 효과는 미검증이다. 이번 독자안에서는 파일 수정, 학습, 장시간 시뮬레이션, ROS 노드 실행 또는 실차 시험을 수행하지 않았다. [참자세 대입 코드](C:/Users/Yun/Desktop/ros2_ws/src/f1tenth/runs/bc_QUAL1201_v8/analysis/oracle_cf.py:18)