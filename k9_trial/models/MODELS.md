# models/

| 파일 | 검증 | 출처 |
|---|---|---|
| `driving_policy_99d_K9_A7_0039m_off.ts` (sha256 `37fd9e5e…`, `SHA256SUMS`) | **실차 검증(12/8, 예선 지도, 노드 8/4/7)**: 완주 12랩 15.41–15.71 s. 시뮬 판정 12.2 s | 99d 갈래, 조합 K9(학습 8/4/4), 잔차 SAC A7 39분 체크포인트. **예선 지도 전용** |
| `contract_A7_0039m.json` | 계약 검사 통과 기록 | main 로더, 4320 입력, 10 m clamp, 하한 1.1, 조향 ±0.48, max_speed 8 |
| `T_K9da.json` | 시연용(등록 모델 아님) | K9 시연 교사 파라미터 |

K9를 다시 내보내거나 이어 학습할 때 쓰는 파일(`files/` 안, 중복해서 넣지 않음):
| 무엇 | 경로 |
|---|---|
| K9 SAC 체크포인트와 설정 | `files/.local/hj/disposable/261207/99d/sac/A7/ck_0039m.pt`, `cfg.json` |
| 고정 기반 학생(K3 DAgger) · 교사 · 속도 프로파일 | `files/.local/hj/disposable/261207/99d/base/dK3B_S_r6.ts`, `T_K3.json`, `vprof_dK3B_r6.npz` |
| 직선 다듬은 레이스라인(K3) | `files/.local/hj/disposable/261206/98a/tline/K3_vmk0.02_v0.7.npz` |
| 맨 처음 기반 학생 X9 | `files/src/f1tenth/results/hj/261205/95a_main/driving_policy_m8dagger95a_x9_off.ts` |
| 실차에서 달린 다른 K 모델(K12 8/2/5, K0 6/2/5) | `files/.local/hj/261208/deploy_1208K/` |

노드 한계는 사람이 launch 인자로 정한다. 32000 rpm, 상한 ≤ 8, 하한 ≥ 1.0, 조향 ±0.48을 지킨다.
TS·pt 파일 안 metadata에는 만든 PC의 경로 문자열이 남아 있다(배포본과 sha256을 같게 두려고 고치지 않았다).
