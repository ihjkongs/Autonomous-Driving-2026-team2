# 벽 변형·날짜별 코스 차이에 대한 견고성 (12/10)

정책: v8 BC (runs/bc_QUAL1201_v8/policy.npz), 후보 cand_it1300_g05. 라인 alat9b.

## 1. 합성 변형 (tools/mapping/deform_walls.py → installation/maps/QUAL1201D<cm>v<k>, 12 dents/lap, ±dmax)
deform_eval.py, deform_eval_96.txt (seeds 42000+, 96판; 위치는 시뮬 오류 모델)
- ±5, ±10 cm: BC·후보 모두 변형 없음과 같은 수준 (loc0 0–1, loc1 4–7).
- ±20 cm: loc0 BC 2 / 후보 6, loc1 BC 17 / 후보 10.

## 2. 날짜별 실제 차이 (SLAM 벽 점을 12/01 지도에 정렬; datemap_compare.py, datemap_local.py, datemaps/)
- 같은 날 12/01 다른 주행 (잡음 기준): 국소 정렬 후 94 % < 5 cm, 99 % < 10 cm.
- 12/07: 대부분 구간 10–25 cm 차이, s 54–4 m(출발 헤어핀), 18–24, 42–50 m에서 0.5–1.3 m.
  (QUAL1201_1207_hits − QUAL1201_hits로 뽑은 12/07 벽 점 기준. SLAM 자체 오차가 일부 섞여 있다.)
- 12/03: 그 bag의 SLAM 루프 닫힘 실패(정렬 점수 0.30), 판정 불가.

## 3. 12/01 + 12/07 벽 (installation/maps/QUAL1201W1207, 12/01 빈 공간에 들어온 12/07 벽 1840칸, 깊이 p50 0.10 p90 0.25 최대 0.6 m)
car_sim_map.py (실제 로컬라이저는 12/01 지도), simmap_eval.py (시뮬 위치 모델), car_sim_1207.txt
- 12/01 벽: BC 0/24, 후보 0/24.
- 12/07 벽 + 실제 로컬라이저: BC 17/24, 후보 15/24, 위치 오차 p99 2.2–2.6 m.
- 12/07 벽 + 거의 정확한 위치: BC 55/96, 후보 34/96, 충돌의 대부분이 s 0–8 m.
- 원인: 출발 헤어핀(s 54–4 m)에서 12/07 벽이 라인 위까지 들어와 있다(라인 중심–벽 0.30 m → 0.00–0.10 m).
  정책은 라인을 따라가며 벽을 피해 돌아가지 못한다.
