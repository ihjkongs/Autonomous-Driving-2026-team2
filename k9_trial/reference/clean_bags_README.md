# K9 예선 모델 실차 bag — 충돌 없는 구간만 (12/8, 노드 8/4/7)

K9 TS `driving_policy_99d_K9_A7_0039m_off.ts`(sha256 37fd9e5e…)를 노드 상한 8 · 가속 4 · 감속 7, 제한기 on으로 달린 한 번의 주행(19:40:44 l → 19:44:40 s)이다.
녹화가 19:43:28–19:43:39에 10.7 s 끊겨 bag이 둘로 나뉘었다. 차는 그동안에도 멈추지 않았다.
그 주행에서 **장애물 접촉이 있던 13·14바퀴는 뺐다**. 녹화 공백 뒤 **5 직선2**(아랫 직선) 끝에 장애물을 일부러 놓았고, 차가 부딪히고 지나갔다.

| bag | 시각 (KST) | 길이 | 들어 있는 바퀴 | 크기 |
|---|---|---|---|---|
| `hj1208K_K9_847_1939_full` | 19:39:51 – 19:43:28 | 217.5 s | 정지 대기 → l(19:40:44) → 출발 부분랩 → 완주 1–10랩 (15.62, 15.42, 15.5, 15.57, 15.47, 15.48, 15.47, 15.62, 15.62, 15.41 s) → 11랩 앞부분 | 71.0 MB |
| `hj1208K_K9_847_1943_until_lap13` | 19:43:39 – 19:44:10 | 30.8 s | 11랩 뒷부분 → 완주 12랩 (15.51 s). 13랩 시작(랩 선 통과)에서 끝, 약 6 m/s로 달리는 중 | 10.9 MB |

- 랩 시간은 Q 지도 위치 추정(floc)과 같은 랩 선(구간 **1 직선1** 안)으로 잰 값이다. 기록 페이지의 바퀴별 표와 같다.
- 두 bag 모두 LiDAR 최소 거리는 0.13 m 이상이다(헤어핀 벽 쪽). 접촉 이벤트는 없다.
- 트랙 위치 이름은 예선 지도 공식 구간 1–8을 따른다: 1 직선1(윗 직선) → 2 헤어핀1 → 3 헤어핀2 → 4 헤어핀3 → 5 직선2(아랫 직선) → 6 헤어핀4 → 7 헤어핀5 → 8 헤어핀6 (그림 `qual_sections.png`, 정의 `qual_sections.json`).
- 설정 근거: 1939 bag 안 `/rosout` launch 줄(19:40:40) `speed_limit=8.00, acceleration=4.00, deceleration=7.00, enable_speed_limiter=True`, `/parameter_events` 같은 값, `/drive` 기울기 +4.05/−6.95. 1943은 launch 줄이 없지만 노드 스캔 번호가 공백 동안 이어진다(재시작 없음).

## 어떻게 잘랐나
- 원본(`rc_backup/bags/hj1208K_K9_lim8_847_1939`, `hj1208K_K9_lim8_847____1943`)은 읽기만 했다. sqlite로 사본을 만든 뒤 사본에서만 범위 밖 메시지를 지웠다.
- 1939는 지운 것이 없다(bag 전체). 1943은 bag 수신 시각 1796726649969001000 ns(13랩 시작) 뒤 메시지를 지웠다. `/tf_static`은 남겼다.
- 남은 메시지는 원본과 바이트 단위로 같다(표본 검사 불일치 0). metadata.yaml은 파일 이름·시작 시각·길이·메시지 수만 고쳤다(rosbag2 v4, sqlite3, ROS 2 foxy).
- 다시 만들기: `python3 cut_bags.py` (결과 `cut_result.json`).

## 쓰는 법
```
ros2 bag info hj1208K_K9_847_1939_full
ros2 bag play hj1208K_K9_847_1939_full
```
토픽: `/scan`, `/agent/prediction`(모델 원출력), `/drive`(제한기 뒤 명령), `/agent/nominal_command`, `/agent/command_preview`, `/commands/motor/speed`, `/commands/servo/position`, `/sensors/core`(VESC), `/odom`, `/tf`, `/tf_static`, `/rosout`, `/parameter_events`, `/agent/control`(키보드) 등.

## sha256
```
07f6aa7c36cfb5a5df2beba63cf2cce7346e599c85b57bfe3c9180c3b461f50c  hj1208K_K9_847_1939_full/hj1208K_K9_847_1939_full_0.db3
62e413f7c71ebb96e760ac43105bae01c58e52cbe1ee189da3e1849ec217e6b6  hj1208K_K9_847_1943_until_lap13/hj1208K_K9_847_1943_until_lap13_0.db3
```
