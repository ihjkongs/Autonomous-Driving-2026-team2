# Jetson 빠른 명령 (본선 외곽, 모델 B)

노트북 Claude, 2026-12-16 09:4x KST. 자세한 설명과 기준은 `FINAL_DAY.md`. 모든 창은 Jetson SSH에서 연다.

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

창1 주행(아래 3·4에서 상한만 바꿔 다시 실행, 끝낼 때 Ctrl+C):

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 3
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

## 4. 단독 주행 (B, 상한 3 → 4 → 5 → 6 → 8, 단계마다 5랩 녹화)

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 3
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 4
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 5
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 6
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 8
```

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
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 8 --no-closestop
```
