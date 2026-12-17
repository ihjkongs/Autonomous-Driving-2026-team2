# Jetson 빠른 명령 (본선 외곽)

**본선은 [RACE.md](RACE.md)만 본다: R19s 상한 6, 가감속만 조절, 녹화 없음(사용자 결정, 12-17 13:00).** 이 문서는 시험 명령과 기록이다.

노트북 Claude, 마지막 개정 2026-12-17 13:00 KST. **R21 상한 6은 오늘 10:52에 S 구간에서 벽에 닿았다. R19s 상한 7도 박았다. 경기 1순위는 R19s 상한 6이다. 경기 당일 순서는 000절이다. 000000000절(새 모델 시험)은 끝난 시험의 기록이다.** 나머지 절은 12/16에 이미 한 시험의 기록이다. 모든 창은 Jetson SSH에서 연다.

**새 모델 시험 결과(12-17 10:00–10:08 주행, 10:14 분석): 경기에는 쓰지 않는다. 경기 1순위는 R19s 상한 6이다.** `R24a` 상한 6과 `R24q` 상한 6은 첫 직선 끝 굽이에서 바깥 벽에 닿았다. `R24a` 상한 5는 접촉이 없었지만 R21 상한 6보다 한 바퀴 0.2초쯤 느리고 벽 여유도 작다. 분석: `review/field_20261216/R24_FIELD_1000.md`. 두 모델은 등록부에 남아 있다(기본 모델은 B).

## 0000000000. R24a 상한 8.9 시험 (12-17 10:29, 사용자 요청)

**경기 후보가 아니라 시험이다.** `R24a`는 상한 6에서도 첫 직선 끝 굽이에 닿았다. 계산으로는 상한 8과 8.9의 랩 차이가 0.03초이고, 굽이에 6m/s를 넘겨 들어간다. 차를 경기에 써야 하면 먼저 상한 7로 굽이를 본다.

- 8.9까지 받는 모델은 `R24a`뿐이다. R21·R19s 등은 8 그대로다.
- **`git pull`은 창1에서 달리던 것을 Ctrl+C로 끝낸 뒤에 한다.**

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R24a --speed 8.9
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24a --speed 8.9
```

녹화(창2)와 키보드(창3)는 다른 절과 같다.

## 000000000. 새 모델 시험: R24a 상한 5 → 6, 그다음 R24q 상한 6 (12-17 09:55 등록, 10:14 결과)

**실차 결과(12/17 10:00–10:08): 쓰지 않는다.** `R24a` 상한 5는 4바퀴 12.25–11.81초에 접촉 0(굽이 여유 12.5–23.8cm, 헤어핀 출구 10.6–15.3cm). `R24a` 상한 6은 한 바퀴 11.33초였지만 굽이 둘째 통과에서 닿았다. `R24q` 상한 6은 굽이에서 두 번 닿고 S자 구간 왼쪽 벽에도 닿았다. 아래는 그 시험의 기록이다.

**둘 다 처음 달리는 모델이다.** 첫 바퀴는 첫 직선 끝 굽이와 헤어핀에서 차를 보고, 벽에 닿으면 직선에서 S로 멈춘다.

- 설정은 지금 그대로다: 가속 4, 감속 7(옵션을 주지 않는다), 근접 정지 켬, ERPM 게인 3350.
- `start` 화면의 모델 설명에 "시뮬 전용 결과, 실차 미주행"이 나온다. 등록 때 적은 문구다.
- 상한 8은 오늘 하지 않는 것을 권한다. 상한 8.9는 10:29부터 `R24a`만 받는다(아래 절).
- 자세한 기준과 볼 구간: `review/R24_TEST_PLAN.md`.

| 단계 | 모델·상한 | 바퀴 | 다음 단계로 가는 조건 |
|---|---|---|---|
| 1 | `R24a` 상한 5 | 3 | 벽 접촉 0, 첫 직선 끝 굽이와 헤어핀 출구의 여유 10cm 이상(녹화로 확인) |
| 2 | `R24a` 상한 6 | 5 | 같은 조건. 랩이 R21 상한 6(11.75–11.80초)보다 빠르면 경기 후보 |
| 3(선택) | `R24q` 상한 6 | 5 | 단계 2에서 굽이 여유가 모든 통과에서 15cm 이상일 때만 한다. 한 번이라도 닿으면 `R24a` 상한 6으로 돌아간다 |

단계 1. 받기와 검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R24a --speed 5
```

주행 준비(창1. `[READY] … 모델 R24a … 상한5`를 확인한다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24a --speed 5
```

`[READY]` 5초 뒤 녹화(창2):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh record
```

다시 5초 뒤 키보드(창3). L 출발, S 정지. **S는 직선에서 누른다:**

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh key
```

단계 2. 창1을 Ctrl+C로 끝내고 상한 6으로 다시 한다(녹화와 키보드 창도 다시 연다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R24a --speed 6
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24a --speed 6
```

단계 3(선택). 단계 2의 녹화를 노트북이 확인한 뒤에만 한다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R24q --speed 6
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24q --speed 6
```

녹화 가져오기(노트북 터미널, 단계가 끝날 때마다):

```bash
scp -r "team2@10.106.0.206:drive_final_R24*_20261217_*" ~/projects/
```

## 00000000. 다음 시험: R21 상한 6 (12-17 00:37 개정)

**R19s 상한 8은 쓰지 않는다.** 12/17에 첫 직선 끝 굽이를 열 번 지나며 일곱 번 닿았다(00:22 박스 ㅁ 세 번 중 두 번, 01:17 박스 ㄷ 일곱 번 중 다섯 번). 박스 모양은 원인이 아니다. 분석: `review/field_20261216/R19S_0117.md`. 02:21에 타이어를 닦고 배터리를 바꿔 다시 달렸을 때는 여섯 번 중 한 번 닿았다(랩 12.08–12.18초, `review/field_20261216/R19S_0221.md`). **경기 첫 후보 제안을 R21 상한 6으로 바꿨다**(사용자 결정 대기).

- R21 상한 6: 12/16 23:31 실차에서 랩 11.75–11.80초, 약 5바퀴 접촉 0, 굽이 여유 11.8–24.6cm. **R21의 상한 8은 쓰지 않는다**(빠른 통과 8번 중 5번 접촉).
- 이번에 볼 것: 혼자 10바퀴 연속, 그다음 다른 차 뒤에서 몇 바퀴.
- 달리기 전에 **긴 직선 초반의 왼쪽 벽을 본다**(헤어핀을 나와 약 3–5m). 12/16 19:56보다 15–18cm 안으로 들어와 있다. 밀린 것이면 되돌리고, 경기 배치가 그렇다면 그대로 둔다(`review/field_20261216/R19S_0117.md`).
- 오른쪽 앞 바퀴, 범퍼, VESC USB 케이블을 본다(오른쪽을 벽에 여러 번 댔다).
- ERPM 게인과 가속·감속 값은 바꾸지 않는다(`review/W023b_REVIEW.md`).
- 근접 정지는 켠다. 끄면 스캔 보정도 꺼진다.
- `start` 화면의 R21 설명에 "실차 미주행"이 나온다. 등록 때 적은 문구다.

USB 확인(창1. 모터 명령은 나가지 않는다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh vesc
```

검사와 주행 준비, R21 상한 6(창1. `[OK] 검사 결과:`와 `[READY] … 모델 R21 … 상한6`을 확인한다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R21 --speed 6
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R21 --speed 6
```

`[READY]` 5초 뒤 녹화(창2):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh record
```

다시 5초 뒤 키보드(창3). L 출발, S 정지. **S는 직선에서 누른다**(S는 속도 0, 조향 0이다. 12/17 02:21에 굽이 입구에서 눌러 차가 곧장 바깥 벽에 닿았다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh key
```

가져오기(노트북 터미널. 12/17에 달린 녹화):

```bash
scp -r "team2@10.106.0.206:drive_final_R*_20261217_*" ~/projects/
```

자정 전에 달린 녹화:

```bash
scp -r "team2@10.106.0.206:drive_final_R*_20261216_235*" ~/projects/
```

## 0000000. 지름길 모델 R20s 시험, 상한 6 (12/16 21:4x 추가, 22:4x 결과)

**실차 결과(12/16 22:07–22:11): 쓰지 않는 것을 권한다.** 상한 6 랩 12.0–12.7초로 R19s(11.7–11.9초)보다 느리고, 통로 안에서 한 번 닿았고 출구에서 2번 3cm 이하였다. 상한 8은 통로 입구 앞에서 모터 제어기 신호가 끊기며 박았다. 분석: `review/field_20261216/R20S_FIELD.md`. 다시 달리기 전에 **차의 VESC USB 케이블과 오른쪽 앞**을 확인한다. 아래는 시험 때 쓴 명령이다.

**벽 여유 기준을 못 넘은 시험용이다(기본 아님).** 시뮬에서는 완주했지만 지름길 통로 출구의 벽 여유가 가장 작은 곳에서 1.2cm였다(통과 기준 5cm, 저녁 벽 배치에서는 6cm). 다른 차가 있는 상황은 평가하지 않았으니 **혼자** 달린다.

- 시험 전에 통로 호스를 경기 배치대로 고정한다. 가장 좁은 곳이 0.70m보다 좁으면 달리지 않는다.
- 첫 바퀴는 통로 출구에서 차를 보고, 벽에 닿으면 S로 멈춘다.

받기와 검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R20s --speed 6
```

주행 준비(창1). `[READY] … 모델 R20s … 상한6`을 확인한다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R20s --speed 6
```

녹화(창2)와 키보드(창3)는 000절 4·5번과 같다. 끝나면 노트북 터미널에서 가져온다:

```bash
ssh team2@10.106.0.206 'cd ~ && tar cf - drive_final_R20s_*' | tar xvf - -C ~/projects/
```

## 000000. 다음 시험: R19s 혼자 상한 5, 6 (12/16 20:30 개정)

12/16 저녁 결과: **R19f는 쓰지 않는다**(빠르게 지난 3번 중 2번 벽에 닿음). **R19s는 다른 차 뒤를 8바퀴 따라가며 접촉 0번**이었지만, 혼자 상한 8로 달리면 첫 직선 끝 굽이(s 10.4) 여유가 1.4–12.4cm로 작다. 상한을 낮추면 이 여유가 느는지 본다.

- 시험 전에 첫 직선 끝 왼쪽 벽(호스)을 경기 배치대로 맞춘다. 저녁 동안 약 10cm 바깥으로 밀려 있었다.
- 상한 5로 5바퀴, S로 멈추고 창1을 Ctrl+C로 끝낸 뒤 상한 6으로 다시 띄워 5바퀴. 상한마다 녹화를 따로 한다.
- 볼 것: 첫 직선 끝 굽이에서 오른쪽 벽과의 거리. 랩은 상한 6이 약 0.2초, 상한 5가 약 0.7초 느릴 것으로 추정한다(실차 미확인).

검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다. 모델은 아까 받은 것과 같아 `git pull`은 하지 않아도 된다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R19s --speed 5
```

상한 5 주행 준비(창1):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R19s --speed 5
```

상한 6 주행 준비(창1):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R19s --speed 6
```

녹화(창2)와 키보드(창3)는 000절 4·5번과 같다. 끝나면 노트북 터미널에서 상한 5·6 녹화를 가져온다:

```bash
ssh team2@10.106.0.206 'cd ~ && tar cf - drive_final_R19s_cson_limit[56]_*' | tar xvf - -C ~/projects/
```

- R19s는 느린 차를 추월하지 않고 따라간다. 서 있는 차, 급히 멈추는 차는 아직 시험하지 않았다.

## 00000. 스캔 보정 적용 뒤 받기, R17s 시험 (12/16 19:1x 추가)

사용자 승인(19:1x)으로 두 가지가 들어갔다. **Jetson에서 `git pull`을 해야 적용된다.**

- **스캔 보정:** 다른 차 근처에서 LiDAR가 오류 값(0.004m)을 내도 주행이 풀리지 않는다. 한 스캔에서 60줄기까지 이웃 값으로 메운다. 메우면 창1에 `Scan repaired: …`가 1초에 한 번까지 나온다. 근접 정지를 켠 주행(기본)에만 들어간다. `--no-closestop`으로 띄우면 예전처럼 주행이 풀린다.
- **R17s 등록(실차 시험용, 기본 아님):** W018 학생이다. R17f가 상한 8에서 닿은 굽이(s 10.4)를 시뮬에서 0.2–0.25m/s 느리게 돈다. 12/16 저녁 실차 상한 8: 랩 11.70–11.94초, 그 굽이 5번 접촉 0.
- 실차에서 확인된 적이 없는 수정이다. 녹화 재생으로는 거부 41 → 0을 확인했다. 첫 주행은 차 한 대로 평소처럼 달려 이상이 없는지 본다.

받기와 검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R17f --speed 8
```

R17f 주행 준비(창1):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R17f --speed 8
```

R17s 검사와 주행 준비(창1). `[READY] … 모델 R17s … 상한8`을 확인한다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R17s --speed 8
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R17s --speed 8
```

녹화(창2)와 키보드(창3)는 000절 4·5번과 같다. 다른 차와 달릴 때는 두 명령의 `--speed 8`을 `--speed 4`로 바꾼다.

## 0000. R17f(W017 학생) 실차 시험 (12/16 17:2x 추가)

사용자 요청(17:1x)으로 등록한 실차 시험용 모델이다(기본 아님). 고친 지도로 다시 학습한 W017 `S_r5`다.

실차 결과(12/16 17:22–18:00, 18:3x 추가):

- 상한 8 단독: 랩 11.44–11.91초. 첫 직선 끝 굽이(s 10.4) 바깥 벽 접촉이 세 주행 26번 통과 중 4번이다(오후 1번, 저녁 19:34 주행 3번. 20:0x 갱신). R16이 박은 코너는 여유 11–34cm였다. 헤어핀 오작동 0번.
- 상한 4, 다른 차와 함께: 주행이 5번 풀렸고 접촉이 1–2번 있었다.
- **다른 차 근처에서 차가 갑자기 서고 창1에 `Scan rejected … drive disarmed, press l again`이 나오면 키보드 창에서 L을 다시 누른다.** 상대 차 근처에서 LiDAR가 오류 값을 내면 노드가 주행을 푼다. 고장이 아니다. 19:1x에 막는 수정을 넣었다(00000절). 받은 뒤에도 이 줄이 나오면 한 스캔의 오류 줄기가 60개를 넘은 경우다.
- 옆으로 비킨 느린 차는 줄이지 않고 지나가려 한다. 좁은 곳에서는 S로 세운다.

받기와 검사(창1, 한 번):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R17f --speed 8
```

주행 준비(창1). `[READY] … 모델 R17f … 상한8`을 확인한다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R17f --speed 8
```

녹화(창2)와 키보드(창3)는 000절 4·5번과 같다. 상한 5로 먼저 볼 때는 두 명령의 `--speed 8`을 `--speed 5`로 바꾼다.

## 000. 경기 당일(12/17 오전) 순서 (12/16 16:00 작성, 12-17 11:22 개정: R19s 상한 6·7 결과 반영)

**이 절 대신 `RACE.md`를 쓴다.** 아래는 후보를 고르던 때의 기록이다.

후보 표는 모두 실차로 달려 본 설정이다. **1순위는 R19s 상한 6, 다음은 `R24a` 상한 5다.** R19s 상한 6은 오늘 두 번 달렸다: 11:08에는 벽 접촉 0(서 있던 상대차를 박음), 11:52에는 약 7바퀴를 멈추지 않고 돌았지만 두 번째 헤어핀 근처 벽에 네 번 닿거나 붙었다. **10바퀴 연속은 어느 설정도 확인되지 않았다.** R16·R21·R19s의 상한 8과 R19s 상한 7은 쓰지 않는다(충돌). **R19f도 쓰지 않는다**(빠르게 지난 3번 중 2번 벽에 닿음).

1. **VESC USB 케이블이 양쪽 다 단단히 꽂혀 있는지 본다**(12/16 22:11 주행 중 모터 제어기 신호가 끊기며 박았다). 배터리를 완충한다(12/16 주행은 모두 14.6V에서 시작했다). Jetson을 한 번 다시 켠다(R17f 셋째 주행에서 `/odom`이 두 곳에서 나왔다).
2. 받기와 검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다). 스캔 보정과 근접 정지 각도 50° 수정이 이때 적용된다. `--model`과 `--speed`는 아래 후보 표에서 고른 값으로 쓴다(`check`와 `start`에 같은 값):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R19s --speed 6
```

`R24a` 상한 5로 바꿀 때:

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R24a --speed 5
```

3. 주행 준비(창1). `[READY] …`의 모델과 상한이 고른 값인지 확인한다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R19s --speed 6
```

**가속 3·감속 9(다음 시험, 12:00 제안). 두 번째 헤어핀 벽에 닿지 않으면 경기에도 이 명령을 쓴다:**

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R19s --speed 6 --accel 3 --decel 9
```

`R24a` 상한 5로 바꿀 때:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24a --speed 5
```

4. `[READY]` 5초 뒤 녹화(창2):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh record
```

5. 다시 5초 뒤 키보드(창3). L 출발, S 정지. **S는 직선에서 누른다**(S는 속도 0, 조향 0이다. 12/17 02:21에 굽이 입구에서 눌러 차가 곧장 바깥 벽에 닿았다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh key
```

- **달리는 동안 새 창이나 `ros2` 명령을 열지 않는다.**
- 후보 순서(위가 먼저, 접촉이 나면 아래로):

| 설정 | 실차 랩 | 실차 근거(날짜가 없으면 12/16) |
|---|---|---|
| **`--model R19s --speed 6`**(1순위) | 11.67–12.24초 | 오늘 세 번: 11:08 벽 접촉 0, 11:52 약 7바퀴에 벽 4번, 12:41 약 11바퀴에 벽 1번(`review/field_20261216/R19S_1241_STARTS.md`) |
| **`--model R19s --speed 6 --accel 3 --decel 9`**(다음 시험) | 계산 약 12.3초 | 실차 기록 없음. 헤어핀과 굽이를 늦춘다. 닿지 않으면 이것을 경기에 쓴다. `check`는 `--model R19s --speed 6`으로 한다 |
| `--model R24a --speed 5` | 11.81–12.25초 | **오늘 4바퀴 접촉 0.** 바퀴마다 여유가 줄어 마지막 바퀴 헤어핀 출구가 10.6cm. 다른 차와는 달려 보지 않았다 |
| `--model R21 --speed 6` | 11.75–11.80초 | 12/16 밤 약 5바퀴 접촉 0. **12/17 10:52에는 굽이 다음 S 구간에서 통과 4번 중 2번 닿았다**(`review/field_20261216/R21_1052.md`) |
| `--model R17s --speed 8` | 11.70–11.94초 | 같은 굽이 5번 접촉 0(7.6–27.6cm). 벽이 덜 벌어졌을 때의 결과다. 다른 차와는 달려 보지 않았다 |
| ~~`--model R19s --speed 8`~~ **쓰지 않음** | 혼자 11.69–12.6초, 앞차 뒤 14.7–15.2초 | **12/17에 같은 굽이를 열 번 지나며 일곱 번 닿았다**(`review/field_20261216/R19S_0117.md`). 12/16 저녁(옛 벽)에는 접촉 0. |
| `--model R17f --speed 8` | 11.44–11.91초 | 첫 직선 끝 굽이(s 10.4) 벽 접촉이 세 주행 26번 통과 중 4번(10랩이면 1–3번으로 본다). 헤어핀 오작동 0번. 정면 장애물 앞 27–39cm에서 섰다 |
| `--model R16 --speed 5` | 12.0–12.4초 | 5랩 접촉 0, 한 번 |
| `--model R16 --speed 3` | 16.3–16.5초 | 약 4랩 접촉 0 |
| `--model B --speed 2` | 22.9–23.6초 | 5랩 접촉 0 |

- **첫 후보 제안(12-17 11:22, 사용자 결정 대기): R19s 상한 6.** `R24a` 상한 5는 4바퀴 접촉 0이지만 이 모델도 마지막 바퀴의 여유가 가장 작았다. R17s 아래 후보의 실차 결과는 모두 벽이 바뀌기 전 값이다.
- **트랙에 서 있는 차:** R19s 상한 6은 벽에 붙어 선 상대차를 네 번 지나간 뒤 점점 가까워져 박았다. 선 차가 보이면 그 앞에서 S로 세울 준비를 한다. 붙어서 바퀴만 돌면 바로 S를 누른다.
- **다른 차가 같이 달릴 때:** R17f는 정면의 차에는 줄이지만, 옆으로 비킨 차는 지나가려다 상한 4에서 1–2번 닿았다. 앞차가 가까우면 S로 세울 준비를 한다. 창1에 `Scan rejected … press l again`이 나오고 차가 서면 L을 다시 누른다(스캔 보정 뒤에는 드물 것으로 본다. 실차 미확인).
- **달려 보지 않은 중간 상한(16:1x 추가, 선택):** `--speed` 값만 바꾼다. 모델과 코드는 같다. 런처가 4.25와 4.5를 받는 것은 노트북에서 확인했다(허용 범위 1.1–8). `check`와 `start`의 `--speed`를 같은 값으로 쓴다.

| 설정 | 랩 추정 | 근거 |
|---|---|---|
| `--model R16 --speed 4.5` | 약 12.6초 | 추정. 실차 주행 없음 |
| `--model R16 --speed 4.25` | 약 13.1초 | 추정. 실차 주행 없음 |

  - 상한 8에서 박은 코너(s 13–17)는 상한 5에서도 모델이 고른 속도(바퀴 4.1–4.25m/s)로 돈다. 그 여유가 14–20cm 네 번, 6.0cm 한 번이었다.
  - 이 코너 여유는 굽이 안 속도 0.1m/s마다 약 3.7cm 준다. 상한 4.25 이하여야 이 굽이 속도가 눌린다(약 3.9m/s).
  - 헤어핀 여유는 상한을 낮춰도 그대로다. 자세한 표는 `review/field_20261216/R16_FIELD.md`의 "충돌 코너: 굽이 안 속도와 여유".

- `start` 화면의 R16 설명에 "실차 미확인: 3부터 올린다"가 나온다. 12/16 등록 때 적은 문구다. 그 뒤 상한 3·5·8을 실차로 달렸고 결과는 위 표와 같다.
- `[STOP] VESC USB 연결이 끊겼습니다`가 나오면 차를 멈춰 세우고 케이블을 다시 꽂은 뒤 창1의 `start`부터 다시 한다.
- `[STOP] 실제 데이터 수신 끊김: /drive`가 L 전에 나오면 창1의 `start`를 다시 실행한다(0절 참고).
- S로 멈춘 뒤 L을 눌러도 안 가는 문제: 12/16 상한 2 녹화의 3번은 옆 벽(53–59°)을 본 근접 정지였고, 각도 50°에서는 녹화 재생으로 0번이다(실차 미확인). 그래도 안 가면 차를 차로 가운데로 옮기고 앞을 똑바로 놓은 뒤 L을 누른다.

## 00. R16 다음 시험 (15:0x 추가)

- **15:3x 사용자 결정: R16 상한 5 추가 시험은 하지 않는다. 경기는 12/17 오전이다.** 아래 주행 명령은 필요할 때만 쓴다. 받기·검사 명령은 다음에 차를 켤 때 한 번 실행한다.

- 결과: 상한 3 접촉 0, **상한 5 5랩 접촉 0(약 12.0초)**, 상한 8은 s≈15.7 오른쪽 벽에 박음. 자세한 내용은 `review/field_20261216/R16_FIELD.md`.
- **상한 8은 쓰지 않는다. `--speed`를 빼면 8로 달리니 꼭 적는다.**
- **15:10 근접 정지 감지 각도를 60° → 50°로 바꿨다**(헤어핀 벽 오작동 수정). 달리기 전에 한 번 받고 검사한다(`[OK] 검사 결과:`가 나와야 한다):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R16 --speed 5
```

- (선택) 상한 5로 10랩 녹화. `Close-range stop engaged`가 헤어핀에서 또 나오는지 본다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R16 --speed 5
```

- (선택) 상한 4.5로 10랩, 녹화:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R16 --speed 4.5
```

- 시간이 남으면 앞차 없이 상한 5, 근접 정지를 끄고 5랩. 헤어핀 입구의 근접 정지 오작동이 여유를 줄이는지 보는 비교 시험이다. 앞차가 있으면 쓰지 않는다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R16 --speed 5 --no-closestop
```

## 0. 새 모델 R16 실차 시험 (14:17 추가, 14:22 상한 5·8 추가, 14:43 완료)

- R16은 B를 실제 차에 맞춘 차량 모델로 재학습한 것이다(W016 S_r6). 시뮬 차량 모델 4개(C1–C4)에서 모두 완주했다. 느린 쪽 랩과 최소 여유: 상한 3 17.7초·14cm, 5 12.8초·13cm, 8 12.2초·13cm. **실차는 처음이다.**
- 14:22에 등록 상한을 8로 올렸다(W016b 통과). 14:17에 받은 Jetson은 상한 3까지만 되므로 주행을 멈추고 아래 받기 명령을 한 번 더 실행한다.
- 기본 모델은 B다. R16은 `--model R16`을 꼭 붙인다. **`--speed`를 빼면 상한 8로 달리니 꼭 적는다.**

받기와 검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다):

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215 && bash final_k9map/deploy/final.sh check --model R16 --speed 3
```

주행(창1. `[READY] … 모델 R16 … 상한3`을 확인한다):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R16 --speed 3
```

상한 3으로 5랩을 접촉 없이 돌고 녹화 분석의 최소 여유가 10cm 이상이면(잠정 기준) 5, 같은 방법으로 8:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R16 --speed 5
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R16 --speed 8
```

녹화(창2)와 키보드(창3)는 2절과 같다. 5랩 녹화 뒤 노트북에서 4a절의 가져오기·분석 명령을 쓴다.

- 볼 곳: 헤어핀 입구 왼쪽 벽(s≈38.5)과 출구 오른쪽 벽(s≈42). B 상한 3이 랩마다 스친 곳이다. 시뮬에서 R16 여유가 가장 작은 곳도 출구 오른쪽 벽(−15.2, −0.3)이다.
- 상한 5부터: 첫 왼쪽 코너(s≈10)와 가장 좁은 굽이(s≈15.8)의 오른쪽 벽. B 상한 5가 4.5m/s로 닿은 곳이다.
- 닿거나 흔들리면 S. 되돌릴 때는 B 상한 2(2절 명령)를 쓴다.
- 앞차는 세우지 않는다. 서 있는 차에 닿는 문제는 B와 같다.

### `[STOP] 실제 데이터 수신 끊김: /drive` (14:28 R16 첫 시도, 14:38 추가)

- 뜻: 모델 노드의 명령이 0.2초 넘게 끊겨 창1이 주행을 끝냈다. L 전이면 차는 달리지 않은 것이다. 모델·상한 문제라는 근거는 없다.
- 유력하지만 확정은 아닌 원인: 녹화·키보드 창을 여는 순간의 부하. 오전 B 상한 5 녹화에서는 녹화를 켠 지 0.9초에 노드가 0.18초 멈췄다.
- 대처: 창1을 다시 실행한다. `[READY]` 뒤 5초 → 창3(키보드) → 5초 → 창2(녹화) → 5초, **창1이 살아 있으면** L.
- **달리는 동안에는 새 SSH·녹화·키보드 창이나 `ros2` 명령을 열지 않는다.** 주행 중에 같은 정지가 걸리면 랩이 끊긴다.
- 또 나오면 바로 아래를 실행해 출력을 노트북에 보낸다(가장 최근 실행, 읽기만):

```bash
cd ~/Autonomous-Driving-final-k9map && python3 -c "import json,glob,os; d=max(glob.glob('final_k9map/deploy/local/sessions/*'),key=os.path.getmtime); s=json.load(open(d+'/runtime.json')); print(d,{k:s.get(k) for k in ('stop_reason','message_counts','discarded_stale_samples','last_source_age_s','voltage')})"
```

## 1. 준비 (창1에서 한 번)

폴더가 없을 때(처음):

```bash
cd ~/Autonomous-Driving-2026-team2
git fetch origin research/final-k9map-20261215
git worktree add --track -b research/final-k9map-20261215 ~/Autonomous-Driving-final-k9map origin/research/final-k9map-20261215
cd ~/Autonomous-Driving-final-k9map
bash k9_trial/run.sh build
```

폴더가 이미 있을 때(업데이트, 노트북이 모델·규칙을 다시 등록할 때마다):

```bash
cd ~/Autonomous-Driving-final-k9map
git pull --ff-only origin research/final-k9map-20261215
```

검사(모터 명령 없음, `[OK] 검사 결과:`가 나와야 함):

```bash
cd ~/Autonomous-Driving-final-k9map
bash final_k9map/deploy/final.sh check --model K9ref --speed 2
bash final_k9map/deploy/final.sh check --model B
```

## 2. 창 3개

창1 주행(아래 4a에서 상한만 바꿔 다시 실행, 끝낼 때 Ctrl+C):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 2
```

창2 녹화(시험할 때만, 끝낼 때 Ctrl+C):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh record
```

창3 키보드(L 출발, S 정지):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh key
```

## 3. 바퀴 띄움 (K9ref, 상한 2)

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model K9ref --speed 2
```

L → 바퀴 돎 → 범퍼 앞 30–40cm 정면에 상자 → 멈춤(`Close-range stop engaged`) → 치우면 다시 돎 → 70cm 이상이나 옆 25cm 이상이면 안 멈춤 → S → Ctrl+C

## 4a. 헤어핀 접촉 대응 (2026-12-16 10:4x 추가, 지금 이것부터)

- 상한 3 녹화 분석: 실제 차가 시뮬보다 덜 돌아 왼쪽 끝 헤어핀을 바퀴 2.2–2.5m/s로 지나다 앞 모서리가 랩마다 2번 닿았다(`review/field_20261216/ANALYSIS.md`).
- **순서(13:27 개정, W015b): 2.2 → 2.4, 둘 다 깨끗하면 2.6.** 단계마다 5랩 녹화. 2.6은 시뮬 여유가 6cm뿐이다. 상한 3 이상은 조향 연동 감속 패치(승인 대기) 전에는 하지 않는다.
- **상한 2 결과(10:48 녹화, 11:1x 분석):** 접촉 0, 움직이는 동안 여유 1퍼센타일 17.8cm, 랩 약 22.9–23.6초. 지금까지 실차에서 깨끗하게 돈 B 설정은 이것뿐이다.
- W015b 보정 시뮬(C3·C4, 각 3회) B 예측: 2.2 → 21.8–22.8초·여유 13cm, 2.4 → 20.2–21.1초·10cm, 2.6 → 18.8–19.6초·6cm, 3.0 → 헤어핀 충돌. 2.6과 3.0 사이는 재지 않았다.

### s로 멈춘 뒤 l을 눌러도 출발하지 않을 때 (상한 2 마지막, 11:1x 분석)

- 원인: 근접 정지가 걸려 있다(창2 로그 `Close-range stop engaged … v_prev=0.1 … steer=0.37`). 서 있는 B가 크게 조향하면 휜 정지 상자가 옆 벽(약 0.6m)에 닿고, 차가 움직이지 않으니 풀리지 않는다. 키보드·VESC 문제가 아니다.
- 대처: s를 누른 뒤 차를 손으로 차로 가운데로 옮기고 앞을 똑바로 놓은 뒤 l. 또는 정규 출발 자리에서 다시 시작한다.
- 코드 수정 후보(`review/closestop_startstraight.patch`)는 적용하지 않았다(승인 필요, W015b 재출발 시험 뒤 확정).

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 2
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 2.2
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 2.4
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 2.6
```

**노트북 터미널에서**(Jetson 아님) 가장 최근 녹화 가져오기. Jetson 비밀번호를 두 번 묻는다. `_settings` 폴더는 뺀다(11:4x 추가):

```bash
scp -r "team2@10.106.0.206:$(ssh team2@10.106.0.206 'ls -td ~/drive_final_* | grep -v _settings | head -1')" ~/projects/
```

노트북에서 접촉·조향 반응 분석(방금 가져온 녹화, 약 45초):

```bash
cd ~/projects/Autonomous-Driving-final-k9map/final_k9map && /home/jiwon/venv/torch210/bin/python3 tools/field_contact_check.py "$(ls -td ~/projects/drive_final_* | grep -v _settings | head -1)"
```

- 출력의 `min … cm (sim minclr)`를 보정 시뮬 예측과 비교한다(W015b C3·C4, B): 상한 2 → 13.9–14.3cm(실차 13.8cm), 2.2 → 13.0–13.2cm, 2.4 → 10.0–10.2cm, 2.6 → 6.3–6.4cm.
- 잠정 기준(실차로 검증된 경계 아님): 접촉 0이고 최소 여유가 예측보다 3cm 넘게 작지 않으면 다음 상한으로 간다. 아니면 바로 앞 상한을 쓴다.

## 4. 단독 주행 상한 올리기 (11:31 개정)

- 예전 순서(상한 3 → 4 → 5 → 6 → 8)는 쓰지 않는다. 실차에서 상한 3은 헤어핀을 13번 스쳤고 상한 5는 박고 멈췄다.
- 지금은 4a절의 2.2 → 2.4 → 2.6만 한다. 조향 연동 감속 패치(sc20n)는 랩당 약 1.5초 손해라 예비책으로만 둔다. 재학습(W016) 모델이 나오면 여기에 적는다.

볼 곳: 가장 좁은 굽이 (−2.5, 5.2), 바깥 벽 돌출 (−10.2, 4.3) 부근, 아래 직선 좌우 흔들림, 앞차 없이 `Close-range stop engaged`가 나오는지

## 5. 녹화 점검 (녹화 창 Ctrl+C 뒤, 가장 최근 녹화)

```bash
cd ~/Autonomous-Driving-final-k9map && ~/venv/torch210/bin/python final_k9map/tools/final_bag_check.py "$(ls -td ~/drive_final_* | head -1)"
```

녹화 목록:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh list
```

## 6. 비상

- 창3에서 S, 그래도 안 서면 창1 Ctrl+C
- 근접 정지 없이 비교 주행(근접 정지가 앞차 없이 작동했을 때만):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 2 --no-closestop
```

## 7. 네트워크가 안 될 때 (2026-12-16 09:5x 추가)

- SSH는 Jetson **Wi-Fi(wlan0)** 주소로 한다. 마지막 기록은 `10.106.0.206`이다(바뀔 수 있음). `192.168.0.15`는 LiDAR 유선(eth0)이라 SSH에 쓰지 않는다.
- 주행에는 네트워크가 필요 없다. Jetson에 모니터·키보드를 연결하고 터미널 3개에서 2절 창1–3을 그대로 실행하면 된다. 네트워크가 필요한 것은 `git pull`뿐이다.

Wi-Fi 상태 보기(설정 안 바꿈):

```bash
nmcli radio wifi
rfkill list
nmcli device status
nmcli device wifi rescan
nmcli device wifi list
```

- `disabled`이면 `nmcli radio wifi on`, `Soft blocked: yes`이면 `sudo rfkill unblock wifi`
- 목록에 보이는데 안 붙으면 `nmcli device wifi connect "SSID" password "비밀번호"`. 학교 로그인 방식 Wi-Fi가 안 되면 휴대폰 핫스팟
- wlan0이 없거나 `unavailable`이면 `ip -br link`, `sudo dmesg | grep -iE "iwlwifi|wlan" | tail -20` 출력을 노트북에 보낸다(안테나 선도 확인)
- 홈 폴더의 `wifi_switch.sh`가 자동으로 도는지: `crontab -l`, `tail -20 ~/wifi_switch.log`
- 붙은 뒤 주소: `hostname -I`

USB로 코드 받기(인터넷이 끝내 안 될 때). 노트북 파일 `~/projects/exports/jetson_bundle_20261216/final_k9map_full.bundle`(179MB, 브랜치 전체 기록, 노트북 09:47 생성)을 USB에 복사해 꽂는다. `/media/team2/USB이름`은 실제 경로로 바꾼다.

```bash
cd ~/Autonomous-Driving-2026-team2
git fetch /media/team2/USB이름/final_k9map_full.bundle research/final-k9map-20261215:research/final-k9map-20261215
git worktree add ~/Autonomous-Driving-final-k9map research/final-k9map-20261215
cd ~/Autonomous-Driving-final-k9map
bash k9_trial/run.sh build
bash final_k9map/deploy/final.sh check --model B
```

- `~/Autonomous-Driving-final-k9map`이 이미 있으면 `git worktree add` 대신 그 폴더에서 같은 `git fetch` 뒤 `git merge --ff-only research/final-k9map-20261215`
- 묶음은 09:47 기준이다. 그 뒤 노트북이 모델·규칙을 다시 등록하면 새 묶음이 필요하다.
