# 2026-2 RC카 자율주행 — IHJ 최종 정리 (team2, 2026-12-31)

조교 기본 코드는 넣지 않았다. 여기에는 **우리가 실차에서 알아낸 것과 우리가 만든 코드**만 있다.

> 본선(4위)에서 실제로 쓴 모델은 팀원의 R19s다. 그 방법은 branch `research/final-k9map-20261215`의 `final_k9map/`(배포 `deploy/RACE.md`, 실차 분석 `review/field_20261216/`)에 있다. 이 폴더는 예선 1위 K9 방법과 결선용 F 모델 시도를 다룬다.

## 읽는 순서
1. `LESSONS.md`: 핵심. 실차와 시뮬의 차이, 학습 방법, 룰, 하지 말 것.
2. `docs/`: LESSONS의 근거 원문.
   - `realgap_real_vs_sim.md`: 실차와 시뮬 랩 차이 분석
   - `sysid_from_bags.md`: bag으로 조향·지연·속도 식별
   - `K_method_recipe.md`: 예선 모델 K9를 만든 단계별 레시피
   - `lidar_sees_floor.md`: 제동·가속 때 LiDAR 인공물
   - `plant_R8.md`: 실차에 맞춘 시뮬 차량 모델
   - `distill_on_real_scans.md`: 실차 스캔 증류 계획
   - `ppo_97p.md`: PPO 시도 결과
3. `code/`: 참고용 코드. **그대로는 돌지 않는다.**
   - 원래 repo 경로 구조를 그대로 유지했고, 일부 파일에 절대 경로(`/home/rtoslab/...`)가 박혀 있다.
   - Claude에게 읽혀서 새 환경에 맞게 옮기는 용도다.
   - 결선 파이프라인 진입점은 `code/.local/hj/261215/finalmap/F1/`(f1_bound → f1_tline → f1_teacher → f1_dagger → f1_sac → f1_judge)이다. 나머지는 이것들이 import하는 모듈이다.
   - `code/car_node_vs_TA_baseline.patch`: 실차 ROS 노드(`f1tenth_stack`)를 조교 원본(커밋 9e039905)과 비교한 변경분이다. 실제로 쓴 코드는 branch `hj/deploy-88e`에 있다.
4. `model/final_F68_follow_short_847stop8w.ts`: 차·노드가 제대로 동작하는지 확인하는 용도.
   - 결선 트랙 전용 모델이라 다른 트랙에서 잘 달릴 거라고 기대하면 안 된다.
   - 입력: [1, 4320] = 4프레임 × 1080빔 LiDAR(10 m에서 자름)를 펼친 것. 프레임 순서와 전처리는 patch의 policy 입력 코드를 볼 것. 상태 없는 TorchScript.
   - 출력: [조향 rad, 속도 m/s], 조향 ±0.48, 속도 1.1–8.0.
   - 낮은 속도 상한(예: 2–3 m/s)과 바퀴를 띄운 상태부터 시작한다.

## 실차 데이터 (`realcar_data_2026.tar.gz`, 64 MB → 풀면 240 MB)
`tar xzf realcar_data_2026.tar.gz` → `realcar_data/`: ROS 2 bag(sqlite3 .db3). 토픽은 /scan, /odom, /drive, /sensors/core(vesc), /agent/*(정책 출력).

| 폴더 | 내용 |
|---|---|
| `final_track/hj1216_F62_lim8_2214` | 결선 트랙 기준 주행. 5랩, 11.0–11.8 s. realgap 분석의 기준 |
| `final_track/hj1217_F68_solo_lim8_0228` | 4랩 무접촉, 11.4–11.9 s |
| `final_track/hj1217_F66_solo_lim8_0231` | 11.2–11.4 s. 5랩째 헤어핀1 진입에서 벽 접촉(새 배터리). 실패 사례 |
| `final_track/hj1217_F65_solo_lim8_gain4000_0019` | erpm gain 4000 시도. 실패 사례 |
| `final_track/hj1216_runlog.txt` | 주행 기록 |
| `final_track_map/` | 결선 트랙 맵(SLAM) |
| `calib/` | 11/19 캘리브레이션 bag(정지, 거리 시험). odom·vesc만 있음 |
| `opp_scan/` | 상대차(조교차)를 0.5–3 m, 여러 각도에서 정지 상태로 찍은 스캔(폴더 이름 = 거리·각도) + 분석 스크립트 |

데이터 주의: `/odom`과 `/sensors/core`에서 값이 전부 0인 메시지를 걸러낼 것. 실제 속도 ≈ 1.1 × erpm/3350 [우리 차].
