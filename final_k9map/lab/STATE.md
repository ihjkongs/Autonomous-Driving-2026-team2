# 연구실 현재 상태

갱신: 2026-12-16 10:59 KST, 연구실 WSL Claude

| 항목 | 값 |
|---|---|
| 호스트 | DESKTOP-G6LDQDH, WSL2 6.18.58.1-microsoft-standard-WSL2, i5-10400(6코어/12스레드), RAM 31GiB |
| GPU | RTX 2070 8GB, compute 프로세스 0개, torch 2.1.0+cu118 CUDA True |
| Python | `~/venv/final/bin/python` 3.10.22, W000 import 전부 성공 |
| 실행 중 작업 | **W013 실행 중**(R1 잔차 SAC, 기반 B, 09:57:24 시작, PID 485802, 60분 학습 끝나고 후보 평가 중, 120분 상한 11:57) + **W015 실행 중**(실제 차 조향 모델 평가, 10:58:44 시작, PID 499701, 워커 2, 45분 상한 11:43. `c1`이 끝나면 `W015_files/early_c1/` 먼저 push) |
| 저장공간 | C:(VHDX 볼륨) 여유 97G(df, 09:56). `final_k9map_runs` 11.4GB, `final_k9map_inputs` 191MB |
| 실행 폴더 | `~/projects/final_k9map_runs/W001`(커밋 `f56687e`), `W004`·`W005a`(커밋 `6758de7`), `W004b`·`W005a2`(커밋 `c91e043`), `W005b`(커밋 `db6a0d4`, 스테이징만), `W005c`(커밋 `c91e043`), `W005b2`(커밋 `db6a0d4`), `W007`·`W008`·`W009`(커밋 `48beeaf`), `W010`(커밋 `3339450`, 4단계까지), `W011`·`W012`·`W011c`(커밋 `3339450`), `W011d`·`W011e`(커밋 `3339450`), `W014`(커밋 `2e313b9`), `W014b`(커밋 `a9231af`), 모두 MANIFEST_OK, 합계 11.4GB |
| push | 2026-12-16 00:14부터 작동. clone 로컬 설정 `credential.helper`를 Windows Git Credential Manager로 두고 `GCM_INTERACTIVE=never`로 push |
| 입력 | `~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz` SHA256 `a5d2c093…16c5` OK |
| 조정용 clone | `~/projects/Autonomous-Driving-final-k9map` (branch `research/final-k9map-20261215`) |

## 작업 상태

| 작업 | 상태 | 보고 |
|---|---|---|
| W000 | 완료 22:42 | `reports/W000.md` |
| W001 | 완료 22:56(중단 기준 해당 없음) | `reports/W001.md`, `reports/W001_files/` |
| W004 | 완료 23:05(중단 기준 해당 없음). 교사 `teacher_rule_not_met` | `reports/W004.md`, `reports/W004_files/` |
| W005a | 완료 23:20(중단 기준 해당 없음). **choice null**(자격 학생 없음) | `reports/W005a.md`, `reports/W005a_files/` |
| W004b | 완료 00:25(중단 기준 해당 없음). 교사 vm03 Ku11 `teacher_rule_not_met`(관문 16/16, PF10 2/2) → W005a2 시작 조건 충족 | `reports/W004b.md`, `reports/W004b_files/` |
| W005a2 | 완료 00:52(중단 기준 해당 없음). **choice null**(빠른 점검 전부 완주한 회차 없음, S_r9·S_r10 D1 0/3) | `reports/W005a2.md`, `reports/W005a2_files/` |
| W005b | **중단 00:54(2단계).** A2 선택 규칙 4단계가 모두 비어 `[STOP] no W005a2 student`. 시뮬·학습 없음 | `reports/W005b.md`, `reports/W005b_files/` |
| W005c | 완료 01:44(중단 기준 해당 없음). 교사 Ku12v6(vmax 6) `passed`. 학생 D1 3/3이나 hp만 초과 → 선택 없음 | `reports/W005c.md`, `reports/W005c_files/` |
| W005b2 | 완료 02:32(중단 기준 해당 없음). A2 = W005c S_r7. 2대 관문 통과 0(최고 S_r7 22/28) → choice·choice_osc null | `reports/W005b2.md`, `reports/W005b2_files/` |
| W007 | 완료 02:44. 판정 시드 3099xx 1회 사용. `JUDGE_PASS A2 X9f`(A2 D1 5/5 10.35초, D2 24/24, TM6 6/6) | `reports/W007.md`, `reports/W007_files/`(A2 TS 포함) |
| W008 | 완료 02:55. 2b B 보충 = W005b2 S_r7 `JUDGE_PASS B`. 2대 판정 통과 0(B@lidar 18/40, A2@lidar 4/40) → **`DEPLOY B best_effort_2car_failed`** | `reports/W008.md`, `reports/W008_files/`(B TS 포함) |
| W009 | 완료 05:37(dev 시드 301951–53, 판정 시드 안 씀). B 상한 3·4·5·6·8 → `CAP_SIM 5`(정지 차 접촉은 모든 상한 30/30) | `reports/W009.md`, `reports/W009_files/` |
| W010 | **중단 05:41(4단계).** 교사 dev2 23/36, 앞차 접촉 12, **벽 1**(PF `w5c21` 301942, (−2.54, 5.2)) → DAgger 시작 안 함. 판정 시드 안 씀 | `reports/W010.md`, `reports/W010_files/` |
| W011 | 완료 06:28. 교사 8종 모두 통과(PF10 9.40–9.97초). 6.5 단계(교사 Ku12v65) 후보 S_r4 dev D1 10.05초지만 2대 dev 벽 4·완주 14 < REF 16 → `STAGE_FAIL no_dev_pick`, **`DEPLOY B keep`**. 판정 시드 안 씀 | `reports/W011.md`, `reports/W011_files/` |
| W011b | 해당 없음 06:50(`W011B_SKIP W011 level 6.5 already used Ku12v65`). 실행 폴더 없음 | `reports/W011b.md` |
| W012 | 완료 07:08(dev 시드 301951–52, 판정 시드 안 씀). 근접 정지 `gap` 0.5/0.8/1.0/1.2: 거짓 정지 모두 0. T 접촉 30/14/10/10, B 38 그대로 → `GAP_OK g05 g08 g10 g12`, `GAP_SIM g05`, `REPRO_W009 same 23 23` | `reports/W012.md`, `reports/W012_files/` |
| W011c | 완료 07:42. 교사 Ku12v65(2대 점검 벽 2). W011 S_r4에서 DAgger 6회차, 후보 S_r3·S_r5·S_r6(dev D1 10.10–10.12초). dev2 S_r6 17/36 벽 1, S_r3 15/36 벽 3(TM s ≈ 16.5–16.8) → `STAGE_FAIL 6.5 no_dev_pick`, **`DEPLOY B keep`**. 판정 시드 안 씀 | `reports/W011c.md`, `reports/W011c_files/` |
| W014 | 완료 08:03(dev 시드, 판정 시드 안 씀). B + 사전 감속 3변형: 서 있는 차 접촉 36 그대로(근접 정지만 36), 처음 작동 거리 대부분 3m 안. 거짓 감속·거짓 정지 0, `none` 랩 10.47 같음 → `SLOW_BEST B B@a10g05 standing 36 contact 37`, `REPRO_W012 same` | `reports/W014.md`, `reports/W014_files/` |
| W011d | 완료 08:42. 6.5 단계 세 번째(W011c S_r6 시작, 데이터 12폴더). dev2 S_r3·S_r6 18/36 벽 0 → D65 = S_r3. **판정 시드 1회 사용**: 단독 `JUDGE_PASS`(D1 5/5 10.07초), 2대 18/40·접촉 20·**벽 2**(TM `opp5` s 16.75) → `STAGE_FAIL judge2 wall 2`, **`DEPLOY B keep`** | `reports/W011d.md`, `reports/W011d_files/` |
| W014b | 완료 08:54(dev 시드, 판정 시드 안 씀). 사전 감속 V1·V3 등 6변형: 서 있는 차 접촉 36 → 35(`ab3g10`), v > 2.0 접촉 28 → 17–19. 거짓 감속·정지 0, `none` 랩 10.47 같음 → `SLOW_BEST B B@ab3g10 standing 35 contact 36`, `REPRO_W014 same` | `reports/W014b.md`, `reports/W014b_files/` |
| W011e | 완료 09:44(보고 09:56). 6.5 단계 네 번째(W011d S_r3 시작, 데이터 18폴더, 앞차 2.5–5.5m/s·서 있는 앞차 0.3). dev2 S_r3·S_r6 18/36 벽 0 → D65 = S_r3(새 모델 `af8f59ab…`). **판정 시드 1회 사용**: 단독 `JUDGE_PASS`(D1 5/5 10.10초, D2 23/24), 2대 18/40·접촉 20·**벽 2**(TM `opp5` s 16.84·16.34) → `STAGE_FAIL judge2 wall 2`, **`DEPLOY B keep`** | `reports/W011e.md`, `reports/W011e_files/` |

## W001 핵심 숫자

- Q 지도 전환 동일성:
  - `same_qbound`, `same_q_d1` 모두 IDENTICAL
  - K9 재내보내기 max_abs_diff 0.0
- Q 원본:
  - 8/3/4 B1 12.59초
  - D1 3/3, 12.18초, 여유 5.79cm(원 기록 5.47cm)
- 외곽 랩 하한 B1:
  - 8/4/4 8.89초, 8/3/4 9.095초, 6/2/3 10.181초
  - 경로 49.64m, 차체 여유 0.161m
- 지름길 랩 하한: 3조합 모두 ERROR. `best is None`, 통로 최소 0.09m.
- K9를 새 지도에 그대로 넣은 결과(참고):
  - 외곽 0/3, 약 23.9초에 (−9.5, 3.2)에서 충돌
  - 지름길 0/3, 4.9초에 (−1.9, 0.2)에서 충돌

## W004 핵심 숫자

- Q 패치 동일성: `same_q_d1_patch` IDENTICAL
- 교사선:
  - vm02_v07: 8.962초, 여유 0.193m
  - vm03_v07: 8.95초, 여유 0.212m
  - 둘 다 infeasible 0
- 교사:
  - 8개 변형이 거의 모든 plant에서 첫 랩 끝(8.5–9.5초), (x 1.3–1.5, y 1.2–2.3) 부근에서 충돌했다.
  - 관문 통과 0개. 규칙대로 `T_out` = vm02_fdec00.8_facc1.5(`teacher_rule_not_met`)를 골랐다.
- 외곽 dev:
  - X9 3/3, 14.73초, 17.05cm, hp_rms 0.06583, 반전율 6.661 → `osc_limit` hp 0.09874 / sign 9.991
  - K9A7 0/3(약 23.9초 충돌)

## W005a 핵심 숫자

- DAgger: 10회차를 23:07:46–23:19:26에 마쳤다. 회차당 59–68초(r1 120초)였다.
- 수집: r2부터 60/60 충돌, r1은 TM 완주 5개뿐이었다. 손실은 0.0183에서 0.0131로 내려갔다.
- 빠른 점검: 10회차 모두 0/6이었다. 그래서 `cands` NONE, 지시서 규칙대로 S_r9·S_r10 D1만 쟀다.
  - 결과: 둘 다 0/3, 8.9–9.0초에 (1.30–1.42, 1.36–1.56)에서 충돌. W004 교사 충돌 위치와 같다.
- 결과: `choice: null`
- 자원: 시스템 GPU used 최대 1950MiB(회차 1 학습은 표본 없음), RAM used 최대 3.0GiB

## W004b 핵심 숫자

- 교사 변형 12개(gamma 0.85–0.9 / plan PF 고정 / PF+Ku 0.11–0.13) × vm02·vm03: 1차 점검 12개 모두 6/6 완주. W004 코너 충돌 사라짐.
- 관문 상위 6개: 모두 16/16, PF10 2/2, 여유 6.4–15.2cm. PF10 osc 0.085–0.097 > 상한 0.07194(X9 PF osc 0.04796 × 1.5)라 규칙 통과 0개.
- `T_out` = vm03_fdec00.8_facc1.5_varKu11(PF 랩 9.40초, 여유 6.39cm, `teacher_rule_not_met`). 최소 여유 지점은 W004 충돌 코너 부근(1.36, 2.26).
- 좁힌 직선 구간 X9 dev: 3/3, 14.73초, 17.05cm, hp_rms 0.0402(W004 0.06583), 반전율 7.138(W004 6.661) → 상한 hp 0.0603 / sign 10.707

## W005a2 핵심 숫자

- DAgger 10회차(00:28:13–00:51:21), 회차당 122–173초. 수집 완주 20–31/60(W005a는 r2부터 0/60). 손실 0.0193 → 0.0163.
- 빠른 점검: r2 PF 2/2(9.43s, 2.8cm), r3 TM 1/2, r9 TM 2/2(9.65s, 5.3cm), 나머지 0. 6개 모두 완주한 회차 없음 → `cands` NONE.
- S_r9·S_r10 D1(PF 10랩): 둘 다 0/3, (−8.9 ~ −9.2, 2.8–3.0), `end_s` 23.1–23.6에서 충돌. W001 K9 외곽 충돌 위치 (−9.5, 3.2) 근처. → `choice: null`
- 자원: GPU used 최대 1946MiB, RAM used 최대 3857MiB
- W005b 2단계 A2 선택 규칙(choice → rank_d1 첫 S_r → 진동 대체 → cands.txt 마지막 줄)이 모두 비어 W005b가 `[STOP] no W005a2 student`로 멈췄다(00:54).

## W005c 핵심 숫자

- 교사 vm03 Ku12v6(vmax 6.0): 관문 16/16, PF10 2/2, 여유 14.32cm, PF 랩 10.28초, 횡가속 p99 17.6, osc 0.0645 → `passed`
- DAgger 10회차(01:08:12–01:41:31), 회차당 159–217초. 빠른 점검 r3–r10 모두 6/6. 수집 완주 r4부터 47–54/60.
- D1(S_r7–S_r10): 모두 3/3, 10.35–10.38초, 여유 12.5–15.2cm, 반전율 3.5. hp_rms 0.0633–0.0655 > 0.0603 → `D1_RANKING []`, 선택 없음
- 자원: GPU used 최대 1946MiB, RAM used 최대 4144MiB
- W005b2 A2는 진동 대체 규칙으로 S_r7(10.35초)이 될 것으로 보인다.

## W005b2 핵심 숫자

- A2 = W005c S_r7(진동 대체 첫 번째). 작동 확인 통과. 교사 2대 점검 T 28/28, 접촉 0 → `OPP_PASS T`
- 앞차 DAgger 10회차(01:48:31–02:23:22), 회차당 139–278초. 빠른 점검 10회차 모두 6/6. `+opp` 앞차 접촉 비율 r1–r4 63–83% → r6–r10 8–38%
- 단독 D1: S_r7–S_r10·A2 모두 3/3, 10.35–10.42초. hp 0.0633–0.0660 > 0.0603 → osc_fallback 순위
- 2대 dev: S_r7 22/28(접촉 5), S_r10 20/28, S_r8·S_r9 19/28, A2 4/28(접촉 22) → 통과 0, choice·choice_osc null
- 자원: GPU used 최대 1946MiB, RAM used 최대 4975MiB

## W007 핵심 숫자(판정 시드 3099xx, 1회 사용)

- B 없음(W005b2 choice·choice_osc null). 계약: A2 `ok`
- A2(W005c S_r7, sha `f2510afb…1cdb`): D1 5/5 10.35초 15.12cm, D2 24/24 최소 5.29cm, TM6 6/6 → 통과. hp 0.0631(한계 0.0603 초과, 판정 제외)
- X9f: D1 5/5 14.73초, D2 23/24(TM 309911 (−17.58, 5.92) 충돌), TM6 6/6 → 통과
- 실차 후보 TS 사본: `reports/W007_files/models/final_out_A2_S_r7.ts`(metadata max_speed 8)

## W008 핵심 숫자(판정 시드 3099xx, 1회 사용)

- 2b B 보충: W005b2 S_r7(sha `bd0f841a…065b`), 계약 `ok`. D1 5/5 10.35초 15.4cm, D2 23/24(TM 309913 (−2.52, 5.25) 충돌), TM6 6/6 → `JUDGE_PASS B`. hp 0.0652(한계 초과, 판정 제외)
- 2대 판정(PF·TM × 10시나리오 × 시드 309941–42, 3랩): B@lidar·B@none 18/40(접촉 22), A2@lidar·A2@none 4/40(접촉 36), 벽 0, 거짓 정지 0 → `JUDGE2_PASS` 빈 값
- B 실패: 정지 차 5종(`w2str`·`w5str`·`w2cex`·`w5cex`·`w5hp`) PF·TM 전부, TM `slow2`. A2는 앞차 있는 시나리오 전부 접촉
- 근접 정지 켬/끔의 완주·접촉 수가 모든 시나리오에서 같다. 정지 작동은 B PF `slow2`, PF·TM `w5hp`뿐
- 실차 후보 TS 사본: `reports/W008_files/models/final_out_B_S_r7.ts`(metadata max_speed 8). 실차 앞차 시험(FINAL_DAY 4.3) 먼저

## W009 핵심 숫자(dev 시드 301951–53, 3랩, B = W005b2 S_r7, 근접 정지 lidar)

- 상한 3/4/5/6/8: 완주 30/30/30/25/27(각 60회), 앞차 접촉 30/30/30/33/32, 벽 0/0/0/2/1, `none` 랩 16.76/13.25/11.43/10.45/10.43초 → `CAP_SIM 5`
- 정지 차 5종은 모든 상한에서 30/30 접촉(속도만 상한 따라 낮아짐). 상한 6·8에서만 TM `slow2` 접촉(3·2회)과 TM `opp5` 벽 충돌((−2.5, 5.2), 2·1회)
- 거짓 정지 0(모든 상한)

## W010 핵심 숫자(4단계 중단)

- 작동 확인 통과: dev2 작업 18, DAgger 에피소드 `wait`·`at_rel` 13.05, rows 135, `tb` null
- 교사 T dev2(PF·TM × 9시나리오 × 301941–42, 3랩, `lidar`): 완주 23/36, 앞차 접촉 12(`w3c15`·`w2s27`·`w5c39` 전부, 0.58–1.06m/s), 벽 1(PF `w5c21` 301942, s 16.8, (−2.54, 5.2)), 정체 0
- (−2.5, 5.2) 부근은 W008 B D2 TM 충돌, W009 TM `opp5` 벽 충돌 위치와 가깝다

## W011 핵심 숫자(판정 시드 안 씀)

- 교사 8종(vm03, fdec 0.8, facc 1.5): 모두 관문 16/16·PF10 2/2. PF10 랩 Ku11 v6.5/7.0/7.5/8.0 = 9.82/9.62/9.47/9.40초(여유 4.5–6.4cm), Ku12 = 9.97/9.80/9.70/9.63초(여유 14.4–15.2cm). osc 0.072–0.097(한계 0.07194 초과, 기록만)
- 6.5 단계: Ku11v65 2대 점검 벽 3/36 → 건너뜀. Ku12v65 벽 2/36 → 사용. DAgger 6회차(06:02–06:23), 빠른 점검 6/6은 r4뿐
- S_r4: dev D1 3/3 10.05초(B 10.35초), 2대 dev 14/36·접촉 18·벽 4(TM (−10.0 ~ −10.1, 4.5)) vs REF 16/36·벽 0 → 자격 없음
- 자원: GPU used 최대 1946MiB, RAM used 최대 3484MiB

## W012 핵심 숫자(판정 시드 안 씀)

- 근접 정지 `gap`만 바꿈(작동 상한 2.0m/s 그대로). 라벨당 56회(14시나리오 × 2시드 × PF·TM, 3랩), LAD 없음(`DEPLOY B keep`)
- T(W005c 교사): 완주 25/41/45/45, 접촉 30/14/10/10(모두 접촉 속도 ≤ 1.18m/s), 벽 1(PF `w5c21` 301951), `t_stop` 10.3/56.4/71.2/74.4초, `mingap` 0.534/0.569/0.6/0.6
- B(W005b2 S_r7): 네 거리 모두 완주 17, 접촉 38(정지 차 36), 벽 1(TM `opp5` 301952). 접촉 속도 > 2.0m/s 30회, ≤ 2.0 8회. `mingap` 0.475
- 거짓 정지 모든 라벨 0, `none` 랩 T 10.51초·B 10.47초(거리와 관계없음)
- `w2str`·`w5str`은 T·B 모두 네 거리에서 4/4 접촉

## W011c 핵심 숫자(판정 시드 안 씀)

- 6.5 단계만(Ku12v65, `tm_share` 0.7, W011 S_r4 시작, W011 데이터 6폴더 추가). DAgger 6회차 21분 48초, 빠른 점검 모두 완주 r2·r3·r5·r6(r1 TM 1/2, r4 TM 0/2)
- 후보 dev D1(랩 / 여유): S_r3 10.10 / 14.05cm, S_r5 10.12 / 14.58cm, S_r6 10.10 / 14.92cm, B 10.35 / 15.17cm. hp_rms 모두 > 0.0603 → `osc_fallback`
- dev2: S_r6 17/36·접촉 18·벽 1(PF `sg3a` s 19.59 (−4.82, 3.82)), S_r3 15/36·접촉 18·벽 3(TM s 16.54–16.77 (−2.3 ~ −2.5, 5.2)), REF 16/36·접촉 20·벽 0
- W011 S_r4의 TM 벽 s ≈ 25.7은 이번 dev2에 없었다.
- 자원: GPU used 최대 1946MiB, RAM used 최대 4188MiB

## W014 핵심 숫자(판정 시드 안 씀)

- B, 변형당 56회(14시나리오 × 2시드 × PF·TM, 3랩). 커밋 `2e313b9`(overlay 23)
- 서 있는 차 접촉: 사전 감속(`a15g05`·`a15g10`·`a10g05`) 36, 근접 정지만(`g05`·`g10`) 36. 그중 v > 2.0: 26 vs 28
- 사전 감속은 36회 중 35회 작동. 처음 작동 거리(범퍼에서) < 1m 14, 1–2m 15, 2–3m 4, ≥ 3m 2(최대 3.24m), 작동 없음 1(TM `w3c15` 301951)
- 거짓 감속·거짓 정지 0, `none` 랩 10.47초(모든 변형). 움직이는 앞차 `slow2` 접촉 2 → 1
- 사본 명령 `res_[ag]*.json`이 `res_all.json`을 잡아 `KeyError` → 연구실이 `res_all.json`만 빼고 다시 실행

## W011d 핵심 숫자(판정 시드는 D65 하나에 1회)

- 6.5 단계(Ku12v65, W011c S_r6 시작, W011+W011c 데이터 12폴더, `tm_share` 0.7). DAgger 22분 21초. 빠른 점검 모두 완주 r1·r3·r4·r5·r6(r2 TM 1/2)
- 후보 dev D1: S_r3 10.07 / 14.35cm, S_r4 10.12, S_r5 10.15, S_r6 10.12 / 13.86cm(B 10.35 / 15.17cm). hp_rms 모두 > 0.0603
- dev2: S_r3·S_r6 18/36·접촉 18·벽 0, REF 16/36·접촉 20·벽 0 → `SPICK S_r3`(D65, TS sha `51700f79…8e2`)
- D65 판정: 단독 D1 5/5 10.07초 여유 11.23cm, D2 24/24, TM6 6/6(`JUDGE_PASS`). 2대 18/40·접촉 20·벽 2(TM `opp5` 309941–42, s 16.75–16.77, (−2.5, 5.24))·거짓 정지 0 → `STAGE_FAIL judge2 wall 2`
- 자원: GPU used 최대 1946MiB, RAM used 최대 4575MiB

## W014b 핵심 숫자(판정 시드 안 씀)

- B, 변형당 56회. 커밋 `a9231af`(overlay 23)
- 서 있는 차 접촉(v > 2.0 / ≤ 2.0): g05 36(28/8), a10g05 36(26/10), ab1g05 36(19/17), ab3g05 36(19/17), ab3d15g05 36(17/19), ab3g10 35(19/16)
- 직선 `w2str`·`w5str`은 V1·V3에서 출발 때 검출(d 5.28/5.58), 접촉 속도 PF 2.7–3.0 → 1.2–1.4(ab3g10 0.45–0.50). 코너 출구·곡선은 처음 작동 0.67–1.33m, 접촉 속도 그대로(4.1–5.2)
- 거짓 감속·거짓 정지 0, `none` 랩 10.47초(모든 변형). `ab3d15g05`만 벽 0(TM `opp5` 4/4), `t_slow` 385초
- 사본 명령 `res_[ag]*.json` `KeyError`(W014와 같음) → `res_all.json`만 빼고 다시 실행

## W011e 핵심 숫자(판정 시드는 D65 하나에 1회)

- 6.5 단계(Ku12v65, W011d S_r3 시작, W011+W011c+W011d 데이터 18폴더, `tm_share` 0.7, `opp_spec` p_wait 0.3·v 2.5–5.5). DAgger 24분 34초. 빠른 점검 모두 완주 r1·r2·r3·r5·r6(r4 TM 1/2)
- 달리는 앞차(`pp`) v ≥ 4.5 에피소드: r1–r6 4·5·3·8·5·6(합 31/94). W011d는 0
- 후보 dev D1: S_r3 10.10 / 15.02cm, S_r5 10.13, S_r6 10.13 / 14.41cm(B 10.35 / 15.17cm). hp_rms 모두 > 0.0603
- dev2: S_r3·S_r6 18/36·접촉 18·벽 0, REF 16/36·접촉 20·벽 0 → `SPICK S_r3`(D65, TS sha `af8f59ab…d7a7`)
- D65 판정: 단독 D1 5/5 10.10초 여유 14.77cm, D2 23/24(TM `audit@12.3`), TM6 6/6(`JUDGE_PASS`). 2대 18/40·접촉 20·벽 2(TM `opp5` 309941 s 16.84 (−2.57, 5.20), 309942 s 16.34 (−2.17, 5.34))·거짓 정지 0 → `STAGE_FAIL judge2 wall 2`. PF `opp5`는 2/2
- 자원: GPU used 최대 1932MiB, RAM used 최대 5219MiB(09:34:05까지만 기록)
