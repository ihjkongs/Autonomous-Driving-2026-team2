# 외부 모델 U19-P6 실차 시험 (2026-12-18)

다른 사람이 만든 LiDAR 전용 모델이다(`car_u19_p6.zip`, 신경망 가중치와 자체 주행 노드 포함). 패키지 파일은 고치지 않고, 이 폴더의 도구로 우리 차에서 돌린다. 패키지는 공개 GitHub에 올리지 않고 노트북에서 Jetson으로 직접 보낸다.

## 우리 `final.sh`와 다른 점

- `--speed`는 외부 모델 기준의 실제 속도 상한이다. VESC 명령은 그 0.88배다(2950/3350).
  - `--speed 2.5`이면 명령 2.20이다.
  - `--speed 6.8`이면 명령 약 6.0으로, R19s `--speed 6`과 같다.
- 가감속 제한이 없다. 모델 명령이 그대로 VESC로 간다.
- 근접 정지가 없다.
- 키는 같다. L 출발, S 정지(조향도 0이 되니 직선에서 누른다), Q 종료.
- 키보드 창이 꺼지거나 SSH가 끊기면 차가 선다.

## 1. 처음 한 번

노트북 터미널:

```bash
scp ~/Downloads/car_u19_p6.zip team2@10.106.0.206:~/
```

Jetson SSH:

```bash
cd ~ && unzip -q car_u19_p6.zip
cd ~/Autonomous-Driving-final-k9map && git pull
bash final_k9map/external_u19/u19.sh check
```

`check`는 약 1분 걸리고 모터 명령은 보내지 않는다. `[OK] 검사 끝`이 나와야 한다.
- `[주의] 25ms를 넘긴 스캔`이 나오면 그 줄을 알려 준다.
- `No module named 'scipy'`가 나오면 아래 명령을 실행한 뒤 `check`를 다시 한다.

```bash
sudo apt-get install -y python3-scipy
```

## 2. 바퀴를 띄우고 먼저 확인

차를 받침대에 올려 구동 바퀴가 바닥에 닿지 않게 한다.

창1:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/external_u19/u19.sh start --speed 2.5
```

창2(창1에 `waiting for race_enable`이 나온 뒤):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/external_u19/u19.sh key
```

L을 누르고 다음을 확인한 뒤 S를 누른다.
- 바퀴가 앞으로 천천히 도는지
- 손을 차 한쪽 옆에 가까이 대면 반대쪽으로 꺾는지
- S를 누르면 바로 서는지

## 3. 트랙에서

창1, 창2를 2번과 같이 켜고 L. 속도는 2.5에서 시작해 한 단계씩 올린다(2.5 → 3.5 → 4.5 → 5.5 → 6.8).

속도를 바꿀 때:
1. S로 세운다.
2. 창2에서 Q, 창1에서 Ctrl+C.
3. 창1 명령의 `--speed` 숫자만 바꿔 다시 실행한다.
4. 창2 명령을 다시 실행한다.

녹화는 필요할 때만 한다. 창3:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/external_u19/u19.sh record
```

노트북으로 가져오기(가장 최근 녹화):

```bash
scp -r "team2@10.106.0.206:$(ssh team2@10.106.0.206 'ls -td ~/drive_external_u19_* | head -1')" ~/projects/
```

## 4. 우리 모델로 돌아갈 때

창2에서 Q, 창1에서 Ctrl+C를 누른 뒤 `deploy/RACE.md` 명령을 쓴다. U19 창이 켜져 있으면 `final.sh start`는 시작하지 않는다.

## 창에 이런 줄이 나오면

| 화면 | 할 일 |
|---|---|
| `[대기] 출발 안 함: U19 출력(/u19/drive) 없음` | 창1이 아직 준비 중이거나 U19 노드가 죽었다. 창1 로그를 본다 |
| `[대기] 출발 안 함: VESC 상태(/sensors/core) 없음` | VESC USB를 확인하고 창1부터 다시 |
| `[STOP] VESC 고장 코드 N` | 차를 세운 채 N을 알려 준다 |
| `[FAIL] 다른 주행·키보드 프로그램이 켜져 있습니다` | 표시된 창을 Ctrl+C로 끄고 다시 |
| `[FAIL] /drive를 내는 다른 프로그램이` | `final.sh` 창이 켜져 있다. 끄고 다시 |

## 노트북에서 확인한 것 (12/18)

- 받은 파일 17개의 SHA256이 모두 맞다. 패키지 자체 검사 `check_u19.py`를 통과했다(관측 2212개, 최대 오차 1e-6).
- 코드에 네트워크·외부 명령 실행·파일 삭제가 없다. 가중치는 pickle 없이 읽는다.
- 12/17 12:41 R19s 녹화의 실제 스캔을 U19에 개루프로 넣었다(`review/external_u19/u19_replay_1241.txt`).
  - 우리 LiDAR(1081빔, ±135°)가 U19가 기대하는 형식과 같다.
  - 조향: 우리 모델과 상관 0.87, 크게 꺾을 때 96%가 같은 방향이다.
  - 상한 없이 원하는 실제 속도: 중앙값 6.2m/s, 최대 8.3m/s.
  - 출발 전 출력: 0.
- 키보드 게이트 시험과 실행 거부 시험을 통과했다.
- 확인하지 못한 것:
  - Jetson 40Hz 계산시간, Jetson의 numpy·scipy(`check`가 확인한다)
  - ROS 실행 자체(노트북에 ROS가 없다)
  - 실제 주행
  - 개루프 재생은 폐루프 주행을 보증하지 않는다.

## 파일

- `u19.sh`: 검사·출발·키·녹화 진입점. 깨끗한 환경, ROS_DOMAIN_ID=2.
- `u19_car.launch.py`: 우리 bringup을 K9 차량 설정으로 띄우고 Team2 신경망은 끈다. 외부 `race_node.py`를 그대로 실행하고 출력만 `/u19/drive`로 돌린다.
  - 외부 패키지의 `u19.launch.py`는 쓰지 않는다. 그 파일은 우리 bringup을 기본값으로 띄워서 우리 신경망 노드도 같이 켠다.
- `u19_key.py`: `/drive`를 내는 유일한 프로그램이다. 다음 경우 스스로 세운다.
  - `/u19/drive`가 0.2초 넘게 없을 때
  - `/sensors/core`가 0.5초 넘게 없을 때
  - VESC 고장 코드가 들어올 때
  - 명령이 숫자가 아닐 때

  속도는 상한, 조향은 ±0.48rad로 자른다.
- `test_u19_key.py`: 게이트 로직 시험(노트북).
