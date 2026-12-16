# 새 모델 실차 시험 계획 (초안, 노트북 Claude, 2026-12-17 04:55 KST)

**아직 쓸 수 없다.** 모델 등록을 사용자가 승인하고 노트북이 등록·push한 뒤에만 아래 명령이 동작한다. 지금은 `R24a`·`R24s`·`R24b`라는 이름이 등록부에 없다. 등록하면 이 내용을 `deploy/JETSON_QUICK.md` 맨 위로 옮긴다.

## 무엇을 시험하나

- 대상: W030 결과(06:00쯤)로 정한 새 모델 하나. 아래 명령은 `R24a`(`A8`)로 적었다. 다른 모델이면 이름만 바뀐다(`R24s` = `S6`, `R24b` = `B2`).
- 설정: 가속 4, 감속 7(지금 값 그대로, 옵션을 주지 않는다), 근접 정지 켬, ERPM 게인 3350 그대로.
- 기대(시뮬, 실차 미검증): 상한 8에서 10.3–10.4초, 상한 6에서 11.3초쯤. R21 실차는 상한 6에서 11.75–11.80초다.
- 위험: 새 모델은 코너를 R21보다 빨리 돈다. 시뮬은 첫 직선 끝 굽이의 벽 여유를 10–20cm 크게 본다. 그래서 낮은 상한부터 올린다.

## 순서(한 단계에 주행 2분, 가져오기와 분석 5분쯤)

| 단계 | 상한 | 바퀴 | 다음 단계로 가는 조건 |
|---|---|---|---|
| 1 | 5 | 3 | 벽 접촉 0, 첫 직선 끝 굽이와 헤어핀 출구의 여유 10cm 이상(녹화로 확인) |
| 2 | 6 | 5 | 같은 조건. 랩이 R21 상한 6(11.75–11.80초)보다 빠른지 본다 |
| 3 | 8 | 5 | 벽 접촉 0이면 경기 후보. 한 번이라도 닿으면 상한 6으로 돌아간다 |

- 바로 멈출 때: 벽에 닿았다, 벽 앞에서 근접 정지가 걸렸다, 화면에 `[STOP]`이 나왔다. `s`는 직선에서 누른다.
- 시간이 한 단계뿐이면 상한 6만 한다.

## 명령(등록 뒤에만 동작)

받기와 검사(창1, 한 번. `[OK] 검사 결과:`가 나와야 한다):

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

다시 5초 뒤 키보드(창3). L 출발, S 정지:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh key
```

단계 2와 3은 창1에서 Ctrl+C로 끝낸 뒤 `--speed 6`, `--speed 8`로 `check`와 `start`를 다시 한다:

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R24a --speed 6
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24a --speed 6
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh check --model R24a --speed 8
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model R24a --speed 8
```

녹화 가져오기(노트북 터미널, 단계가 끝날 때마다):

```bash
scp -r "team2@10.106.0.206:drive_final_R24*_20261217_*" ~/projects/
```

## 노트북이 녹화에서 보는 것

- 랩타임, 첫 직선 끝 굽이와 헤어핀 출구의 벽 여유(통과마다), 벽 접촉(벽 점이 차체 선 안쪽, 바퀴 속도 급감, 전류 급증), 근접 정지가 걸린 횟수와 위치, 바퀴 속도와 명령의 차이.
- 기준: R21 상한 6의 같은 굽이 여유 11.8–24.6cm.

## 모르는 점

- 녹화 폴더 이름이 `drive_final_R24a_…` 형식으로 나오는지(지금까지는 `drive_final_<모델>_…`이었다). 다르면 `ls -td ~/drive_final_* | head -3`으로 확인한다.
- 새 모델이 실차의 타이어 접지 한계 안에서 도는지. 시뮬에는 타이어 포화가 없다.
