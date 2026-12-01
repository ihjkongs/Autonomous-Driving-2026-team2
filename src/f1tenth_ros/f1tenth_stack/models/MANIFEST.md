# 실차 정책 파일 (2026-11-25 묶음)
| 파일 | 시스템 | 출처(이 PC) | 용도 |
|---|---|---|---|
| driving_policy_77.ts | 77 = BC77 + guard V2f | results/hj/261124/77_bc_ga2_from75_4000_seed261130/sim2real/driving_policy.ts | **1순위** |
| driving_policy_75.ts | 75 = BC75 + guard V2f | results/hj/261123/75_bc_ga_adversarial_from72_4000_seed261127/sim2real/driving_policy.ts | 백업 |
| driving_policy_68.ts | 71 = BC68 + guard V2f | results/hj/261123/68_bc_compact_dagger_from67_4000_seed261123/sim2real/driving_policy.ts | 비교용 |
guard(V2f)는 노드 패키지 쪽 파일이며 세 시스템 공통. SHA는 SHA256SUMS.
| driving_policy_85b1.ts | 85b1 = BC85b1 + guard V2f | results/hj/261201/85_bc_fastdr_from79_seed261137/sim2real/85b1/actor.pt (TS sha 2a742fc5…) | 2026-12-01 추가. 시뮬 실제 트랙 랩 10.07 s(77/79 대비 약 12% 빠름). 등급 B: 지연 100 ms 교란 780회 중 2회 실패, 그 외 관문 모두 통과 |
| driving_policy_79.ts | 79 = BC79 + guard V2f | results/hj/261129/79_bc_steerdr_from77_4000_seed261131/sim2real/actor.pt | 2026-12-01 추가. 현재 최선(모든 관문 통과), 시뮬 실제 트랙 랩 11.40 s. 85b1의 비교 기준 |
