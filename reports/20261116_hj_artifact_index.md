# hj 산출물 색인 (2026-11-16 현재)

## 먼저 볼 곳

- 채택 기준과 변경 결과: [버전 이력](20261116_hj_version_history.md).
- 현재 기준 모델: [모델6](../src/f1tenth/results/imitation/6_20261116_bc_cnn_v8_speed/). 실차 배포 승인을 의미하지 않는다.
- 최근 완료 실험: [모델7 비교](../src/f1tenth/results/imitation/7_20261116_bc_fusion_comparison/sim2real/). 비선형 모델은 미채택.
- 원본 실험 폴더는 이동/삭제/이름 변경하지 않았다. 아래 링크만으로 찾아간다. 데이터·가중치는 로컬 산출물이며 Git 문서만으로 다른 PC에 자동 복제되지 않는다.

## results 바로 아래 디렉터리 전수 색인

크기는 하위 일반 파일의 논리 크기 합이며 파일시스템 점유량과 다를 수 있다. 이 표는 생성 시점의 스냅샷이다.

| 기존 경로 | 용도 | 파일 수 | 크기 MiB |
|---|---|---:|---:|
| [20261116_cnn_bc_evaluator_smoke](../src/f1tenth/results/20261116_cnn_bc_evaluator_smoke/) | 평가기 실행 점검;주행 성능 모델 아님 | 4 | 0.0 |
| [20261116_cnn_bc_speed_pilot](../src/f1tenth/results/20261116_cnn_bc_speed_pilot/) | CNN 소규모 학습 점검;최종 모델 아님 | 6 | 2.4 |
| [20261116_cnn_bc_v8_lidar](../src/f1tenth/results/20261116_cnn_bc_v8_lidar/) | v001 LiDAR-only 전체 학습 원본 | 7 | 2.4 |
| [20261116_cnn_bc_v8_lidar_development](../src/f1tenth/results/20261116_cnn_bc_v8_lidar_development/) | v001 LiDAR-only 23트랙 개발 평가 | 26 | 2.0 |
| [20261116_cnn_bc_v8_lidar_validation230](../src/f1tenth/results/20261116_cnn_bc_v8_lidar_validation230/) | v001 LiDAR-only 확대평가228/230 | 233 | 20.2 |
| [20261116_cnn_bc_v8_speed](../src/f1tenth/results/20261116_cnn_bc_v8_speed/) | v001 차속 CNN 전체 학습 원본;모델6 복사본의 출처 | 7 | 2.4 |
| [20261116_cnn_bc_v8_speed_development](../src/f1tenth/results/20261116_cnn_bc_v8_speed_development/) | v001 차속23트랙 개발 평가 | 27 | 2.7 |
| [20261116_cnn_bc_v8_speed_validation230](../src/f1tenth/results/20261116_cnn_bc_v8_speed_validation230/) | v001 차속 확대평가230/230 | 234 | 20.9 |
| [20261116_expert_routes_23maps](../src/f1tenth/results/20261116_expert_routes_23maps/) | 전문가 기준선·실제 궤적·지도 위 속도색 시각화 | 4 | 3.9 |
| [20261116_rl_core_validation](../src/f1tenth/results/20261116_rl_core_validation/) | PPO/SAC 구현 smoke;학습된 주행 성능 아님 | 7 | 0.0 |
| [bc_centerline_curve_eval_desktop_20261113](../src/f1tenth/results/bc_centerline_curve_eval_desktop_20261113/) | 곡률속도 전문가의 desktop 폐루프 평가 | 6 | 0.0 |
| [bc_centerline_curve_v8_lta08_20261113](../src/f1tenth/results/bc_centerline_curve_v8_lta08_20261113/) | 초기8m/s LiDAR-only BC 실험 | 74 | 549.1 |
| [bc_centerline_curve_v8_lta08_speedinput_20261113](../src/f1tenth/results/bc_centerline_curve_v8_lta08_speedinput_20261113/) | 차속 포함115000샘플 전문가 데이터 및 초기 MLP;CNN 학습 데이터 출처 | 56 | 535.1 |
| [bc_centerline_curve_v8_lta08_speedinput_dagger_20261113](../src/f1tenth/results/bc_centerline_curve_v8_lta08_speedinput_dagger_20261113/) | 초기 BC 복구 데이터 보강 실험 | 55 | 565.7 |
| [bc_centerline_curve_v8_lta08_speedinput_dagger_shanghai_20261113](../src/f1tenth/results/bc_centerline_curve_v8_lta08_speedinput_dagger_shanghai_20261113/) | Shanghai 추가 복구 데이터·재학습 실험 | 78 | 1037.5 |
| [bc_centerline_curve_v8_lta08_speedinput_daggerall_20261113](../src/f1tenth/results/bc_centerline_curve_v8_lta08_speedinput_daggerall_20261113/) | 다중맵 BC 복구 보강;Shanghai 실패 이력 | 43 | 957.2 |
| [bc_centerline_curve_v8_lta08_speedinput_montrealbalanced_20261113](../src/f1tenth/results/bc_centerline_curve_v8_lta08_speedinput_montrealbalanced_20261113/) | Montreal 균형 보강 BC 실험;개별 JSON으로 결과 확인 | 48 | 623.9 |
| [bc_centerline_montreal_curve_v8_speedinput_extra_20261113](../src/f1tenth/results/bc_centerline_montreal_curve_v8_speedinput_extra_20261113/) | Montreal 추가 전문가 데이터 | 2 | 99.3 |
| [bc_centerline_v1](../src/f1tenth/results/bc_centerline_v1/) | 이전 기준 BC 데이터·모델 이력 | 74 | 549.1 |
| [imitation](../src/f1tenth/results/imitation/) | 팀 공통 번호 기반 모델·실험 디렉터리;아래 상세 참조 | 308 | 113.2 |

## 번호 기반 모델과 원본 연결

| 기존 폴더 | 출처·용도 | 우선 확인 파일 |
|---|---|---|
| `imitation/2_bc_mlp_4mps_verified_1080pts_1frame_realtest_20261110` | 팀 기존 모델2;4m/s MLP | `sim2real/actor.pt`,obs scale,backup |
| `imitation/5_bc_cnn_6mps_dagger_avgpool4_270pts` | 팀 기존 모델5;6m/s CNN | `sim2real/driving_policy.ts` |
| `imitation/6_20261116_bc_cnn_v8_speed` | HJ-IL-v001 기준;v002 진단 추가 | 루트 `20261116_provenance.json`, `sim2real/actor.pt` |
| `imitation/7_20261116_bc_fusion_comparison` | HJ-IL-v003;3개 후보,모델6 유지 | `sim2real/20261116_comparison.json`,각 후보 manifest/history |

모델6의 원본 학습은 `results/20261116_cnn_bc_v8_speed/`,230회 평가는 `results/20261116_cnn_bc_v8_speed_validation230/`에 있다. 복사본을 다른 학습 모델로 세지 않는다.

## 모델6/7 내부 실험 위치

폴더 배치가 서로 다른 기존 이력을 그대로 적는다. `sim2real` 아래에 있는 진단 폴더를 위로 이동하지 않는다.

| 모델 | 상대 경로 | 내용·상태 |
|---|---|---|
| 6 | `20261116_three_laps/` | 기존23맵 연속3랩45/46 |
| 6 | `20261116_spatial21/` | 기존3맵 지속 이상치7/9 |
| 6 | `20261116_dropout21/` | 기존3맵 짧은dropout9/9 |
| 6 | `sim2real/20261116_shanghai_diagnosis_{clean,spatial,three_laps}/` | 같은시드 대조·마지막10초 입력 계측 |
| 6 | `sim2real/20261116_shanghai_diagnosis.{json,png}` | 진단 요약·지도 위 속도색 주행선 |
| 6 | `sim2real/20261116_shanghai_all_lap_diagnostic/` | 전체3랩 상태·입력;`20261116_lap_comparison.{json,png}` |
| 6 | `sim2real/20261116_cuda_training_smoke/` | GPU256샘플1epoch;배포 모델 아님 |
| 7 | `sim2real/20261116_{linear_speed,nonlinear_speed,nonlinear_lidar}/` | 각 후보 학습 manifest/history/actor/source backup |
| 7 | 각 후보의 `20261116_{clean,spatial,three_laps,development23}/` | 후보별4종 평가·JSONL·궤적 |
| 7 | `sim2real/20261116_status.json` | 학습·Shanghai 자동 실행 상태;전체23평가는 각후보 summary로 확인 |
| 7 | `sim2real/20261116_*_*.log` | 학습·평가 로그;일부 별도 평가 로그는 세션 출력에만 존재 |

중괄호는 실제 이름들을 압축해서 표시한 것이며 이름에 중괄호가 들어가는 폴더는 없다.

## 파일 형식 읽는 법

| 형식 | 의미 |
|---|---|
| `*_manifest.json` / `*_evaluation.json` | 데이터/모델 hash,설정,seed,장치,평가 조건 |
| `*_history.json` | epoch별 학습·검증 손실;완주 결과 아님 |
| `*_summary.json` / `*_episodes.jsonl` | 전체 요약 / 에피소드별 완주·충돌·timeout·경로 |
| `*_trajectories/*.npz` | 전체 XY·실제속도·명령;columns로 단위 확인 |
| `*_diagnostic.npz` | 행동 전 상태·정확한 정책 입력·교란 전 scan;기본 궤적의 행동 후 시점과 구분 |
| `*_expert_trajectories.npz` | 전문가 기준선과 실제 주행선;offset 배열로 개별 주행 구분 |
| `*.pt` / `*.ts` / `*_scale.pkl` | Python 정책 / TorchScript / 외부 정규화. 서로 바꿔 쓸 수 없음 |
| `*_sources/` | 해당 학습 실행 당시 코드 복사본 |
| `*.png` | 지도 위 주행선과 속도색;원시 데이터는 NPZ로 보존 |

## 이후 유지 방법

새 개선마다 버전 표에 변경·결과·판정을 추가하고 이 색인에 원본 학습→평가→배포 후보 연결을 추가한다. 실패/파일럿/기준 모델을 구분하고, 추가 경로는 기존 팀 규칙을 따른다. main 작업과 병합 시 충돌을 줄이기 위해 이 hj 전용 문서로 관리하며 기존 팀 폴더나 README를 재배치하지 않는다.
