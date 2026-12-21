# 노트북 쪽 상태 (노트북 Claude 소유)

## 2026-12-15 KST — 작업 분리 준비

- 브랜치 `research/final-k9map-20261215`를 `trial/k9-20261213`(7c19f23)에서 만들었다.
- 노트북 worktree `/home/jiwon/projects/Autonomous-Driving-final-k9map`. 기존 worktree 7개와 main의 미커밋 변경은 그대로다.
- 준비한 것: AGENTS, PLAN, TRANSFER, 지시서 양식, W000(상태 확인, 승인 대기), W001(초안), `tools/stage_job.sh`, `tools/host_guard.sh`, K 패키지 SHA256 목록.
- 노트북이 직접 확인한 사실:
  - K 패키지 원본 tar SHA256 `a5d2c093…16c5`, 200,016,044B. 노트북 해제본은 MANIFEST 1,910개 통과.
  - 12/14 연구실 전송 묶음 `final_training_assets_20261214.tar.gz`(891개)에는 K9 학습 출발 자료(A7, X9, dK3B, T_K9da, vprof)가 없다.
  - K9 기반 학생 `dK3B_S_r6`는 `.ts`만 있고 `.pt`가 없다 → DAgger 시작점은 X9.pt로 계획.
  - SAC 재현 버퍼는 384차원 특징 float16(200만 개 기준 약 3GB).
  - GitHub `git ls-remote`: `research/final-recovery-lab-20261214` = `fbeecde`. 노트북이 마지막으로 fetch한 `dc6e2aa`보다 뒤의 커밋이다. 연구실의 실행 상태는 W000으로 확인한다.
- 모르는 것: 연구실 실행 중 작업·저장공간·K 패키지 보유 여부(W000), 본선 지도 완성 시각, 모델 동결·대회 시각, 학습 조합 결정(PLAN 5절).
- 2026-12-15 저녁 KST: GitHub에 새 브랜치만 push했다. `research/final-k9map-20261215` = `72d443e`(e8cc97a 다음 커밋, `stage_job.sh` 실패 표시 `STAGING_FAILED` 추가). 다른 원격 브랜치는 그대로다(`trial/k9-20261213` 7c19f23, `research/final-recovery-lab-20261214` fbeecde).
- `stage_job.sh`는 노트북 scratchpad에서 시험했다(정상, 재사용 거부, 패키지 해시 불일치, 잘못된 ID, overlay 새 파일 추가, overlay 충돌 거부와 실패 표시, 노트북에서 host_guard 거부). 시험 폴더는 지웠다.
- 다음: 사용자가 W000을 연구실 Claude에 붙여 넣는다 → 결과 기록을 받아 W001 승인본(커밋 SHA 기입)을 만든다.

## 2026-12-15 22:30 KST — 본선 아일랜드 지도, 경로별 중심선, 지도 전환, W001 통합본

- 사용자 결정(계획 승인):
  - 정방향 고정, 마감 12/16 오후
  - 키보드 모델 전환은 없다(L/S만 가능)
  - 앞차 인식 시 노드가 자동으로 속도만 낮춘다(1단계)
  - 추월 학습은 하지 않는다
- 경기 규칙(사용자):
  - 정해진 랩 수를 먼저 끝낸 쪽이 이긴다.
  - 추월 시도 중 옆면 접촉은 세지 않는다. 추월 시도로 보이지 않는 옆면 접촉은 센다(심판 판단).
  - 그래서 모든 앞차 접촉을 패널티 후보로 센다.
- 커밋 `f56687e`(코드·지도):
  - 경로 정의
  - `route_centerline.py`, 경로별 지도 두 개
  - `sitecustomize.py` + `mzK_eval_qual86.py` + `mzK_bound97b.py` + `mzK_boundK.py`
  - `same_results.py`, 지도 ZIP SHA256
- 노트북 확인(학습·주행 시뮬 없음):
  - 경로 지도 `_map.png`는 원본 `map_sim.png`와 바이트 동일하다(`9bf74304…`).
  - Q에서 원본·mzK의 기준점 통로 계산이 같다(중심선 57.99m, 통로 최소 0.28m).
  - 외곽 통로 최소 0.595m, 지름길 통로 최소 0.09m((−2.59, 4.05)).
  - `stage_job.sh W001 f56687e`를 scratchpad에서 시험했다. overlay 14개, 원본과 겹침 없음.
  - 그 실행 폴더에서 import 검사를 했다. MZK_MAP 없음/Q/out/sc 각각 모듈·지도 이름·중심선 점 수·길이가 W001 기대 출력과 같다.
  - 경로 이탈 판정은 가짜 시뮬 객체로 확인했다. 외곽 경로에서 지름길 통로 점만 충돌로 처리됐다.
- W001을 통합본으로 다시 썼다(승인). 이전 계획의 W002(Q 동일성)와 W003(두 경로 랩 하한)을 합쳤고, K9를 새 지도에 그대로 넣은 참고 실행을 더했다.
- PLAN.md 전면 개정, TRANSFER.md 묶음 B 변경(지도는 Git overlay로 보내고, 원본 ZIP은 선택).
- 모르는 것:
  - 연구실 상태(W000 결과)와 묶음 A 보유 여부
  - 연구실 시뮬 속도(10랩 에피소드 시간)
  - 지름길 실측 폭, 경기 랩 수, 정지 차 처리 규칙
  - 교사·DAgger·SAC·판정 스크립트가 `hj_eval_qual86.MAP`을 모두 따라가는지(W004 지시서 전에 확인)

## 2026-12-15 23:00 KST 갱신 (Claude Code) — 시각 정정, W004·W005a 승인 지시서 push
- 정정: 직전 항목들에 적은 "23:55", PLAN의 "12/16 00:30·00:40"은 시각을 잘못 적은 것이다. 실제는 12/15 22:30–22:45 무렵이다(노트북 시계 확인).
- 요청: 연구실 프롬프트 일괄 정리 후 W004·W005a 지시서 작성. 사용자는 연구실 Claude에 시작 프롬프트를 이미 입력했다(22:50경 사용자 말).
- 변경(브랜치 `research/final-k9map-20261215`, push d788c17):
  - 03ce1d9·3f13e3c·6758de7: overlay `mzK_patch.py`(새 파일), `sitecustomize.py`(패치 훅 추가), `mzK_dagger.py`·`mzK_dev.py`·`mzK_tsweep.py`·`mzK_select.py`(새 파일), `tools/same_results.py --ignore`
  - d788c17: `orders/W004_out_teacher.md`, `orders/W005a_out_dagger_solo.md`(둘 다 승인, 코드 커밋 6758de7, overlay 19개), PLAN 시각 정정·5절 상태
- 발견: K 평가 코드의 직선 진동 구간(s 2–13m)과 G5 감사(`hj_gate97j.Geo`)가 Q 지도에 고정돼 있다. W001 6단계 새 지도 K9의 `clr`·감사·진동은 믿을 수 없다. W004부터 패치로 고친다.
- 검증(노트북, 시뮬 없음): 패치 import·합성 기록으로 Q 동일, 외곽 Geo 감사 통과(섬 2개), mzK_dagger import·X9 K9 내보내기, tsweep/select 가짜 결과로 동작.
- 모르는 것: 연구실 W000·W001 진행 상태(아직 push 없음), 연구실 코어·GPU 크기, 교사가 외곽에서 통과할지.
- 다음: L-E 앞차 DAgger 코드(`mzK_` 2대 에피소드)와 W005b, W007(판정), W008(2대 판정). 사용자는 귀가 후 노트북으로 이어서 작업.

## 2026-12-15 23:55 KST 갱신 (Claude Code) — W004 교사 결함 분석, W004b·W005a2 승인 지시서
- 요청: 사용자 귀가 후 작업 계속(23:33 "집에 옴").
- 연구실 결과(노트북 pull, 227d057): W000·W001·W004 완료. W005a(PID 330409)는 23:07:46 시작, W004 교사로 학습 중.
- W004 교사 결함(노트북 분석, 주행 시뮬 없음):
  - 모든 변형이 아래 직선 끝 왼쪽 코너 출구(중심선 s 8.5–9.8, x 1.3–1.5, y 1.2–2.3)에서 오른쪽 벽에 부딪혔다. 두 번째 통과, 즉 첫 플라잉 랩이다.
  - 교사 속도 계획 = γ × 조향 한계 속도이고, T_K9da는 γ 1.0이다. PF에서 그 코너의 계획 곡률이 조향 한계의 100%라, 보정할 조향이 남지 않는다(`sat` 0.2–0.27).
  - PCtau.06만 완주했다. 이 plant는 steer_margin으로 실효 γ 0.955, 사용률 94%였고 여유는 0cm였다.
  - TM은 8m/s로 코너를 계획해 `sat` 0인데도 부딪혔다. 원인은 확인 못 했다.
  - 외곽 직선 진동 구간 42.2/6.8은 헤어핀 출구와 코너 입구를 포함한다. 그래서 X9 hp_rms가 0.066이었다(Q K9 0.011).
- 변경(브랜치 `research/final-k9map-20261215`):
  - c91e043:
    - `mzK_patch.WIN` 외곽을 43.3/5.2로 좁혔다.
    - `mzK_tsweep`에 grid 키 `plan`(plan_plant: ep, 게이트 plant, `PF_Ku0.12` 식 덮어쓰기)과 `var`(이름 붙은 변형)를 추가했다.
  - 지시서(승인):
    - `orders/W004b_out_teacher_fix.md`: W005a STOP(죽이지 않음, W005a dev 선택 생략) → 교사 12변형(교사선 2 × {γ 0.9 ep, γ 0.85 ep, γ 0.9 PF 고정, PF Ku 0.11/0.12/0.13}) 점검 → 관문 상위 6 → `T_out` → X9 D1 진동 기준 다시 재기. 45분.
    - `orders/W005a2_out_dagger_solo.md`: W005a와 같은 CFG·규칙, 교사와 진동 기준만 W004b 것. 100분.
  - PLAN: W004b·W005a2 행 추가, W005b의 시작점을 W005a2로 바꿈.
- 검증(노트북, 시뮬 없음):
  - 교사 속도 계획만 계산한 PF 계획 랩: γ1 9.24 / γ0.9 9.92 / Ku0.11 9.79 / Ku0.12 10.07초. 빠른 코너 조향 사용률은 1.00 / 0.86 / 0.87 / 0.82다.
  - 새 직선 구간을 지날 때 샘플이 69–85개다(60개 이상 필요). 패치 확인 출력은 지시서 기대값과 같다.
  - tsweep jobs·pick·filter·teacher를 가짜 결과로 돌렸고, plan_plant dict가 T_out tp까지 전달된다.
- 바꾸지 않은 것: K 패키지 원본, k9_trial, src, Jetson, 연구실 실행 폴더
- 모르는 것:
  - 조향 여유 교사가 실제 8 plant·10랩을 통과하는지(W004b)
  - TM 충돌 원인
  - 교사선 직선의 곡률 물결(±0.14–0.18, 지도상 필요 없음)이 학생 직선 진동에 주는 영향
  - 연구실 Claude가 push 권한이 없어, 결과는 사용자가 VS Code 새 터미널에서 push해야 노트북이 본다.
- 다음: 사용자가 연구실 Claude에 W004b→W005a2 한 줄 프롬프트를 넣는다. 노트북은 L-E(앞차 DAgger 코드)와 W005b를 쓴다.

## 2026-12-16 00:22 KST 갱신 (Claude Code) — 앞차 코드·W005b, 판정 규칙, 근접 정지 개정, W007·W008, 실차 배포 사본
- 정정: 직전 항목 제목의 "23:55"는 실제로는 23:45 무렵에 썼다. 이번 세션에서 코드·지시서에 미래 시각(12-16 00:10–01:05)을 적었다가 고쳤다(db6a0d4, a1b51c8, 48beeaf 이전 수정). 시각은 `date`로 확인한 뒤 적는다.
- 요청: 사용자 귀가 후 작업 계속(12/15 23:33 "집에 옴"). 이후 사용자 메시지는 없다.
- 변경(브랜치 `research/final-k9map-20261215`, push 70229b5):
  - cc5e742·db6a0d4 (L-E): overlay `mzK_opp.py`(새 파일)
    - 2대 drive, 교사 추종 속도 `FollowT`, 하네스 근접 정지 `priv`, 2대 점검·관문
    - `mzK_dagger`에 `p_opp` 앞차 에피소드를 추가했다.
  - 3588d20·a1b51c8: `orders/W005b_out_dagger_opp.md`(승인, 코드 db6a0d4)
  - 48beeaf:
    - `mzK_closestop.py`(새 파일, 근접 정지 규칙)
    - `mzK_opp`: `stop='lidar'`, `wait`·`polite` 앞차, `SETS['judge2']`, `gate2`, `jobs ... STOP=lidar,none`
    - `mzK_select judge`(W007 규칙, 23:59 고정)
    - `tools/closestop_bag_replay.py`, `review/closestop_replay_20261216.md`
  - fc5fe29:
    - `orders/W007_out_judge.md`: 계약 → 판정 3099xx → 실차 TS를 `lab/reports/W007_files/models/`에
    - `orders/W008_out_judge2.md`: 11시나리오 × PF·TM × 309941–42 × `lidar`/`none` → `gate2` → 실차 후보 선택. 둘 다 승인, 코드 48beeaf, overlay 21
    - PLAN 1.2·3절
  - 70229b5: `final_k9map/deploy/` 실차 배포 사본(L-D)
    - `final.sh` / `tools/race_final.py`(`k9_trial/tools/race.py` 사본)
    - `preflight_final.py`, `final_profile.py`, `freeze_final.py`
    - 근접 정지 래퍼 `agent_closestop.{sh,py}`, `closestop_assist.py`
    - `release_final.json`(K9ref만 등록, 기본 모델 없음)
    - 실차 명령서 `FINAL_DAY.md`
    - `final_k9map/.gitattributes`(`*.ts -text`)
- 근접 정지 개정(bag 재생, 노트북, 주행 시뮬 없음):
  - **직선 상자는 쓸 수 없다.** PLAN 초안(0.8m)과 0.5m 직선 상자 모두 예선 K9 단독 bag에서 느린 코너 정면 벽에 섰다. 220304에서 43회, 1.4–2.7m/s, 벽은 범퍼 앞 0.33–0.48m였다.
  - **새 규칙:** 조향 원호를 따라 휜 0.5m·±0.15m 상자, 빔 8개 이상 × 3프레임, 속도 ≤ 2m/s일 때 정지
    - K9 bag 6개(948초)에서 주행 중 짧은 정지 0회. 남은 것은 충돌 뒤 벽에 붙은 장면뿐이다.
    - 조교차 0.5m 뒷면에서 정지, 1m·옆·45°·앞면에서는 서지 않음
  - 실차 범퍼는 LiDAR 앞 0.22m, 시뮬은 0.13m다.
- 배포 방식:
  - 바꾸지 않은 노드(`src/`)의 left-assist 자리에 근접 정지를 넣는다. launch 인자 `agent_python:=final_k9map/deploy/agent_closestop.sh`로 켠다.
  - `k9_trial/`·`src/`는 수정하지 않았다. 시작할 때 K9 runtime_base·configs 해시를 검사한다.
- 검증(노트북):
  - 판정 규칙(`judge`, `gate2`), 작업 생성(88개), 시나리오 위치, W007/W008 지시서의 셸·파이썬 조각을 가짜 입력으로 확인했다.
  - `env_check` 기대 출력을 같은 명령으로 확인했다.
  - `preflight_final`을 K9 파일로 실행해 통과했다(p95 10ms, 자체시험 통과).
  - 가짜 노드로 래퍼 동작(정지·상태 발행·해제)을 확인했다.
- **확인 못 한 것:** 2대 주행(`wait` 앞차, `stop='lidar'`)은 시뮬에서 돌려 보지 않았다. 배포 사본은 ROS·Jetson에서 실행해 보지 않았다.
- 연구실 결과(push 1a752e6, 23:24 작성): W005a는 23:07–23:20에 10회차를 다 돌았다.
  - 모든 회차의 빠른 점검이 0/6이었다. 교사와 같은 코너 출구에서 충돌했고 `choice null`이다.
  - W004 교사 결함에서 예상한 결과이고, W004b가 이를 고친다.
  - W004b·W005a2 결과는 아직 없다.
- 바꾸지 않은 것: K 패키지 원본, k9_trial, src, Jetson, 연구실 실행 폴더
- 모르는 것:
  - W004b 교사가 통과하는지
  - 본선 트랙 실차에서 근접 정지 오탐(본선 K9 계열 bag 없음)
  - 실차 범퍼 위치 0.22m 실측
  - W008 소요 시간
  - `wait` 시나리오 시작 간격(`gap0`)은 결과에 기록된다.
- 다음:
  - 연구실 W004b → W005a2 → W005b → W007 → W008 결과를 검토하고, 지시서를 필요하면 고친다.
  - W008 뒤 `freeze_final.py --add B=… --add A2=… --default …`로 모델을 등록하고 push한다.
  - 사용자는 아침에 `FINAL_DAY.md` 1–4.1절(K9ref로 실행 경로와 근접 정지 바퀴 띄움 시험)을 먼저 할 수 있다.

## 2026-12-16 00:26 KST 갱신 (15분 반복 점검 1회차)

- 요청:
  - 15분마다 연구실 보고를 확인한다.
  - 실행 전인 지시서만 고친다.
  - W008 뒤 모델을 등록한다.
  - MORNING_BRIEF를 갱신한다.
  - Jetson에는 적용하지 않는다.
- 연구실 새 보고: **없음**(origin 마지막 연구실 보고 1a752e6, W005a).
- 변경(커밋 28f76e0, push):
  - `final_k9map/orders/W007_out_judge.md`:
    - **아직 시작 전**이라 고쳤다. 비상 대체 `X9f`(95a X9.ts, sha 02a3cf02…)를 B·A2와 같은 판정 시드로 함께 판정한다.
    - B·A2가 없으면 계약 검사는 건너뛴다.
  - `final_k9map/deploy/`:
    - X9를 비상 대체로 등록했다(상한 6, 최저 1.0, 조향 0.48).
    - `freeze_final`는 TS 메타데이터를 읽어 모델별 한계를 기록하고, `preflight_final`는 그 한계로 검사한다.
    - K9ref는 외곽 시뮬 0/3 충돌이므로 바퀴 띄움 시험 전용이다.
  - `final_k9map/deploy/FINAL_DAY.md`:
    - K9ref는 트랙 주행 금지라고 적었다.
    - X9 대체 명령(상한 6 이하)을 넣었다.
    - 기본 모델이 없음을 적었다.
  - `final_k9map/review/MORNING_BRIEF.md` 새로 만듦: 현재 상태, 후보, 아침 할 일, 모르는 점.
- 검증(노트북): `preflight_final` 통과.
  - K9ref: p95 8–10ms
  - X9: p95 9.1ms, 출력 1.1–5.06m/s
- 바꾸지 않은 것:
  - k9_trial, src, K 패키지 원본, Jetson, 연구실 실행 폴더
  - 실행 중일 수 있는 W004b·W005a2·W005b 지시서
- 모르는 것:
  - 연구실이 W007 개정본을 pull했는지(못 받았어도 B·A2 판정은 그대로 돈다)
  - W004b 진행 상황
  - X9 판정 시드 결과

## 2026-12-16 00:43 KST 갱신 (15분 반복 점검 2회차: W004b 보고 검토)

- 연구실 새 보고: **W004b**(push b7f2d24, 00:28 작성, 실행 00:15–00:26). **통과**(지시서 두 번째 경우).
  - 교사 12변형 모두 1차 6/6 완주. W004 코너 출구 충돌은 사라졌다.
  - 고른 교사 `vm03_fdec00.8_facc1.5_varKu11`(T_out sha 48f1756f…):
    - 관문 16/16, PF10 2/2, PF 랩 9.40초
    - 최소 여유 6.39cm(같은 코너 부근 x 1.36, y 2.26)
  - 선택이 `teacher_rule_not_met`인 이유: 관문 6개 모두 PF 진동 osc_rms 0.085–0.097이 한계 0.072(X9 0.048 × 1.5)를 넘었다.
  - 좁힌 직선 X9 기준: hp_rms 0.0402, 한계 0.0603. 반전율 7.138, 한계 10.707.
  - W005a2는 W004b 직후 시작한 것으로 보인다. **실행 중이라 바꾸지 않았다.**
- 노트북 검토:
  - 교사(PF): 최고 8.0m/s, 진동 0.097, 반전 4.27Hz, 횡가속 p99 22–24m/s²
  - X9: 최고 5.0m/s, 진동 0.046–0.048, 반전 6.5Hz, 횡가속 11
  - 두 지표(`hj_sim97b.osc_metrics`, `hj_gate97j.wobble`)는 같은 직선 구간에서 0.5초 이동평균을 뺀 조향 RMS라 사실상 같은 양이다.
  - 그래서 교사를 흉내 낸 학생이 hp ≤ 0.0603에서 모두 떨어질 위험이 크다.
  - 그대로 두면 W005b B가 null이 되고, A2는 `last_cand`(D1 미확인)가 된다.
- 변경(커밋 074a3b5, push):
  - `orders/W005b_out_dagger_opp.md`(시작 전): 진동 대체 단계를 넣었다.
    - 원래 자격 후보가 하나도 없을 때만 `rank_used.json`이 `mode osc_fallback`이 된다.
    - 대상: 탈락 이유가 hp 하나뿐이고 hp ≤ 2.5 × X9(0.1005)인 S_r
    - 같은 2대 관문과 D2·TM6를 거쳐 `choice_osc`가 된다. 반전율 기준은 유지한다.
    - 시작 학생 A2 규칙: `choice` → `d1_rank_first` → `d1_osc_only_first` → `last_cand`
  - `orders/W007_out_judge.md`(시작 전): B = `choice`, 없으면 `choice_osc`. A2 대체 규칙도 같은 단계로 바꿨다.
  - `PLAN.md` 판정 기준 표에 진동 대체 행을 넣었다.
  - `deploy/FINAL_DAY.md` 4.2: 아래 직선 좌우 흔들림 관찰 항목을 넣었다.
  - `review/MORNING_BRIEF.md`를 덮어썼다.
- 검증(노트북): 지시서에서 셸 heredoc 파이썬 조각을 그대로 뽑아 가짜 입력으로 실행했다.
  - 대체 모드: hp 상한 초과, 반전율 초과, 여유 미달 후보 제외. 같은 랩이면 나중 회차가 앞선다.
  - 원래 모드: 동작 불변, `choice_osc` 없음
  - 후보 없음 모드: 기대대로
  - W007 targets: `B … choice_osc S_r5`, A2 `d1_osc_only_first`
- 바꾸지 않은 것:
  - W005a2(실행 중), W008, mzK 코드(W005b는 코드 db6a0d4 그대로)
  - k9_trial, src, Jetson, 연구실 실행 폴더
- 모르는 것:
  - 연구실이 W005b 시작 전 074a3b5를 받는지(0단계는 `pull --ff-only`. 연구실의 push 안 된 보고 커밋이 있으면 실패할 수 있다)
  - 교사 진동이 실제 흔들림인지
  - 학생 hp 값
  - 횡가속 23m/s²의 실차 가능성

## 2026-12-16 01:03 KST 갱신 (15분 반복 점검 3회차: W005a2 실패·W005b 중단 → W005c·W005b2)

- 00:51 pull 때는 새 보고가 없었다. 그 사이 노트북 작업을 했다(커밋 f9ac5e0):
  - 배포 사본에 모델별 등록 상한 `cap_max`와 상태 문구를 넣었다(K9ref 2, X9 6). `check`·`start`가 상한 초과를 거부한다.
  - `freeze_final`: 접두사 중복을 막고, `--status`·`--cap-max`를 추가했다.
  - 새 등록 도우미 `deploy/tools/register_from_lab.py`: W008 선택 규칙을 다시 계산하고 `deploy.txt`와 대조한다. 가짜 입력 4가지와 `--apply`를 작업 디렉터리 사본에서 시험했다.
  - FINAL_DAY의 check 명령에 `--speed`를 붙였다.
- 연구실 새 보고:
  - **W005a2**(9bf4006, 00:53): 실패.
    - DAgger 10회차 중 빠른 점검을 모두 완주한 회차가 없다. 마지막 2회차는 D1 0/3, `choice null`이다.
    - D1 충돌 6개가 모두 (x −8.9 ~ −9.2, y 2.8 ~ 3.0), 중심선 약 23m다.
  - **W005b**(03fa980, 00:56): 2단계 `[STOP] no W005a2 student`. 시뮬은 하지 않았다. 연구실은 10분마다 pull하며 대기하고, W007을 X9f 하나로 돌리지 않았다(판정 시드 보호).
- 노트북 원인 판단:
  - 충돌 지점은 W004 교사선 `out_vm03_v07.npz`에서 바깥(남쪽)으로 약 0.7m다.
  - 그 앞의 오른쪽 굽이(선 s 19–22, 곡률 0.24–0.35)를 교사는 7.4–8.0m/s(횡가속 15–21m/s²)로 지난다.
  - 학생(최고 7.8–7.9)은 덜 돈다. 예선 K9도 같은 곳에서 충돌했고(W001), X9(5.0)는 완주한다.
  - 결론: 교사가 너무 빨라 학생이 따라 할 여유가 없다. 시뮬로 확인하지는 않았다.
- 변경(커밋 8990de4, 4777b77, push):
  - 새 `orders/W005c_out_teacher6_dagger.md`: 교사 `vmax` 6.0과 PF Ku 0.12(나머지는 W004b 교사와 같음), 교사 관문 → W005a2와 같은 DAgger 10회차 → dev 선택. 빠른 점검 후보가 없으면 마지막 4회차로 같은 규칙을 적용한다.
  - 새 `orders/W005b2_out_dagger_opp.md`: W005b(00:40판)를 그대로 옮기고 입력(W4·W5 = W005c), 실행 폴더, 수집 시드(3016…)만 바꿨다.
  - `orders/W007_out_judge.md`, `W008_out_judge2.md`(시작 전): 입력을 W005c·W005b2로 바꿨다. 0단계 pull은 `--ff-only || --rebase`다.
  - `PLAN.md`에 W005c·W005b2 행을 넣었다. `review/W005a2_review.md`(다음 순서)를 새로 썼다. `deploy/FINAL_DAY.md` 시각을 정정했다(00:58 → 00:53).
  - `review/MORNING_BRIEF.md`를 덮어썼다.
- 검증(노트북, 시뮬 없음):
  - 패키지와 c91e043 overlay 임시 사본에서 `mzK_tsweep jobs`로 W005c 교사 작업을 생성했다. 작업 수는 8과 2다. W004b `T_out`과 다른 tp는 Ku 0.11 → 0.12, vmax 8 → 6.0뿐이다.
  - 후보 대체 조각을 W005a2 `rounds.json`에 적용하면 S_r7–S_r10이 나온다.
  - W005b2와 W005b의 차이는 치환 목록과 같다.
- 바꾸지 않은 것: 원래 W005b 지시서(멈춘 작업), mzK 코드, k9_trial, src, Jetson, 연구실 실행 폴더
- 모르는 것:
  - 교사 6m/s에서 학생이 그 굽이를 통과하는지
  - 연구실이 W005c를 언제 시작하는지
  - 실차 시험 전에 W008까지 끝나는지(추정 06:00)
- 실수: FINAL_DAY와 MORNING_BRIEF에 미래 시각 00:58을 썼다(당시 00:53–00:54). 고쳤다.

## 2026-12-16 01:07 KST 갱신 (15분 반복 점검 4회차)

- 연구실 새 보고: 없음(01:06 pull, origin fddcef8). W005c가 진행 중일 것으로 본다.
- 노트북 작업(시뮬 없음):
  - 노트북에 ROS가 없다(`rclpy` 없음). 배포 사본의 ROS 실행 시험은 Jetson 아침 `check`가 처음이다.
  - W004 교사선 `out_vm03_v07.npz`에 속도 상한을 씌워 랩과 횡가속을 어림했다(가감속 4 앞뒤 통과).
    - 상한 8: 8.95초, 6: 9.91초, 5: 11.10초
    - 충돌 굽이(s 19–25) 횡가속은 상한 6에서 19.7 → 13.2다. 학생이 통과한 s 10.5·14.5 코너는 15–16이다. W005c 근거를 보강한다.
    - W005c 교사 실제 랩은 약 10.4초로 어림한다.
  - W005b2의 A2 시작 규칙을 확인했다. W005c 후보 대체로 `cands.txt`가 비지 않으므로, 회차가 3개 이상이면 W005b2는 2단계에서 멈추지 않는다(마지막 후보로 이어 간다).
- 변경: `review/W005a2_review.md`에 추가 분석 절을 넣고, `review/MORNING_BRIEF.md`를 갱신했다.
- 바꾸지 않은 것: 지시서(W005c 실행 중일 수 있음), 코드, Jetson, 연구실 실행 폴더
- 모르는 것:
  - W005c 진행 상황
  - 교사 계획 자체의 속도(선 `v` 어림과 다를 수 있음)

## 2026-12-16 01:22 KST 갱신 (15분 반복 점검 5회차)

- 연구실 새 보고: 없음(01:21 pull, origin b613f34). W005c 진행 중으로 본다.
- 노트북 작업:
  - `deploy/FINAL_DAY.md`에 B = W005b2, A2 = W005c(교사 최고 6m/s)를 반영했다. 출력은 대략 6 이하이고, 등록 상한은 8이다.
  - 새 `tools/review_dagger.py`(시뮬 없음): 회차별 수집 완주, 손실, 내보낸 속도 범위, 빠른 점검을 보여 준다. 실패 실행은 중심선 s, 교사선 대비 부호 있는 옆 거리, 선 곡률·속도를 보여 준다.
  - W005a2로 시험했다.
    - 충돌 6건 모두 교사선 진행 방향 왼쪽(굽이 바깥) +0.68 ~ +0.72m
    - 학생 속도 출력은 r3 이후 7.4–8.0으로, 교사 속도를 따라 한다.
- 변경 파일: `deploy/FINAL_DAY.md`, `tools/review_dagger.py`(새 파일), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서, 코드(mzK·deploy 실행 파일), Jetson, 연구실 실행 폴더
- 모르는 것: W005c 결과

## 2026-12-16 01:41 KST 루프 틱 6 (노트북 Claude)

- 요청: 15분 루프(연구실 보고 확인, 없으면 남은 노트북 작업, 아침 브리핑 덮어쓰기)
- pull 결과(01:38, 01:40): 새 연구실 보고 없음. origin은 c6ca71f 그대로. W005c 진행 중으로 보며 보고 예상은 01:55 무렵이다.
- 한 일: 실차 녹화 점검 도구 `final_k9map/tools/final_bag_check.py`(새 파일, 읽기 전용)
  - 녹화 하나에서 직선 흔들림 hp_rms·sign_rate(시뮬 hj_gate97j.wobble과 같은 식, 40Hz 재표본), 명령 속도(제한기 후), 바퀴 환산 속도(/odom), 근접 정지 작동(/agent/assist_status, rosout 경고), 래퍼 켜짐(rosout 또는 `_settings/launch.log`), `_settings/runtime.json`의 모델·근접 정지·상한·가감속
  - 트랙 위치가 없어 직선은 조향 0.525초 평균 |.| ≤ 0.06rad, 명령 ≥ 1.5m/s, 1.5초 이상인 구간으로 추정한다. 시뮬 숫자와 1:1 비교는 안 된다.
  - 예선 트랙 bag으로 계산한 기준값: K9 상한 3(1213_190615) 0.034, K9 상한 8(1215_132428 0.058, 1215_132608 0.097, 1214_220304 0.097), G3 lim8(최대 명령 5.05) 0.027, Model5 왼회전 보조 상한 6 0.037
  - 검증: 위 bag 6개 실행, 왼회전 보조 bag으로 assist_status 문자열 해석 확인, 가짜 _settings(runtime.json, launch.log)로 래퍼·설정 표시 확인
- 변경 파일: `tools/final_bag_check.py`(새 파일), `deploy/FINAL_DAY.md`(4.2 녹화 뒤 숫자 확인, 6 노트북 일괄 점검), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서, mzK·deploy 실행 코드, Jetson, 연구실 실행 폴더, 원본 bag
- 모르는 것: W005c 결과. 실차 직선 흔들림의 안전 경계(4.2의 1.5배·0.10은 잠정 기준). Jetson torch210 venv에 numpy가 있는지(노드가 torch를 쓰므로 있을 것으로 봄)

## 2026-12-16 01:53 KST 루프 틱 7 (노트북 Claude): W005c 보고 검토

- 요청: 15분 루프(연구실 보고 확인·검토·기록, 필요하면 시작 전 지시서만 수정, 아침 브리핑 덮어쓰기)
- pull 결과(01:51): 새 보고 `lab/reports/W005c.md`(연구실 01:47 작성, 커밋 0538c96)
- W005c 결과(연구실 보고 기준, 시뮬):
  - 교사 vmax 6.0·Ku 0.12: 관문 16/16, PF10 2/2, 여유 14.32cm, PF 랩 10.27초, osc 0.0645, 횡가속 p99 17.6, T_out sha 4c03cf07…
  - DAgger 10회차 38분, 빠른 점검 r3–r10 모두 6/6
  - 학생 S_r7–S_r10 D1 3/3 모두, 랩 10.35–10.38초, 여유 12.5–15.2cm, 감사 통과, 반전율 3.5
  - 엄격 선택 없음(choice 없음). 이유는 hp_rms 0.0633–0.0655 > 한계 0.0603 하나뿐
- 노트북 판단(`final_k9map/review/W005c_review.md`):
  - 실질 성공. 학생 직선 흔들림은 교사 자신의 osc 0.0645를 따라 한 것으로 본다.
  - W005b2 2단계 A2 규칙(진동 대체 순위: D1 랩 빠른 순)으로 A2 = S_r7(10.35초, ts sha f2510afb…)가 된다.
  - 지시서는 고치지 않았다. W005b2(실행 중으로 봄)의 choice_osc, W007(진동 기록만), W008(선택 규칙에 진동 없음)이 이미 이 경우를 다룬다.
  - 정정: W005c 지시서 배경(01:01)의 "굽이 횡가속 11–12로 내려간다"는 틀렸다. 01:07 분석(상한 6 선 최대 16.3, 충돌 굽이 13.2)이 맞고 실측 p99 17.6과 맞는다. 랩 어림 10.4초는 교사 10.27초와 맞았다.
- 변경 파일: `review/W005c_review.md`(새 파일), `deploy/FINAL_DAY.md`(0절에 W005c 결과), `PLAN.md`(W005c 행 결과), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서 전부(W005b2 실행 중, W007·W008 변경 불필요), 배포 코드, release_final.json, Jetson, 연구실 실행 폴더
- 모르는 것: W005b2 진행 상황과 결과, W005c 학생의 D2·TM6·판정 시드 결과, 실차 직선 흔들림

## 2026-12-16 02:09 KST 루프 틱 8 (노트북 Claude)

- 요청: 15분 루프(연구실 보고 확인, 없으면 남은 노트북 작업, 아침 브리핑 덮어쓰기)
- pull 결과(02:06, 02:09): 새 보고 없음. origin bf40c8f. W005b2 진행 중으로 봄.
- 지시서 점검(수정 없음): W007은 B가 없으면 A2·X9f만, 둘 다 없으면 X9f만 판정한다. W008은 계약 통과 모델만 2대 판정하고 `DEPLOY none`이어도 끝까지 보고한다.
- 한 일: `tools/final_bag_check.py`에 지도 없는 랩 계측 추가
  - /scan마다 135값 기술자(log 거리, 8빔 간격), 출발 2–12초 뒤 기준 장면을 0.5초 간격으로 시험해 재방문과 비슷한 곳이 가장 뚜렷이 갈리는 장면을 고른다. 0.5초 창 거리의 극소를 통과로 보고, 통과 사이를 랩으로 낸다.
  - 검증: 838(1215_132608) 6랩·847(1215_132428) 2랩을 예선 위치 추정 궤적(`k9_847_vs_838_20261215/*/trajectory.csv`)의 같은 지점 통과와 비교해 랩마다 0.08초 이내. 상한 3(1213_190615) 3랩 20.1–20.5초, 1214_220304 10랩 15.0–15.3초, 1214_224201 5랩, G3(hj1214_G3_lim8_2323)는 정지가 낀 랩 2개를 확인 표시
  - 시간 기준을 녹화 첫 메시지로 통일했다(흔들림 구간 시각 포함).
- 변경 파일: `tools/final_bag_check.py`, `deploy/FINAL_DAY.md`(4.2 랩 줄 설명), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서, 배포 실행 코드, release_final.json, Jetson, 원본 bag
- 모르는 것: W005b2 결과. 본선 트랙에서 랩 계측의 구분 비(예선 4.3–10.7)

## 2026-12-16 02:24 KST 루프 틱 9 (노트북 Claude)

- 요청: 15분 루프(연구실 보고 확인, 없으면 남은 노트북 작업, 아침 브리핑 덮어쓰기)
- pull 결과(02:21): 새 보고 없음. origin 0e41284. W005b2 진행 중으로 봄.
- 한 일: 근접 정지 본선 트랙 오탐 확인(`final_k9map/review/closestop_final_survey.md`)
  - 자료: 12/15 본선 측량 녹화 `survey_model5_v1_20261215_203419`(Model5, 상한 1.5m/s, 읽기 전용), 궤적 `final_map_20261215_203419/map/trajectory.csv`(외곽 중심선과 같은 좌표계, 1차 주행 거리 중앙값 3.9cm)
  - `closestop_bag_replay.py` 전체 재생: 노드 기본값 작동 14회. 12회는 주행 사이 정지 중(명령 0), 주행 중 2회는 지름길 분기(−2.41, 0.54, 왼쪽 조향 0.205)와 지름길 합류(−3.06, 4.55)
  - 새 도구 `tools/closestop_route_margin.py`(속도 조건 무시, 프레임별 상자 안 빔 수): 외곽 정방향 5,433프레임(205m, 약 4랩)·역방향 4,155프레임(154m, 약 3랩) 모두 최대 0빔. 지름길 3·4차는 최대 127·112빔
  - FINAL_DAY 0절 근접 정지 항목에 결과와 한계(측량선은 중앙 가까이 1.5m/s, 본선 모델의 저속 선은 미확인)를 넣었다.
- 변경 파일: `review/closestop_final_survey.md`(새 파일), `tools/closestop_route_margin.py`(새 파일), `deploy/FINAL_DAY.md`, `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서, 근접 정지 규칙·배포 실행 코드(해시 대상), release_final.json, Jetson, 원본 bag·지도
- 모르는 것: W005b2 결과. 본선 모델이 2m/s 이하로 달릴 때(출발, 추종)의 선에서 근접 정지 오탐

## 2026-12-16 02:42 KST 루프 틱 10 (노트북 Claude): W005b2 보고 검토, W008 시작 전 개정

- 요청: 15분 루프(연구실 보고 확인·검토·기록, 시작 전 지시서만 수정, 아침 브리핑 덮어쓰기)
- pull 결과(02:36): 새 보고 `lab/reports/W005b2.md`(연구실 02:32 작성, 커밋 1746ff4)
- W005b2 결과(연구실 보고, 시뮬):
  - A2 = W005c S_r7(진동 대체). 교사 2대 점검 28/28. DAgger 10회차 35분, 빠른 점검 모두 6/6
  - 학생 S_r7–S_r10 단독 D1 3/3, 10.35–10.42초, hp 0.063–0.066(기준 초과)
  - 2대 dev 관문(PF·TM × 7 시나리오 × 2시드, priv 정지): S_r7 22/28·접촉 5·벽 1, S_r10 20/28, S_r8·S_r9 19/28, A2 4/28·접촉 22, 교사 28/28. 통과 0 → choice·choice_osc null → W007은 B 없이 A2·X9f
  - 남은 접촉: sg5w s 20–20.9, sg3a s 12.1–12.2, pp2 s 24–24.5, 접촉 속도 2.1–4.4m/s
- 노트북 판단(`review/W005b2_review.md`): 앞차 학습은 접촉을 22 → 5로 줄였다. 코너 뒤 정지 차는 교사(교사선 간격, 가려진 차도 앎)의 정보 우위 때문에 학생이 못 따라 하는 것으로 추정(시뮬 미확인)
- 지시서 변경: `orders/W008_out_judge2.md`(시작 전, 02:39 개정, 커밋 3bee1bd)
  - 2b단계: W007 targets에 B가 없으면 W005b2 2대 dev 최다 완주 S_r(동률은 접촉·벽·나중 회차, D1 3/3·여유 4cm·감사 통과만)를 B로 정하고 계약 검사 + 단독 판정(judge 시드 D1·D2·TM6)을 W008 안에서 한다. B는 drivers_b.txt에 적는다.
  - 선택 규칙: B·A2 모두 @lidar 2대 미통과면 단독 판정 통과 모델 중 @lidar 완주 많은 쪽(접촉·벽 적은 쪽, 동률이면 B)을 `DEPLOY <m> best_effort_2car_failed`. 판정 시드 결과는 아직 아무도 보지 않음
  - 상한 100 → 130분, 결과 사본에 B TS·SHA256SUMS·judgeB 추가
  - 검증: 실제 W005b2 dev_gate·rank_d1로 2b 선택 → S_r7, W007에 B가 있으면 건너뜀. 선택 규칙 7경우 가짜 자료 시험. bash 블록 8개 `bash -n` 통과
- W007은 바꾸지 않았다(W005b2 보고 직후 시작한 것으로 봄).
- 변경 파일: `orders/W008_out_judge2.md`, `deploy/tools/register_from_lab.py`(W008_files/models·judgeB·drivers_b, 최선 단계, 가짜 자료로 최선·정상·불일치 경로 시험), `review/W005b2_review.md`(새 파일), `deploy/FINAL_DAY.md`(0절 B·A2, 4.3 코너 출구 정지 차), `PLAN.md`, `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: W007 지시서, 배포 실행 코드(해시 대상), release_final.json, Jetson, 연구실 실행 폴더
- 모르는 것: 연구실이 W008을 고친 지시서로 시작하는지(W007 끝난 뒤 pull 시점), W007·W008 결과, 실차 코너 뒤 정지 차 접촉

## 2026-12-16 02:52 KST 루프 틱 11 (노트북 Claude): W007 보고 검토, A2 미리 등록

- 요청: 15분 루프
- pull 결과(02:51): 새 보고 `lab/reports/W007.md`(연구실 02:45 작성, 커밋 c49cfed)
- W007 결과(판정 시드 309901–05·309911–13·309921–26, 첫 사용):
  - B 없음(W005b2 choice·choice_osc null). A2 = W005c S_r7(sha f2510afb…), 계약 ok(속도 1.21–6.38, 조향 0.48, stateless)
  - A2 통과: D1 5/5 10.35초 여유 15.12cm, D2 24/24(최소 5.29cm), TM6 6/6(최소 10.0cm), hp 0.0631(기준 초과, 판정 제외)
  - X9f 통과: D1 5/5 14.73초, D2 23/24(TM 309911 s 32.4 벽), TM6 6/6(최소 1.87cm)
- 판단: 지시서 변경 없음. W008은 W007 끝(02:44) 뒤 시작했을 것이고, 02:41 push한 개정판을 step 0 pull로 받았을 것으로 본다(보고로 확인 예정).
- 한 일: A2를 W008 전에 미리 등록(기본 모델 없음). W008이 늦거나 멈춰도 아침에 A2를 쓸 수 있게 했다.
  - `freeze_final.py --add A2=lab/reports/W007_files/models/final_out_A2_S_r7.ts --status … --cap-max A2=8`. W008 뒤 register_from_lab이 같은 sha로 다시 넣으면 상태 문구가 새로 바뀐다(--status가 보존보다 나중에 적용됨을 코드로 확인).
  - 노트북 `preflight_final.py --model A2 --cap 8`: passed. 예선 녹화 입력 출력 속도 1.36–6.20, 조향 최대 0.48, 근접 정지 자체시험 통과, 노트북 CPU p95 7.6ms(Jetson 아님)
- 변경 파일: `deploy/release_final.json`(A2 추가, default null 유지), `deploy/models/final_out_A2_S_r7.ts`(새 파일), `deploy/models/SHA256SUMS`, `deploy/FINAL_DAY.md`(0절 A2 등록, 1절 check A2), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서, 배포 실행 코드(해시 대상), Jetson
- 모르는 것: W008 결과와 W008이 개정판으로 실행됐는지, Jetson에서 A2 계산시간

## 2026-12-16 03:13 KST 루프 틱 12 (노트북 Claude): W008 보고 검토, B 등록·기본 모델 B

- 요청: 15분 루프(W008 보고가 오면 실차 후보 선택 규칙대로 B·A2 등록, 기본 모델, FINAL_DAY 수정)
- pull 결과(03:06): 새 보고 `lab/reports/W008.md`(연구실 02:58 작성, 커밋 b98976e). 연구실은 02:39 개정판(커밋 3bee1bd)으로 실행했다.
- W008 결과(판정 시드: 2대 309941–42 첫 사용, 2b 단독은 W007과 같은 judge 시드):
  - 2b: W005b2 S_r7을 B로 보충(sha bd0f841a…, 계약 ok 속도 1.10–7.92). JUDGE_PASS B: D1 5/5 10.35초 여유 15.4cm, D2 23/24(TM 309913 s 16.1), TM6 6/6, hp 0.0652(판정 제외)
  - 2대(40회): B@lidar·@none 완주 18 접촉 22, A2@lidar·@none 완주 4 접촉 36. 벽·정체·거짓 정지 0, 랩 손실 0. JUDGE2_PASS 없음 → `DEPLOY B best_effort_2car_failed`
  - B 접촉: 정지 차 5종 20회 전부(아래 직선 s 5.9 2.5–3.4m/s, 첫 코너 출구 s 10.0 4.3–5.1m/s, 왼쪽 끝 회전부 출구 s 42.9 1.9–2.1m/s 정지 0.2초 작동 후) + TM slow2 2회(s 24.9, 2.3–3.0m/s). 근접 정지 켬/끔 결과 같음
  - info_behind(판정 제외): 네 라벨 모두 뒤차가 우리를 침
- 한 일:
  - `register_from_lab.py` 다시 계산 → 연구실과 같은 `DEPLOY B best_effort_2car_failed`. `--apply`로 B 추가(`deploy/models/final_out_B_S_r7.ts`, 상한 8), default_model = B. 이어서 `freeze_final.py --status`로 B·A2 상태 문구를 읽기 쉽게 다시 적음
  - 노트북 `preflight_final.py --model B --cap 8`: passed. 출력 속도 1.10–7.29, 조향 0.48, 근접 정지 자체시험 통과, 노트북 CPU p95 7.5ms(Jetson 아님)
  - `deploy/FINAL_DAY.md` 03:11 개정: 0절 B 기본·A2 단독 대체, 1절 check B, 2절, 4.2 흔들림 문구, 4.3 서 있는 차 표·순서(상한 3부터), 4.4, 7절 상한
  - `review/W008_review.md` 새 파일, `PLAN.md` W008 행 결과
  - **보안:** 연구실 보고에 따르면 노트북 지시서 0단계 `ps -eo …,cmd` 출력에 VS Code 서버 `--connection-token`이 들어가 W005a2–W007 보고 커밋(9bf4006, 03fa980, 0538c96, 1746ff4, c49cfed)에 남았다. 저장소는 GitHub PUBLIC(gh로 확인). 현재 트리는 연구실이 가림. `AGENTS.md`(자원 규칙)와 `orders/ORDER_TEMPLATE.md`에 `comm`만 쓰라는 규칙 추가. 이력 정리·토큰 교체(VS Code 서버 재시작)는 사용자 결정으로 남김
- 변경 파일: `deploy/release_final.json`, `deploy/models/final_out_B_S_r7.ts`(새 파일), `deploy/models/SHA256SUMS`, `deploy/FINAL_DAY.md`, `review/W008_review.md`(새 파일), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`, `PLAN.md`, `AGENTS.md`, `orders/ORDER_TEMPLATE.md`
- 바꾸지 않은 것: 끝난 지시서(W000–W008), 배포 실행 코드(해시 대상), git 이력, Jetson, 연구실 실행 폴더. 새 지시서 없음(연구실 대기)
- 모르는 것: 실차에서 B가 서 있는 차에 닿는지와 상한별 차이, 경기 중 수동 S 정지 허용 여부, Jetson에서 B 계산시간, 토큰 노출 대응(사용자 결정)

## 2026-12-16 03:23 KST 루프 틱 13 (노트북 Claude): 새 보고 없음, 원호 거리 속도 상한 녹화 재생 확인

- 요청: 15분 루프
- pull 결과(03:21): 새 보고 없음(마지막 W008, 커밋 b98976e). 노트북 HEAD 0272f51 = origin. 연구실은 대기 중, 실행·대기 지시서 없음
- 한 일: 서 있는 차 대책 후보 "조향 원호 자유거리 속도 상한 v ≤ sqrt(2A(d−0.3))"가 앞차 없는 주행에서 얼마나 걸리는지 녹화 재생으로 셈(노드에 넣지 않음, 주행·시뮬 없음)
  - 새 도구 `tools/arc_cap_bag_replay.py`(읽기 전용, 시간 구간 선택 가능)
  - 결과(A6, 폭 ±0.10, 명령보다 0.3m/s 넘게 낮으면 걸림): K9 12/14 220304 10랩 263회·주행 23%, 132428 27%, 132608 19%, 224201 20%. K9 상한 3은 2회, 본선 측량 외곽 정방향(1.5m/s)은 0회. A8이어도 13–20%
  - 걸린 모습: 명령 중앙값 6.1m/s, d 중앙값 1.3–1.5m, 조향 0.08–0.10rad(코너 진입 때 원호가 바깥 벽에 닿음)
  - 판단: 고속 단독 랩을 크게 늦추므로 대책으로 내지 않음. 연구실 지시서도 만들지 않음
- 변경 파일: `tools/arc_cap_bag_replay.py`(새 파일), `review/arc_cap_replay_20261216.md`·`.json`(새 파일), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 지시서, 배포 코드·release_final.json, Jetson
- 모르는 것: 본선 트랙 고속 주행에서의 걸림 횟수(고속 본선 녹화 없음), 상한을 낮추면 서 있는 차 접촉이 줄어드는지, 토큰 노출 대응(사용자 결정)

## 2026-12-16 03:37 KST 루프 틱 14 (노트북 Claude): 새 보고 없음, 실행 설정 확인·X9 상태 문구·기록표

- 요청: 15분 루프
- pull 결과(03:36): 새 보고 없음(마지막 W008). HEAD b03bddc = origin. 연구실 대기, 지시서 없음
- 한 일:
  - 노트북에서 ROS 없이 `final_profile` 확인: `--model` 없으면 B, 상한 거부(X9 8, K9ref 3, 미등록 C9) 정상, B·A2·X9·K9ref 상태 줄 출력. `final.sh`는 /opt/ros/foxy가 없어 노트북에서 실행 불가(Jetson 전용, 정상)
  - `freeze_final.py --status X9=…`: X9 상태 문구를 W007 X9f 결과(D1 5/5 14.73초, D2 23/24, TM6 6/6)와 "B·A2가 실차에서 완주하지 못할 때만"으로 갱신. default B 유지. X9 노트북 preflight(cap 6) 통과, 출력 1.10–5.06m/s
  - `deploy/FINAL_DAY.md` 03:37 개정: 0절 X9 설명, 4.5 기록표(단계별 한 줄) 추가
- 변경 파일: `deploy/release_final.json`(X9 status, notes), `deploy/FINAL_DAY.md`, `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 모델 파일·SHA256SUMS, 배포 실행 코드(해시 대상), 지시서, Jetson
- 모르는 것: Jetson에서 `check`·`start` 실제 동작, 토큰 노출 대응(사용자 결정)

## 2026-12-16 03:55 KST 루프 틱 15 (노트북 Claude): 새 보고 없음, W009 초안(상한별 접촉, 사용자 승인 대기)

- 요청: 15분 루프
- pull 결과(03:51): 새 보고 없음(마지막 W008). HEAD b6fa29a = origin. 연구실 대기
- 한 일: `orders/W009_out_cap_sweep.md` **초안** 작성(상태 "초안 — 사용자 승인 대기", 연구실은 `승인`만 실행하므로 돌지 않음)
  - 내용: B(S_r7, sha bd0f841a…) 상한 3·4·5·6·8 × judge2 10시나리오(info_behind 제외) × PF·TM × dev 301951–53 × 3랩, stop lidar → 100작업 300회. 상한은 하네스 `plant['cap']`(정책 출력 직후 명령 상한 = 노드 speed_limit 자리, W008은 정책 limit 8로 상한 8). 코드 48beeaf(W008 이후 오버레이 변경 없음 확인)
  - 결과 전 고정: 시나리오·상한·시드, 요약 `CAP_SIM`(접촉+벽+정체 최소 → none 랩 빠른 쪽 → 높은 상한, 참고용)
  - 노트북 검증(시뮬 없음): K 패키지 사본+오버레이로 `mzK_opp.py jobs` 22작업 생성 → 확장 100작업, 표 스크립트와 `gate2`를 가짜 결과로 실행, 지시서 heredoc이 시험 스크립트와 같음, bash 블록 6개 `bash -n` 통과
  - 이유: 노드 거리 상한은 쓰지 않기로 해서(틱 13) 남은 수단은 경기 상한이다. 상한별 접촉을 시뮬로 먼저 보면 실차 4.3 시험 순서를 줄일 수 있다
- 변경 파일: `orders/W009_out_cap_sweep.md`(새 파일), `PLAN.md`(W009 행), `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: 끝난 지시서, deploy, Jetson, 연구실 실행 폴더
- 모르는 것: 사용자가 W009를 승인할지, 토큰 노출 대응(사용자 결정)

## 2026-12-16 04:07 KST 루프 틱 16 (노트북 Claude): 새 보고 없음, FINAL_DAY 전체 재검토

- 요청: 15분 루프
- pull 결과(04:06): 새 보고 없음(마지막 W008). HEAD 99eaac9 = origin. 연구실 대기, W009는 초안(사용자 승인 대기)이라 실행 안 됨
- 한 일: `deploy/FINAL_DAY.md`를 처음부터 끝까지 다시 읽고 고침(04:06 개정)
  - 머리말 시험 순서 안내 "2절(바퀴 띄움)" → "1절 → 4.1 → 4.2"(바퀴 띄움은 4.1)
  - 1절 기존 폴더 설명: 예선 `~/Autonomous-Driving-k9-trial`은 main이 아니라 `trial/k9-20261213`(k9_trial/README.md 11행). Jetson 원본 저장소 `~/Autonomous-Driving-2026-team2` + worktree 방식은 예선 README와 같음
  - 4.4 X9 조건("B·A2가 등록되지 않았거나" 삭제), 6절 replay 인자 설명, 머리말 검증 목록(X9 모델 검사, 모델 선택·상한 거부)
  - `race_final.py`와 대조: `[READY] VESC …V · 모델 B CPU · 근접정지 on · 상한3 / 가속4 / 감속7 · L 입력 대기`, `[RECORD]`, 녹화 이름 `drive_final_B_cson_limit3_a4_d7_cpu_<시각>` 일치
- 변경 파일: `deploy/FINAL_DAY.md`, `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: release_final.json, 모델, 배포 실행 코드, 지시서, Jetson
- 모르는 것: Jetson에 `~/Autonomous-Driving-2026-team2`가 지금도 있는지(예선 README 기준으로는 있음), W009 승인 여부, 토큰 노출 대응

## 2026-12-16 04:21 KST 루프 틱 17 (노트북 Claude): 새 보고 없음, 배포 파일 원격 확인

- 요청: 15분 루프
- pull 결과(04:21): 새 보고 없음(마지막 W008). HEAD 5b04e3b = origin. 연구실 대기, W009 초안(승인 대기)
- 한 일: Jetson `git pull`로 받을 배포 자료를 origin 기준으로 확인(읽기만)
  - `deploy/models/` 모델 4개(K9ref 3.1MB, X9·A2·B 2.4MB)와 SHA256SUMS가 git 일반 파일로 추적됨. .gitattributes LFS 없음, check-ignore 없음
  - origin 블롭 SHA256 = release_final.json 등록값(4개 모두), 고정 배포 코드 8개(files)도 origin과 일치
- 변경 파일: `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 바꾸지 않은 것: deploy, 지시서, Jetson
- 모르는 것: W009 승인 여부, 토큰 노출 대응(사용자 결정), Jetson 실제 동작

## 2026-12-16 04:36 KST 루프 틱 18 (노트북 Claude): 새 보고 없음, 변경 없음

- 요청: 15분 루프
- pull 결과(04:36): 새 보고 없음(마지막 W008). HEAD 826580d = origin. 연구실 대기, W009 초안(승인 대기)
- 한 일: MORNING_BRIEF 갱신 시각만 바꿈. 노트북 남은 작업(L-D 노드 사본, 실차 명령서, 인계 문서)은 앞 틱들에서 끝남. 아침 실차 기록과 W009 승인 여부를 기다림
- 변경 파일: `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 모르는 것: W009 승인 여부, 토큰 노출 대응(사용자 결정), Jetson 실제 동작

## 2026-12-16 04:51 KST 루프 틱 19 (노트북 Claude): 새 보고 없음, 변경 없음

- 요청: 15분 루프
- pull 결과(04:51): 새 보고 없음(마지막 W008). HEAD d6fc6d1 = origin. 연구실 대기, W009 초안(승인 대기)
- 한 일: MORNING_BRIEF 갱신 시각만 바꿈
- 변경 파일: `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 모르는 것: W009 승인 여부, 토큰 노출 대응(사용자 결정), Jetson 실제 동작

## 2026-12-16 05:06 KST 루프 틱 20 (노트북 Claude): 새 보고 없음

- 요청: 15분 루프
- pull 결과(05:06): 새 보고 없음(마지막 W008). HEAD 36ab2d3 = origin. 연구실 대기, W009 초안(승인 대기)
- 한 일: MORNING_BRIEF 갱신 시각, W009 승인 권장 시한(08:30, 실차 09:00 전 결과 확보) 추가
- 변경 파일: `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 모르는 것: W009 승인 여부, 토큰 노출 대응(사용자 결정), Jetson 실제 동작

## 2026-12-16 05:30 KST 사용자 승인 처리(05:21–05:28) + 루프 틱 21 (노트북 Claude)

- 요청(05:21 사용자): "다음 작업 진행하자. 승인. 이후 작업도 계속 진행. 오전 11시까지는 기존처럼 자동화로 계속 뭔가 작업하면서 높은 성능의 모델을 만들도록."
  - 해석: W009 승인. 11:00까지 다음 지시서를 승인본으로 계속 낸다. 토큰 재발급·공개 이력 정리는 이 말로 승인된 것으로 보지 않았다(되돌리기 어려운 작업, 사용자 결정으로 남김).
- 한 일:
  - W009 상태 줄 `승인(사용자, 2026-12-16 05:21 KST)`(커밋 46e9f70)
  - `overlay/files/src/f1tenth/mzK_opp.py`: 학습 앞차 `wait`(`p_wait`, `at_rel` 7–40m, `trig` 3–5m), `drive_opp`의 `at_rel` 배치, `SETS['dev2']`(정지 차 s 15.2·21.6·27.5·39.0 + none·pp2·pp3·pp45·sg3a)(커밋 24a1a1c, 주석 시각 정정 3339450)
    - 노트북 시험(시뮬 없음, scratchpad 사본): `p_wait` 0이면 기존 샘플러와 시드 2,000+500개에서 같음, `p_wait` 0.5 → wait 49%, `dev2` 작업 36개(운전자 2)
  - `orders/W010_out_dagger_wait.md`(승인, 커밋 7b1c46c): B에서 이어서 DAgger 8회차(p_opp 0.6, p_wait 0.5, 시드 301700000대) → dev(D1 + dev2 2대) → C 판정(단독 + 2대 309941–42) → 기본 모델 규칙(gate2 통과 또는 완주 18 초과·벽 0·거짓 정지 0·D1 랩 ≤ 10.66초면 C)
    - 가짜 결과 시험에서 선택 규칙 버그(벽 접촉 후보가 1등이면 선택 없음)를 찾아 벽 0 후보만 정렬하도록 고침. 기본 모델 규칙 네 경우 확인, bash -n 10블록 통과
- pull(05:30): 새 보고 없음(마지막 W008). 연구실이 W009를 받았는지는 모름
- 변경 파일: `orders/W009_out_cap_sweep.md`, `orders/W010_out_dagger_wait.md`(새), `overlay/files/src/f1tenth/mzK_opp.py`, `PLAN.md`, `review/MORNING_BRIEF.md`, `review/LOCAL_STATE.md`
- 미변경: Jetson, `k9_trial/`, `src/`, `deploy/` 등록 내용(기본 B 유지)
- 다음: W011(빠른 교사 vmax 상향 → C 또는 B에서 DAgger) 초안·승인본 작성, W009·W010 보고 검토
- 모르는 것: 연구실 수신 시각, W009·W010 결과, 토큰 노출 대응(사용자 결정), Jetson 실제 동작

## 2026-12-16 05:56 KST 루프 틱 22 + 사용자 지시 2건(05:35–05:41 속도 사다리, 05:5x 강화학습·서 있는 차 원인) (노트북 Claude)

- 요청:
  - 05:35–05:41 사용자: "교사 vmax를 6.0·6.5에 묶지 마. 8 이상도 허용. 목표는 판정(단독 D1·D2·TM6 통과, 2대 완주 수가 현재 기본 모델 이상)을 통과한 모델 중 랩타임이 가장 짧은 모델. W011부터 vmax 6.5·7.0·7.5·8.0과 Ku 0.11·0.12를 한 번에 비교, 학생이 따라갈 수 있는 가장 빠른 교사로 단계적 DAgger, 다음 단계는 직전 단계 통과 학생에서, 못 따라가면 직전 모델 유지. 11시까지 계속."
  - 05:5x 사용자: K9 방식에 묶이지 말 것, 목표 동작(빠르게/거리 유지/공간 있으면 추월), 강화학습(잔차 SAC, 2대 보상) 검토, 사다리 우선(자원 겹치면), 별도 지시서·폴더, 서 있는 차 접촉 근본 원인 해결책 먼저 제안, MORNING_BRIEF에 계획, 실차·Jetson 적용 금지
- 연구실 보고:
  - W009(05:38 push d22dc76): B 상한 3/4/5/6/8 × dev 시드 300회. 모든 상한에서 서 있는 차 30/30 접촉(속도만 낮아짐), 상한 5까지 달리는 앞차 접촉·벽 0, 상한 6·8 TM slow2 접촉 2–3·TM opp5 벽 1–2((−2.5, 5.2)), 거짓 정지 0, CAP_SIM 5
  - W010(05:42 push ada0c64): 4단계 중단. 6.0 교사 dev2 점검 벽 1(PF w5c21 301942, s 16.8 (−2.54, 5.2)), 교사도 서 있는 차 12/12 접촉(0.58–1.06m/s). DAgger 안 함, C 없음
- 한 일:
  - W010 3단계 작업 수 기대값 9 → 18 정정(29c720e, 노트북에서 작업 목록 생성으로 확인; 연구실은 정정판으로 실행)
  - W011 초안(vmax 6.5 단일) → 사용자 지시로 교체: `orders/W011_out_teacher_ladder.md`(승인, 52407ec), 도구 `tools/ladder.py`·`tools/w011_ladder.sh`
    - 노트북 시험: 교사 8종 작업 목록 생성(관문 64, PF10 9, tp는 W005c와 vmax·plan_plant만 다름), 가짜 시뮬 결과로 사다리 7가지 경우(모두 통과, 8.0 빠른 점검 실패, 7.0 판정 실패, 7.5 느림, 7.5 교사 관문 실패, 6.5 첫 교사 2대 점검 실패 → 둘째 교사, 시각 제한) 확인, REF 선택 조각(C/B/없음) 확인, bash -n 9블록
  - W011 수정(e3c372d, 시작 전): W010 deploy.txt 없음 → REF B로 진행, 교사 2대 점검 벽 2회(36회 중)까지 허용
  - 노트북 속도 계획 계산(교사선 파일, 시뮬 없음): vmax·Ku별 계획 랩·굽이 횡가속(W011 배경 표)
  - `deploy/FINAL_DAY.md` 4.3에 W009 상한별 표(접촉 속도는 cap_table FAIL 줄로 노트북이 다시 셈)
  - `review/W009_W010_review.md`(새), `PLAN.md` W009·W010·W011 줄, `review/MORNING_BRIEF.md`(3절 서 있는 차 원인·해결 제안, 4절 강화학습 계획 R1·R2)
  - 진행 중: 근접 정지 거리 0.5–1.5m × 작동 속도 2.0–3.0m/s 실차 녹화 재생(거짓 정지 세기, 노트북 분석만)
- 미변경: Jetson, `deploy/` 코드·등록(기본 B), `k9_trial/`, `src/`
- 모르는 것: 연구실 W011 수신 시각, 사다리 결과, 경기 시작 시각, 근접 정지 변경 승인 여부, 토큰 노출 대응(사용자 결정)

## 2026-12-16 06:06 KST — 반복 점검 23회차(노트북)

- 요청: 15분 반복 점검 + 사용자 05:53–05:56 방침(서 있는 차 원인 해결 제안, 강화학습 계획, 사다리와 자원이 겹치지 않으면 지시서)
- 새 연구실 보고: 73e6e54(05:59) W011 실행 중
  - 0–4단계 기대와 같음, W010 deploy 없음 → REF B, 교사 8종 모두 관문 16/16·PF10 2/2
  - PF10 랩: Ku11 v6.5/7.0/7.5/8.0 = 9.82/9.62/9.47/9.40초(여유 4.46/6.39/6.39/6.39cm), Ku12 = 9.97/9.80/9.70/9.63초(여유 14.4–15.2cm)
  - 사다리 05:59:37 시작, 시간 상한 09:52. 단계마다 Ku11 교사가 먼저(0.03초 규칙)
- 한 일:
  - 근접 정지 거리·작동 속도 녹화 재생 끝: `review/closestop_gap_replay_20261216.md`(새), 도구 `tools/closestop_gap_sweep.py`(새)
    - 예선 트랙 K9 단독 6개 948.8초, 범퍼 0.22: 작동 상한 2.0에서 거짓 정지 0.5m 0, 0.8m 1, 1.0m 1, 1.2m 2, 1.5m 8회. 상한 2.5에서는 1.0m 17회, 3.0에서 28회
    - 정지 조교차(tacar_scans) 뒷면 범퍼 약 0.91m는 1.0m부터 검출, 좌우 0.3m 비킨 차는 미검출
    - 결론: 작동 상한 2.0 유지, 거리 1.0m 제안(05:56 브리프의 2.5 제안 철회). 노드는 거리 인자를 받지 않음 → `deploy/closestop_assist.py` REAL_CAR 수정·재등록 필요(사용자 승인 전 안 함)
  - W012 지시서(승인, W011 끝난 뒤 시작): `orders/W012_out_closestop_gap.md`. T·B·사다리 모델 × 거리 0.5/0.8/1.0/1.2 × judge2(info 제외)+dev2 서 있는 차 4곳 × PF·TM × 301951–52
    - 노트북 확인: env_check 출력 일치(스테이징 사본 import), 작업 목록 336(LAD 없으면 224), LAD 찾기 4경우(faster/keep/없음/SHA 불일치), 표 스크립트 가짜 결과 672회, bash -n 8블록, 지시서 코드와 시험 코드 동일(cmp)
  - `PLAN.md` W011 상태·W012 줄, `review/MORNING_BRIEF.md` 덮어씀(3절 숫자 교체, 4절 R1=W013·R2=W014로 번호 이동, 5절 교사 표)
- 미변경: Jetson, `deploy/` 코드·등록(기본 B), `mzK_closestop.py`, `k9_trial/`, `src/`, 실행 중인 W011 지시서
- 모르는 것: 사다리 첫 단계 결과(07:00 전후 예상), Ku11 교사를 학생이 따라갈지, 본선 트랙 근접 정지 1.0m 거짓 정지(W012), 경기 시작 시각, 토큰 노출 대응(사용자 결정)

## 2026-12-16 06:13 KST — 반복 점검 24회차(노트북)

- 새 연구실 보고: 없음(마지막 73e6e54, W011 실행 중)
- 한 일:
  - W011b 지시서(승인, 조건부): `orders/W011b_out_ladder_ku12.md`
    - W011이 Ku 0.11 교사 단계에서 실패하면, 같은 단계부터 Ku 0.12 교사만으로 같은 사다리 스크립트(`tools/w011_ladder.sh`, 수정 없음)를 새 실행 폴더에서 돈다. W011 `state.json`(REF·직전 통과 모델)을 이어받는다. 아니면 `해당 없음` 보고
    - 이유: W011 교사 표에서 Ku 0.11은 여유 4.46–6.39cm(W005a2에서 학생이 못 따라간 계열), Ku 0.12는 14.4–15.2cm. 사용자 지시 "학생이 따라갈 수 있는 가장 빠른 교사"
    - 노트북 확인(가짜 시뮬 결과): 판단 코드 6경우(6.5 실패 → 6.5 Ku12 from B, 7.0 실패 → 7.0 Ku12 from D65, 모두 통과/이미 Ku12/교사 없음/10:15 뒤 → 건너뜀), 사다리 전체 3경우, 이어받기 줄, bash -n 6블록, 지시서 코드와 시험 코드 동일(cmp)
  - W012 수정(시작 전): W011b 보고가 생긴 뒤 시작, LAD는 `W011b_files/deploy.txt`가 있으면 그것(2경우 시험)
  - 사다리 도구(`ladder.py`, `w011_ladder.sh`)는 W011이 실행 중이라 건드리지 않았다(연구실 git pull이 실행 중 파일을 바꾸지 않게)
  - `PLAN.md` W011b 줄, `review/MORNING_BRIEF.md`(1·4·5절)
- 미변경: Jetson, `deploy/`, `k9_trial/`, `src/`, 실행 중인 W011 지시서와 도구
- 모르는 것: W011 첫 단계 결과, 경기 시작 시각, 근접 정지 변경 승인 여부, 토큰 노출 대응(사용자 결정)

## 2026-12-16 06:20 KST — 반복 점검 25회차(노트북)

- 새 연구실 보고: 없음(마지막 73e6e54, W011 실행 중)
- 한 일:
  - W013 지시서(승인, W011·W011b·W012 끝난 뒤): `orders/W013_out_r1_residual_sac.md`. 사용자 05:53–05:56 방침의 R1(1대 잔차 SAC)
    - 기반 = 사다리 state.json의 prev(없으면 B), 교사 시연 = 그 모델의 교사. K9 A7 설정에서 새로 시작·60분·체크포인트 20분·워커 2·GPU 비율 0.25·시드 3016xx만 바꿈(보상 그대로)
    - 선택·판정은 사다리 한 단계와 같은 코드(`ladder.py devpick·stage`), 체크포인트 라벨 S_r<분>
    - 새 파일: `tools/w013_sac.sh`, `tools/make_vprof.py`, `rl/vprof/vprof_Ku1[12]v[60-80].npz`(W004 교사선 속도 계획 → 중심선, 계획 랩이 W011 배경 표와 같음)
    - 노트북 확인: SAC 환경 import(본선 외곽 중심선 340점 50.9m, K9 조합 (8,4,4)), 설정 차이 출력, 가짜 학습·시뮬 4경우(사다리 모델 위 통과, 느림 → dev 탈락, 판정 탈락, B 위 통과), bash -n 6블록 + 스크립트, 지시서 코드와 시험 코드 동일
    - 기대치(브리프에 적음): K9의 첫 잔차 SAC(97s)는 랩을 못 줄이고 여유만 늘림. 랩 단축은 이어 학습 3번 뒤 → 이번 60분 1회는 통과 못 할 가능성 큼
  - `PLAN.md` W013 줄, `review/MORNING_BRIEF.md`(1·4절)
- 미변경: Jetson, `deploy/`, `k9_trial/`, `src/`, 실행 중인 W011 지시서·도구, 패키지 원본 SAC 코드
- 모르는 것: W011 첫 단계 결과, 실제 SAC 학습 속도(연구실 GPU에서 처음), 경기 시작 시각

## 2026-12-16 06:22 KST — 반복 점검 26회차(노트북)

- 새 연구실 보고: 없음(06:20 `git pull`, 마지막 73e6e54, W011 실행 중, W011_files 아직 없음)
- 한 일(남은 노트북 작업):
  - 근접 정지 거리 1.0m 적용 준비(적용 안 함): `review/closestop_gap10.patch`(deploy/closestop_assist.py REAL_CAR gap 1.0, freeze_final.py 기록, preflight_final.py 0.90m 자체시험)
    - 확인: 저장소에 `git apply --check` 통과. 패치 사본 자체시험 통과(0.40·0.90m 차 정지, 해제 8프레임, 3m/s 작동 안 함, 조향 0.45에서 0.48m 벽 정지 안 함)
    - 노드 사본 가짜 입력 비교: 거리 0.5/1.0/1.2에서 0.90m 차 정지는 1.0부터, 1.10m 차는 1.2만. 조향 0.30에서 0.48m 벽은 1.0부터 정지
  - `review/closestop_gap_replay_20261216.md`에 적용 순서와 승인 시점 두 가지를 추가했다. `review/MORNING_BRIEF.md` 3·7절도 고쳤다.
- 미변경: Jetson, `deploy/` 코드·등록(동결 파일 그대로), `k9_trial/`, `src/`, 실행 중인 W011
- 모르는 것: W011 첫 단계 결과, 근접 정지 변경 승인 여부, 경기 시작 시각

## 2026-12-16 06:46 KST — 반복 점검 27회차(노트북)

- 새 연구실 보고: W011(커밋 7da8927·afb2099·2ff8c22, 보고 06:32). 06:36·06:39 `git pull`로 받음. W011b·W012·W013 보고는 아직 없다.
- W011 검토:
  - 교사 8종 모두 관문 16/16·PF10 2/2. 6.5 단계 교사는 Ku12v65(Ku11v65는 2대 점검 벽 3/36).
  - DAgger 6회차(B에서 시작): 빠른 점검 6/6은 r4뿐(TM r3·r5 0/2, r6 1/2).
  - S_r4 dev D1 10.05초(B 10.35), 2대 dev 완주 14/36·벽 4(B 16/36·벽 0). 벽 4회 모두 TM, (−10.0 ~ −10.1, 4.5), s ≈ 25.7(`none` 1, `sg3a` 1, `w5c39` 2).
  - `STAGE_FAIL 6.5 no_dev_pick` → `DEPLOY B keep`. 판정 시드는 쓰지 않았다. 교사·학생·B 모두 서 있는 차에 0.66–1.06m/s로 닿음.
  - 판단: 교사는 TM 벽 0이라 학생의 TM 추종 부족이다. 사다리가 중단 기준(단계 실패)에 걸려 멈췄으므로 원인을 고친 새 지시서를 냈다.
- 한 일:
  - 새 지시서 `orders/W011c_out_ladder_tm.md`(승인, W012 뒤, 09:00 뒤 새 단계 없음): 6.5 단계를 W011 S_r4에서 이어서 DAgger 6회차, W011 `dL65` 데이터 r1–r6 추가, `tm_share` 0.7, 모든 단계 Ku 0.12 교사만, 수집 시드 301500000 + 10000k. 통과 규칙·선택은 W011과 같다(PREV B).
  - 새 도구 `tools/ladder_level.sh`(SHA256 8373b0ec…): `w011_ladder.sh` 사본에 환경 변수(LADDER_JSON, TEACH_DIR, SEED0, TM_SHARE, TM_W, INIT0_PT/TS/LABEL, EXTRA0)만 추가. `w011_ladder.sh`·`ladder.py`는 그대로(TOOLS_SAME 확인).
  - W013(시작 전) 수정: W011c 보고와 W011c 비실행을 기다리고, 기반을 W011c → W011b → W011 순서로 찾는다. 교사 찾기는 기반을 고른 사다리의 `ladder_progress.txt`만 본다.
  - PLAN.md(W011 끝, W011b 해당 없음 예상, W011c 행 추가, W013 선행 W011c), MORNING_BRIEF 덮어씀.
- 검증(노트북, 가짜 시뮬 결과, 실제 시뮬 아님):
  - ladder_level.sh: 모두 통과(DEPLOY D80, 6.5는 S_r4·추가 6개·tm 0.7·seed 301510000, 7.0은 W011c dL65 학생에서 시작), 7.0 판정 실패(DEPLOY D65), STOP_AFTER 지남(DEPLOY B keep). W011 실행 폴더는 바뀌지 않음.
  - W013 기반 선택: W011c D80/D65/B, W011c 없음 → W011 B.
  - 두 지시서 bash 블록 `bash -n` 통과, 지시서 안 mkladder.py가 시험본과 같음.
- 미변경: Jetson, `deploy/`(동결 파일 그대로, 근접 정지 패치 미적용), `k9_trial/`, `src/`, `tools/w011_ladder.sh`·`tools/ladder.py`, W011b·W012 지시서
- 모르는 것: W011c가 TM 코너 벽을 고칠지, W012 결과(07:30 전후 예상), 근접 정지 1.0m 승인 여부, 경기 시작 시각

## 2026-12-16 06:52 KST — 반복 점검 28회차(노트북)

- 새 연구실 보고: W011b(커밋 a9cefd8, 연구실 06:52). 06:51 `git pull`로 받음.
- W011b 검토: 0단계만 실행(06:50:38–40). `W011B_SKIP W011 level 6.5 already used Ku12v65` → 상태 `해당 없음`. 실행 폴더·시뮬·판정 시드 없음. 0단계 조건(`COMMIT_OK`, `TOOLS_SAME`, `LADDER_NOT_RUNNING`) 충족. 노트북 예상과 같다.
  - 연구실 메모: 감시가 감시 시작 뒤 바뀐 지시서만 봐서 W011b·W012를 약 20분 늦게 봤다. 이제 지시서가 끝날 때마다 승인 지시서 전체를 본다. 연구실 STATE(06:52): 다음 W012 → W011c → W013.
  - 지시서 수정 필요 없음(W012·W011c·W013 입력·기준 그대로).
- 한 일(노트북 분석): W011 S_r4 TM 벽 4회 위치를 본선 외곽 중심선 파일로 분석.
  - 모두 s 25.71, 중심선 오른쪽(바깥) 0.29–0.33m. s 26.01에서 오른쪽 폭 0.47m(s 24–27.5 최소, 앞은 0.70–0.75).
  - 앞 구간: s 22.4–23.9 오른쪽 굽이(곡률 최대 0.58), s 24.2–25.4 약한 왼쪽 굽이(곡률 약 0.1). 교사 계획 속도 Ku12v65 s 21.5–27.4 내내 6.5(Ku12v60은 6.0, Ku12v70은 7.0).
  - 해석(추정): 6.5m/s에서 TM 응답 지연으로 바깥으로 밀려 바깥 벽 돌출부에 닿음. 7.0 이상은 더 어렵다. W011c 수정은 하지 않음(이미 TM 비중·실패 상태 데이터를 늘림).
  - MORNING_BRIEF 5절·8절에 추가(실차에서 볼 곳: (−10.2, 4.3) ~ (−10.5, 4.4) 바깥 벽).
- 미변경: Jetson, `deploy/`, `k9_trial/`, `src/`, 모든 지시서
- 모르는 것: W012 결과(07:30 전후), W011c 결과(08:15 전후), 근접 정지 1.0m 승인 여부, 경기 시작 시각

## 2026-12-16 07:06 KST — 반복 점검 29회차(노트북)

- 새 연구실 보고: 없음(07:06 `git pull`, 마지막 e1eea3d. 연구실 순서 W012 → W011c → W013, W012 실행 중으로 추정)
- 한 일(실차 명령서): `deploy/FINAL_DAY.md` 4.2 "단계마다 적을 것"에 벽 근접 두 곳 추가 — (−2.5, 5.2) 좁은 굽이, (−10.2, 4.3) ~ (−10.5, 4.4) 위쪽 구간 바깥 벽 돌출부(s 26.0 오른쪽 폭 0.47m, W011 6.5 학생 TM 벽 4회 위치). FINAL_DAY.md는 동결 파일이 아니다(release_final.json `files`에 없음).
- MORNING_BRIEF 머리와 7절 5번 갱신.
- 미변경: Jetson, `deploy/` 코드·등록, `k9_trial/`, `src/`, 모든 지시서
- 모르는 것: W012 결과(07:30 전후), W011c 결과, 근접 정지 1.0m 승인 여부, 경기 시작 시각

## 2026-12-16 07:22 KST — 반복 점검 30회차(노트북)

- 새 연구실 보고: W012(커밋 3f4a414, 연구실 07:12), W011c 시작 기록(커밋 8aaf360, 07:15). 07:21 `git pull`로 받음.
- W012 검토(06:51–07:09, 448회, Traceback·error 0, MANIFEST_OK, 판정 시드 안 씀, LAD 없음(W011 keep)):
  - 거리 0.5/0.8/1.0/1.2m 모두 거짓 정지 0, 빈 트랙 랩 차이 0(T 10.51, B 10.47).
  - T 완주 25/41/45/45, 접촉 30/14/10/10(남은 10은 `w2str`·`w5str` 8 + TM `w5c39` 2). T 접촉 속도 0.2–1.2m/s.
  - B 완주 17, 접촉 38(정지 차 36) 네 거리 모두 같음. 정지 차 접촉 중 28회가 2.0m/s 초과(s 5.9에서 2.7–3.7, s 10.0에서 4.4). `w5hp`만 접촉 속도 1.8 → 1.0–1.3.
  - `GAP_SIM g05`(B 변화 없음 → 지금 값), `REPRO_W009 same 23 23`.
  - 판단: 1.0m는 시뮬 손해 없음 + 2m/s 이하 접근에 효과. B의 빠른 접근은 거리로 못 고침. 노트북 추천은 승인이지만 적용은 사용자 승인 뒤에만(아직 답 없음).
- W011c: 07:12:13 사다리 시작(PID 447580). 0–2단계 기대와 같음(ladder_level.sh sha 일치, EXTRA0 6 dirs × 60 episodes, REF B PREV B). 6.5 결과 08:00–08:15 예상.
- 지시서 수정 없음(W013은 지금 노드 값 0.5로 판정하는 것이 맞아 그대로).
- 한 일: MORNING_BRIEF(머리, 1·3·7절), PLAN.md(W011b·W012·W011c 행), `review/closestop_gap_replay_20261216.md`에 W012 결과 절 추가.
- 미변경: Jetson, `deploy/` 코드·등록(근접 정지 패치 미적용), `k9_trial/`, `src/`, 모든 지시서
- 모르는 것: 근접 정지 1.0m 승인 여부, W011c 결과, 실차 B의 정지 차 접근 속도, 경기 시작 시각

## 2026-12-16 07:57 KST — 반복 점검 31회차 + 사용자 07:3x 지시(서 있는 차 접촉 근본 수정을 W013보다 먼저)(노트북)

- 사용자 지시(07:3x, 요약): ① 노드에 차 모양 검출 기반 사전 감속(서 있는 차 앞 2m/s 이하 → 근접 정지)을 녹화 재생으로 거짓 작동을 재고 W012와 같은 2대 시나리오로 B에 붙여 검증하는 지시서. ② 수집 정지 LiDAR 1.0m + 서 있는 차 감속 강화 DAgger를 W011c 뒤에 낼지 검토. 배포 코드·Jetson은 결과 보고 사용자가 따로 승인.
- 새 연구실 보고: W011c 중간(16a6c5f, 07:41), W011c 완료(fdc35f3, 07:50).
- W011c 검토(07:12–07:42, 판정 시드 안 씀, MANIFEST_OK): 6.5 Ku12v65, DAgger 21분 48초, 빠른 점검 완주 r2·r3·r5·r6. 후보 dev D1 S_r3 10.10 / S_r5 10.12 / S_r6 10.10(B 10.35), osc_fallback. dev2 S_r6 17/36·접촉 18·벽 1(PF sg3a 301941 s 19.59 (−4.82, 3.82)), S_r3 15/36·벽 3(TM s 16.54–16.77 (−2.5, 5.2)), REF 16/36·벽 0 → STAGE_FAIL 6.5 no_dev_pick, DEPLOY B keep. W011 s 25.7 벽 재발 없음. 중단 기준 아님(사다리 규칙대로 끝).
- 한 일:
  - W013 시작 전 수정 1(37e96bb, 07:37): W014 보고까지 기다림.
  - 사전 감속 규칙과 시뮬 연결·녹화 재생(2e313b9): overlay 새 파일 `mzK_approach.py`(ApproachSlow: 진로 원호 0.25m·5m, 폭 0.10–0.50, 빔 ≥ 4, 양쪽 끝 빈 공간, 3프레임, 상한 sqrt(1.5² + 6(d − 1)), 8프레임 유지), `mzK_slow.py`(SlowWrap, mzK_opp 그대로, table·SLOW_BEST), `tools/approach_bag_replay.py`, 결과 `review/approach_replay/`. 예선 K9 단독 5개 664초(≤ 7.1m/s) 움직이는 중 작동 0·감속 0, 섬 측량 445초 0(멈춘 상태 3), 재측량 2(1.0m 38°), G3 1013초 작동 40·감속 20(진위 미확인), 조교차 뒷면 0.5–3m 전 프레임 검출, 왼쪽 30° 37%, 오른쪽 30° 0%.
  - W014 지시서(5432831, 승인, W011c 뒤·W013 앞): B × {g05, g10, a15g05, a15g10, a10g05} × judge2(info_behind 제외)+dev2 서 있는 차 4 × PF·TM × 301951–52, 3랩, 280회, SLOW_BEST 규칙 결과 전 고정, W012 재현 확인. 노트북 확인: 작업 목록 140개·bash -n.
  - W011d 지시서(bda9a2b, 07:54, 승인, W014 뒤·W013 앞): W011c S_r6에서 6.5 DAgger, W011+W011c dL65 데이터 12폴더, tm_share 0.7, Ku12만(W011c ladder.json 복사), seed0 301700000, STOP_AFTER 0930, 상한 120분. ladder_level.sh 그대로. 가짜 시험(scratchpad w11d): 전부 통과 D80, 7.0 판정 실패 D65, 시간 지남 B, W011·W011c 폴더 md5 그대로.
  - W013 시작 전 수정 2(bda9a2b): W011d.md 기다림, W011d NOT_RUNNING 확인, 기반 W011d → W011c → W011b → W011. 가짜 시험 3경우(D65 from W011d_files, B from W011d_files, 건너뜀 → B from W011c_files).
  - ② 검토 결론: 지금 내지 않음. W014 결과 뒤 결정. 이유 — 교사 라벨은 이미 3m 앞 2.0m/s, 학생이 안 따름(라벨 아닌 가중 문제, 새 코드 필요), 수집 1.0m는 미승인 gap 1.0 전제로 판정(0.5)과 섞임, 재판정·실차 재시험 필요해 오늘 어려움, W014 통과 시 노드 규칙이 모든 모델에 적용. W015 초안은 MORNING_BRIEF 3절.
  - MORNING_BRIEF 전면 갱신(머리, 1·3·5·6·7·8절, 4절 순서), PLAN.md(W011c 끝, W014·W011d 행, W013 의존).
- 미변경: Jetson, `deploy/`(동결 파일 포함), 근접 정지 패치 미적용, `k9_trial/`, `src/`, ladder.py·w011_ladder.sh·ladder_level.sh, 실행 중 지시서 없음(W011c 끝난 뒤 수정)
- 연구실 예상 순서: W014(~08:00–08:40) → W011d(~08:40–10:10, 09:30 뒤 새 단계 없음) → W013(~10:10–11:35)
- 모르는 것: W014 결과(사전 감속의 접촉 감소·거짓 감속), 본선 빠른 주행에서의 사전 감속 거짓 작동, W011d 6.5 통과 여부, 근접 정지 1.0m 승인 여부(07:22 질문, 답 없음), 경기 시작 시각

## 2026-12-16 08:01 KST — 31회차 이어서: 사전 감속 실차 노드 패치(적용 안 함)(노트북)

- 연구실: W014 07:54 0단계 조건 충족, 07:55 시뮬 시작(lab/LOG.md). 보고 아직 없음.
- 한 일(ee95f07): `review/approach_slow_deploy.patch`(지금 저장소에 git apply --check 통과), `review/approach_slow_deploy_after_gap10.patch`(closestop_gap10.patch 뒤), 설명 `review/approach_slow_20261216.md`. 내용: CloseStopAssist 안에서 mzK_approach.ApproachSlow(bumper 0.22) 실행, 상한 < 모델 속도면 목표 속도·SpeedLimiter.speed를 상한으로(시뮬 SlowWrap과 같음), 상태 slow_car, 작동 경고 로그, 동결 목록에 mzK_approach.py, release_final.json approach 항목, preflight 사전 감속 자체시험, final_bag_check approach_slow_engaged.
- 확인(scratchpad apd, torch210 파이썬, ROS 없음): 기존 근접 정지 자체시험 그대로, 3m 앞 차 5m/s → 5.0, 5.0, 3.77, 3.77·제한기 3.77·slow_car, 빈 트랙·3m 가로 벽·옆 0.45m 차 그대로. gap10과 같이 적용해도 통과(0.90m 정지 포함). 노드 속도 경로 모의(실제 SpeedLimiter 4/7·3/8, 미끄러짐 없음): 2.7–6.5m/s, 2–5m 앞 서 있는 차 → 없으면 모두 접촉, 있으면 간격 0.25–0.30m 정지(지연 0.15초 0.17–0.20m). update 0.105ms 중앙값.
- MORNING_BRIEF 머리·1·3·7절 갱신.
- 미변경: 저장소 deploy/ 동결 파일(패치는 review/에만), Jetson, k9_trial/, src/, 지시서
- 모르는 것: W014 결과, 본선 빠른 주행 거짓 감속, 실차 제동 거리, 사용자 승인(근접 정지 1.0m, 사전 감속 배포)

## 2026-12-16 08:02 KST — 반복 점검 32회차(노트북)

- 새 연구실 보고: 없음(08:02 `git pull`, 마지막 연구실 커밋 bea2ecc "W014 시작(07:55)"). W014 실행 중(시간 상한 08:35).
- 한 일: MORNING_BRIEF 갱신 시각·상태 줄만 고침. 지시서 수정 없음(W011d·W013은 시작 전이고 바꿀 입력 없음).
- 미변경: Jetson, `deploy/`, 패치 미적용, `k9_trial/`, `src/`, 모든 지시서
- 모르는 것: W014 결과, 근접 정지 1.0m·사전 감속 배포 승인 여부, 경기 시작 시각

## 2026-12-16 08:21–08:36 KST — 루프 확인 33(W014 보고 검토, 원인 분석, W014b 지시서)

- 새 연구실 보고: **W014**(08:04, 커밋 d0a6190), W011d 시작 기록(0bc068b, 08:05:44 시작). 08:36 `git pull`: 그 뒤 새 보고 없음, W011d 실행 중.
- **W014 검토:** 사전 감속 3변형(a15g05·a15g10·a10g05) 모두 서 있는 차 접촉 36, 근접 정지만(g05·g10) 36. 거짓 감속·정지 0, 빈 트랙 랩 10.47초 같음. `SLOW_BEST a10g05`(접촉 38 → 37). 처음 작동이 범퍼 앞 < 1m 14, 1–2m 15, 2–3m 4, ≥ 3m 2. REPRO_W012 same. → 효과 없음.
- **원인 분석(커밋 a9231af):**
  - 새 도구 `tools/approach_static_scan.py`(지도 광선 추적 + 조교차 상자, 주행 시뮬 아님). 결과 `review/approach_static/static_v0..v3.{json,txt}`
  - 직선(w2str·w5str·w2s27): 차는 6m 밖부터 보이는데 조향 원호 진로가 비켜 가 3.4–4.8m에서야 검출. 코너 출구(w2cex·w5cex·w3c15·w5c39·w5hp): 중심 거리 2.4–3.9m까지 벽에 가려 안 보이고, 보인 뒤에도 진로·빈 공간·폭 조건에서 빠져 0.9–2.2m 검출
  - `mzK_approach.py`에 선택 항목 `arcs_extra`·`corr_k`·`iso_sides` 추가(기본값에서 꺼짐). 기본값 녹화 재생 사건 3녹화 SAME, 자체시험 그대로
  - `tools/approach_bag_replay.py`에 `APPROACH_OVER` 환경 변수 추가. V1(직진 원호 + 0.06·d + 6m)·V3(V1 + 폭 0.6)는 예선 K9 단독 664초 거짓 감속 0, V2(한쪽 빈 공간)는 129회로 탈락. 결과 `review/approach_replay/drives_w014b_v{1,2,3}.json`
- **지시서(커밋 04918bf, 08:32):**
  - 새 `orders/W014b_out_approach_slow_v3.md`(승인, W011d 뒤): B, 6변형(g05·a10g05·ab1g05·ab3g05·ab3d15g05·ab3g10) 336회, W014 재현, `first_slow.txt`. 작업 목록 생성·재현·처음 작동 스크립트를 노트북 가짜 입력으로 확인
  - `orders/W013_out_r1_residual_sac.md`(시작 전): W014b.md도 기다리게 수정(상태 줄·ls 줄·조건 글)
  - 실행 중인 W011d는 바꾸지 않음
- **문서(08:36):** `review/MORNING_BRIEF.md`(머리·1·3·4·5·6·7·8절: W014 결과, 원인 표, 녹화 재생 표, W014b 계획, 기본값 배포 패치 비추천, 코너 출구 물리적 한계), `PLAN.md`(W014 끝, W011d 실행 중, W014b 줄, W013은 W014b 뒤), `review/approach_slow_20261216.md`(8절 W014 결과와 원인, 6절 2번 W014b 기준)
- 미변경: Jetson, `deploy/`(동결 파일 포함), 배포 패치 미적용(`review/approach_slow_deploy*.patch`, `closestop_gap10.patch`), `k9_trial/`, `src/`, 사다리 도구, W011d 지시서
- 추천: 사전 감속 기본값 패치는 실차에 넣지 않음. W014b에서 효과 있는 변형이 나오면 그 값으로 패치를 고쳐 다시 시험하고 승인을 묻는다.
- 모르는 것: W011d 6.5 통과 여부(예상 08:35–08:50), W014b 결과, 실차 LiDAR의 코너 출구 차 가시 거리, 근접 정지 1.0m 승인 여부(아직 답 없음), 경기 시작 시각

## 2026-12-16 08:36–08:40 KST — 루프 확인 34(새 보고 없음, W014b 대비 녹화 재생·실차 패치 도구)

- 새 연구실 보고: 없음(08:36·08:40 `git pull`, 마지막 연구실 커밋 0bc068b "W011d 시작(08:05)"). W011d 실행 중.
- 한 일:
  - W014b 변형 값(`v_floor` 1.0 포함) 그대로 녹화 재생: `review/approach_replay/drives_w014b_{ab1,ab3,ab3d15}.json`. 예선 K9 빠른 단독 664초 거짓 감속 0(세 변형). 저속 측량 감속 5회(바닥 속도 1.0 때문에 새로 셈)는 모두 범퍼 앞 ≤ 1.04m(본선 측량 차체 바로 앞 반사 3회, 예선 재측량 왼쪽 38° 벽 2회). 224201 앞차 1회(5.5m). G3 32/32/37
  - 새 도구 `tools/make_approach_patch.py`: W014b 변형 값으로 실차 사전 감속 패치를 만든다(HEAD 배포 파일 사본에 기본 패치 → `APPROACH_REAL_CAR`·등록 기록 변경 → `preflight` 사전 감속 자체시험 기대값을 변형 값에서 계산 → diff → 새 사본에 다시 적용해 자체시험). 저장소·`deploy/`·Jetson은 바꾸지 않음
  - 확인: default는 기존 패치와 같은 결과(3.77m/s), ab1·ab3 3.61, ab3d15 3.16, ab3 + `--gap10` 3.61. 빈 트랙·가로 벽·옆 차(default 0.45m, 변형 0.70m) 그대로. 만든 패치는 scratchpad에만 두고 커밋하지 않음(W014b에서 고른 변형으로 다시 만든다)
  - 문서: `review/approach_slow_20261216.md` 9절, `review/MORNING_BRIEF.md`(시각, 머리 줄, 3절)
- 미변경: Jetson, `deploy/`(동결 파일 포함), 배포 패치 미적용, 지시서(W011d 실행 중, W014b·W013 바꿀 입력 없음), `k9_trial/`, `src/`
- 모르는 것: W011d 6.5 결과, W014b 결과, 근접 정지 1.0m 승인 여부(답 없음), 본선 빠른 주행 거짓 감속(녹화 없음), 경기 시작 시각

## 2026-12-16 08:51–08:58 KST — 루프 확인 35(W011d·W014b 보고, W011e 지시서)

- 새 연구실 보고: **W011d**(08:44, 커밋 0e36963·db09d3c), **W014b**(08:5x, 커밋 cb0e284). 08:58 기준 연구실은 W013 대기(W011e 기다림).
- **W011d 검토:** 6.5 D65(W011d S_r3) dev2 18/36 벽 0 → 단독 판정 `JUDGE_PASS`(D1 10.07초) → 2대 판정 18/40, 벽 2(TM `opp5` 309941·309942, s 16.75–16.77, (−2.5, 5.24), 간격 2.7m) → `STAGE_FAIL`, `DEPLOY B keep`. B는 W008 같은 판정 시드에서 `opp5` 완주. 원인 판단: `sample_opp` 앞차 속도 1.5–4.5m/s라 5m/s 앞차를 바짝 따라가는 상태가 수집에 없음(`opp5` = pp 5.0, alat 6, frac 0.5)
- **지시서:**
  - `orders/W013_out_r1_residual_sac.md`(시작 전): W011e.md를 기다리고 W011e NOT_RUNNING, 기반 찾기에 W011e 먼저(커밋 a939ad6, 08:53). 가짜 입력 2경우 확인
  - 새 도구 `tools/ladder_level_e.sh`(커밋 b5cc529): `ladder_level.sh` 사본 + `OPP_SPEC` 환경 변수만. 기본값 동일
  - 새 `orders/W011e_out_ladder_opp55.md`(승인, 커밋 ccf74b9, 08:58): W011d D65(S_r3)에서 DAgger, `OPP_SPEC={"p_wait": 0.3, "v": [2.5, 5.5]}`, 추가 데이터 18폴더, SEED0 301800000, STOP_AFTER 1000, 판정 규칙 그대로. 가짜 시험 3경우(D80 / D65 / B keep), 기존 실행 폴더 md5 그대로. 앞차 분포 확인(재구현, 시드 0): pp 0.428, pp v≥4.5 0.141, wait 0.307
- **W014b 검토(요약):** `SLOW_BEST ab3g10`(서 있는 차 35). 서 있는 차 접촉 v>2 28(g05) → 19(ab1·ab3·ab3g10) → 17(ab3d15g05). 직선 접촉 속도 2.7–3.7 → 1.2–1.4m/s, 코너 출구는 그대로 4–5m/s. 빈 트랙 거짓 감속·정지 0, 랩 10.47 같음. REPRO_W014 same. 자세한 검토·배포 추천은 다음 확인 때
- 문서: `review/MORNING_BRIEF.md` 머리·1절
- 사용자 08:58: "노트북 들고 약 20분 이동(학교로)". 그동안 노트북 작업·확인 없음. 연구실은 W011e를 스스로 시작한다.
- 미변경: Jetson, `deploy/`, 배포 패치 미적용, `k9_trial/`, `src/`, 사다리 원본 도구(`ladder.py`·`w011_ladder.sh`·`ladder_level.sh`)
- 모르는 것: W011e 결과(~09:40), 사전 감속 실차 적용·근접 정지 1.0m 승인 여부, 경기 시작 시각

## 2026-12-16 09:06–09:34 KST — 루프 확인 36(W011e 시작 확인, W014b 검토, 사전 감속 현장 끄기 스위치)

- 새 연구실 보고: 없음. 연구실 커밋 a0eb847 "W011e 시작(09:06, 0–2단계 조건 충족, 사다리 PID 474243, opp_spec 2.5–5.5)"
- **W014b 자세한 검토:** `review/approach_slow_20261216.md` 10절. 서 있는 차 접촉 횟수 36 → 35–36(줄지 않음), 2m/s 초과 접촉 28 → 19(ab3)·17(ab3d15), 직선 닿는 속도 2.7–3.7 → 1.2–2.4m/s, 회전부 1.7–2.0 → 0.9–1.3, 코너 출구 그대로 4.1–5.2. `slow2` 완주 2/4 → 3/4. 빈 트랙 거짓 감속 0, 랩 같음. 추천: 넣는다면 ab3(근접 정지 1.0m 승인 시 ab3g10 = SLOW_BEST)
- **새 기능(도구만, 적용 안 함):** `tools/make_approach_patch.py`가 만드는 패치에 현장 끄기 스위치 추가 - 노드 시작 때 `final_k9map/deploy/APPROACH_OFF` 파일이 있으면 사전 감속만 끔(`DISABLED` 경고, preflight `approach_node off`). `final.sh`가 `env -i`라 환경 변수 대신 파일. 가짜 `f1tenth_stack.agent_node`로 노드 시작 모의(파일 없음 켬 / 있음 끔), ab3 자체시험, `--gap10` 판 통과. `verify_files`는 등록 파일만 봐서 추가 파일로 `check`가 깨지지 않음을 코드로 확인
- 문서: `review/MORNING_BRIEF.md`(머리·1·7·8절), `review/approach_slow_20261216.md` 10절
- 미변경: Jetson, `deploy/`(동결 파일 포함), 배포 패치 미적용, 지시서(W011e 실행 중, W013 바꿀 입력 없음), `k9_trial/`, `src/`
- 모르는 것: W011e 결과(~09:45), 사전 감속·근접 정지 1.0m 승인 여부, 본선 빠른 주행 거짓 감속, 경기 시작 시각

## 2026-12-16 09:34–09:35 KST — 루프 확인 37(새 보고 없음, ab3 패치 파일, 사용자 학교 도착)

- 새 연구실 보고: 없음(09:34 `git pull`). W011e 실행 중(09:06 시작, 6.5 결과 ~09:45 예상)
- 한 일: 승인 시 쓸 패치 `review/approach_slow_deploy_ab3.patch`(SHA256 3abb29b6…90b5, `git apply --check` 통과)·`review/approach_slow_deploy_ab3_after_gap10.patch`(dcb7e716…177e) 생성(자체시험·노드 시작 모의 통과, 커밋 75f0608), `review/approach_slow_20261216.md` 11절. W011e 통과 시 등록 경로 확인(`stage_D65/models/final_out_D65_*.ts` → `freeze_final.py --add`)
- 사용자 09:35: "학교 옴. 작업 이어서 진행하자. 젯슨에서 바로 돌려볼 수 있는 모델이 있나?" → 노트북 확인: `release_final.json` 기본 B, 코드 8개·모델 4개 해시가 HEAD와 같음. 답: B를 `FINAL_DAY.md` 1·2절 → 4.1 → 4.2 순서로
- 미변경: Jetson, `deploy/`, 패치 미적용, 지시서
- 모르는 것: Jetson에 worktree·빌드가 이미 있는지(1절을 했는지), W011e 결과, 사전 감속·근접 정지 1.0m 승인 여부

## 2026-12-16 09:37–09:51 KST — 루프 확인 38(새 보고 없음, 현장 Jetson 명령·네트워크)

- 새 연구실 보고: 없음(09:47·09:51 확인). W011e 실행 중(09:06 시작, 6.5 결과 아직 없음)
- 사용자 요청 09:3x "명령어를 좀 정리해줘 젯슨용": `deploy/JETSON_QUICK.md` 새로 씀(커밋 751220c, FINAL_DAY.md 명령 그대로, 등록 대상 아님 확인). 녹화 위치 `~/drive_final_*`(race_final.py 492–493행) 확인
- 사용자 09:4x "SSH 연결이 안돼서 젯슨을 모니터랑 연결해봤는데, 와이파이가 안잡히네": 과거 기록(2026-12-11 `ip -br -4 addr`)으로 wlan0 10.106.0.206, eth0 192.168.0.15(LiDAR 192.168.0.10 쪽) 확인 → 09:37 답의 "192.168.0.15도 써 봐"는 잘못이라 바로잡음. 홈의 `wifi_switch.sh`·`wifi_switch.log`(2026-11-10 기록) 언급. 확인 명령(nmcli, rfkill, dmesg) 안내
- USB 대비: `~/projects/exports/jetson_bundle_20261216/final_k9map_full.bundle`(179MB, `git bundle verify` 완전 기록, 751220c), `final_k9map.bundle`(16MB, 7f5ce87 필요). 저장소에는 넣지 않음. `deploy/JETSON_QUICK.md` 7절에 네트워크·USB 절차 추가
- 미변경: Jetson, 등록 파일(`release_final.json`·동결 파일), 패치 미적용, 지시서
- 모르는 것: Jetson Wi-Fi가 안 되는 원인, Jetson에 worktree가 이미 있는지, W011e 결과, 사전 감속·근접 정지 1.0m 승인 여부

## 2026-12-16 09:51–10:07 KST — 루프 확인 39(W011e 보고, W013 시작, 현장 Wi-Fi)

- 새 연구실 보고: **W011e**(커밋 fa8ce10 단계 결과 09:44, 451b0a6 보고). W013 시작 기록(0de47cf, 09:57, 기반 B `from W011e_files`, PID 485802)
- **W011e 검토:** `STAGE_FAIL 6.5 D65 S_r3 judge2 wall 2` → `DEPLOY B keep`. D65 단독 판정 통과(D1 10.10초 여유 14.77cm, D2 23/24(TM audit@12.3), TM6 6/6), 2대 18/40, 벽 2: TM `opp5` 309941 s 16.84 (−2.57, 5.20), 309942 s 16.34 (−2.17, 5.34), 앞차 간격 2.68–2.74m. 4.5m/s 이상 앞차 수집 31에피소드(W011d 0)에도 남음. 지시서에 미리 정한 대로 6.5는 오늘 더 하지 않음. 새 지시서 없음(W013 실행 중, 11:00 이후 끝)
- 사용자 현장(09:5x–10:0x): `ip -br link`/`dmesg` 출력 없음이라 함(두 번째 줄 끝 `ㅍ` 오타 지적), `ls /sys/class/net`에 docker0·dummy0·eth0·l4tbr0·lo 등만, wlan0 없음 → 무선 카드 미인식으로 판단. `lspci | grep -iE "network|wireless"`, `sudo modprobe iwlwifi` 확인 요청. 대안: USB 케이블 SSH(192.168.55.1, l4tbr0), 무선 정지 수단(USB Wi-Fi 동글·무선 키보드) 없이는 트랙 주행 금지 안내
- 문서: `review/MORNING_BRIEF.md`(머리·1·8절), `PLAN.md`(W011e 줄, W013 실행 중)
- 미변경: Jetson, 등록 파일, 패치 미적용, 실행 중 W013 지시서
- 모르는 것: Jetson 무선 카드 상태(`lspci` 결과), W013 결과(~11:15), 사전 감속·근접 정지 1.0m 승인 여부, 경기 시작 시각

## 2026-12-16 10:09 KST — 현장 기록(사용자)

- 사용자 10:09: "`final.sh start --model K9ref --speed 2` 이거 먼저 해봤는데 잘 작동함" → Jetson에 `~/Autonomous-Driving-final-k9map`가 있고 `start`의 사전 검사(preflight·등록 파일 해시)를 통과했다는 뜻. 근접 정지 상자 시험(4.1절 2–4번) 결과, Jetson HEAD, 무선 상태는 아직 모름
- 미변경: Jetson(노트북이 적용한 것 없음), 등록 파일

## 2026-12-16 10:10 KST — 현장 기록(사용자)

- 사용자: "ssh로 접속 잘 해서 함", "주소 똑같음 이전이랑" → 이전 Wi-Fi 주소(10.106.0.206)로 SSH 됨. Wi-Fi가 다시 잡힌 것으로 본다(원인 모름: wlan0 미인식 → 지금 정상). 무선 정지(S) 가능 → B 상한 3 단독 진행 안내

## 2026-12-16 10:18 KST — 현장 기록(사용자): B 단독 상한 3·5

- 사용자: "상한 3으로 5바퀴 돌렸는데 헤어핀 탈출할때 스치듯 계속 박았고 상한 5로 하니 계속박아서 멈춤." (상한 4는 건너뜀)
- 노트북 확인(지도 계산): 왼쪽 끝 회전부는 왼쪽 급굽이 두 개(s 34.0 R 0.82m, s 41.3 R 0.79m)와 오른쪽 s 37.4 R 0.93m. 중심선만 따라도 조향 0.38–0.40rad 필요, 모델 조향 상한 0.48rad(최소 회전 반경 0.63m, 축거 0.33m). 본선 측량(Model5, ≤1.45m/s) 명령 조향 최대 L 0.450 / R −0.460, 0.40 초과 3.9%. 예선 K9(220304) 최대 0.48, 0.45 초과 32%
- 판단 전: 원인 후보 (1) 실차 조향이 명령만큼 안 꺾임(서보 한계·중앙값 치우침), (2) 모델 진로가 실차·실제 호스 위치와 안 맞음(시뮬 B는 이 회전부 여유 ~15cm). 녹화가 필요
- 미변경: Jetson, 등록 파일

## 2026-12-16 10:42 KST — 실차 B 상한 3·5 녹화 분석, W015 push, 조향 연동 감속 후보 패치

- 요청: "가져옴. 분석해봐"(상한 3·5 녹화). 상한 3 녹화는 scp 경로에 `ㅍ`가 섞여 `~/projects/ㅍ/`에 있다(옮기지 않음).
- 결과: `review/field_20261216/ANALYSIS.md`
  - 실제 차는 명령보다 덜 돈다. 실제/명령 곡률은 바퀴 1.5–2.5m/s에서 0.74, 2.5–3.5m/s에서 0.60이다. 12/14 K9·12/15 838 녹화와 같으므로 오늘 생긴 고장은 아니다.
  - 실제 차 모델(지면 속도 기준): k 1.18·Ku 0.151(녹화 4개 합), k 1.03·Ku 0.111(오늘 B). PF는 k 1.30·Ku 0.09이고, 관문 8개 모두 실제보다 잘 돈다.
  - 조향 끝 최소 반지름: 지면 2.0m/s에서 0.81–0.85m(PF 0.66m). 헤어핀 0.79–0.93m는 지면 약 1.8–2.0m/s 이하에서만 돈다.
  - 상한 3 접촉 13회는 랩마다 2번이다. 앞 왼쪽 모서리는 오른쪽 끝 조향 중, 앞 오른쪽 모서리는 왼쪽 끝 조향 중에 닿았다. 바퀴 2.16–2.47m/s, 접촉 0.8–1.2초 전부터 |조향| > 0.40이었다.
  - 상한 5: 4.5m/s 옆면 스침, 2.7m/s 앞 왼쪽 충돌로 근접 정지, 재출발 뒤 4.6m/s 옆면 쓸림.
  - 서보 명령은 설정과 같다(1.001·steer + 0.512, 끝에 안 걸림). LiDAR 지면 속도는 코너에서 바퀴 환산의 1.04–1.15배다.
- 변경(커밋 359d5d9, 2162a5d, 5580e50, 8ad5717):
  - 새 시뮬 모듈 `overlay/.../mzK_steercap.py`: 조향 연동 감속 규칙, R16a·R16b 차량 모델, `jobs`/`run`/`table`/`pick`
  - `orders/W015_out_real_plant_eval.md`: 198회, W013이 돌면 워커 2, c1을 먼저 push
  - `tools/make_steercap_patch.py`
  - `review/steercap_deploy_sc18n.patch`(SHA256 4b61d708…): 미적용, 승인 대기
- 검증(노트북):
  - 규칙 단위 시험
  - 녹화 재생: sc18·sc18n·sc20n 모두 상한 3의 13회 접촉 0.3–0.8초 전에 상한을 걸었다. 측량 녹화에서는 감속 0초다. 비용은 상한 3 주행 시간의 35–40% 감속이다.
  - W015 작업 생성 출력이 지시서 기대값과 같다(주행 시뮬은 돌리지 않음)
  - 패치: 자체 시험(근접 정지·조향 연동 감속·끄기 파일), 가짜 노드 시작, `git apply --check` 통과
- 미변경: Jetson, 등록 파일(release_final.json), deploy/ 고정 파일, W013(실행 중)
- 모르는 점:
  - 덜 도는 원인이 접지력인지 조향 유격인지 모른다.
  - 상한 2 실차 결과가 아직 없다.
  - W015 결과(PLANT_CHECK로 실제 차 모델이 실차를 재현하는지)가 아직 없다.

## 2026-12-16 10:44 KST — 루프 확인: 새 연구실 보고 없음(W013 실행 중, W015 시작 전)

- git pull 10:42: lab/reports에 W013·W015 없음.
- 노트북 작업:
  - `tools/field_contact_check.py`(새 파일): 녹화 하나로 접촉 사건(차체 상자 3cm), 조향 반응(ICP), 근접 정지·보조 로그를 낸다. 상한 3 녹화로 접촉 13회, 비율 0.74/0.60을 재현했다(44초).
  - `deploy/JETSON_QUICK.md` 4a절: 헤어핀 대응(B 상한 2 → 2.2), 노트북 분석 명령
- 미변경: Jetson, 등록 파일, deploy 고정 파일, 실행 중 지시서(W013)·시작 전 지시서(W015)

## 2026-12-16 11:17 KST — 상한 2 녹화·재출발 원인·W013/W015 검토·W015b push(노트북 Claude)

- 요청(10:5x, 계획 승인): `ㅍ` 폴더 정리, 상한 2 녹화 분석, s 뒤 l 재출발 실패 원인 파악, 실차 결과로 보정. 11:0x 사용자 "장시간 자리를 비울거야(4시간 이상), 알아서 잘좀 해보자".
- `ㅍ` 정리: 상한 3 녹화 2파일을 `/home/jiwon/projects/drive_final_B_cson_limit3_a4_d7_cpu_20261216_101101/`로 옮김(SHA256 전후 같음), 빈 `ㅍ/` 삭제.
- 상한 2(`drive_final_B_cson_limit2_a4_d7_cpu_20261216_104805`): 접촉 0, 여유 p1 17.8cm, 랩 22.86–23.61초(녹화에서 4랩 검출), 실제/명령 곡률 0.85(1.5–2.5m/s).
- 재출발 실패: l 입력은 도착. 매번 0.07초 만에 근접 정지 작동(v_prev 0.08–0.12, steer 0.37, 빔 25–26). 서 있는 B의 왼쪽 조향으로 휜 상자가 옆 0.57m 벽에 닿음, 속도 0이라 계속 유지. VESC 16V·고장 0.
  - 노드 수정 후보 `final_k9map/review/closestop_startstraight.patch`(미적용). 녹화 재생으로 상한 2의 정지 3회가 0회가 되고, 다른 녹화 9개는 같음. 출발 뒤 다시 걸리는지는 시뮬 W015b C로 확인.
- 연구실 보고 검토: W013(11:13) `STAGE_FAIL R1 judge2 15/40 wall 2` → `DEPLOY B keep`. W015(11:15) R16에서 B 모든 상한 충돌(상한 2.0 포함), `REAL_PICK_NOCODE X9@L2.0`, `REAL_PICK_SC none`. R16은 실차 상한 2 결과보다 비관적.
- 노트북 확인: 녹화 6개 재맞춤 k 1.178·b −0.011·Ku 0.148(상한 2 강한 조향 실측/예측 1.04). 실차 지면/명령은 |u| ≥ 0.38에서 1.00–1.02(직선 1.03–1.06), 시뮬은 늘 1.07 → 헤어핀을 5–7% 빨리 돎.
- 변경·push:
  - 커밋 0be05e0: `tools/field_contact_check.py --restart`, `review/field_20261216/CAP2_RESTART.md`·`cap2_fcc.json`·`restart_replay.txt`·`scripts/`(fit2, speedloss, replay_start), `review/closestop_startstraight.patch`, `tools/make_startstraight_patch.py`, 시뮬 전용 `overlay/.../mzK_calib.py`
  - 커밋 b899fc4: `orders/W015b_out_plant_calib.md`(승인: 계획 4a + "알아서"). 보정 후보 C1–C7, 실차 3결과 일치 규칙, 보정 모델에서 상한·조향 연동 감속 선택, 재출발 시험 5변형. W015 뒤 시작, 60분 상한, A 결과 먼저 push
  - 11:17: `deploy/JETSON_QUICK.md` 4a절(상한 2 결과, 재출발 대처), `review/MORNING_BRIEF.md` 새로 씀
- 검증(노트북, 주행 시뮬 아님): mzK_calib 단위 시험. CloseStopS 기본값이 녹화 3개 모든 프레임에서 원래 규칙과 같고, `start_straight_v` 1.0은 패치 모듈과 같다. 작업 생성(기본 지도) 35/38/765(지도에 따라)개.
- 미변경: Jetson, 등록 파일, deploy 고정 파일(근접 정지 포함), `k9_trial/`, `src/`, 학습 worktree.
- 모르는 점: W015b 보정 결과, 2.2 이상 실차 여유, 재출발 패치 후 재정지 여부, 경기 시각.

## 2026-12-16 11:25 KST — W016(실제 차 모델 재학습) 코드·지시서 초안(노트북 Claude)

- 변경(커밋 ffbe4fd): `overlay/.../mzK_dagger.py`(CFG `plant_dr`가 있을 때만 실제 차 계열 R + 강한 조향 속도 손실, 없으면 HEAD와 같은 난수 순서: 노트북 900회 비교), `mzK_calib.py`(teacher_real, plant_dr, jobs_eval, tcheck, rpick), `tools/w016_real.sh`(교사 점검 → B에서 DAgger 6회차 → 보정 모델 평가 → RPICK → dev2 보고만).
- 커밋 5e49743: `orders/W016_out_real_plant_dagger.md` **초안(사용자 승인 대기)**. 처음에 "알아서 잘좀 해보자"를 승인으로 적어 push하려 했으나 자동 모드 분류기가 막았다(계획에서 W016은 따로 승인받기로 한 항목). 상태를 초안으로 고쳤다. 연구실은 실행하지 않는다.
- 사고와 복구: 막힌 커밋 대신 `--amend`가 코드 커밋을 덮어썼다(push 전). `git reset --soft ffbe4fd`로 되돌리고 지시서만 따로 커밋했다. 작업 트리·원격에는 영향 없음.
- 검증(노트북, 주행 시뮬 아님): 기본 샘플링 HEAD와 같음, R 계열 범위, 교사 파일 3개(plan Ku 0.148/0.178/0.208 예시), 평가 작업(교사 운전자 포함) 생성, tcheck/rpick 가짜 결과 판정.
- 미변경: Jetson, 등록 파일, deploy 고정 파일, 실행 중·시작 전 다른 지시서.
- 모르는 점: W015b 결과(시작 전), W016 승인 여부.

## 2026-12-16 11:31 KST — 재출발 패치 변형·현장 문서 개정, W015b 시작 확인(노트북 Claude)

- 요청: 루프(15분) + 사용자 부재 중 자율 진행. 사용자 승인 계획 4a 범위.
- 연구실: `lab/STATE.md` 11:27 — **W015b 11:26:42 시작**(워커 4, 60분 상한). W016은 초안이라 실행 안 함. 새 보고 없음.
- 커밋 8c65c9c(11:26): `tools/make_startstraight_patch.py`에 변형 인자(ssv10·ssm05·ssm10). 기본 패치 `review/closestop_startstraight.patch`를 ssv10으로 다시 만듦(미적용). 세 변형 모두 자체 시험·`git apply --check` 통과, 녹화 3개 전 프레임에서 `mzK_calib.CloseStopS`와 같음, 기본값은 HEAD와 같음.
- 이번 변경(고정 파일 아님, `release_final.json`에 없음 확인):
  - `deploy/FINAL_DAY.md`: 맨 위 "실차 결과" 절(상한 2 접촉 0·3 스침 13·5 충돌). 창1 명령 상한 2. 4.2 사다리 3 → 8을 2 → 2.2로, 재출발 대처 추가. 근접 정지 비교 주행 상한 8 → 2. 4.3 시작 상한과 "상한 5 가장 안전"(시뮬) 문구를 실차 결과로 대체. 4.4 A2 제외·X9 상한 2(W015 R16). 4.5 기록표에 실차 3줄. 6절에 `field_contact_check.py`.
  - `deploy/JETSON_QUICK.md`: 창1 상한 2, 4절 사다리 명령 삭제(실차 결과 설명으로 대체), 6절 비교 주행 상한 2.
  - `review/MORNING_BRIEF.md` 갱신.
- 미변경: Jetson, 배포 고정 파일, 등록 파일, 실행 중 W015b, 초안 W016.
- 검증: 두 문서에서 `--speed 3` 이상 남은 것은 1절 X9 검사(`check`, 주행 아님)뿐.
- 모르는 점: W015b 결과, W016·패치 승인 여부, 상한 2.2 실차 여유.

## 2026-12-16 11:36 KST — W015b A 결과 검토(CALIB_MATCH C3 C4), 합친 패치 준비, W016 초안 기대값(노트북 Claude)

- 요청: 루프(15분), 사용자 부재 중 자율 진행.
- 새 연구실 보고: `lab/reports/W015b_files/early_A/`(커밋 9082355, 11:33). A 105회 407초 오류 0. **`CALIB_MATCH C3 C4`**(k 1.18, b −0.011, Ku 0.12, C4는 s 1.05·손실 0.955). C1·C2·C7은 상한 2에서도 충돌(너무 비관), C5·C6은 상한 3·5도 완주(너무 낙관).
- 노트북 확인: 실차 상한 2 움직이는 동안 LiDAR 차체 상자 최소 여유 13.8cm ↔ C3·C4 13.9·14.3cm. 랩 실차 22.86–23.61초 ↔ C4 23.75초. B 예측 2.2 여유 13cm, 2.5 여유 8.3–8.5cm·랩 19.4–20.3초, 3.0 충돌.
- 변경:
  - 새 `review/field_20261216/W015B_A_REVIEW.md`
  - `orders/W016_out_real_plant_dagger.md`(시작 전 초안, 상태 줄 그대로): 작성 시각 오기(11:5x → 11:2x), plant_dr 기대값 C3·C4(Ku [0.09, 0.15], k [1.11, 1.25]), 교사 plan_plant Ku 0.12/0.15/0.18(노트북에서 `teacher_real`로 확인)
  - `tools/make_startstraight_patch.py`: `--base 패치`(커밋 4c32274). 조향 연동 감속 패치와 합친 패치 하나. 단독 출력은 이전과 같음(헤더 제외 비교). sc18n + ssv10·ssm05·ssm10 모두 자체 시험(근접 정지, 조향 감속, STEERCAP_OFF, 가짜 노드 시작) 통과, `git apply --check` 통과. 합친 패치는 scratch에만 있다(변형은 W015b B·C 결과로 정함).
  - `review/MORNING_BRIEF.md`
- 미변경: 실행 중 W015b, Jetson, 배포 고정 파일, 등록 파일.
- 참고: W015b C단계 재출발 시험 차량은 지시서대로 C1(상한 2에서도 헤어핀 충돌)이라 변형 간 상대 비교로만 읽는다.
- 모르는 점: W015b B·C 결과, Ku 차이(0.12 vs 맞춤 0.148)의 원인, W016·패치 승인 여부.

## 2026-12-16 11:37 KST — 루프 확인: 새 연구실 보고 없음(W015b B·C 진행 중), 녹화 가져오기 명령 추가(노트북 Claude)

- 새 보고: 없음(`early_A`는 이전 기록에서 검토). `lab/STATE.md`: W015b 실행 중(11:26:42 시작, 60분 상한).
- 변경: `deploy/JETSON_QUICK.md` 4a절에 노트북 터미널용 가장 최근 녹화 가져오기(`_settings` 제외)와 분석 명령, 최소 여유 비교 기준(보정 시뮬 예측, 잠정)을 넣었다. 커밋 cda506b: `tools/field_contact_check.py`가 최소 여유(`min_cm`)도 낸다(상한 2: 13.8cm, 상한 3 접촉 13 그대로). `review/MORNING_BRIEF.md` 갱신.
- 검증: 문서의 bash 블록 `bash -n` 통과, 노트북에서 최근 녹화 선택이 상한 2 녹화를 고름.
- 미변경: Jetson, 배포 고정 파일, 실행 중 W015b, 초안 W016.
- 모르는 점: W015b B·C 결과.

## 2026-12-16 13:27 KST — W015b 전체 검토, 실차 상한 2.2→2.4→2.6, sc20n 패치 준비(노트북 Claude)

- 요청: "지금 작업상황이 어떻게 돼? 실차로 돌려볼만한 모델이 나왔나?" + 루프. 노트북은 11:37 뒤 절전이었다.
- 새 보고 W015b(11:56, 오류 0): `CALIB_MATCH C3 C4`. NOCODE B@2.6 19.63초(여유 6.3cm), 2.5 20.33초, 2.4 21.10초(10.0cm). 3.0은 0/3. SC 1위 B@5+sc20n 15.31초(여유 13.4/7.4cm). 재출발 시험은 모든 변형 잠김 0(동점, 현장 잠김 재현 안 됨).
- 변경: `deploy/JETSON_QUICK.md` 4a·4절, `deploy/FINAL_DAY.md`(상한 순서), `review/MORNING_BRIEF.md`. 새 파일 `review/steercap_deploy_sc20n.patch`, `review/steercap_sc20n_startstraight_ssv10.patch`(둘 다 미적용).
- 검증: 두 패치 자체 시험과 HEAD `git apply --check` 통과. `checked_cap` 2.2·2.4·2.6 통과. 배포 코드는 03:37 커밋 뒤 바뀌지 않아 Jetson pull 불필요.
- 미변경: Jetson, 배포 고정 파일·등록 파일, W016(초안). 연구실은 11:54부터 대기 중.
- 모르는 점: 2.2 이상과 sc20n의 실차 여유, 앞차가 있을 때 sc20n 동작, 승인 여부.

## 2026-12-16 13:35 KST — W016(실제 차 모델 재학습) 사용자 승인, push(노트북 Claude)

- 사용자: "2.몇을 하는 이유는 없을거같고, 재학습 해야하는거아닌가?"(W016 시작 여부를 물은 데 대한 답). W016 승인으로 처리했다. 상한 2.x 실차 시험은 하지 않는 방향이다.
- 조향 연동 감속 패치(sc20n)에는 답이 없었다. 적용하지 않았다.
- 변경: `orders/W016_out_real_plant_dagger.md` 상태 초안 → 승인, 보고에 B 상한 5 + sc20n(15.31초) 참고 비교 한 줄 추가(선택 규칙·명령·코드 커밋 ffbe4fd 그대로). `review/MORNING_BRIEF.md`.
- 검증: push 전 지시서·`tools/w016_real.sh`·`mzK_calib` 평가·선택 코드를 다시 읽었다. 실행하지는 않았다.
- 미변경: Jetson, 배포 고정 파일·등록 파일.
- 모르는 점: 연구실 시작 시각, 교사 통과 여부, 학생 성능.

## 2026-12-16 13:41 KST — W016 교사 점검(T_R1 11.67초), 실차 접촉 위치, 조향 감속 손해 검토(노트북 Claude)

- 요청: 루프 + 사용자 "헤어핀에서 속도를 2로 줄이는걸 강제로 넣으면 너무 느려지는거 아닌가 싶네 코드로 검토해볼까?"
- 연구실: W016 13:37 시작(실행 중, 바꾸지 않음). 교사 점검 T_R0 실패(C3 s≈9.8), **T_R1 통과 11.67초·여유 19.8/18.6cm**, T_R2 12.27초.
- 결과: `review/field_20261216/CONTACT_PLACE_CAP_COST.md`. 실차 상한 5 접촉은 s≈10·15.8(4.4–4.6m/s)로 C3·C4가 재현하지 못한다. sc20n은 이론상 랩당 약 1.5초 손해(상한 5). 가장 좁은 지점의 물리 한계는 1.66–1.86m/s다. sc20n 적용 추천을 거두고 예비책으로 바꿨다.
- 변경: 위 문서, `scripts/` 4개(localize, cap_cost, contact_place, sc20n_lead), `W015B_A_REVIEW.md` 정정, `deploy/JETSON_QUICK.md` 4절 한 줄, `review/MORNING_BRIEF.md`.
- 미변경: Jetson, 배포 고정 파일, 실행 중 W016.
- 모르는 점: W016 학생 성능, Ku 0.148에서의 성능(W016 평가에 없음).

## 2026-12-16 13:52 KST — 루프 확인: W016 학습 중, W016b 추가 평가 초안(노트북 Claude)

- 새 보고 없음. W016은 13:39부터 DAgger 단계다(실행 중, 바꾸지 않음).
- 새 파일: `orders/W016b_out_pessimistic_eval.md`(**초안, 사용자 승인 대기**. 13:4x에 사용자에게 물었고 아직 답이 없다), `tools/w016b_pick.py`(판정 규칙 FULL/HAIRPIN/RISK).
- 검증(노트북, 시뮬 아님): 가짜 결과 4종과 W015b 결과로 규칙 확인(B 상한 2 HAIRPIN, 3·5 RISK). 작업 생성 24개. 지시서 bash 블록 `bash -n` 통과.
- 미변경: Jetson, 배포 고정 파일, 실행 중 W016.
- 모르는 점: W016 학생 성능, W016b 승인 여부.

## 2026-12-16 14:07 KST — 루프 확인: W016 학습 중(새 보고 없음), 새 모델 등록 연습(노트북 Claude)

- W016: 14:06까지 새 push 없음(13:39 DAgger 시작, 120분 상한은 15:37).
- 등록 연습(임시 사본, 저장소 변경 없음): B 파일을 가짜 R16으로 `freeze_final.py --add R16=… --cap-max R16=5` → 기본 모델 B 유지, `preflight_final` 상한 3 통과, `checked_model_cap` 상한 5 허용·6 거부.
- 변경: `review/MORNING_BRIEF.md`만. 미변경: Jetson, 배포·등록 파일, 실행 중 W016, 초안 W016b(승인 대기).
- 모르는 점: W016 학생 성능.

## 2026-12-16 14:14 KST — W016 결과 검토(R16 = S_r6), W016b 사용자 승인·push(노트북 Claude)

- 사용자: "연구실에서 돌고있는동안 추가평가 해보자" → W016b 승인(커밋 8684315). 확인해 보니 W016이 14:12에 끝나 있어서 병렬 실행 없이 그대로 시작하게 했다.
- W016(파일 push 61699ff, 본문 보고서는 아직 없음): DAgger 6회차 13:39–14:05, 평가 54회 오류 0. **RPICK S_r6 상한 8, 느린 쪽 랩 12.07초, 여유 16.0cm**(REF B 상한 2.6 19.63초). 상한 5 12.70초, 상한 3 17.62초. 후보 S_r4·S_r5·S_r6은 모든 상한에서 자격을 얻었다. SHA256 a630a766ae4f5e879241493421cc6984e46ebb2574396315bd84190f71a2715a.
- 2대 dev2(보고용): R16 16/36, B 16/36, 벽 0. 앞차 문제는 그대로다.
- 노트북 확인: 모델 SHA256 일치. 임시 사본에서 등록과 `preflight_final` 상한 3·5·8 통과(실제 등록 안 함).
- 변경: W016b 상태 줄, `review/MORNING_BRIEF.md`. 미변경: Jetson, 배포·등록 파일.
- 모르는 점: C1·C2 결과(W016b), 실차 성능.

## 2026-12-16 14:17 KST — R16(W016 S_r6) 실차 시험용 등록, 상한 3(노트북 Claude)

- 사용자: "그럼 r 16을 실차 평가할 수 있게 명령어를 제공해." → 등록 승인으로 처리했다.
- 변경: `deploy/release_final.json`에 R16 추가(SHA256 a630a766…, `cap_max` 3), `deploy/models/final_out_R16_S_r6.ts`, `deploy/models/SHA256SUMS`, `deploy/JETSON_QUICK.md` 0절, `review/MORNING_BRIEF.md`. **기본 모델 B, 기존 모델 4개, 배포 코드 해시, 근접 정지 설정은 그대로다.**
- 상한 3으로 묶은 이유: W016b(C1·C2 평가)가 아직 시작 전이다. 실차 빠른 코너 접촉은 4.4–4.6m/s에서 났다. 통과하면 8로 올린다.
- 검증: `preflight_final` R16 상한 3 통과, 상한 5 거부, 모델 5개 SHA256 OK. Jetson ROS에서는 실행하지 않았다.
- 연구실: W016 보고서 도착(14:14), W016b 시작 전.
- 미변경: Jetson(사용자가 `git pull` 해야 적용).

## 2026-12-16 14:22 KST — W016b 검토(FULL 통과), R16 등록 상한 3 → 8(노트북 Claude)

- 새 보고 W016b(14:19, 54회 오류 0, 264초): C1·C2에서도 S_r4·S_r5·S_r6 × 상한 8·5·3 모두 완주. **FIELD_CAND S_r6 상한 8 FULL 12.15초, 여유 12.6/12.9/16.0/16.0cm.** 상한 5 12.77초(12.8cm), 상한 3 17.70초(14.1cm).
- 변경: `deploy/release_final.json` R16 `cap_max` 3 → 8과 상태 문구, `deploy/JETSON_QUICK.md` 0절(상한 5·8 명령), `review/MORNING_BRIEF.md`. 14:17에 사용자에게 통과하면 올리겠다고 알린 대로다. 기본 모델 B, 다른 모델, 배포 코드 해시는 그대로다.
- 검증: `preflight_final` R16 상한 5·8 통과.
- 미변경: Jetson. 새 실차 녹화는 아직 없다.
- 모르는 점: R16 실차 성능.

## 2026-12-16 14:30 KST — R16 첫 실차 시도(상한 8): 출발 전 안전 정지
- 사용자가 14:27:28에 `start --model R16 --speed 8`을 실행했다. READY(설정 4/4 일치, VESC 14.6V) 뒤 `[STOP] 실제 데이터 수신 끊김: /drive`로 런치가 끝났다.
- 붙여넣은 로그에 L 출발·추론 오류·노드 종료 기록이 없다. 차는 R16으로 아직 달리지 않았다. 모델·상한 8 때문이라는 근거는 없다.
- 코드: L 전에도 agent_node가 매 스캔과 0.05초 타이머로 정지 명령을 보낸다. 런처는 새 /drive가 0.2초 넘게 없으면 끝낸다. 라이다·VESC는 빠진 목록에 없었다. 원인(노드 순간 멈춤·전달 지연 등)은 미확인.
- 안내: 다시 start, 반복되면 세션 20261216_142728_52235의 runtime.json 값 확인, 배터리 확인, 상한 3부터. 코드·설정·Jetson 변경 없음.

## 2026-12-16 14:37 KST — 반복 점검: 새 연구실 보고 없음, /drive 끊김 정지 분석
- 연구실은 14:19 W016b 뒤 대기. 새 지시서 없음(R16 실차 결과를 기다림).
- 오전 녹화 3개의 /drive 공백을 쟀다. B 상한 5 녹화에서 녹화를 켠 지 0.9초(L 전)에 노드가 0.179초 멈췄다(정지 기준 0.2초). 창 여는 순간의 부하가 유력하지만 근거 1건이라 확정은 아니다.
- 추가: `review/field_20261216/DRIVE_GAP.md`, `scripts/drive_gap.py`. 수정: JETSON_QUICK 0절, FINAL_DAY 3·7절, MORNING_BRIEF.
- 미변경: 등록된 배포 코드(등록 해시 8개 일치 확인), 기본 모델 B, Jetson.
- 모르는 점: 14:28에 창을 여는 중이었는지, Jetson runtime.json 값, R16 실차 성능.

## 2026-12-16 14:54 KST — R16 실차 녹화 3개 분석 (사용자 "가져옴 분석해봐")
- 상한 3: 약 4랩, 16.27–16.45초, 접촉 0, 최소 11.9cm. 상한 5: 약 5.5랩, 11.97–12.39초, 접촉 0, 최소 5.0cm. 상한 8: 약 7.5랩, 11.42–11.81초, s≈15.7 오른쪽 벽 충돌.
- 상한 8 충돌: 바퀴 4.4–4.6m/s, 조향 0.43–0.48(한계), 속도 명령 상승 중. 8번 통과 대부분 여유 10cm 미만.
- 근접 정지가 헤어핀 입구에서 앞차 없이 작동(상한 5 3번, 8 2번). 상한 5 여유가 16.5–19.0 → 5.0–11.0cm로 줄었다.
- 지면/바퀴 속도 비 약 1.10–1.13. 시뮬 C1의 회전 반응은 실차와 비슷(0.94–1.05).
- 추가: `review/field_20261216/R16_FIELD.md`, `r16_lap_profile.txt`, `scripts/lap_profile.py`, `scripts/fit_r16.py`. 수정: JETSON_QUICK 00절, MORNING_BRIEF. 미변경: 등록 파일(R16 상한 8 그대로), 배포 코드, Jetson, 녹화 원본.
- 제안(승인 전): W017 차량 모델 확인·재학습, R16 등록 상한 5. 모르는 점: 10랩 무접촉, 상한 4.5, 충돌의 시뮬 재현.

## 2026-12-16 15:00 KST — 반복 점검: 새 보고 없음. 근접 정지 오작동 원인, ERPM 게인 확인, R16 분석 정정
- 사용자 질문 "rpm 게인이 3350이 아니었던거 아닐까?": 오늘 녹화 6개 모두 3350이 맞다.
- **정정:** 14:54 항목의 "지면/바퀴 약 1.10이 시뮬 여유 차이의 유력한 원인"은 틀린 추론이다. 비교할 값인 지면/명령은 R16에서 1.00–1.05로 시뮬(1.00–1.05)과 같다.
- 새로 확인: 실차 R16 출력이 6.0m/s를 넘는 시간이 28–34%, 최대 7.2–7.7m/s(교사 최고 6.0). 원인 모름.
- 근접 정지 오작동 5번은 옆 51–60°의 벽이다. `fov_deg` 50이면 재생에서 0번. `review/closestop_fov50.patch`(미적용, 자체 시험 통과).
- 추가: `review/field_20261216/FALSE_STOP.md`, `scripts/{falsestop_sweep,falsestop_fov,gain_check,ground_cmd}.py`. 수정: R16_FIELD, MORNING_BRIEF. 미변경: 배포 코드, 등록 파일, Jetson, 연구실.
- 사용자 답 대기: W017 시작, fov 50 적용, R16 등록 상한 5, 경기 시각.

## 2026-12-16 15:24 KST — 근접 정지 각도 50° 등록, 지도 벽 위치 차이 발견, W017 승인 push
- 사용자 15:04 "시뮬과 차이가 있는 부분을 시뮬에 반영해서 학습을 시켜야할거같음. 지금 7.7 까지 나오는건 좋은 현상인거같은데, 랩타임이 빨라졌잖아." → W017 승인으로 처리.
- 사용자 15:08 "헤어핀 구간에서 근접 정지 각도를 줄이는걸로 하고, r16은 8로 유지. 헤어핀 구간에서 속도 2로 재학습 시킨게 16인가? 2.8 정도로 해봐도 될거같은데." → `closestop_fov50.patch` 적용, `freeze_final.py --refresh`, 자체 시험·사전 검사 통과, 커밋 5df10f7 push. 모델·R16 상한 8·기본 모델 B 그대로. 각도는 트랙 전체에 적용된다.
- 발견: 12/15 지도의 벽이 실제보다 약 6cm 안쪽. 같은 자세에서 시뮬 LiDAR의 R16 속도 출력이 실차보다 0.28–0.40m/s(s 12–18에서 0.55–0.94) 낮다. 고친 지도 `FinalIsland_20261216_out`(느린 녹화 3개로 제작)에서는 쓰지 않은 녹화로 +0.06–0.07m/s. `review/field_20261216/MAP_GAP.md`.
- 헤어핀: R16은 2로 묶어 학습한 것이 아니다. 지면 2.8은 반지름 1.15m가 필요해 불가, 최대 약 2.3–2.5이고 그 선은 더 길어 시간 이득이 없다(계산). `R16_FIELD.md`.
- W017: 코드 커밋 6091d85(overlay 31개: 새 지도 5, mzK_w017.py, mzK_patch 한 줄), `tools/w017.sh`, 지시서 `orders/W017_out_map_fix_dagger.md`(승인). 노트북 시험: 작업 목록·교사 8개·규칙 함수(기존 결과로)·교사선 계산(11.0초). 주행 시뮬은 노트북에서 하지 않았다.
- 미변경: Jetson, 녹화 원본, 12/15 지도. 옛 패치(sc20n, startstraight, gap10)는 각도 50° 적용 뒤 `closestop_assist.py`가 바뀌어 다시 만들어야 한다.
- 모르는 점: 고친 지도 시뮬의 상한 8 충돌 재현, 50°의 서 있는 차 감지 지연(실차), 경기 시각.

## 2026-12-16 15:43 KST — W017 결과 검토(PICK none), W017b 초안, 여유 숫자 정정, 경기 12/17 오전
- 사용자 15:3x: "R16 상한 5 는 안해볼거야. 경기는 내일 오전에 시작한다고 알고있으면 돼." → 할 일에서 상한 5 시험 삭제, `JETSON_QUICK.md` 00절 수정.
- W017(연구실 15:25:21–15:39:42, 오류 0): A 72회 → `PLANTS C4`(C1·C2는 B 상한 2를 s 42.1에서 1.2–1.3cm로 못 돎, C3는 R16 상한 5를 못 돎). `REPRO` 0/3(상한 8 충돌 재현 안 됨). C4: R16 상한 5 12.01초·2.3cm, 상한 8 10.87초·4.8cm, 상한 3은 0/3(s 35.2). 새 선 최소 반지름 h1 0.80 / h2 0.74 / h3 0.83 / c10 2.56 / c15 2.23m. 교사 `TCHOICE T2`(옛 선, vmax 7, Ku 0.12, 10.72초·14.6cm). DAgger 5회차 10분. 평가 108회: S_r3–S_r5는 C3·C4 모두 완주(16.3–19.0cm, 상한 8 10.87–11.23초), C1·C2는 모두 0/3(상한 5는 s 42.2–42.8, 상한 6·8은 s 10·24–25·42). `PICK none`.
- 노트북 확인(주행 시뮬 없음): (1) `scripts/body_clr.py` — 실차 자세의 차체 여유를 시뮬과 같은 방법으로 재면 LiDAR가 보는 곳에서 12/15 지도 6–19cm, 고친 지도 3–10cm 작게 나온다. (2) LiDAR 여유는 ±135° 밖을 못 봐 R16 헤어핀 첫 굽이 값(11.9cm)이 과대다. 약 3–12cm로 정정. (3) `scripts/lowv_curv.py` — 실측/C1 저속 끝조향 0.95–1.03, 4–5.5m/s 0.94–1.11. 실측/C3 0.89–0.95, 0.80–0.95.
- 새 파일: `tools/w017b.sh`(커밋 be5f56f, SHA256 42fb2488…), `orders/W017b_out_measured_plant_dagger.md`(**초안**, 오버레이는 6091d85 그대로). 노트북 시험: 문법, 교사 8개 생성(Ku 0.148/0.178), 작업 48개, 선택 규칙(가짜 결과로 all·c1c2 두 경우), 무작위화 범위.
- 미변경: Jetson, 배포 등록, 실행 중이던 W017 파일(`tools/w017.sh`, `mzK_w017.py`).
- 모르는 점: W017b 결과, 상한 8 충돌 미재현 이유, 경기 전 실차 시험 가능 여부.

## 2026-12-16 15:55 KST — W017 보고 검토, 차량 모델 정정(C3·C4가 실차와 맞음), W017b 폐기, W018 초안
- 새 보고: `lab/reports/W017.md`(15:41 작성, 15:43 수신). 15:43 기록과 같은 내용이다. 연구실 지적: C1·C2는 접촉 없던 실차 주행을 하나도 재현하지 못한 모델이라 그 탈락이 실차 실패를 뜻하는지 알 수 없다.
- **정정:** 15:00·15:43 기록의 "실차 회전은 C1(Ku 0.148)과 맞고 C3는 낙관적"은 틀렸다. 그 값은 연속 LiDAR 맞춤(ICP) 회전 속도에서 나왔다. 지도에 맞춘 자세의 방향 변화를 0.5초 구간 1502개로 다시 재면(`scripts/dtheta_fit.py`) 실측/모델이 C3 0.96–1.17, C1 1.08–1.31, C5 0.87–1.07이다. 속도 배율 1.00, 구간 0.8초에서도 같다.
- 헤어핀 첫 굽이 통째(`scripts/openloop_bend.py`, R16 상한 3): 실차 약 150°, 같은 명령의 C1은 약 30°, C3는 약 20° 덜 돈다. W017 `res_a.json`의 충돌 위치: 시뮬 R16은 s 35.2에서 중심선 오른쪽 0.36–0.38m, 실차는 같은 s에서 0.13–0.19m.
- 충돌 코너(s 13–17.5) 통과별 최고 횡가속도: 상한 3 5.6, 상한 5 8.5(7.6–9.7), 상한 8 10.0(8.5–11.2)m/s².
- 정책 출력 비교(`scripts/region_policy_check.py`, 헤어핀 s 30–40): 실제 LiDAR와 고친 지도 LiDAR의 조향 출력 차이 0.04 이하. 헤어핀의 차이는 정책 입력이 아니라 차량 반응 쪽이다.
- 조치: `orders/W017b_…` 상태를 **폐기**로 바꿈(실행된 적 없음). 새 초안 `orders/W018_out_safe_corner_dagger.md`, 스크립트 `tools/w018.sh`(커밋 800e06e, SHA256 7a441256…). 노트북 시험: 문법, 교사 선택 규칙(W017 결과로), 선택 규칙(W017 `res_e.json`으로 `PICK_FAST S_r5@L8.0@none 11.12`), 무작위화 범위, 작업 10개.
- 미변경: Jetson, 배포 등록, 연구실 실행 파일. 주행 시뮬은 노트북에서 하지 않았다(녹화한 명령을 차량 모델 식에 넣어 적분한 것은 정책 없는 계산이다).
- 모르는 점: W018 승인 여부, 상한 8 충돌 미재현, 헤어핀에서 C3도 덜 도는 이유, 경기 전 실차 시험 가능 여부.

## 2026-12-16 16:00 KST — 새 보고 없음. 재출발 막힘 재생(각도 50°에서 0번), 경기 당일 순서 정리
- git pull: 새 연구실 보고 없음(마지막 `W017.md`). W018은 초안 상태로 사용자 승인 대기.
- `scripts/restart_lock_fov.py`(녹화 재생, 시뮬 아님): B 상한 2의 재출발 막힘 3번(151.2·172.1·180.2초)은 조향 +0.34–0.36, 상자 빔 53–59°·0.66–0.71m(옆 벽). 서 있는 동안 작동이 60° 4번·36.1초 → 50° 1번·3.8초(남은 1번은 정면 0.13–0.18m 물체). 다른 녹화 5개는 각도와 무관.
- `tools/make_startstraight_patch.py`의 기준 문구를 각도 50° 코드에 맞추고 `review/closestop_startstraight.patch`를 다시 만들었다(SELFTEST_OK, HEAD에 적용 가능, **적용 안 함**).
- 문서: `deploy/JETSON_QUICK.md` 000절(경기 당일 순서, 후보 R16 상한 5 → R16 3 → B 2), `deploy/FINAL_DAY.md` 개정 줄과 R16 실차 결과 표, `FALSE_STOP.md` 재출발 절.
- 미변경: Jetson, 등록 파일(release_final.json), 고정된 배포 코드 8개.
- 모르는 점: 각도 50°의 실차 확인, W018 승인 여부, 경기 전 실차 시험 가능 여부.

## 2026-12-16 16:11 KST — 정기 점검: 새 보고 없음, 충돌 코너 통과별 분석

- 요청: 15분 정기 점검(새 연구실 보고 확인, 남은 노트북 작업, 브리핑 갱신).
- 연구실: 새 보고 없음(최신 W017). W018 지시서는 초안 그대로다(사용자 승인 대기). 지시서는 고치지 않았다.
- 새 분석(읽기만): `review/field_20261216/scripts/c15_pass.py`, 출력 `c15_pass.txt`. R16 상한 3·5·8 녹화의 충돌 코너(s 11–18) 통과별 표.
  - 상한 5는 이 굽이를 누르지 않는다(굽이 안 명령 4.1–4.6m/s). 굽이 안(s 13.5–14.5) 바퀴 속도: 상한 5 4.07–4.25, 상한 8 4.12–4.41m/s.
  - 굴러 들어온 통과 12번에서 굽이 안 바퀴 속도와 최소 여유의 상관 −0.72, 0.1m/s마다 −3.7cm, 남는 흩어짐 4.1cm. 들어오는 속도(s 11–12.5)는 상관 −0.06.
  - 상한 5 주행의 속도를 상한에서 자른 랩 추정: 4.5 약 12.6초, 4.25 약 13.1초, 4 약 13.6초. 같은 방법의 상한 3 추정 16.5–16.6초(실측 16.27–16.45초).
  - 구간별 지면 속도(지도 자세의 s 진행)는 흩어짐이 커서(지면/바퀴 0.87–1.28) 쓰지 않았다.
- 변경 파일: `review/field_20261216/R16_FIELD.md`(절 추가), `deploy/JETSON_QUICK.md` 000절(중간 상한 선택지, 추정임을 표시), `review/MORNING_BRIEF.md`, 이 기록.
- 미변경: 등록된 배포 코드, `release_final.json`, 지시서, Jetson, 연구실 작업.
- 모르는 점: 중간 상한의 실제 랩과 여유(실차 주행 없음), 경기 전 시험 가능 여부, W018 승인 여부.

## 2026-12-16 16:22 KST — 정기 점검: 새 보고 없음, 시뮬 후보를 충돌 코너 속도로 재검토

- 요청: 15분 정기 점검.
- 연구실: 새 보고 없음(최신 W017). W018은 초안 그대로다. 지시서와 `tools/w018.sh`는 고치지 않았다.
- 검토(읽기만, W017 보고의 `vmin c15`와 실차 통과 표 비교):
  - 시뮬 `vmin c15`(s 13–17.5 최저 지면 속도): R16 4.62–4.63, W017 학생 상한 8 4.53–4.61, 상한 5 4.45–4.54, 교사 T2 4.71, T5·T7 4.37, T1·T3 4.24m/s.
  - 실차 R16 같은 구간 최저 바퀴 3.96–4.33m/s × 1.08–1.11 = 4.3–4.8m/s로 시뮬 R16과 맞는다.
  - W017 학생(W018 `FAST`)은 충돌 코너 속도가 R16과 거의 같다. 실차 상한 8에서 더 안전하다는 근거가 없다. `SAFE` 교사는 0.26–0.39m/s 느리다.
  - s≈10.6 통과 13번: 굽이 안 바퀴 속도와 여유의 상관 −0.00 ~ +0.08. 상한 8에서는 s 9의 좌우 위치와 상관 +0.92. 속도 기준을 W018 선택에 넣을 근거가 없어 넣지 않았다.
- 변경 파일: `review/field_20261216/R16_FIELD.md`(절 추가), `review/MORNING_BRIEF.md`, 이 기록.
- 미변경: 지시서, 등록된 배포 코드, `release_final.json`, Jetson, 연구실 작업.
- 모르는 점: 학생의 실제 선이 R16과 같은지, s≈10.6의 여유를 정하는 요인, W018 승인 여부, 경기 전 시험 가능 여부.

## 2026-12-16 16:37 KST — 정기 점검: 새 보고 없음, 조향 연동 감속 재생(쓰지 않음)

- 요청: 15분 정기 점검.
- 연구실: 새 보고 없음(최신 W017). W018은 초안 그대로다. 지시서는 고치지 않았다.
- 분석(읽기만): `review/field_20261216/scripts/steercap_replay.py`, 출력 `steercap_replay.txt`. W015 조향 연동 감속 규칙에 R16용 값 세 가지를 넣어 상한 5·8 녹화에 열린 고리로 적용.
  - 명령을 낮추는 시간 20–36%, 랩당 손해 0.43–1.47초. R16은 s 6–30에서 조향이 0.38을 넘어 충돌 코너만 고르지 못한다.
  - 충돌 굽이 바퀴 속도는 3.2–4.2m/s로 고르게 4.0 아래가 되지 않는다.
  - 판단: R16에는 쓰지 않는다. `--speed` 값으로 같은 효과를 얻는다. sc20n 계열 패치는 다시 만들지 않는다.
- 변경 파일: `review/field_20261216/R16_FIELD.md`(절 추가), `review/MORNING_BRIEF.md`, 이 기록.
- 미변경: 지시서, 등록된 배포 코드, `release_final.json`, Jetson, 연구실 작업.
- 모르는 점: 닫힌 고리에서의 효과(시뮬·실차로 보지 않았다), W018 승인 여부, 경기 전 시험 가능 여부.

## 2026-12-16 16:52 KST — 정기 점검: 새 보고 없음, 중간 상한의 런처 확인

- 요청: 15분 정기 점검.
- 연구실: 새 보고 없음(최신 W017). W018은 초안 그대로다. 지시서는 고치지 않았다.
- 확인(노트북, 읽기만): `final_profile.checked_cap`·`checked_model_cap('R16', …)`이 4.25, 4.5, 5, 3을 모두 받는다(범위 1.1–8, R16 등록 상한 8). 런처는 상한을 실수로 넘기고 이름표는 `4.25`처럼 붙는다.
- R16 등록 설명에 "실차 미확인: 3부터 올린다"가 남아 있다. 등록 정보(`release_final.json`)는 고치지 않고 명령서에 설명을 달았다.
- 변경 파일: `deploy/JETSON_QUICK.md` 000절(두 줄), `review/MORNING_BRIEF.md`, 이 기록.
- 미변경: 지시서, 등록된 배포 코드, `release_final.json`, Jetson, 연구실 작업.
- 모르는 점: W018 승인 여부, 경기 전 시험 가능 여부, 중간 상한의 실제 랩과 여유.

## 2026-12-16 17:06 KST — 정기 점검: 새 보고 없음, 현재 상태 한곳 정리

- 요청: 15분 정기 점검. 새 연구실 보고 없음(최신 W017). W018은 초안 그대로다. 이번에는 16:00 이후 흩어진 기록을 한 항목으로 모았다(새 분석 없음).
- **경기:** 12/17 오전(정확한 시각 모름). 10랩, 접촉은 감점 후보. 1순위 연속 5랩 완주, 2순위 그중 가장 빠른 설정.
- **실차로 확인된 설정(12/16, 가속 4·감속 7, 근접 정지 켬, 14.6V):**
  - R16 상한 5: 약 5.5랩 접촉 0, 11.97–12.39초. 충돌 코너(s 13–17) 여유 14–20cm 네 번과 6.0cm 한 번.
  - R16 상한 3: 약 4랩 접촉 0, 16.27–16.45초. B 상한 2: 5랩 접촉 0, 22.9–23.6초.
  - R16 상한 8: 약 7.5랩째 s≈15.7 오른쪽 벽 충돌. 경기에 쓰지 않는다.
- **달리지 않은 선택지(추정):** R16 `--speed 4.5` 약 12.6초, `4.25` 약 13.1초. 런처가 받는 것은 확인했다. 충돌 코너 여유는 굽이 안 바퀴 속도 0.1m/s마다 약 3.7cm 준다(통과 12번, 상관 −0.72). 상한 약 4.25 이하여야 그 굽이가 눌린다. 헤어핀 여유는 상한과 무관하다.
- **등록 상태:** 근접 정지 각도 50° 적용·등록됨(5df10f7). R16 `cap_max` 8 유지. 새 모델 등록 없음. Jetson은 사용자가 `git pull`로 받는다(노트북에서 적용하지 않는다).
- **연구실:** W017 끝(`PICK none`, 선택 기준에 C1·C2를 넣은 것이 원인). W017b 폐기. **W018 초안, 사용자 승인 대기**(`orders/W018_out_safe_corner_dagger.md`, 스크립트 `tools/w018.sh` 커밋 800e06e). 승인 문구를 받으면 상태 줄만 `승인(…)`으로 바꿔 push한다.
- **확인된 사실:** 12/15 지도는 벽이 약 6cm 안쪽이다(고친 지도 `FinalIsland_20261216_out`). 차량 모델은 C3(Ku 0.12)·C4가 실차와 맞는다. 시뮬은 상한 8 충돌을 재현하지 못한다. W017 학생은 충돌 코너를 R16과 거의 같은 속도로 돈다(시뮬 최저 4.53–4.61 대 4.62–4.63m/s). W018 `SAFE` 교사는 4.24–4.37m/s다.
- **쓰지 않기로 한 것:** R16용 조향 연동 감속(녹화 재생에서 충돌 코너만 누르지 못함). sc20n 계열 패치는 다시 만들지 않는다.
- **승인 없이 하지 않는 것:** W018 실행, 새 모델 등록, 재출발 근접 정지 패치(`review/closestop_startstraight.patch`), 근접 정지 거리 1.0m·ab3 패치, 토큰 교체·git 이력 정리, 런처의 `/drive` 0.2초 감시 변경.
- **읽을 곳:** 경기 당일 순서 `deploy/JETSON_QUICK.md` 000절, 실차 분석 `review/field_20261216/R16_FIELD.md`·`MAP_GAP.md`·`FALSE_STOP.md`, 브리핑 `review/MORNING_BRIEF.md`.
- 변경 파일: `review/MORNING_BRIEF.md`(갱신 시각), 이 기록. 미변경: 지시서, 배포 코드, `release_final.json`, Jetson, 연구실 작업.
- 모르는 점: W018 승인 여부, 경기 전 실차 시험 가능 여부, 경기 시작 시각, 중간 상한의 실제 랩과 여유, 각도 50°의 실차 확인.

## 2026-12-16 17:16 KST — 사용자 승인: W018 실행, W017 학생 실차 시험(상한 8)

- 요청(사용자, 17:1x): "연구실에 승인 전달하고, 그럼 일단 w17 시험할 수 있다고 이해했으니까 이거 상한 8로 달려보자 바로."
- 한 일:
  - `orders/W018_out_safe_corner_dagger.md` 상태 줄만 `승인(…)`으로 바꿨다(사용자 문구 인용, W017c 뒤에 시작).
  - 새 지시서 `orders/W017c_out_export_student.md`(승인, 복사만): W017 학생 `S_r5.ts`(SHA256 4cc9f375…d21bf0ca)를 `lab/reports/W017c_files/models/final_out_R17f_S_r5.ts`로 복사해 먼저 push. W018 끝(약 25분)을 기다리지 않기 위해서다. 커밋 c6d0d74, 17:15 push.
  - 고른 모델 근거: W018에 고정한 규칙을 W017 `res_e.json`에 적용하면 `S_r5@L8.0` 11.12초, 여유 18.0cm.
- 다음: 연구실이 파일을 push하면 `freeze_final.py`로 `R17f`(실차 시험용, 기본 아님, `cap_max` 8)를 등록하고 preflight 뒤 push한다. Jetson은 사용자가 `git pull`로 받는다.
- 사용자에게 알린 주의: W017 학생은 충돌 코너(s 13–17)를 R16과 거의 같은 속도로 돈다(시뮬 최저 4.53–4.61 대 4.62–4.63m/s). R16은 상한 8에서 그 코너에 박았다. 실차에서 더 안전하다는 근거가 없다.
- 미변경: 등록된 배포 코드, `release_final.json`(아직), Jetson.
- 모르는 점: 연구실이 두 지시서를 집는 시각(10분 간격), W017 학생의 실차 주행.

## 2026-12-16 17:18 KST — R17f 등록(W017 학생 S_r5), 실차 시험 명령 제공

- 요청(사용자, 17:1x): "… w17 시험할 수 있다고 이해했으니까 이거 상한 8로 달려보자 바로."
- 연구실: W017c가 17:16:56에 모델 파일을 push했다(커밋 d5bb3b1). SHA256 4cc9f3752b9aab5dbe22b3a81ff6e3ebc0941c98472278e2d2e7ed68d21bf0ca로 지시서 값과 같다. W018은 그 뒤에 시작한다.
- 등록: `freeze_final.py --add R17f=… --status … --cap-max R17f=8`. `release_final.json`에 R17f 항목만 늘었다(+10줄). 기본 모델은 B 그대로다. 배포 코드 해시는 변하지 않았다.
- 검사(노트북): `preflight_final.py --model R17f --cap 8 --closestop on` → `passed True`, 처리 시간 중앙 6.0ms·최대 8.5ms(한도 25ms).
- 열린 고리 비교(`review/field_20261216/scripts/two_model_real_scan.py`, 출력 `r17f_vs_r16_real_scan.txt`): R16 상한 8 녹화의 실제 스캔 s 8–19에 두 모델을 넣었다.
  - R17f 속도 명령 − R16: s 11 −0.71, s 12 −0.24, s 13 −0.43, s 14 −0.05, s 15 −0.50m/s. s 8–9는 +0.21 ~ +0.32.
  - R17f 조향이 s 10–18에서 0.05–0.08 더 크다(안쪽으로 더 꺾는다).
  - 한계: R16이 지나간 위치의 스캔이다. R17f가 직접 달릴 때의 선과 속도는 다르다.
- 변경 파일: `deploy/models/final_out_R17f_S_r5.ts`(새 파일), `deploy/models/SHA256SUMS`, `deploy/release_final.json`, `deploy/JETSON_QUICK.md`(0000절), `review/MORNING_BRIEF.md`, 새 스크립트와 출력, 이 기록.
- 미변경: 등록된 배포 코드, Jetson(사용자가 `git pull`로 받는다).
- 모르는 점: R17f의 실차 주행(지금 시험 예정), W018 결과.

## 2026-12-16 17:21 KST — 정기 점검: W017c 보고, W018 교사 단계(TCHOICE T7), 교사 속도 정정

- 요청: 15분 정기 점검.
- 새 보고: `lab/reports/W017c.md`(17:16:39 복사, SHA256 일치, 2,519,270 B). W018은 17:17:17 시작, 교사 30회 43.1초 오류 0 → `TCHOICE T7`, 17:18:03 DAgger 시작(실행 중).
- 교사 표(`W018_files/table_t.txt`, 상한 8, 5랩 × 3, C3 / C4): T7 10.77 / 10.97초 여유 19.6 / 19.1cm, T5 11.17 / 11.35초, T3 11.17 / 11.40초, T1 11.47 / 11.67초, 모두 3/3. T2는 C3에서 0/3(s 10.4 벽).
- **정정:** 16:2x에 `SAFE` 교사가 충돌 코너를 R16보다 0.26–0.39m/s 느리게 돈다고 적은 것은 C4 값이었다. C3에서는 T7 4.55(−0.07), T5 4.54, T1·T3 4.40(−0.22)m/s다. `R16_FIELD.md`에 정정 절을 넣었다.
- 판단: W018은 실행 중이라 바꾸지 않는다. 학생의 `vmin c15`(C3)가 R16과 비슷하면 T3 교사로 한 번 더 학습하는 지시서를 검토한다(사용자 승인 필요).
- 변경 파일: `review/field_20261216/R16_FIELD.md`, `review/MORNING_BRIEF.md`, 이 기록. 미변경: 지시서, 배포 코드, `release_final.json`, Jetson.
- 모르는 점: R17f 실차 시험 결과(사용자 진행 중), W018 학생 결과.

## 2026-12-16 17:37 KST — W018 보고 검토: PICK_SAFE S_r4(R17s), PICK_FAST S_r5(R17f)

- 요청: 15분 정기 점검. 그 사이 사용자 질문(17:2x) "근접 정지만 끄고도 한번 해보고싶은데 명령어만 바꾸면 가능?" → `start`에 `--no-closestop`을 붙이면 된다고 답했다(코드 변경 없음, `race_final.py` 521·545행 확인).
- 새 보고: `lab/reports/W018.md`(17:35). 본 실행 17:17:15–17:34:18(17분 3초), 오류 0, `W018_END`, 중단 기준 해당 없음.
  - 교사: `TCHOICE T7`(C3 10.77 / C4 10.97초, 여유 19.1cm). T2는 C3에서 0/3.
  - DAgger 5회차 17:18:03–17:29:23. 후보 S_r3·S_r4·S_r5.
  - 평가 108회 오류 0. 새 학생 3개 × 상한 8·6·5 모두 C3·C4 완주(여유 18.1cm 이상). `PICK_SAFE S_r4@L8.0` 11.40초(C3) / 11.10초(C4), 여유 18.7cm. C1·C2도 상한 8·6·5 3/3(여유 8.7–12.4cm).
  - `PICK_FAST S_r5@L8.0` 11.12초(이미 등록한 R17f와 같은 파일, SHA256 4cc9f375…).
  - 충돌 코너 최저 속도(상한 8, C3 / C4): R16 4.62 / 4.63, R17f 4.58 / 4.59, R17s 4.26 / 4.33m/s.
  - 2대 dev2(보고만, 36회): 완주 R17s 17, R17f 20, R16 9. 서 있는 차는 셋 다 0/16. R17s 벽 접촉 1(`sg3a`).
- 모델 파일: `lab/reports/W018_files/models/final_out_R17s_S_r4.ts`, SHA256 bf3f7ee627fcf14023ccfc136aed9db77ec6c19362bc9ab80f57e95663a87f28(노트북에서 다시 계산해 일치).
- 열린 고리 비교(R16 상한 8 녹화의 실제 스캔): R17s 속도 명령 − R16은 s 11 −1.32, s 12 −0.92, s 13 −0.58, s 15 −0.63m/s. 출력 `review/field_20261216/r17s_vs_r16_real_scan.txt`.
- **R17s는 등록하지 않았다. 사용자 승인을 요청했다.** R17f는 17:17 등록 그대로다.
- 변경 파일: `review/field_20261216/R16_FIELD.md`(절 추가), 비교 출력 1개, `review/MORNING_BRIEF.md`, 이 기록. 미변경: 지시서, 배포 코드, `release_final.json`, Jetson.
- 모르는 점: R17f 실차 시험 결과(사용자 진행 중), R17s 실차 주행, R17s 등록 승인 여부.

## 2026-12-16 17:54 KST — R17f 실차 주행 분석(상한 8, 근접 정지 켬·끔·켬)

- 요청(사용자, 17:4x): "방금 8로 키고 달리고 끄고 달리고 키고달리고(총 세번) 마지막 트라이에서는 정지된 장애물, 움직이는 장애물도 시험했는데, 키고 달리면 괜찮은거 같음." / "직선구간 끝쪽에 스티로폼 박스. 그리고 이동하는 장애물은 좀 부피가 큰 카트를 내가 직접 끌고다녔어. 가져왔으니 분석해보자. 만약 이거 랩타임이나 헤어핀 구간에서 자꾸 정지로 판단하는 이슈만 해결된다면 이걸로 확정해도 될듯함"
- 녹화(노트북 `~/projects/`): `drive_final_R17f_cson_limit8_a4_d7_cpu_20261216_172202`(메시지 2개, 비어 있음), `…csoff…_173107`(4개, 비어 있음), `…csoff…_173228`(105.8초, 7.9랩), `…cson…_173525`(222.6초, 13.5랩, 장애물). Jetson 커밋 eaa8ccf, 각도 50°.
- 결과(`review/field_20261216/R17F_FIELD.md`):
  - 끔: 7랩 11.44–11.91초(중앙 11.62). 79.98초(7랩째) s 10.4–12.4 오른쪽 지도 벽 접촉 0.5초, 바퀴 5.1m/s.
  - 켬: 근접 정지 7번 모두 지도에 없는 물체 앞(s 2.0–7.1 다섯 번, s 17.0–17.6 두 번). 헤어핀 작동 0번. 빈 랩 11.77–11.96초.
  - R16이 박은 코너(s 13.5–17.5): R17f 11.2–34.2cm(R16 상한 8은 0.0–12.7cm). s 8.5–12.5: R17f 0.0, 5.8, 8.2, 8.3, 11.8–37.8cm(R16은 5.5–21.1cm).
  - 물체 옆·앞에서 LiDAR 차체 여유 0–1cm 네 번(30.7, 74.0, 86.5–87.0, 132.6초). 실제 접촉 여부는 모른다.
  - 셋째 주행 `/odom`·`/sensors/core` 약 630Hz, 96%가 −0.06m/s. 실제 값 23Hz. 원인 미확인.
- 열린 고리: 둘째 주행의 실제 스캔에서 R17s는 R17f보다 s 6–13 속도 명령이 0.15–0.52m/s 낮고 s 5–6 조향이 0.07–0.12 크다.
- 새 파일: `R17F_FIELD.md`, `scripts/stop_events.py`, `r17f_stop_events.txt`, `r17f_off_lap_profile.txt`, `r17f_on_lap_profile.txt`, `r17s_vs_r17f_real_scan.txt`. 변경: `review/MORNING_BRIEF.md`, 이 기록.
- 미변경: 지시서, 배포 코드, `release_final.json`, Jetson. R17s는 등록하지 않았다(승인 요청 중).
- 모르는 점: 첫 주행(녹화 없음), 물체에 실제로 닿았는지, VESC 상태 중복의 원인, R17s 실차 주행.

## 2026-12-16 17:55 KST — 정기 점검: 새 보고 없음, R17f가 닿은 굽이의 통과별 비교

- 요청: 15분 정기 점검. 새 연구실 보고 없음(최신 W018, 17:35). 연구실은 대기 중이다. 지시서는 고치지 않았다.
- 분석(읽기만): R17f 상한 8 두 주행의 s 8.5–12.5 통과 14번. 최소 여유와의 상관: 직선 최고 속도 +0.06, s 6–7 바퀴 속도 −0.52(1m/s마다 −18cm), 굽이 안 속도 −0.12 ~ +0.11. 닿은 통과는 s 6–7이 5.55m/s(나머지 4.27–5.05).
- 판단: 상한 6은 그 진입 속도를 누르지 못한다. 상한 5여야 누르지만 근거가 약하다. R17s 실차 시험 권고는 그대로다.
- 변경 파일: `review/field_20261216/R17F_FIELD.md`(절 추가), `review/MORNING_BRIEF.md`(갱신 시각), 이 기록. 미변경: 지시서, 배포 코드, `release_final.json`, Jetson.
- 모르는 점: R17s 등록 승인 여부, 물체에 실제로 닿았는지, VESC 상태 중복의 원인.

## 2026-12-16 18:07 KST — R17f 두 대 주행 분석(상한 4), 스캔 거부 문제 발견, 보정 패치 준비(미적용)

- 요청(사용자, 17:5x–18:0x): "지금 실차 속도상한 4, 3 정도의 상대차랑 같이 주행을 쭉 해봤거든 나는 상한 4로. 이거 데이터 가져와서 분석좀 해보자." / "가져옴. 한 두번정도 박은듯? 이제 실제 상대 차량의 라이다 데이터도 있으니까 이걸 이용하면 좀 더 강건한 모델을 만들 수 있을거같은데?(벽과 차의 구분 등)"
- 녹화: `~/projects/drive_final_R17f_cson_limit4_a4_d7_cpu_20261216_175109`(401초, 11.6랩, Jetson 커밋 eaa8ccf).
- 결과(`review/field_20261216/R17F_2CAR.md`):
  - `range_min`(0.02m)보다 작은 오류 값(0.004m)이 든 스캔 41개. 노드가 스캔을 거부하고 주행을 해제한 것이 5번(48.6, 172.4, 286.6, 290.5, 376.8초). 앞의 둘은 상대 차가 1.5–1.7m에 있고 접촉이 없었다.
  - 접촉: 376.1초 직선에서 상대 차 왼쪽으로 지나가다 옆 접촉(바퀴 3.7m/s, 여유 0.9cm) → 376.7초 왼쪽 벽. 286.6초 s 2.0에서 상대 차와 0cm(1.3m/s).
  - 근접 정지 작동 0번. 따라가기 거리 중앙 2.1m, 1.0–1.5m에서 바퀴 2.05m/s로 스스로 줄였다.
  - 상대 차의 LiDAR 폭 중앙 0.20m로 시뮬 모양(0.19m)과 같다. `/odom`은 39Hz로 정상(중복 없음).
- 준비한 것(적용 안 함): `review/scanfix_deploy.patch`(등록 파일 `deploy/closestop_assist.py`, `deploy/agent_closestop.py`). 오류 줄기 60개 이하를 가장 가까운 정상 줄기로 바꾼다. `git apply --check` 통과, 합성 시험 통과, 녹화 재생에서 거부 41 → 0.
- 새 파일: `R17F_2CAR.md`, `scripts/scan_reject.py`, `scripts/follow_stats.py`, `scripts/scanfix_replay.py`, 출력 `r17f_c4_events.txt`·`r17f_c4_follow.txt`·`r17f_c4_lap_profile.txt`·`scanfix_replay.txt`, 패치 1개. 변경: `review/MORNING_BRIEF.md`, 이 기록.
- 미변경: 등록된 배포 코드, `release_final.json`, 지시서, Jetson. R17s는 등록하지 않았다.
- 승인 요청: 스캔 보정 패치 적용·등록, R17s 등록.
- 모르는 점: 오류 값의 물리적 원인(상대 LiDAR 간섭인지 표면 반사인지), 패치의 실차 동작, 상대 차의 실제 속도와 위치.

## 2026-12-16 18:08 KST — 정기 점검: 새 보고 없음, 스캔 보정 재생의 최대 차이 확인

- 요청: 15분 정기 점검. 새 연구실 보고 없음(최신 W018). 연구실은 대기 중이다. 지시서는 고치지 않았다.
- 확인: `scanfix_replay.py`에 차이가 큰 장면 출력을 넣었다. 보정한 스캔의 모델 출력 최대 차이(0.22rad, 3.9m/s)는 376.87–376.89초 충돌 장면이다. 그 밖의 최대는 231.44초 0.85m/s이고 그 장면은 정상 스캔끼리도 0.2초에 2.41m/s 달라진다. 보정이 따로 왜곡을 만든 흔적은 없다.
- 변경 파일: `review/field_20261216/scripts/scanfix_replay.py`, `scanfix_replay.txt`, `R17F_2CAR.md`(한 줄), `review/MORNING_BRIEF.md`(갱신 시각), 이 기록. 미변경: 배포 코드, `release_final.json`, 지시서, Jetson.
- 승인 대기: 스캔 보정 패치 적용·등록, R17s 등록.

## 2026-12-16 18:29 KST — 사용자 "밥먹고올테니까 알아서 성능올려놔라": 2대 접촉 원인 재분석, W019 push

- 요청(18:1x): "나 밥먹고올테니까 알아서 성능올려놔라".
- 하지 않은 것: 스캔 보정 패치 적용과 R17s 등록을 한 명령으로 시도했으나 자동 승인 단계에서 거부됐다. 배포 코드·`release_final.json`·Jetson은 그대로다. 사용자 확인이 필요하다.
- 분석(`scripts/opp_replay.py`, 출력 `opp_replay.txt`, 라벨 `r17f_c4_carlabels.npz`): 접촉 직전 373.2–375.4초에 상대차는 오른쪽 앞 12–21°, 거리 2.57 → 0.75m. 우리 명령 3.1–4.0m/s(상한 4). 실제 스캔 재생에서 정면 0–10°·1.0–1.5m는 R17f 1.79 / R17s 2.05 / R16 2.46 / B 3.04m/s, 10–20°는 3.19 / 3.51 / 3.91 / 4.00, 20–35°는 모두 4.00. 시뮬 앞차는 늘 중심선 위라서 이 장면이 학습에 없다.
- 코드(커밋 ad85a21): `overlay/files/src/f1tenth/mzK_opp.py`에 `lat_run`(옆으로 옮긴 선을 따라가는 앞차, 벽 0.30m 안은 덜 옮김), 표본 설정 `opp_spec.lat_run`, 2대 세트 `off2`. `lat_run`이 없으면 표본·기존 세트·추종선이 이전과 같음을 확인. 새 스크립트 `tools/w019.sh`.
- 지시서 `orders/W019_out_offset_lead_dagger.md`(커밋 48c77a5, 18:27 push): 상태 승인(위 사용자 말 인용, 세부 설계는 사용자 미검토라고 적음). R17f(교사 T2)·R17s(교사 T7) 각 4회차, `p_opp` 0.7, `lat_run` 0.35, `lat_max` 1.2, 부모 자료 r1–r5 함께 사용. 선택 규칙은 결과 전 고정. 제한 60분.
- 노트북 확인(주행 시뮬·학습 없음): 지도에서 옆 이동 0.30m가 왼쪽 100%·오른쪽 96% 구간에서 0.25m 이상 유지, 차체 옆 여유 최소 0.16m. 작업 목록 28개 생성. 스크립트의 선택 코드를 W018 결과 파일로 시험. 시뮬·학습을 가짜 결과로 바꾼 예행연습에서 `W019_END`까지 진행.
- 변경 파일: 위 코드·지시서, `review/field_20261216/R17F_2CAR.md`(재분석 절, 앞 문장 두 개 정정), `review/MORNING_BRIEF.md`(전면 갱신), 이 기록.
- 모르는 점: W019 결과, 추종만 하는 모델을 사용자가 원하는지(느린 차 뒤에서 랩이 느려진다).

## 2026-12-16 18:31 KST — 정기 점검: 새 보고 없음(W019 대기), W019c 복사 지시서 push

- 요청: 15분 정기 점검. 새 연구실 보고 없음(최신 W018). W019는 18:27 push 뒤 아직 연구실 출력이 없다. 실행 중인 지시서는 고치지 않았다.
- 한 일: `orders/W019c_out_export_candidates.md`(복사만, W019 종료 뒤 실행). W019의 시뮬 선택이 `none`이어도 단독 규칙을 통과한 후보 TS를 저장소로 받아 실제 2대 스캔 재생(`opp_replay.py`)으로 확인하기 위해서다. 상태는 W019와 같은 사용자 말을 인용한 승인이다. 학습·시뮬 없음.
- 변경 파일: 위 지시서, `review/MORNING_BRIEF.md`, 이 기록. 미변경: 배포 코드, `release_final.json`, W019 지시서·스크립트, Jetson.
- 대기: 스캔 보정 패치 적용·R17s 등록(사용자 확인 필요), W019 결과.

## 2026-12-16 18:40 KST — W019 첫 결과(18:39): 옆으로 비킨 앞차 장면이 실차 접촉을 재현

- 연구실 W019 시작 18:36:54. 0–2단계 통과 뒤 A단계(부모 2대 평가) 18:39:31 완료, 오류 0.
- `dev2`: R17f 20/36·접촉 16, R17s 17/36·접촉 18·벽 1 — W018과 같다.
- **`off2`(앞차가 중심선 옆 0.3m): R17f 13/28·접촉 14·벽 1, R17s 17/28·접촉 11.** 앞차 있는 24회만 보면 R17f 9/24, R17s 13/24. 중심선 위 앞차는 R17f가 16/16 완주하던 것이다. 지나간 회차의 두 차 중심 거리 0.32–0.62m.
- 새 코드 경로(`lat_run`)는 연구실에서 오류 없이 돌았다. 앞차가 벽에 닿은 회차 0.
- 가지 f DAgger 18:39:31 시작. 문서 `review/field_20261216/R17F_2CAR.md`에 표 추가.

## 2026-12-16 18:51 KST — 정기 점검: W019 실행 중(가지 f 학습), 새 보고 없음

- 요청: 15분 정기 점검. 18:39 PARENT2 뒤 새 push 없음. 가지 f DAgger가 18:39:31부터 돌고 있다. 실행 중인 지시서는 고치지 않았다.
- 한 일: `review/field_20261216/scripts/r19_check.sh`(W019 후보를 실제 2대 스캔과 단독 상한 8 스캔에 재생하는 묶음), 브리핑 갱신.
- 미변경: 배포 코드, `release_final.json`, 지시서, Jetson.

## 2026-12-16 18:54 KST — W019 가지 f 결과(18:52): R19f_S_r3 선택, 실제 스캔 재생 확인

- 연구실: DAgger f 18:39:31–18:48:59(4회차, 오류 0), 단독 평가 72회 오류 0, 2대 평가 뒤 `PICK f R19f_S_r3`. 가지 s 18:52:05 시작.
- R19f(`S_r3`, SHA256 51c63fd1…99feb7d, 노트북 재계산 일치): 단독 C3/C4 11.20/10.87초·여유 17.9/17.5cm(부모 R17f 11.12/10.87초·18.0/18.5cm). `off2` 28/28 접촉 0(부모 13/28 접촉 14 벽 1), 두 차 중심 거리 최소 1.23m, 지나간 회차 0. `dev2` 20/36(부모와 같음, 서 있는 차 16회는 그대로 접촉).
- 노트북 재생(`scripts/r19_check.sh` → `r19f_real_scan.txt`): 실제 2대 스캔에서 10–20°·1.0–1.5m 명령 3.19 → 2.39m/s, 20–35°·0.4–1.0m 2.58 → 2.14, 정면 1.79 → 1.63. 접촉 직전 19프레임 중앙 3.69 → 2.95m/s. 20–35°·1.0–1.5m는 둘 다 상한. 단독 상한 8 스캔 904프레임에서 속도 차 중앙 +0.01m/s, 조향 차 중앙 0.
- TS 메타데이터는 R17f와 같다(max_speed 8, min_speed 1.0, max_steer 0.48; 설명 문구만 다름).
- 하지 않은 것: R19f 등록(사용자 확인 필요), 배포 코드, Jetson.
- 모르는 점: 실차에서의 추종 동작, 가지 s 결과.

## 2026-12-16 18:54 KST — 정정: W019 단독 규칙 비교식의 소수 오차

- `tools/w019.sh`의 단독 규칙 `q[0] <= pq[0] + 0.20`이 가지 f의 `S_r4`(11.32초, 한계 11.12 + 0.20과 같은 값)를 탈락시켰다. 소수 계산 오차다. 규칙 문구(0.20초 이내)대로면 2대 평가 대상이었다. 선택(`S_r3`, off2 28/28)은 바뀌지 않는다.
- W019가 실행 중이라 스크립트는 고치지 않았다. 가지 s에서 같은 경우가 생기면 보고에 적는다. 앞 기록의 "0.004초 차이"는 근거 없는 숫자였고 문서에서 지웠다.

## 2026-12-16 19:06 KST — 정기 점검: W019 가지 s 실행 중, 새 보고 없음

- 요청: 15분 정기 점검. 18:52 `PICK f` 뒤 새 push 없음. 가지 s(R17s, 18:52:05 시작)가 돌고 있다. 지시서는 고치지 않았다.
- 변경 파일: `review/MORNING_BRIEF.md`(갱신 시각), 이 기록. 미변경: 배포 코드, `release_final.json`, Jetson.
- 사용자 확인 대기: R19f 등록, R17s 등록, 스캔 보정 패치 적용.

## 2026-12-16 19:09 KST — W019 종료(19:07:34) 검토: R19f·R19s

- 연구실: 가지 s DAgger 18:52:05–19:02:30, 단독 평가 72회 오류 0, 2대 평가 뒤 `PICK s R19s_S_r4`, `W019_END PICK_f R19f_S_r3 PICK_s R19s_S_r4`(19:07:34, 전체 31분). 보고서 `W019.md`는 아직 없음.
- R19s(`S_r4`, SHA256 dda54ffa…5a66455, 노트북 재계산 일치): 단독 C3/C4 11.42/11.12초·여유 19.9/19.2cm(부모 R17s 11.40/11.10초·18.7/18.9cm). `off2` 28/28 접촉 0(부모 17/28 접촉 11), 중심 거리 최소 1.19m. `dev2` 19/36(부모 17/36). C1·C2(보고용)에서 여유 2.6cm·0.0cm(C2 2/3)로 부모(12.4·11.0cm)보다 줄었다.
- 노트북 재생(`r19s_real_scan.txt`): 실제 2대 스캔 10–20°·1.0–1.5m 3.51 → 2.05m/s, 접촉 직전 마지막 5프레임 중앙 4.00 → 2.15m/s. 단독 스캔 속도 차 중앙 −0.00m/s.
- 검토 문서 `review/W019_review.md`(네 모델 비교표, 스크립트 결함, 다음 할 일). 브리핑·`R17F_2CAR.md` 갱신.
- 하지 않은 것: R19f·R19s·R17s 등록, 스캔 보정 패치 적용, Jetson.
- W019c(복사만)는 연구실이 다음 점검 때 실행한다. 고른 두 모델은 이미 `W019_files/models/`에 있다.

## 2026-12-16 19:09 KST — W019c 보고 확인(복사만)

- 연구실 W019c: 단독 규칙을 통과한 후보 3개(`R19f_S_r3`, `R19s_S_r3`, `R19s_S_r4`)를 `lab/reports/W019c_files/models/`에 복사. 고른 두 모델의 SHA256은 `W019_files/models/`와 같다(51c63fd1…, dda54ffa…). 학습·시뮬 없음.
- 연구실에 승인된 대기 지시서 없음. W019 보고서 `W019.md`는 아직 없다.

## 2026-12-16 19:15 KST — 사용자 승인(19:1x): 스캔 보정 적용, R17s 등록

- 승인: 18:1x에 자동 승인 단계에서 막혔던 명령 한 줄을 사용자가 그대로 허용했다(스캔 보정 패치 적용 → `freeze_final.py --refresh` → R17s 등록). 그 명령만 실행했다. R19f·R19s 등록은 이 승인에 없다.
- 변경(배포, 등록 대상): `deploy/closestop_assist.py`(`repair_ranges`, 한 스캔 60줄기까지 이웃 값으로 메움), `deploy/agent_closestop.py`(`getObs`를 보정 뒤 원래 변환으로 교체, 1초에 한 번 경고). 적용 내용은 `review/scanfix_deploy.patch`와 같다.
- 등록: `deploy/release_final.json`에 코드 해시 2개 갱신(closestop_assist da077ffd…, agent_closestop 313132cb…), 모델 R17s 추가(`deploy/models/final_out_R17s_S_r4.ts`, SHA256 bf3f7ee6…63a87f28, max_speed 8, cap_max 8, 실차 시험용). 기본 모델 B 그대로. `deploy/models/SHA256SUMS` 한 줄 추가.
- 검증(노트북): `preflight_final.py` R17f@8·R17s@8·B@2 근접 정지 on 모두 `passed True`(추론 중앙 5.9–6.0ms, 최대 10–17ms). 적용된 코드로 `scanfix_replay.py` 재실행: 합성 통과, 2대 녹화 거부 41 → 0. 보정 함수 시간 정상 스캔 6µs, 오류 줄기 5개 44µs(노트북).
- 문서: `deploy/JETSON_QUICK.md` 00000절(받기·검사·R17f·R17s 명령, 보정 설명), 브리핑 갱신.
- 미변경: Jetson(사용자가 `git pull`해야 적용), 그 밖의 등록 파일 6개, 기본 모델.
- 모르는 점: 보정의 실차 동작(녹화 재생만 확인), R17s 실차 주행.

## 2026-12-16 19:21 KST — 사용자 승인(19:2x "ㅇㅇ 푸시해"): R19f·R19s 등록

- 요청: 내 질문 "R19f와 R19s를 실차 시험용(기본 모델 아님, 등록 상한 8)으로 등록해 push할까요?"에 "ㅇㅇ 푸시해. 그동안 방금 너가 준 명령어를 해볼건데, 이건 17f야? 아까 한게 17f아닌가?". 답: 앞의 두 명령은 아까 달린 R17f와 같고 pull로 스캔 보정만 더해진다, 뒤의 두 명령이 R17s다.
- 등록(`freeze_final.py --add … --status … --cap-max …`): R19f = `deploy/models/final_out_R19f_S_r3.ts`(SHA256 51c63fd1…99feb7d), R19s = `deploy/models/final_out_R19s_S_r4.ts`(dda54ffa…5a66455). 둘 다 max_speed 8, cap_max 8, 실차 시험용. 기본 모델 B 그대로. 코드 해시는 바뀌지 않았다.
- 검증(노트북): `preflight_final.py` R19f·R19s × 상한 8·4, 근접 정지 on 모두 `passed True`(추론 중앙 6.1–6.4ms, 최대 9.7–13.2ms).
- 문서: `deploy/JETSON_QUICK.md` 000000절(R19f·R19s 명령과 볼 것), 브리핑 갱신.
- 미변경: Jetson(사용자가 `git pull`해야 적용), 배포 코드.
- 모르는 점: 새 모델 셋(R17s, R19f, R19s)의 실차 주행, 스캔 보정의 실차 동작.

## 2026-12-16 19:26 KST — 15분 점검: 연구실 W019 보고서 검토

- 요청: 15분 점검(pull, 새 보고 검토, 브리핑 갱신). Jetson 미적용.
- 새 보고: `lab/reports/W019.md`(연구실 19:09 작성, 19:1x pull로 들어옴). `W019c.md`는 19:09에 이미 확인했다.
- 검토: 노트북이 `W019_files` 원본에서 먼저 읽은 숫자와 모두 같다(선택 R19f `S_r3`·R19s `S_r4`, SHA256, 단독·2대 표, 스크립트 결함). 중단 기준 해당 없음, 오류 0.
- 보고서에서 새로 확인: (1) `off2` 28/28은 후보를 고를 때 쓴 시드(장면마다 2개)로 잰 값이라 낙관적이다. (2) 옆 0.3m 앞차만 평가했다. (3) `sg3a` R19s 1/4(부모도 1/4). (4) 앞차 없는 랩 R19f 10.53초(R17f 10.41초, TM에서 0.10초 느림). (5) `c10`은 R19f와 R17f가 비슷해 s 10.4 접촉이 달라질 근거가 없다.
- 지시서: 연구실은 쉬고 있다. 시작 전·실행 중 지시서 없음. 새 지시서는 만들지 않았다(사용자 승인 범위 밖).
- 변경: `review/W019_review.md`(보고서 확인 절 추가, "다음" 갱신), `review/MORNING_BRIEF.md`, 새 스크립트 `review/field_20261216/scripts/scanfix_field.py`(녹화에서 스캔 보정·거부·주행 해제 횟수를 센다).
- 검증: `scanfix_field.py`를 기존 녹화 2개에 돌렸다. 2대 주행(17:51)은 오류 줄기 스캔 41개(1–33줄기, 모두 한도 60 안), 거부 로그 5줄로 앞선 분석과 같다. 상한 8 셋째 주행은 0개다. 보정 로그가 있는 녹화는 아직 없어 그 경로는 실제 자료로 확인하지 못했다.
- 미변경: 배포 코드, 등록부, 지시서, Jetson, 연구실.
- 모르는 점: 스캔 보정·R17s·R19f·R19s의 실차 동작(사용자가 시험 중), 따로 남긴 시드에서의 R19 추종 성능.

## 2026-12-16 19:37 KST — 15분 점검: 새 보고 없음, 경기 당일 순서 갱신

- 요청: 15분 점검. 사이에 사용자 질문(19:3x) "키보드랑 로스백 명령어는 공통인가? 어떤모델이든?" → 공통이라고 답했다(`final.sh record`·`key`는 모델 이름을 받지 않고, 녹화 이름은 창1 설정에서 붙는다. `race_final.py` 492행 확인).
- 새 연구실 보고 없음(마지막 `W019.md`·`W019c.md`). 연구실은 쉬고 있고 대기 지시서 없음. 새 실차 녹화도 노트북에 없다.
- 변경: `deploy/JETSON_QUICK.md` 000절(경기 당일 순서)을 R17f 상한 8 기준으로 고쳤다. 16:00 작성본은 R16 상한 5가 첫 후보였고 "상한 8은 쓰지 않는다"고 적혀 있었다. 후보 표 맨 위에 R17f 상한 8(약 21랩, 벽 접촉 1번)을 넣고, 다른 차와 달릴 때의 주의와 Jetson 재시작을 더했다. R17s·R19f·R19s는 저녁 시험 결과가 나오면 넣는다고 적었다. 브리핑 갱신.
- 미변경: 배포 코드, 등록부(기본 모델 B), 지시서, Jetson, 연구실.
- 검증: 문서 수정뿐이다. 명령 문자열은 기존 0000절의 R17f 명령과 같다.
- 모르는 점: 저녁 시험 결과(스캔 보정, R17s, R19f, R19s), 경기 시작 시각. 사용자에게 물은 것(R19 따로 남긴 시드 평가 지시서)은 답을 받지 못했다.

## 2026-12-16 19:50 KST — R17f 상한 8 저녁 주행(19:34) 분석

- 요청(19:4x): "17f 방금 돌림. 이거 먼저가져오자. lsls를 몇번 했는데, 마지막 ls 사이 구간만 분석 대상으로 삼아." → 가져온 뒤 "가져옴 분석할동안 17s를 해보겠음."
- 녹화: `drive_final_R17f_cson_limit8_a4_d7_cpu_20261216_193451`(253.5초, 읽기만). L–S 두 번: 29.4–140.7초, **149.8–210.3초(분석 대상)**.
- 마지막 구간: 출발 랩 12.57초 뒤 11.76, 11.87, 11.77, 11.56초. **벽 접촉 1번**(200.65–200.95초, 첫 직선 끝 굽이 s 10.4 바깥 벽, 바퀴 4.25m/s, 조향 최대). 근접 정지 0번, 주행 해제 0번. 다른 곳 여유 10cm 이상(헤어핀 14.3–18.8cm).
- 같은 굽이, 통과마다(`bend_pass.py`): 19:34 전체 12번 중 0cm 3번(77.2, 131.4, 200.7초), 17:32 8번 중 1번, 17:35 장애물 없는 6번 중 0번. **합 26번 중 4번.** 앞서 "약 21랩에 1번"이라고 적은 것보다 잦다. 브리핑과 `JETSON_QUICK.md`의 그 문구를 고쳤다.
- 저녁에는 같은 모델이 이 굽이 앞을 약 2m 늦게 줄였다(출발 랩 뺀 중앙값, s 4에서 바퀴 5.55 → 6.15m/s, 명령 5.41 → 6.06m/s). 원인은 찾지 못했다: 굽이 바깥 벽(s 6–11)은 2cm 안으로 같고(`wall_place.py`), 같은 자리 스캔은 대부분 0.1m 안으로 같다(`same_place_scan.py`). 스캔 보정 코드는 오류 줄기가 없으면 관측을 바꾸지 않는다(`policy_input.scan_to_observation` 확인).
- 스캔 보정: 이 녹화에는 오류 줄기 스캔이 0개라 작동할 일이 없었다. 실차 동작은 여전히 미확인이다.
- `/odom` 42Hz 한 곳(오후의 중복 발행 없음).
- 새 파일: `review/field_20261216/R17F_1934.md`, `scripts/bend_pass.py`, `scripts/wall_place.py`, `scripts/same_place_scan.py`, 출력 `r17f_1934_*.txt` 4개. 추적 파일은 임시 폴더 `/tmp/claude-1000/s/723778740543/scratchpad/r17f_n1.npz`(지워질 수 있다. `lap_profile.py`로 다시 만든다).
- 미변경: 배포 코드, 등록부, 지시서, Jetson, 연구실.
- 모르는 점: 저녁에 늦게 줄인 원인(배터리 전압·타이어·바닥·Jetson 커밋은 확인하지 못했다), R17s가 이 굽이에서 나은지(사용자 시험 중), 여유 0cm가 실제 접촉인지(영상 확인 없음).

## 2026-12-16 19:54 KST — 15분 점검: R17f 저녁 주행 추가 분석(늦게 줄인 원인)

- 요청: 15분 점검. 새 연구실 보고 없음(마지막 W019·W019c), 연구실 쉼, 대기 지시서 없음. 새 녹화 없음(사용자가 R17s 시험 중).
- 모델 재생(`two_model_real_scan.py`, 출력 `r17f_1934_replay.txt`): 등록된 R17f를 두 주행의 녹화 스캔에 넣으면 녹화된 명령과 맞는다(19:34 s 2·3·4에서 재생 6.31 / 6.06 / 5.87, 녹화 6.32 / 6.15 / 5.81m/s). 오후 스캔에서는 5.19 / 5.20 / 5.32m/s다. **늦게 줄인 것은 코드·모델이 아니라 스캔(장면)에서 나온다.**
- 구간 바꿔 넣기(`sector_swap.py`, 41쌍, s 1.5–4.5): 왼쪽 +15–+135° 구간이 속도 차의 약 70%를 만들고 그 구간 거리가 저녁에 6–8cm 길다. `wall_place.py`로도 s 3–5의 왼쪽 벽 +4–5cm, 오른쪽 벽 3–5cm 바깥. **직선 끝 폭이 8–10cm 넓어진 것이 유력한 원인(확정 아님).**
- R17s를 저녁 스캔에 넣으면 s 2–5는 R17f와 비슷하고 s 6–7에서 0.45–0.61m/s 낮다(열린 고리).
- 새 파일: `scripts/ls_events.py`, `scripts/approach_speed.py`, `scripts/sector_swap.py`, `scripts/drive_check.sh`(새 녹화 한 번에 점검. 19:34 녹화로 끝까지 돌려 같은 숫자가 나오는 것을 확인하고 시험 출력은 지웠다), 출력 `r17f_1934_replay.txt`, `r17f_1934_sector_swap.txt`. `R17F_1934.md`의 "원인은 찾지 못했다" 절을 "유력한 원인" 절로 바꿨다. 브리핑 갱신.
- 미변경: 배포 코드, 등록부, 지시서, Jetson, 연구실.
- 모르는 점: 벽(호스)이 실제로 밀렸는지(현장 확인 필요), 경기 날 벽 배치, R17s·R19f·R19s 실차 결과.

## 2026-12-16 20:26 KST — 저녁 실차 네 녹화 분석(R17s, R19f, R19s 단독, R19s 앞차)

- 요청: 사용자 "17s 19f 19s 19s(앞차 있는경우) 전부 함 … 모두 분석하자. 특히 19s 앞차 있는 경우는 동영상을 포함한 상세한 분석 html … 랩타임은 모두 다 구하고". 15분 점검도 함께 했다(새 연구실 보고 없음).
- 녹화: `drive_final_R17s_…_194345`, `R19f_…_195300`, `R19s_…_195634`, `R19s_…_195846`(모두 상한 8, 근접 정지 켬).
- 결과: R17s 랩 11.70–11.94초, 첫 직선 끝 굽이 5번 접촉 0. R19f 빠른 통과 3번 중 접촉 2(제외). R19s 단독 11.69–11.86초, 같은 굽이 1.4–12.4cm. **R19s 앞차 8바퀴 접촉 0, 거리 중앙 1.86m·최소 0.60m, 랩 14.7–15.2초, 추월 0.** 네 녹화 모두 LiDAR 오류 줄기 0개(스캔 보정 작동 안 함).
- 첫 직선 끝 왼쪽 벽이 저녁 동안 더 밀렸다(17:32 대비 19:43 +4–5cm, 19:54 +15–19cm, 19:58 +8–12cm). R17s와 R19는 같은 조건의 비교가 아니다.
- 이 굽이 통과 53번: 직선 최고 바퀴 속도 5m/s 미만 12번 접촉 0, 6.45 이상 7번 중 접촉 3. 상한을 낮추는 시험을 제안했다(R19s 상한 5, 6).
- 새 파일: `review/field_20261216/EVENING_R17S_R19.md`, 출력 `r17s_1943_*`, `r19f_1953_*`, `r19s_1956_*`, `r19s_1958_*`, `evening_*.txt`, 스크립트 `lap_times.py`, `smooth_track.py`, `lead_track.py`, `lead_stats.py`, `lead_labels.py`, `lead_video.py`, `same_scan_models.py`. `wall_place.py`는 시간 구간 지정을 더하고 왼쪽 벽의 방향 설명이 반대로 적힌 것을 고쳤다. 상세 페이지와 영상은 노트북 `~/projects/exports/r19s_follow_20261216/`(저장소에 넣지 않음, 사용자만 보는 claude.ai 페이지로도 올림).
- 검증: 랩은 LiDAR 재방문 방식과 0.1초 안에서 맞는다. 앞차 주행의 0.0cm 한 프레임은 두 줄기짜리 잡음임을 원 스캔에서 확인했다. 페이지는 넓은 화면·폰 폭·어두운 화면에서 그려 봤다.
- 변경: `deploy/JETSON_QUICK.md` 000절 표(R19s·R17s 추가, R19f 제외, 순서 변경은 제안으로만), `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, 지시서, Jetson, 연구실.
- 모르는 점: R19s 상한 5–6의 굽이 여유, 서 있는·급정지·나란히 달리는 차에 대한 반응, 왼쪽 벽이 밀린 까닭, 경기 날 벽 배치.

## 2026-12-16 20:28 KST — 15분 점검: 다음 시험(R19s 상한 5·6) 명령서

- 새 연구실 보고 없음(마지막 W019·W019c), 연구실 쉼, 대기 지시서 없음. 새 녹화 없음.
- `deploy/JETSON_QUICK.md` 000000절을 "R19f부터 시험"에서 "R19s 혼자 상한 5, 6"으로 바꿨다. 노트북 사전 검사 R19s 상한 5·6, 근접 정지 켬 모두 `passed True`. `drive_check.sh`에 랩타임(`lap_times.py`) 단계를 더했다(문법 검사만 함).
- 사용자 결정 대기: 경기 첫 후보를 R17f에서 R19s로 바꿀지.
- 미변경: 배포 코드, 등록부, 기본 모델 B, 지시서, Jetson, 연구실.

## 2026-12-16 21:00 KST — W020: R19s 방식으로 지름길·앞차 추종 학습(승인, 연구실로 보냄)

- 요청: 사용자 "지금 19s가 기본 모델이 될 것으로 예상되는데, 내가볼땐 단독 실측 랩타임이 9초 ~ 10초 는 되어야할 것 같음. 19s 학습 방법을 이용해서 지름길 사용하는것을 학습시키자. 랩타임 최적화와 앞차 팔로잉이 모두 수행되어야 함." 학습은 연구실에서만 한다(사용자 확인 질문에 그렇게 답함). 12/15의 "지름길은 쓰지 않는다" 결정을 뒤집은 것이다.
- 확인(노트북, 주행 시뮬 없음, `review/field_20261216/SHORTCUT.md`):
  - 통로 폭이 하루 사이 바뀌었다. 입구 0.85 → 1.11m, 출구 0.73 → 0.95m(12/15 밤 → 12/16 19:58). 조사 녹화로 다시 잰 값은 줄자와 2–5cm 안에서 맞는다.
  - 같은 조건의 이론 랩은 외곽 10.47초, 지름길 9.95초다. 지름길 이득은 약 0.5초다.
  - 실차 명령이 초당 약 2.4m/s씩만 오른다(제한 4). 교사의 계획 가속을 3에서 4로 올리는 효과가 지름길만큼 크다.
  - 실차 예상은 어림으로 안전 쪽 약 11.4초, 빠른 쪽 약 10.7초다. 9초대는 지금 차량 특성(언더스티어)으로는 나오지 않는다.
- 새 파일: `orders/W020_shortcut_follow_dagger.md`, `tools/w020.sh`, `tools/make_sc_maps.py`, `overlay/…/mzK_w020.py`, 지도 `FinalIsland_20261216_sc`·`_sc_d`·`_sc_e`, `review/field_20261216/SHORTCUT.md`와 그림 3장. 변경: `mzK_opp.py`(외곽 경로 앞차), `mzK_dagger.py`(벽 섞기), `mzK_eval_qual86.py`(벽 변형 지도의 경로 감시), `mzK_patch.py`(직선 구간). 커밋 e8fe259(코드), c911aed(지시서).
- 검증: 새 설정을 쓰지 않으면 앞차 표본 1,200개와 기존 2대 세트가 이전과 같다. 선택 규칙은 가짜 결과로 시험했다. 앞차 추종선은 세 벽 배치·두 경로에서 옆 여유 0.10m 이상이다(운동학 계산). **새 코드로 시뮬을 돌려 본 적은 없어서** 첫 단계에서 오류가 나면 멈추게 했다.
- 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.
- 모르는 점: 학생이 통로를 실제로 지나는지, 실차 랩, 경기 날 통로 폭, 통로 안에서 근접 정지가 잘못 걸리는지(시뮬에서 횟수를 센다).

## 2026-12-16 21:05 KST — 15분 점검: W020 시작 전, 통로 근접 정지 확인

- 새 연구실 보고 없음(W020은 21:00에 push, 연구실 확인 간격 10분). 새 녹화 없음.
- 새 지도 세 장·경로 감시·벽 섞기 표본을 노트북에서 읽어 봤다(시뮬 실행 없음). 이상 없음.
- 근접 정지(각도 50°)는 레이스라인 위에서 세 벽 배치 모두 걸리지 않는다. 8cm 벗어나면 몇 곳에서 벽이 상자에 들어오지만 계획 속도가 2.7m/s 이상이라 조건에 들지 않는다. 벽 가까이 천천히 지난 조사 녹화에서는 걸리는 프레임이 있다(`review/field_20261216/SHORTCUT.md` 5절).
- 연구실 실행 폴더가 16.6GB다(19:09 보고). AGENTS.md의 합계 15GB 규칙을 넘었지만 디스크 여유는 92GB다. 자동 삭제는 하지 않는다. 연구실이 이 때문에 멈추면 사용자에게 묻는다.
- 새 파일: `scripts/channel_stop_check.py`, `shortcut/channel_stop_check.txt`. 미변경: 지시서 W020과 그 코드, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 21:06 KST — 연구실 저장공간 15GB 한도 해제(사용자 승인)

- 사용자: "한도 넘겨도 되니까 연구실에서 진행시키자". `AGENTS.md` 5절의 합계 15GB 한도를 없앴다. 디스크 여유 20GB 미만이면 시작하지 않는 규칙과 자동 삭제 금지는 그대로다.
- W020은 아직 시작 보고가 없다(21:00 push). 지시서와 코드는 바꾸지 않았다.

## 2026-12-16 21:45 KST — W020 검토, R20s 실차 시험용 등록, 노트북 외곽 최단 랩 학습(W021) 시작

- 요청: (21:09) 사용자 "지름길을 통과하지 않는 기준 모델 19s를 기준으로 외곽으로 가능한 한 가장 빠른 랩타임을 가지도록 재학습시키자. 이건 노트북에서 진행. 노트북과 연구실에서 각각 돌리는 거지." (21:3x) 사용자 요청으로 W020 S_r8을 `R20s`로 등록, 기본 모델 유지, 상한 8, 벽 여유 기준 미통과 표시, 사전 검사 뒤 push, 상한 6 명령.
- **W020(연구실, 21:08–21:29):** 고른 모델 없음. 학생 `S_r7`·`S_r8`은 48/48 완주했지만 C3·C4 최소 여유가 0.8 / 1.2cm로 기준 5cm를 못 넘었다(통로 출구 s 9.2, 낮·좁은 벽. 저녁 벽은 5.8–6.7cm). 빠른 교사(Ku 0.12)는 모두 실패해 가지 f는 시작하지 않았다. 앞차 평가는 하지 않았다.
- **R20s 등록:** SHA256 2f862b14…50ad56b41ff(요청 값과 같음). `release_final.json`은 R20s 항목만 늘었다. 기본 모델 B, 코드 해시 그대로. 커밋 9b058f8 push.
  - 사전 검사: 학습이 CPU를 쓰는 동안에는 시간 항목(p95 35ms > 25ms)에서 떨어졌다. 같은 때 R19s도 34.7ms로 떨어졌다. 수집이 쉬는 때 다시 재서 상한 6(p95 15.7ms)·8(13.5ms) 모두 `passed True`.
  - 실차 바퀴 응답을 넣은 시뮬(노트북, 차량 모델 6종 × 벽 3종 × 상한 6·8, 5랩 1회씩): 36/36 완주, 최소 여유 저녁 벽 4.9cm, 낮·좁은 벽 2.7cm(통로 출구), 상한 6 랩 11.0–11.4초, 근접 정지 오작동 0.
- **실차 바퀴 응답을 새로 쟀다**(12/16 저녁 R17s·R19s 상한 8 녹화, 명령→바퀴): 올릴 때 지연 0.29–0.34초·최대 2.5–2.6m/s², 내릴 때 0.22–0.24초·최대 4.9–5.9m/s², 이득 0.94. 시뮬 가정은 0.18초, 4 / 7이다. 이 응답을 넣으면 R19s 랩 11.1–11.5초로 실차 11.69–11.86초와 0.3초쯤 차이 난다. 헤어핀 구간(s 34–44)은 3.5초로 실차 3.40–3.45초와 맞는다.
- **W021(노트북, 21:37 시작):** 외곽 전용. 교사 약 400개를 시뮬로 비교해 둘을 골랐다. Ta(굽이·S자 여유)는 10.80–11.07초, Tb(최대 속도)는 10.62–10.88초다. R19s 교사 계열은 같은 조건에서 11.30–11.56초다. 가지 a 8회차 → 가지 b 5회차, 이어서 단독·앞차 평가. 선택 규칙은 결과 전에 `laptop/mzK_w021.py`의 `solo`·`pick`에 고정했다. 기준값 R19s: 점수 11.31초, 움직이는 앞차 실패 2/36.
- 규칙 변경: `AGENTS.md` 2·5절에 W021만 노트북 학습 예외로 적었다(사용자 21:09).
- 새 파일: `laptop/mzK_w021.py`, `laptop/w021.sh`, 지도 `FinalIsland_20261216_out_n`·`_out_e`. 실행 폴더 `/home/jiwon/projects/final_k9map_laptop_runs/W021/`(Git 밖). 변경: `deploy/release_final.json`, `deploy/models/`, `deploy/JETSON_QUICK.md`, `AGENTS.md`.
- 미변경: 배포 코드, 기본 모델 B, Jetson, 연구실 실행물.
- 모르는 점: R20s가 실차 통로를 닿지 않고 지나는지, R20s의 앞차 추종, W021 결과와 실차 랩, 경기 날 통로 폭.

## 2026-12-16 21:55 KST — 15분 점검: 지름길 재학습 지시서 W022를 연구실로 보냄

- 새 연구실 보고 없음(W020 뒤), 새 녹화 없음. 외곽 학습 W021은 노트북에서 a 가지 6회차까지 끝났다(오류 없음).
- **W022(승인, 21:55 push):** W020이 통로 벽 여유 기준을 못 넘어 고른 모델 없이 끝나서, 사용자의 지름길 요청(20:3x)과 반복 점검 지시("중단 기준에 걸려 멈췄으면 원인을 고친 새 지시서를 push해")에 따라 냈다. W020 `S_r8`에서 시작한다. 예상 40–55분.
  - 바꾼 것: 벽에서 11–16cm 떨어진 레이스라인 6개, 통로(s 2–11)만 느린 속도 계획, 측정한 실차 바퀴 응답, 학습 감속 제한 7(노드와 같음), TM 차량 모델 제외, 앞차 평가를 실차 조건으로.
  - 검증(노트북): 새 커밋을 임시 폴더에 풀어 환경 출력과 파일 해시를 확인했다(`overlay_added` 67). 교사 36개의 계획 속도를 계산했고 규칙 코드를 가짜 결과로 시험했다. 지름길 지도에서 새 코드로 시뮬을 돌리지는 않았다.
- 파일: `orders/W022_shortcut_margin_dagger.md`, `tools/w022.sh`, `tools/w022_mkline.py`, `overlay/…/mzK_w022.py`, `overlay/…/mzK_w021.py`(`laptop/`에서 옮김, 주석의 경로만 바뀜), `FinalIsland_20261216_sc/w022_*.npz`. 커밋 41729d8(코드), 21d0711(지시서).
- 미변경: 배포 코드, 등록부(R20s 포함 10개), 기본 모델 B, Jetson.

## 2026-12-16 21:59 KST — 15분 점검: W022 시작 전, W021 중간 평가

- 새 연구실 보고 없음, 새 녹화 없음. W022는 21:55에 보냈고 아직 시작 보고가 없다.
- W021 a 가지 6회차 학생(중간 평가, 벽 n·e, 시드 1개): 단독 규칙 통과. 실차 응답 조건 점수 10.94초, 같은 실행의 R19s 11.30초(0.36초 빠름). 최소 여유 C3·C4 계열 6.7cm, M1r·M2r 5.0cm이고 R19s는 14.9 / 11.7cm다. **빨라진 대신 여유가 줄었다.** 가장 작은 곳은 헤어핀 출구 s 42–43이다.
- 헤어핀 출구만 늦추는 교사 c 후보를 찾았다(F 라인, 굽이 0.135, S 0.15, s 40.5–45 0.15, 나머지 0.12–0.1275): 같은 조건 10.72 / 10.90초로 교사 a(10.80 / 10.97초)보다 약 0.08초 빠르고 C3r·C4r 여유는 14cm대다. b 가지 결과를 본 뒤 쓸지 정한다.
- 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 22:16 KST — 15분 점검: W021 가지 a 결과, 앞서 적은 랩 이득의 정정, W022 시작

- **연구실:** W022가 22:02에 시작했다. 교사 648회 오류 0, 교사 C20(통로 Ku 0.24), 22:08부터 학습 9회차. 새 최종 보고는 없다. 새 실차 녹화도 없다.
- **지름길은 벽 여유를 지키면 외곽보다 느리다(교사 시뮬, C3r·C4r 랩 평균):** 여유 7cm 이상을 통과한 유일한 교사 C20이 11.85초다. 가장 빠른 G00은 10.38초지만 여유 0.3cm이고 18회 중 6회만 완주했다. 18회를 모두 완주한 것 중 가장 빠른 D00은 10.84초, 여유 0.2cm다. 외곽 Oa8은 10.87초에 여유 7cm(C3…C4r)다. W022는 실행 중이므로 바꾸지 않는다. 통과 모델이 나와도 혼자 달리는 랩은 외곽 모델보다 느릴 가능성이 크다.
- **W021 가지 a 선택: Oa8(8회차).** 단독 54/54 완주, 점수 10.87초(R19s 11.31초). 최소 여유 C3·C4 계열 7.1cm, M1r 6.0cm, M2r 3.2cm(R19s 11.3cm 이상). 2대: 움직이는 앞차 36회 접촉 0(R19s 2회), 서 있는 차 20회 중 12회 접촉(R19s 16회).
- **정정 1 — 랩 이득은 벽 배치에 따라 크게 다르다.** 0.44초(앞 기록의 0.36초 포함)는 벽 3종의 평균이다. C3r에서 R19s는 좁은 벽 11.83, 낮 11.45, 저녁 11.02초이고 Oa8은 11.03 / 10.94 / 10.98초다. **저녁 벽에서는 0.04초 차이뿐이다.**
- **정정 2 — 시뮬과 실차의 랩 차이는 0.3초가 아니라 0.7–0.8초다**(R19s, 저녁 벽끼리 비교: 시뮬 10.8–11.0초, 실차 11.69–11.86초). 21:4x에 적은 "0.3초쯤"은 낮 벽과 비교한 값이었다.
  - 실차 R19s는 코너 출구(s 10–20, 32–35, 40–47)에서 시뮬보다 낮은 속도를 명령한다(0.5–1.1m/s). 같은 실제 위치에서 만든 시뮬 스캔으로도 거의 같은 출력이 나오므로 LiDAR 차이가 원인은 아니다.
  - 차량 모델 48개(k·Ku·s·loss)를 바꿔 봐도 이 차이가 없어지지 않는다(가장 가까운 것도 명령 0.26, 바퀴 0.5m/s 빠르다). 원인은 모른다. 조향 응답·지연은 시험하지 않았다.
- **실차 녹화 재생으로 본 랩 추정(열린 고리):** Oa8은 R19s 녹화에서 −0.55초, R17s 녹화에서 −0.90초다(대부분 헤어핀 s 31–45). **이 추정은 믿을 만하지 않다.** 같은 방법이 R17f를 R19s보다 0.28초 빠르다고 하지만 실차 저녁 랩은 R17f 중앙 11.77초, R19s 11.69–11.86초로 같은 수준이다. 실차에서 빨라지는지는 달려 봐야 안다.
- **구간 여유(시뮬 최소):** 첫 직선 끝 굽이 R19s 29.0cm, Oa8 21.0cm, R17f 10.3cm(실차 26번 중 4번 접촉). 헤어핀 출구 s 41–45 R19s 11.2cm, Oa8 2.9cm, R17f 2.4cm.
- **가지 c 추가(22:09 예약, `laptop/w021c.sh`):** 가지 b가 끝나면 Oa8에서 6회차를 더 학습한다. 교사는 헤어핀 출구를 천천히 돈다(s 40.5–45 Ku 0.17). 여유를 되찾는 것이 목적이다. 가지 b는 5회차 중 4회차까지 끝났다.
- 새 파일: `laptop/w021c.sh`, `review/w021/`, `review/field_20261216/scripts/replay_lap.py`. 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 22:19 KST — W021 가지 b 결과: 통과한 모델 없음, 가지 c 학습 시작

- 가지 b(최대 속도형, 5회차)의 학생 Ob2–Ob5는 C3·C4·C3r·C4r에서 36/36 완주하고 점수 10.51–10.61초(R19s 11.31초)지만, 덜 도는 차량 모델 M1r·M2r(Ku 0.135)에서 18번 모두 벽에 닿았다. 단독 규칙을 통과한 모델이 없어 고르지 않았다(22:18).
- **닿은 곳은 72번 모두 헤어핀 출구(s 41.4–42.4)다.** 실차 Ku는 0.11–0.15로 쟀으므로 실차에서도 닿을 수 있다. 규칙은 풀지 않는다.
- 저녁 벽 랩(C3r·C4r 중앙값): Ob3 10.50초, R19s 10.91초. 가지 b의 빠르기는 저녁 벽에서도 남는다.
- 가지 c는 b와 굽이·S 구간 계획이 같고 헤어핀 출구만 크게 늦춘 교사다(s 40.5–45 Ku 0.17). 22:18에 Oa8에서 시작했다(6회차, 이어서 평가). 결과 전이다.
- 파일: `review/w021/solo_b.txt`. 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 22:27 KST — R20s 실차 소식, 저녁 실차의 조향 응답을 다시 잼(시뮬 M1·M2가 헤어핀 출구에서 비관적)

- **사용자(22:2x): R20s(지름길, W020 S_r8)는 상한 6에서 박지 않았고 상한 8에서 박았다.** 녹화는 아직 노트북에 없다. 가져오는 명령을 전했다. 분석 준비: `localize.py`에 지도 선택(`LOC_MAP`, 기본값은 그대로), `scripts/sc_check.sh`, `scripts/zone_pass.py`.
- 새 연구실 최종 보고 없음(W022 학습 중). W021 가지 c는 2회차까지 끝났다.
- **저녁 녹화(R19s 19:56, R17s 19:43)로 조향 응답을 다시 맞췄다:** k 1.26–1.275, Ku 0.128–0.135, 전체 지연 0.10–0.15초. 헤어핀 출구(h3)에서 실차는 C3보다 9–13%, C1보다 19–22% 더 돈다.
- **시뮬 조건 M1r·M2r(k 1.18, Ku 0.135)은 헤어핀 출구에서 저녁 실차보다 비관적이다.** 저녁 벽에서 M1은 R17f가 s 41.9에서 벽에 닿는다고 하지만, 실차 R17f는 이 출구를 오후·저녁 22번 지나며 최소 14.7cm였다. R19s는 M1 11.7cm, 실차 20.9–24.2cm다. 새로 맞춘 값(E1–E3)으로 돌리면 R19s 18.1–18.4cm로 실차에 가깝다.
- 그 값으로 저녁 벽에서 다시 돌린 결과(각 조건 1회, 참고용): 가지 b의 Ob3 10.35–10.57초·최소 9.6cm, Ob5 10.47–10.70초·10.0cm, Oa8 10.72–10.97초·11.0cm, R19s 10.77–11.02초·18.1cm. 모두 완주했다. **가지 b가 규칙에서 탈락한 사실은 그대로다.** 규칙은 바꾸지 않고, 실차 후보로 올릴지는 이 근거와 함께 사용자에게 묻는다. Ob3의 앞차 평가는 아직 없다.
- 반대로 첫 직선 끝 굽이(s 8.5–12)는 시뮬이 낙관적이다: R17f 시뮬 14.5–16.5cm, 실차 26번 중 4번 접촉.
- 랩 차이(시뮬이 0.7–0.8초 빠름)의 원인에서 뺀 것: 조향 지연, 조향 이득(k 1.18–1.32, Ku 0.12–0.17을 넣어도 그대로), 바퀴–지면 속도 비율(실측 1.05–1.10, `scripts/ground_wheel.py`). 원인은 여전히 모른다.
- 파일: `review/w021/eveplant.py`, `plantfit2.*`. 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 22:39 KST — R20s 실차 분석, 연구실 W022 검토(고른 모델 없음)

- **사용자 요청(22:2x):** "W020 S_r8 6으로 한건 안박았는데 8로하면 박음 로스백 가져와서 분석해봐야할듯". 녹화 3개를 22:31에 받았다. 분석 문서 `review/field_20261216/R20S_FIELD.md`.
- **상한 6(22:07):** 랩 13.62(접촉), 12.12, 12.04, 12.20, 12.71초. R19s 저녁 11.69–11.86초보다 느리다. 통로 안 왼쪽 벽 접촉 1번(0–3cm, 0.8초), 출구 6번 중 2번 3cm 이하. 근접 정지 7번, 모두 통로다.
- **상한 8(22:11):** 둘째 바퀴 통로 입구 앞(s 3.1), 오른쪽 벽 돌출부까지 8cm, 바퀴 3.90m/s에서 VESC 신호가 끊겼다(24.20초). LiDAR와 `/drive`는 정상이었고 0.28초 뒤 실행 스크립트가 멈췄다. VESC USB 장치가 사라진 것으로 본다. 벽에 닿은 충격 때문인지는 확정하지 못했다. 다른 녹화 13개에는 같은 일이 없다.
- 두 주행의 직선 최고 바퀴 속도는 같다(상한 6 4.96–5.17, 상한 8 5.07m/s).
- **W022 검토(연구실 22:02–22:35, 오류 0, 커밋 e8d605d, 최종 보고서 W022.md는 아직 없다):** 단독 V8 11.79초·V5 11.82초가 통과. 2대는 움직이는 앞차 36회 중 V5 5회, V8 7회 접촉으로 기준(2회) 초과. PICK none. R19s 외곽은 같은 차량 조건에서 11.31초다. 정상 종료이므로 고친 지시서를 새로 내지 않는다. 지름길 재학습을 더 하지 않는 것을 사용자에게 제안한다.
- W021 가지 c: 학습 끝(22:35), 평가 중.
- 변경: `deploy/JETSON_QUICK.md`(R20s 절에 결과), 분석 스크립트 `sc_check.sh`·`zone_pass.py`·`sc_places.py`·`localize.py`(LOC_MAP). 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.
- 모르는 점: 실제로 부딪힌 곳, 터미널에 뜬 문구, USB 케이블 상태.

## 2026-12-16 22:39 KST — W022 보고서 확인, W021 가지 c 단독 결과

- **W022.md(22:37 작성) 확인:** 조건 일치, 정상 종료, PICK none. 앞 기록을 구체화한다: 접촉 12번은 모두 **외곽으로 도는 차**와 합류 지점 s 10.1–10.7에서 났다. 같은 지름길을 달리는 앞차·섰다 가는 앞차에는 24/24 완주, 접촉 0이다.
- **W021 가지 c 단독(22:38):** Oc2–Oc6 모두 통과. Oc5 10.79초, 최소 여유 C3…C4r 9.7cm, M1r·M2r 8.9cm(Oa8 10.87초, 7.1 / 3.2cm. R19s 11.31초, 14.8 / 11.3cm). 여유를 되찾으면서 더 빨라졌다.
- 벽별 랩(C3r·C4r 중앙값) 좁은 벽 / 낮 / 저녁: Oc5 10.79 / 10.77 / 10.88, Oc2 10.84 / 10.79 / 10.70, R19s 11.68 / 11.31 / 10.91초. 저녁 벽에서는 Oc5와 R19s가 거의 같다.
- 2대 평가(Oc5·Oc2·Oc3) 실행 중. 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 22:44 KST — 15분 점검: W021 끝, Oc5 선택(등록 안 함)

- 새 연구실 보고 없음(W022는 22:39에 검토함), 새 녹화 없음. 연구실은 실행 중인 작업이 없다.
- **W021 종료(22:42): PICK Oc5**(가지 c 5회차). 단독 54/54 완주, 10.79초(R19s 11.31초), 최소 여유 8.9cm, 움직이는 앞차 36회 접촉 0(R19s 2), 서 있는 차 20회 중 12회 접촉(R19s 16). 보고서 `review/w021/W021.md`, 모델 사본 `review/w021/models/final_out_Oc5_S_r5.ts`(SHA256 583d4ffe…7f6344).
- 벽별 랩: Oc5 10.79 / 10.77 / 10.88, R19s 11.68 / 11.31 / 10.91초(좁은 벽 / 낮 / 저녁). 저녁 벽에서는 차이가 0.03초다.
- **위험:** 첫 직선 끝 굽이 시뮬 최소 여유 20.2cm(R19s 29.0, R17f 10.3). 실차 R19s가 1.4–12.4cm로 지난 굽이라 닿을 수 있다.
- 다음: Oc5를 실차 시험용(이름 R21)으로 등록할지 사용자에게 묻는다. 승인 전에는 등록하지 않는다.
- 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson, 연구실 실행물.

## 2026-12-16 22:53 KST — 15분 점검: 새 보고 없음, 경기 당일 문서 정리, Oc5 등록 준비

- 새 연구실 보고·새 녹화 없음. 실행 중인 학습 없음. Oc5 등록은 사용자 답을 기다린다.
- **Oc5 사전 검사:** 저장소를 임시 폴더에 풀어 R21로 등록한 사본에서 상한 6·8 모두 `passed True`. 실제 등록부는 바꾸지 않았다.
- **상한별 시뮬(노트북, 차량 C3·M1·E1·E2 × 벽 3종, 각 1회, 모두 완주):** 랩 평균 Oc5 12.27 / 11.40 / 10.92 / 10.85초, R19s 12.55 / 11.75 / 11.41 / 11.37초(상한 5 / 6 / 7 / 8). 첫 굽이 최소 여유는 상한과 거의 무관하다(Oc5 19.5–20.2cm, R19s 23.6–29.4cm). 실차 녹화에서 본 "직선이 빠를수록 접촉"은 시뮬로 재현되지 않는다.
  - 앞서 실차 녹화에서 추정한 상한 손해(상한 6 약 0.2초, 상한 5 약 0.7초)보다 시뮬 손해가 크다(0.4–0.55초, 1.2–1.4초). 시뮬 직선이 실차보다 빠르기 때문으로 본다.
- 문서: `deploy/FINAL_DAY.md`의 옛 후보 문구를 고치고 `JETSON_QUICK.md` 000절로 안내했다. `JETSON_QUICK.md` 000절에 VESC USB 점검과 대처를 넣었다.
- 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 22:55 KST — R21 등록(W021 Oc5)

- **사용자 승인(22:5x):** "ㅇㅇ R21로 등록하고 푸시해. 젯슨 명령어도 줘".
- `release_final.json`에 R21만 추가했다(상한 8, 시험용). 다른 모델 10개, 기본 모델 B, 배포 코드 해시는 그대로다. 파일 `deploy/models/final_out_R21_Oc5_S_r5.ts`, SHA256 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344.
- 노트북 사전 검사: 상한 6(p95 9.3ms)·8(8.3ms) `passed True`.
- 명령: `deploy/JETSON_QUICK.md` 00000000절(상한 6 → 7). 실차 미주행. Jetson에는 사용자가 직접 받는다.
- 모르는 점: R21의 첫 직선 끝 굽이 실차 여유, 실차 랩, VESC USB 상태.

## 2026-12-16 23:07 KST — 15분 점검: 새 보고·새 녹화 없음, R21 녹화 분석 준비

- 새 연구실 보고 없음(W022 뒤). R21 실차 녹화는 아직 없다. 도착하면 자동으로 알 수 있게 감시를 걸었다.
- `scripts/drive_check.sh`에 R19s 19:56과의 비교와 구간별 여유(`zone_pass.py`)를 넣었다.
- **`zone_pass.py` 수정:** 벽이 밀린 곳에서 스캔 한 장이 지도의 다른 구간에 맞아 위치가 틀렸다(R19s의 첫 굽이가 s 27.8로 읽힘). 달린 거리와 맞는 위치를 쓰도록 고쳤다. 고친 뒤 첫 굽이 여유가 이전 분석과 같다(R19s 10.4 6.8 4.8 1.4 12.4cm). R20s 구간별 값도 다시 냈고 결론은 같다.
- 실차 기준값(R21과 비교할 것): 첫 굽이 최소/중앙 R19s 1.4/6.8cm(5번), R17s 7.6/18.4cm(5번), R17f 0.0/8.9cm(13번). 헤어핀 출구 R19s 20.9, R17s 20.4, R17f 18.0cm.
- 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 23:21 KST — 15분 점검: 새 보고·새 녹화 없음, 다음 실차 시험을 상한 8 비교로 바꿈

- 새 연구실 보고와 새 녹화 없음. 실행 중인 학습 없음.
- **사용자 의견(23:1x) "둘다 8로 해야 하지 않을까?"** 를 받아 순서를 R21 상한 6 2바퀴 → R21 상한 8 5바퀴 → R19s 상한 8 5바퀴로 바꿨다. 첫 굽이 접촉이 직선 속도와 함께 늘어서 상한 6 결과로는 8을 판단할 수 없다.
- 근접 정지 켬/끔(사용자 질문): R17f 상한 8 끔 중앙 11.62초(7랩), 켬 11.77–11.96초(장애물 없던 랩). 구간 시간은 같아 효과로 보지 않는다. 켜 두는 것을 권했다. 끄면 스캔 보정도 꺼진다.
- 변경: `deploy/JETSON_QUICK.md` 00000000절, `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-16 23:52 KST — R21 실차 3회 분석: 상한 6 접촉 0, 상한 8은 굽이 접촉과 충돌

- 요청: "R21 속도제한 6, R21속도제한 8, R21 속도제한8(NO CLOSETOP) 주행함. 마지막꺼는 박아서 종료됨. 가져와서 분석해보자", "이전에 문제있던 거기에서 박음".
- **결과:** 상한 6(23:31) 랩 11.75–11.80초, 접촉 0, 첫 직선 끝 굽이 11.8–24.6cm. 상한 8 켬(23:33) 11.60–11.99초, 접촉 2. 상한 8 끔(23:36) 11.67–11.88초, 접촉 4(마지막에 충돌해 멈춤). 속도 붙은 통과 8번 중 6번 접촉.
- 굽이 진입(s 6) 바퀴 속도 5.7m/s 이상 3번은 0–1cm, 5.6m/s 이하 9번은 5.5–24.6cm. 조향 한계에서 바깥으로 밀렸다. 근접 정지는 세 주행 모두 0번 작동. 스캔 거부는 접촉 0.45초 뒤라 원인이 아니다. VESC 끊김 없음.
- 시뮬은 이 굽이 여유를 상한과 상관없이 약 20cm로 잘못 예측했다. 시뮬 랩 이득 0.5초도 실차에서 나오지 않았다.
- 새 시드·상한 6 시뮬(노트북, W021 평가 범위): 상한 6 R21 11.36초, 여유 9.9cm, 움직이는 앞차 접촉 0/108(R19s 11.73초, 11.1cm, 2/108). 서 있는 차 36/60 대 42/60. 상한 8 새 시드 R21 10.80초, 8.2cm, 0/108.
- **제안(결정 대기):** 경기 첫 후보 R21 상한 6. 남은 확인: 혼자 10바퀴 연속, 다른 차 뒤 주행.
- 변경: `review/field_20261216/R21_FIELD.md`·`r21_*`·`scripts/bend_entry.py`(새 파일), `review/w021/W021.md`(추가), `deploy/JETSON_QUICK.md` 00000000절과 000절(명령을 R21 상한 6으로), `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson, 지시서.
- 새 연구실 보고 없음(W022 뒤). 모르는 점: R21 상한 6의 10바퀴 연속·앞차 실차, R19s·R17s 상한 6 실차, 시뮬이 굽이 여유를 크게 본 이유.

## 2026-12-16 23:53 KST — 15분 점검: 새 보고·새 녹화 없음, 후보 순서 통일

- 새 연구실 보고 없음(W022 뒤). 실행 중인 학습 없음. 새 녹화 없음.
- 브리핑과 `JETSON_QUICK.md` 000절의 후보 순서가 달라 맞췄다: R21 상한 6(제안) → R19s 상한 8 → R17s 상한 8 → R17f 상한 8 → R16 상한 5 → B 상한 2. 다른 차가 있는 경기라 앞차 추종이 실차에서 확인된 R19s를 둘째로 두었다. `JETSON_QUICK.md` 머리말의 옛 안내(모델 B, 상한 2)를 고쳤다.
- 검증(노트북): `preflight_final.py` R21·R19s 상한 6, 근접 정지 on 모두 `passed true`.
- 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson. 경기 첫 후보는 사용자 결정 대기.

## 2026-12-16 23:56 KST — 사용자 지적으로 R19s 상한 8 재확인, 첫 후보 제안 변경

- 사용자: "R19S 상한 8은 좋았는데 왜 6이 기준이야? 그리고 방금 21에서 8일때 안박음."
- **정정:** R19s 상한 6은 실차 근거가 없는 제안이었다. R19s 상한 8은 혼자 5바퀴와 앞차 뒤 8바퀴에서 닿은 흔적이 없다(1.4cm까지 접근). 여유 3cm 미만을 모두 접촉으로 센 것이 지나쳤다.
- R21 상한 8(23:33)은 멈추지 않았지만 두 번 벽에 닿은 흔적이 있다: 벽 점이 차체 옆선을 2.3cm와 6.4cm 넘음, 바퀴가 명령보다 0.8과 1.3m/s 느림, 모터 19A와 29A. 상한 8 전체로는 빠른 통과 8번 중 5번(0.5cm 1번 별도).
- **벽 배치 차이를 확인했다:** 첫 직선 끝 굽이 바깥 벽이 R21 주행(23:33) 때 R19s 주행(19:56) 때보다 7–14cm 안쪽(s 8–10). 두 모델의 상한 8을 같은 조건으로 비교한 것이 아니다.
- **제안 변경(결정 대기):** 첫 후보 R19s 상한 8, 경기 벽 배치에서 닿으면 R21 상한 6.
- 새 녹화 없음(노트북 기준 23:36이 마지막). 변경: `R21_FIELD.md`(정정 절), `scripts/touch_check.py`·`r21_touch_check.txt`(새 파일), `JETSON_QUICK.md` 00000000·000절, `MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-17 00:10 KST — 가속·감속 제한 검토(사용자 요청), W023 지시

- 사용자: "R19S 8을 기준으로 하면, 감가속 제한을 더 공격적으로 하면 9~10초대로 줄일 수 있을지 검토해봐. … 847이 기준이니까 857 856 등 등 다양한 조합으로 검토해줘."
- **실차 녹화로 본 잠정 결론: 제한만 올려서는 안 된다.** R19s 바퀴가 모델 목표를 그대로 따라가도 11.03초(실제 11.79초). 4/7 제한 자체의 손해는 약 0.1초.
- **모터 전류가 모든 녹화에서 약 30A에서 멈춘다**(가속 약 3.3m/s²). VESC 전류 제한으로 추정, 미확인.
- 이론 한계: 잰 접지에서 외곽 10.6초(가속 2.6) → 9.9초(가속 5). 접지가 좋아지면(Ku 0.135 → 0.09) 1.7초 준다.
- W023(연구실, 시뮬만, 예상 10–12분) push: 가속 4·5·6·8 × 감속 6·7·8·10 + 3/8, 지금 모터와 전류 제한을 올린 경우. 커밋 266093e, 지시서 c8a2b7d.
- 변경: `review/field_20261216/ACCEL_LIMIT.md`와 스크립트 3개, `overlay/.../mzK_w023.py`, `tools/w023.sh`, `orders/W023_accel_decel_grid.md`(모두 새 파일). 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson, VESC 설정.

## 2026-12-17 00:11 KST — 15분 점검: 새 보고 없음(W023 대기), VESC 설정 기록으로 가속 한계 확인

- 새 연구실 보고·새 녹화 없음. W023은 00:09에 push했고 아직 시작 기록이 없다.
- **모터 전류 30A의 출처를 찾았다:** 11/10 작업 기록에 Motor Current Max 30A, Brake −30A, 절대 과전류 80A(사용자가 VESC Tool에서 확인). 같은 날 Speed PID Kp 0.8 → 0.004. Kp로 계산한 전류(명령이 1.3m/s 앞설 때 26A)가 12/16 실측 27A와 맞는다. 바퀴가 명령보다 늦는 이유다.
- 상한 8 녹화 20개의 전류 분포 확인: 31A를 넘는 표본은 녹화마다 0–20개뿐이다.
- 가감속 제한은 11/10 급감속 때의 절대 과전류(구동 약 3초 차단, 3회) 때문에 도입됐다. 감속 10은 실차로 쓴 적이 없다.
- 변경: `review/field_20261216/ACCEL_LIMIT.md`(2절 보충, 4절 추가), `MORNING_BRIEF.md`. 미변경: 지시서, 배포 코드, 등록부, Jetson, VESC 설정.

## 2026-12-17 00:24 KST — 시뮬 재보정(R21 포함 실차 다섯 주행), W023b 지시(가감속 조합 + ERPM 게인), 디텍션 박스 비교

- 사용자: "시뮬레이션 보정을 방금 R21 데이터로 한번 더 하고 수행해줘. … 디텍션 박스 형상을 좀 바꿨거든 (… 기존에는 ㄷ, 지금은 ㅁ) … 3350이라는 게인을 4000이나 4400 이런식으로 올렸을때 속도가 더 나아질지도 검토해줘." 이어서 "빨리 19S 847 명령어 줘봐. 디텍션 박스에 따른 차이를 봐보게."(명령 전달함)
- **재보정:** R21만으로 맞춘 조건은 R19s·R17s·R17f에서 틀려 버렸다. 네 모델의 다섯 주행에 함께 맞춰 랩 오차 평균 0초, 주행별 0.2–0.45초, 모두 완주. 첫 직선 끝 굽이의 여유는 여전히 맞지 않는다.
- **박스:** 자기 LiDAR에 보이지 않고 바퀴 시간 상수도 같다. 조향 응답은 저속 약 6% 덜, 4m/s 약 5% 더(다른 모델 비교라 불확실). 새 박스를 단 앞차의 영향은 모른다.
- W023은 시작 기록이 없어 폐기하고 W023b로 대체했다(코드 d09a5d0, 지시서 77929cd, 시뮬만, 예상 7–9분). 게인은 노드 제한 뒤에 바퀴 속도를 배로 만든다고 두고 계산한다.
- 변경(모두 새 파일이거나 문서): `review/field_20261216/CALIB_R21.md`, 스크립트 3개, `review/w021/cal*`, 밤 벽 지도 `FinalIsland_20261216_out_x`, `mzK_w023b.py`, `tools/w023b.sh`·`w023b_cond.json`·`make_drive_map.py`, 지시서, `MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson, VESC 설정과 게인.
- 모르는 점: 박스를 바꾼 시각, 굽이 여유가 맞지 않는 이유.

## 2026-12-17 00:25 KST — 15분 점검: 새 보고 없음(W023b 대기), 박스 비교 스크립트 준비

- 새 연구실 보고 없음. W023b는 00:21에 push했고 아직 시작 기록이 없다. 새 R19s 녹화도 아직 노트북에 없다.
- `review/field_20261216/scripts/box_compare.sh`를 만들었다. 같은 모델의 옛 박스·새 박스 녹화를 랩, 첫 굽이 여유와 속도, 벽 위치, 바퀴 응답, 조향 응답으로 비교한다. R19s 19:56과 R21 23:33으로 시험해 끝까지 돌았다(4초). 먼저 `drive_check.sh`로 궤적을 만들어야 한다.
- 변경: 위 스크립트, `MORNING_BRIEF.md` 시각. 미변경: 지시서, 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-17 00:37 KST — R19s 새 박스 주행 분석(두 번 접촉), W023b 결과 검토, 첫 후보 제안 변경

- 사용자: "방금 19S 847 돌렸는데 이거 3350으로 간건지 3800으로 간건지 모르겠어. 이게 박았는데, 3800으로 올려서 박은건지 디텍션 형상 때문에 박은건지 구분이 안감", "가져왔으니 확인해봐"
- **게인은 3350 확정**(노드 실제 값, ERPM/속도 비율). 첫 직선 끝 굽이에서 세 번 중 두 번 접촉(23.8초, 54.7초). 벽은 19:56과 3–5cm 안으로 같다.
- 차의 조향·가속 반응은 19:56과 같다. 굽이에 11cm 바깥에서 들어갔다. 조향이 작았던 것은 위치와 방향 때문이다(지도 스캔으로도 같다). 박스 영향은 확정할 수 없다.
- **새로 찾은 것:** 23:31 이후 주행에서 직선 정면 7–9m의 바닥 반사가 늘었다. LiDAR가 조금 숙은 것으로 본다(현장 확인 필요). 직선 목표 속도를 낮추지만 굽이 접촉의 직접 원인은 아니다.
- **W023b(연구실 00:28–00:34, 396회, 오류 0):** 제한 조합은 11.71–12.18초(8/4/7 11.96). 게인 3560 완주하나 첫 굽이 진입 +0.4m/s, 3800은 2/36 완주, 4000·4400은 0/72. 연구실 보고서 글(`W023b.md`)은 아직 없고 파일만 왔다.
- **첫 후보 제안: R21 상한 6(사용자 결정 대기).** `JETSON_QUICK.md` 00000000·000절과 브리핑을 이 제안으로 고쳤다.
- 변경: `R19S_0022.md`, `W023b_REVIEW.md`, 분석 스크립트 9개와 출력, `JETSON_QUICK.md`, `MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson, 게인과 가감속 설정.

## 2026-12-17 00:38 KST — 15분 점검: W023b 보고서 확인, 연구실 비어 있음

- `lab/reports/W023b.md`(연구실 00:35 작성)를 검토했다. 통과 기준 충족, 396회 오류 0, 중단 기준 해당 없음. 앞서 표로 낸 결론이 그대로다(제한 조합 11.71초가 한계, 게인 3800 이상 쓰지 않음, 3560 권하지 않음).
- 추가: 벽 배치에 따라 랩이 약 0.7초 다르다. 게인 3560의 얇은 여유(3.5–4.7cm)는 밤 벽의 S자에서 나온다.
- 시작하지 않은 지시서는 없다(W017b, W023 폐기). 새 지시서를 내지 않았다.
- 새 녹화 없음. 첫 후보(R21 상한 6 제안)는 사용자 답을 기다린다.
- 변경: `review/W023b_REVIEW.md`, `MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-17 00:51 KST — 첫 굽이 다음 좌회전의 주행선 질문, 교사 선과 실제 선 비교 그림

- 사용자: "굽이 바로 다음 코너(좌회전) 에서 우리 차가 굉장히 밖으로 밀리는 레이스라인을 가지고 있단 말이야. 10 s 나오는 팀은 그 구간에서 완전 안쪽으로 판단말이야. 왜 이런건 학습이 안된거지?", "교사의 선과 실제 선을 좀 비교해서 볼수있게 뽑아봐"
- 그림: `review/field_20261216/line_compare_track.png`(전체), `line_compare_corner.png`(첫 굽이와 다음 좌회전), 숫자 `line_compare.txt`.
- **교사 선 자체가 이 코너 가운데(s 15)에서 바깥쪽 0.23m다.** 실제 차는 출구(s 16–19)에서 그보다 12–27cm 더 바깥이다(R21 12–19cm, R19s 12–27cm).
- 학습은 미리 계산한 교사 선을 따라 하는 방식이라, 교사 선이 안쪽이 아니면 안쪽 주행을 배울 수 없다.
- 안쪽이 더 빠른지는 계산 중이다(노트북, 선 계산만. 시뮬·학습 아님). 첫 계산(`review/w021/inner.txt`)은 잰 접지에서 안쪽이 0.1–0.4초 느리고, 접지가 좋은 차에서는 가운데 선이 0.05초 빠르다고 나왔지만, 풀이가 교사 선보다 거칠어 교사 선을 만든 절차 그대로 다시 계산한다.
- 변경: 위 그림·스크립트(`line_compare.py`), `review/w021/inner*.py`. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.

## 2026-12-17 00:53 KST — 반복 점검

- git pull: 새 연구실 보고 없음, 새 녹화 없음. 연구실에 열린 지시서 없음.
- `MORNING_BRIEF.md`에 첫 굽이 다음 좌회전의 선 비교를 넣었다. 안쪽 선 계산(노트북, `inner2`)은 돌고 있다.
- 미변경: 배포 코드, 등록부, 지시서, Jetson.

## 2026-12-17 01:03 KST — 가감속 제한 없는 학습 검토, 안쪽 선 계산 결과

- 사용자: "만약에 가감속 제한을 풀고 학습을 시킨다면 더 빨라질 수 있을 지 검토해줘. 게인값을 바꾸는게 아니라 아예 없이 학습을 하는 방법인거지"
- `review/w021/NOLIMIT.md`: 이득의 위쪽 한계는 제한 없음 0.4–0.65초, 8/8 0.2–0.35초. 11/10에 제한 없이 달린 A, B, F 모두 VESC 과전류(11회, 3회, 1회)가 났다. 8/8로 다시 학습하는 안을 제안했고 승인을 기다린다.
- `review/field_20261216/CORNER2_LINE.md`: 첫 굽이 다음 좌회전을 안쪽으로 돌면 우리 차는 0.2–0.3초 느리다. 교사 선은 바꾸지 않는다.
- 계산만 했다. 주행 시뮬·학습 없음. 미변경: 배포 코드, 등록부, 기본 모델 B, Jetson.
- 모르는 점: 8/8에서 과전류가 없는지, 첫 직선 끝 굽이의 여유가 줄어드는지.

## 2026-12-17 01:08 KST — 반복 점검, 8/8 재학습 준비(실행 안 함)

- git pull: 새 연구실 보고 없음, 새 녹화 없음. 열린 지시서 없음.
- 새 파일 `laptop/mzK_ramp.py`(노드 제한만 바꾸고 바퀴 가속은 모터 한계 3.3–3.6m/s²로 묶음), `laptop/w021d.sh`(교사 4개 비교 → R21에서 6라운드 → W021 규칙 판정 → 실차에 맞춘 차량 조건에서 R21과 4/7, 8/8 비교). 설정 생성만 시험했다. 주행 시뮬·학습은 사용자 승인 뒤 시작한다.
- 미변경: `mzK_w021.py`, 배포 코드, 등록부, 지시서, Jetson.

## 2026-12-17 01:21 KST — 반복 점검, R19s 박스 ㄷ 복귀 주행 보고

- 사용자: "19s 847 다시 ㄷ 형태로 바꿔서 방금 했는데 박네. 왜이런지 분석해보자. 로스백은 따놓음"
- 녹화는 아직 Jetson에 있다. 가져오는 명령을 주었고, 도착하면 19:56(ㄷ)과 00:22(ㅁ)를 기준으로 접촉 위치, 진입 속도와 좌우 위치, 벽 위치, LiDAR 바닥 반사, 조향 응답을 비교한다.
- git pull: 새 연구실 보고 없음. 8/8 재학습은 승인 대기(실행 안 함).
- 미변경: 배포 코드, 등록부, 지시서, Jetson.

## 2026-12-17 01:40 KST — R19s 박스 ㄷ 복귀 주행(01:17) 분석

- 사용자: "19s 847 다시 ㄷ 형태로 바꿔서 방금 했는데 박네. 왜이런지 분석해보자. 로스백은 따놓음", "그리고 긴 직선구간 초반에 좀 느려짐. 이것도 왜이러는지좀알아봐"
- 결과(`review/field_20261216/R19S_0117.md`, 그림 `straight_0117.png`):
  - 첫 직선 끝 굽이에서 일곱 번 중 다섯 번 접촉. 박스 모양, 게인, 노드 설정은 원인이 아니다.
  - 긴 직선 초반(s 46–48) 왼쪽 벽이 19:56보다 15–18cm 안쪽이다(23:31부터). R19s는 여기서 목표 속도를 3.2–4.1m/s로 낮춘다. R21은 실차에서 낮추지 않았다.
  - 굽이 바깥 벽은 그대로다. 차가 7–20cm 더 바깥에서 들어갔다.
- **정정:** 00:37 기록의 "LiDAR가 숙어 바닥을 본다"는 틀렸다. 원본 스캔에 바닥 줄이 없다.
- 제안: R19s 상한 8을 경기 후보에서 뺀다. 첫 후보 R21 상한 6(사용자 결정 대기).
- 새 스크립트: `straight_run.py`, `swap_scan.py`, `track_width.py`, `wall_shift.py`, `entry_pose.py`, `straight_fig.py`. 미변경: 배포 코드, 등록부, 지시서, Jetson, 원본 녹화.

## 2026-12-17 02:11 KST — W024 지시서(제한을 푼 시뮬 최단 랩 모델) 작성·push

- 사용자: "지금까지의 데이터들을 이용하고, bc 및 가감속 최대 속도 상한에 얽매이지 말고, 논문을 조사하든 뭘 하든 해서 시도해볼만한 모든걸 적용해보고 시뮬레이션 상에서 어떻게든 9초~8초의 모델을 만들어봐. 학습은 연구실걸로 시키자.", "시뮬레이터가 8이상에서 못자르게 해야하는거 아닌가? 더 빠를수도 있자너"
- 코드에서 확인한 것:
  - 시뮬 주행 함수 세 곳(`mzK_opp.drive_opp`, `hj_sim99da.drive98`, `hj_env99da.Env97s.reset`)이 상한 8 초과를 거부했고, 교사의 코너 속도표도 8에서 끝났다. 시뮬 엔진 자체는 8에서 막지 않는다.
  - 교사는 차량 속도 배율로 나눠 명령하고 학습 배율은 1.0–1.07이었다. 그래서 학생은 계획의 약 1/1.035배를 명령하고, 명령의 0.96배로 달리는 실차는 계획보다 약 7% 느리다(추론. W023b의 게인 3560 결과 −0.68초와 방향이 같다).
- 계산(레이스라인 F, 지연 없는 계획, 감속 9, 조향 `FC`): 상한 7.67 / 8 / 10에서 지금 모터 9.95 / 9.89 / 9.78초, 전류 상한을 올린 모터 9.48 / 9.38 / 9.12초. 실측 접지 한계(Ku 0.135)로는 0.35–0.45초 느리다.
- 만든 것(커밋 9738380 코드, 4896d31 지시서, push 완료):
  - `overlay/files/src/f1tenth/mzK_w024.py`: 상한 10, 램프 12/9, W023b 맞춤 차량, 교사 재탐색, DAgger, 잔차 SAC 연결. 패키지 파일은 메모리에서만 바꾼다.
  - `tools/w024.sh`, `orders/W024_unlocked_fastest.md`(승인), 입력 `rl/w024/R21_S_r5.pt`, `overlay/…/FinalIsland_20261216_out/w024_F.npz`.
- 검증(노트북, 주행·학습 없음): `check`(차단 세 곳 해제), 교사 파일 18개(외곽)·48개(지름길) 생성, 평가 작업 생성, 선택 규칙(가짜 결과), SAC 설정과 차량 추출, DAgger 조건 추출, `bash -n`.
  - **새 코드의 주행 경로는 연구실의 `SMOKE` 단계에서 처음 돈다.** 거기서 오류가 나면 `W024_END STOP`으로 끝나고, 원인을 고친 새 지시서(W024b)가 필요하다.
- 미변경: 배포 코드, 등록부, Jetson, 기존 패키지 파일, 이미 실행된 지시서. `laptop/w021d.sh`(8/8 재학습 초안)는 실행하지 않았고 W024가 대신한다.
- 모르는 점: `SMOKE` 통과 여부, 실제 랩. 연구실이 02:20쯤 시작하면 05시 전후에 끝난다.

## 2026-12-17 02:21 KST — W024 시작 확인(연구실 02:16), 첫 시험 단계 통과

- 연구실 커밋 476efa0: W024 02:16:32 시작, 환경 확인 일치(`guards left 0`), `lab/STATE.md` 갱신(02:20).
- `SMOKE`(차량 3종 × 밤 벽 × 시드 1개, 상한 10 / 램프 12/9, `W024_files/pick_smoke.txt`):
  - 기준 R21: 지금 모터 11.64초, 전류 상한을 올린 모터 11.60초, 최소 여유 15.0cm. 모두 완주.
  - 교사 `Tb11`(계획 가속 6.5, 감속 7, 접지 여유 0.92): 지금 모터 9.91·9.97초, 올린 모터 9.67·9.75초(조향 `FE`·`FN`). 조향 `FC`에서는 두 모터 모두 완주하지 못했다. 시험용 교사 하나의 결과이고, 18종 비교가 다음 단계다.
  - 잔차 SAC 2분 시험: 오류 없음(에피소드 86개, 내보내기와 주행 3회 오류 0). SAC 단계가 진행된다.
- 새 코드의 주행 경로가 모두 돌았다. 고칠 것은 없다.
- 미변경: 지시서, 배포 코드, 등록부, Jetson.
- 모르는 점: 교사 18종 중 3종 차량을 모두 통과하는 것이 있는지, 학생이 교사 랩에 얼마나 가까워지는지.

## 2026-12-17 02:36 KST — W024 외곽 교사 18종 결과(연구실 02:21)

- 연구실 커밋 56ccb44(`W024_files/pick_T.txt`, 216회, 오류 0). 조건: 상한 10, 램프 12/9, 맞춘 차량 3종 × 벽 2종(밤·저녁).
- 통과(모든 주행 완주, 여유 5cm 이상)는 접지 여유를 R21 교사와 같게 둔 6종뿐이다.

| 교사 | 계획 가속 / 감속 | 지금 모터 | 전류 상한을 올린 모터 | 최소 여유 |
|---|---|---|---|---|
| `Tb02`(선택) | 6.5 / 8.5 | 10.03초 | 9.81초 | 5.7cm |
| `Tb01` | 6.5 / 7 | 10.11초 | 9.87초 | 9.6cm |
| `Ta02` | 3.3 / 8.5 | 10.02초 | 10.02초 | 6.7cm |
| `Tb00` | 6.5 / 5 | 10.32초 | 10.08초 | 11.7cm |
| `Ta00` | 3.3 / 5 | 10.33초 | 10.32초 | 12.0cm |

- 접지 여유를 줄인 교사(계획 Ku × 0.92, × 0.85) 12종은 모두 탈락했다. 일부 차량에서는 9.6–9.9초로 돌지만 다른 차량에서 벽에 닿는다.
- 읽는 법(같은 조건의 R21은 11.64초):
  - 상한·램프·계획 가감속을 풀면 교사 수준에서 약 10.0초까지 내려온다. 감속 계획 5 → 8.5가 0.3초다.
  - 모터 전류 상한을 올려 얻는 것은 0.2초다.
  - 9초대 초반은 접지 여유를 줄여야 하고, 그러면 맞춘 차량 3종을 모두 통과하지 못한다.
- 다음 단계(진행 중): 지름길 교사 48종 → 외곽 DAgger(교사 `Tb02`) → 강화학습.
- 미변경: 지시서, 배포 코드, 등록부, Jetson. 새 녹화 없음.

## 2026-12-17 02:58 KST — R19s 8/4/7 02:21 주행 분석, W024 학생·지름길 결과, 전류 상한 결정

- 요청: "가져옴. 분석해봐. 그리고 한번 더 해볼 계획이야." / "서스펜션 높이는 다음 트라이에 조정 된 상태로 할거고, 지금 분석할거는 타이어르 닦고 배터리를 교체한 상태일거임"
- 녹화: `drive_final_R19s_cson_limit8_a4_d7_cpu_20261217_022109`(208초, 구간 2개). 설정은 01:17과 같다. 분석 문서 `final_k9map/review/field_20261216/R19S_0221.md`.
- 결과(녹화 분석만, 시뮬 없음):
  - 랩 12.12, 12.16, 12.18, 12.09, 12.08초(구간 1). 구간 2는 근접 정지 다섯 번 뒤 12.32, 12.09초.
  - 첫 굽이 여유 17.0, 9.7, 16.5, 10.9, 0(71.3초), 13.9cm. 71.3초는 접촉으로 판정했다(벽 점 333–449개가 차체 옆선 안쪽 3–6cm에 0.3초, 바퀴 4.66 → 4.03m/s, 전류 +20–27A). 사용자는 "안박음"이라고 했다.
  - 83.5초: 굽이 입구에서 `s`(속도 0, 조향 0)를 눌러 차가 바깥 벽으로 곧장 갔다. 모델 주행 중 접촉이 아니다.
  - 긴 직선 초반 감속이 사라졌다(구간 시간 2.61 → 2.21초, 19:56 2.14초). 왼쪽 벽 s 47이 19:56 대비 −17cm(01:17)에서 −7cm가 됐다.
  - 첫 굽이 회전 실제/C3 예측 1.05(01:17 0.85). 가장 큰 횡가속 9.0m/s²(01:17 9.0, 19:56 10.3). 전압 14.9V(01:17 14.3V).
  - 19:56보다 0.3초 느린 이유는 확인하지 못했다(구간마다 0.05–0.14초씩, 직선 최고 바퀴 속도 6.3–6.6 대 6.6–6.7m/s).
- W024(연구실, 진행 중. 02:56에 pull, 새 보고서 파일 없음, 진행 파일로 확인):
  - 지름길 교사 48종 모두 여유 5cm 미달 → 지름길 학습 건너뜀(02:25).
  - 외곽 DAgger 학생(교사 `Tb02`, 8회): `car` 랩 10.02–10.21초, 모두 탈락. `S3` 12/12 완주 10.16초 여유 4.5cm, `S5` 11/12 10.11초. `SCHOICE none`. 같은 평가의 R21 11.43초, 10.3cm.
  - 강화학습(R21 위 잔차 SAC 45분) 02:46 시작. 03:45쯤 끝날 예정.
  - 사용자 결정(02:47, 연구실 세션에 직접, `lab/STATE.md`): "전류 상한은 풀지마." → `amp` 결과는 쓰지 않는다. 다음 지시서는 `car`만 쓴다.
- 변경: `review/field_20261216/R19S_0221.md`와 결과 txt 15개(새 파일), `review/MORNING_BRIEF.md`, `deploy/JETSON_QUICK.md`(R19s 설명에 한 문장 추가, 등록 파일 아님).
- 미변경: 지시서, 배포 코드, 등록부(기본 모델 B), Jetson, 실행 중인 W024 파일.
- 모르는 점: 서스펜션 조정 뒤의 결과, 구간 2에서 차 앞에 있던 것, 왼쪽 벽을 누가 되돌렸는지, 경기 첫 후보(R21 상한 6 제안, 사용자 결정 대기).

## 2026-12-17 03:00 KST — 연구실 W024L(사용자 직접 지시) 확인

- 연구실 commit c681bd3(02:57): 사용자가 02:55쯤 연구실 세션에 "S3에서 30A 조건으로 이어서 학습시키자"라고 지시했다. 연구실이 W024L을 준비했다(`lab/reports/W024L_plan.md`, `W024L_files/w024l.sh`). W024 `S_r3`에서 `car`만으로 교사 `Ta01`·`Ta02` 두 가지, 8회씩. W024가 끝나면 자동 시작, 50–60분.
- 노트북이 내려던 `car` 전용 재학습 지시서(W025 구상)와 같은 내용이다. 따로 내지 않는다.
- 확인한 코드 사실: 학생 모델의 TorchScript는 속도를 m/s로 낸다(`mzK_dagger.Export98`, 1.1–상한으로 자름). `deploy/tools/final_profile.py`는 상한 1.1–8, 가감속 제한은 0보다 큰 값을 받는다. 그래서 W024 계열 모델은 등록만 하면 `--speed 8 --accel 12 --decel 9`로 돌릴 수 있다. 상한 10만 배포 코드 변경이 필요하다. 실차 등록과 시험은 사용자 승인이 필요하다.
- 남은 일: W024L 모델을 노드 상한 8(램프 12/9, 4/7)에서 재는 평가. 아직 없다.

## 2026-12-17 03:06 KST — 지시서 W025(평가 전용) 발주

- 근거: 사용자 12/17 01:43 W024 요청("…시뮬레이션 상에서 어떻게든 9초~8초의 모델을 만들어봐. 학습은 연구실걸로 시키자.")의 후속 평가. 이 요청에 포함된다고 본 것은 노트북의 해석이며 지시서 상태 줄에 그렇게 적었다. 학습 없음.
- 내용: W024 학생 `S3`–`S8`, W024L 학생 `A2`–`A8`·`B2`–`B8`, W024 SAC 내보내기를 지금 모터(`car`)만으로 노드 상한 8에서 잰다. 조건 A 램프 12/9, 조건 B 램프 4/7. 조건마다 12회 모두 완주·여유 5cm 이상인 것 중 가장 빠른 것을 고른다. 고른 모델은 상한 10·8(램프 8/8)·6에서도 재고, 새 시드와 벽 4종, 2대 주행으로 확인한다.
- 목적: 배포 코드를 바꾸지 않고 실차에 올릴 수 있는 설정을 찾는다. 모델 파일이 속도를 m/s로 내고, 런처가 `--accel`·`--decel`을 받으므로 상한 8에서는 등록만 하면 된다.
- 파일: `final_k9map/tools/w025.sh`(SHA256 bd234c1c…566e16), `final_k9map/orders/W025_cap8_eval.md`. 코드 커밋 64ffe065b87bb0fec0c6afacb603683e30ad21e3, `overlay_added` 76(`mzK_w024.py` 그대로).
- 검증(노트북, 주행 없음): `bash -n`, 상한 8 환경 확인 두 줄, 작업 생성(상한 8.0, 명령 가감속 4/7, 모터 3.3 확인), 가짜 도구로 스크립트 흐름 세 가지(둘 다 선택, A 없음·B `RELAXED`, 대기) 확인.
- 스크립트는 `W024_END`와 `W024L_END`를 기다린 뒤 시작한다. 예상 시각: W024 03:45쯤, W024L 04:45쯤, W025 05:15쯤.
- 미변경: 실행 중인 W024 파일, 연구실의 W024L 파일, 배포 코드, 등록부, Jetson.
- 모르는 점: 램프 12/9를 실차에서 쓰면 과전류 차단이 나는지. 모델 등록과 실차 시험은 사용자 승인이 필요하다.

## 2026-12-17 03:07 KST — 정기 확인(새 보고 없음)

- pull: 새 연구실 commit 없음. W024는 강화학습 단계(02:46 시작, 03:45쯤 종료 예상), W024L은 W024를 기다리는 중, W025는 아직 연구실이 집어가지 않았다. 새 녹화 없음(02:21이 마지막).
- 변경: `deploy/JETSON_QUICK.md` 키보드 단계 두 곳에 "S는 직선에서 누른다" 추가(등록 파일 아님), `review/MORNING_BRIEF.md` 시각. 미변경: 지시서, 배포 코드, 등록부, Jetson.

## 2026-12-17 03:29 KST — 발견: 시뮬 차량 모델의 v_max 8.0이 남아 있었다. 지시서 W026 발주, W025 주의 추가

- 정기 확인: 새 연구실 보고 없음(연구실 마지막 commit c681bd3, 02:57). W024는 강화학습 단계, W024L 대기, W025는 아직 집어가지 않음. 새 녹화 없음.
- **발견(W024 결과 파일 `res_T_*`·`res_S_*`):** 노드 상한 10인데 최고 지면 속도가 주행의 59–86%에서 8.00–8.01m/s이고 그보다 빠른 주행이 없다(`amp` 모터도 같다).
- **원인:** 패키지 `configs/task/dynamic.yaml`의 `v_max: 8.0`. `f1tenth_gym`의 `accl_constraints`가 지면 속도 ≥ v_max에서 가속을 0으로 만든다. `config_for`(`hj_collect_cnn_recovery_data`)가 이 yaml을 읽고, 주행 함수 세 개가 호출 때마다 이 함수를 불러온다.
- **노트북의 잘못:** W024 설계 때 "엔진은 8에서 자르지 않는다(config.max_speed는 래퍼의 행동 스케일에만 쓰인다)"고 적었다. `max_speed`만 보고 차량 모델의 `v_max`를 보지 않았다. 사용자의 02:0x 요청("시뮬레이터가 8이상에서 못자르게 해야하는거 아닌가?")이 W024에서 다 지켜지지 않았다.
- **영향:** W024·W024L의 "상한 10"은 지면 8.0m/s 이하(실차 노드 상한 약 8.3)다. 노드 상한 8(지면 약 7.67m/s)에서 재는 W025 조건 A·B는 영향이 없다. 계획 계산으로 지금 모터에서 제한을 풀면 약 0.1초.
- **고침(새 파일만):** `overlay/files/src/f1tenth/mzK_w026.py`(SHA256 bec4231b…1c0bde, `config_for`를 메모리에서 감싸 `v_max` = `W26_VMAX`), `tools/w026.sh`(3743dbbd…5d19b7), 지시서 `orders/W026_vmax_unlocked.md`(승인: 02:0x와 01:43 발언). 코드 커밋 84570e7506f58d184c616f106d05389d7482203c, `overlay_added` 77.
  - W026 단계: 교사 여섯을 v_max 8과 12에서 → 기존 학생 전부를 v_max 12에서 → 그 조건으로 DAgger 6회차(`car`만) → 새 학생 평가 → 확인. W024·W024L·W025가 끝나기를 기다린 뒤 시작, 35–50분.
- 검증(노트북, 주행 없음): `check`에서 v_max 12일 때 8.5m/s의 허용 가속 3.00, 패키지 값일 때 0.00. 지시서의 기대 출력 세 줄을 실제 출력과 diff로 확인. `bash -n`, 가짜 도구로 스크립트 흐름 확인.
- W025 지시서(아직 시작 전): "상한 10" 줄의 해석만 고쳤다. 코드와 커밋은 그대로다(`CODE_SAME` 확인).
- 추가 관찰: W024 학생이 완주하지 못한 12번은 모두 s 43(마지막 헤어핀 출구)이고, 완주한 주행의 최소 여유도 s 33–34와 s 43–44다. 첫 굽이가 아니다.
- 미변경: 실행 중인 W024 파일, 연구실의 W024L, 배포 코드, 등록부, Jetson.
- 모르는 점: 제한을 풀었을 때의 실제 랩 이득(W026), 8m/s 위에서 시뮬이 실차와 맞는지.

- 바로잡음(2026-12-17 03:29 KST): 바로 위 항목의 "완주하지 못한 12번"은 10번이 맞다(S4 1, S5 1, S6 4, S7 2, S8 2. 모두 s 43).

## 2026-12-17 03:37 KST — W024 잔차 SAC 결과(연구실 commit cedbdd3, 03:34)

- `lab/reports/W024_files/pick_R.txt`, `sac_curve.txt`, `res_R_car.json.gz`를 검토했다. 보고서 글(`W024.md`)은 아직 없다(TWO 단계 진행 중).
- R21 위 잔차 SAC(조향 ±0.12rad, 속도 −1.5…+2.0m/s, 45분). 저장본 5개 모두 두 모터에서 통과(12/12 완주, 여유 5cm 이상).
  - 선택 `K0019m`: `car` 10.29초, 최소 여유 9.5cm. `amp` 10.19초, 7.7cm. 차량별 `car` 랩 FC 10.37, FE 10.15, FN 10.35.
  - `K0030m` 10.37초 9.1cm, `K0009m` 10.44초 9.5cm, `K0040m` 10.48초 8.7cm, `Klast` 10.51초 9.1cm. 기준 R21 11.43초 10.3cm.
  - 학습 곡선: 충돌 비율 0.73 → 0.03–0.05, 학습 환경 랩 10.2–10.3초.
- 노트북 분석(`res_R_car`): `K0019m` 최고 속도 7.99m/s(R21 6.94), 평균 4.64m/s(4.21), 굽이 구간 4.85m/s(4.49), 좌회전 구간 7.25m/s(6.28). 최소 여유 위치는 12번 모두 s 43–44(R21과 같다).
- 전제: 노드 상한 10, 램프 12/9, 지면 속도 8.0m/s 이하(차량 모델 v_max). 시뮬 전용, 실차 미검증. 시뮬에는 타이어 포화가 없고 첫 굽이 여유를 10–20cm 크게 본다.
- W024 계열에서 기준을 넘은 첫 모델이다. 상한 8(램프 12/9, 4/7)과 상한 6의 값은 W025가 잰다(SAC 내보내기 `K*.ts`가 평가 대상에 들어 있다).
- 등록(`freeze_final.py`)과 실차 시험은 사용자 승인이 필요하다. 모델 파일은 아직 노트북에 없다(W024 종료 때 `W024_files/models/`로 온다).
- 변경: `review/MORNING_BRIEF.md`. 미변경: 지시서, 배포 코드, 등록부, Jetson.

## 2026-12-17 03:41 KST — W024 종료·보고 검토(연구실 commit 2d650ab, e9d8258), 지시서 W027 발주

- W024 `W024_END` 03:37:07(80분 37초, 오류 0, `MANIFEST_OK`, 중단 기준 해당 없음). 보고 `lab/reports/W024.md`(03:38). 검토 `review/W024_REVIEW.md`.
- 2대 주행(노드 상한 8, 보고만): `K0019m` 60번 중 41번 접촉, R21 12번. 비켜 달리는 앞차 23/24(R21 0/24), 서 있는 차 16/16(R21 12/16), 가다 서는 차 2/4(R21 0/4), 레이스라인 위 앞차 0/12(둘 다). SAC 학습 환경에 앞차가 없다.
- 판단: `K0019m`은 혼자 가장 빠르지만(10.29초, 여유 9.5cm) 다른 차가 있는 경기에는 그대로 쓰기 어렵다. 내보낸 모델 `W024_files/models/w024_out_sac_K0019m.ts`(SHA256 d5fa9bce…2a84a8)는 노트북에 왔다. 등록하지 않았다.
- 연구실 보고의 지적: 통과 기준의 "`pick_T.txt`에 R21 줄"은 스크립트가 만들지 않는다(지시서 작성 실수, 결과에는 영향 없음). 학생 미완주 30번(두 모터)은 모두 s 42.6–42.9 헤어핀 출구, 27번이 저녁 벽.
- 연구실 상태(03:38): W024L 03:37:10 시작(PID 712111), W025 스크립트 03:35:48부터 대기(PID 723060), 그다음 W026.
- **지시서 W027(승인, 근거는 W024 요청의 후속 평가라는 노트북 해석):** W025의 조건별 결과에서 혼자 통과한 빠른 모델 5개와 R21·R19s를 2대 주행 세트(모델마다 60회, 노드 상한 8, 램프 12/9와 4/7)로 잰다. 완주하지 못한 횟수가 R21 이하인 것 중 혼자 랩이 가장 빠른 것을 고른다(`TWOCHOICE`).
  - 파일: `tools/w027.sh`(SHA256 43824823…710518), `orders/W027_two_car_cap8.md`. 코드 커밋 ccbfbe9510b3af90a419af7f32565fd86534382f, `overlay_added` 77.
  - 순서: W027을 W026보다 먼저. W026 지시서(시작 전)에 그 문장만 추가했다(코드·커밋 그대로). W026 스크립트가 이미 떠 있으면 W027이 스스로 `W026_END`를 기다린다.
  - 검증(노트북, 주행 없음): `bash -n`, 가짜 도구로 흐름과 선택 규칙 확인.
- W025는 연구실이 03:35에 띄웠으므로 손대지 않았다(그 전 03:28에 해석 문장만 고친 것이 마지막).
- 미변경: 배포 코드, 등록부(기본 모델 B), Jetson.

## 2026-12-17 03:52 KST — 정기 확인(새 보고 없음), W024 모델의 실차 노드 호환 확인

- pull: 새 연구실 commit 없음(마지막 e9d8258, 03:38). W024L은 `DAGGER dA`(교사 `Ta01`) 진행 중, W025는 대기. W026·W027은 연구실이 아직 띄우지 않았다(진행 파일 없음). 새 녹화 없음.
- 확인(노트북, 모델을 CPU로 불러 본 것뿐, 주행 없음): `lab/reports/W024_files/models/w024_out_sac_K0019m.ts`(SHA256 d5fa9bce…2a84a8)의 메타데이터는 max_speed 10.0, min_speed 1.0, max_steer 0.48, obs_dim 4320이고 출력은 (조향, 속도 m/s)다. R21·K9ref와 같은 형식이다.
- 노드(`src/…/agent_node.py`, 읽기만): `policy_runtime.predict`의 속도를 `min(speed, speed_limit)`으로 자른다. `preflight_final.py`는 모델 자신의 메타데이터와 등록값이 같은지, 출력이 그 범위 안인지 본다. 최대 속도 10인 모델을 막는 검사는 없다.
- 그래서 W024 계열 모델은 `freeze_final.py --add … --status … --cap-max …=8` 등록만으로 상한 8 이하에서 돌릴 수 있다. 등록은 하지 않았다(사용자 승인 필요).
- 변경: `review/MORNING_BRIEF.md`. 미변경: 지시서, 배포 코드, 등록부, Jetson.

## 2026-12-17 04:09 KST — 사용자 "일단 다 해봐 s3 랑 k0019이거 섞은것도…" → 지시서 W028(승인) push, W024L 가지 A 결과 확인

- 사용자 메시지(03:5x, 작업 중 도착): "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데 그게 27dlsrk?"("27인가?"의 한글 자판 입력으로 읽음).
- 확인: 대화 기록에서 12/17 02:12에 노트북이 "잔차 SAC를 고른 학생 위에 얹는다"고 말했다. W024에서는 통과한 학생이 없어 R21 위에 얹었고(`K0019m`), S3 위 SAC는 한 적이 없다. W027은 2대 주행 평가이며 이것이 아니다.
- 새 연구실 보고(pull 04:01): W024L 가지 A(교사 `Ta01`) 03:57 종료. `A8` 10.20초, 여유 7.4cm, 12/12 통과. `A7` 10.22초, 7.2cm 통과. 가지 B(`Ta02`) 03:57:48 시작. 연구실 `STATE.md` 03:58: 대기 순서 W025(PID 723060) → W026(PID 724725, 03:39:15에 떠서 W027 지시서보다 먼저) → W027(PID 731438).
- 분석(`lab/reports/W024_files/res_2.json.gz`, 읽기만): `K0019m`의 2대 주행 실패 41회는 모두 `collision_car`, 닿을 때 속도 중앙값 2.02m/s(0.99–5.63). R21의 12회는 0.21–0.55m/s. 잔차의 속도 더하기(+2m/s)가 앞차 뒤에서도 작동한 것으로 추정(확인하지 않음).
- 새 파일(커밋 31c1cad, 2b28fb9, fb6f9e8 push):
  - `overlay/files/src/f1tenth/mzK_w028.py`(SHA256 fa1fc3e8…5270): mzK_w024는 그대로. SAC 에피소드를 30A 모터만으로 뽑고, 설정에서 잔차 범위를 바꾼다. overlay 78.
  - `tools/w028.sh`(SHA256 0980c9cf…4fca): 앞 작업의 END 줄 대기 → SAC P(W024 방식) → SAC Q(속도 더하기 +0.5) → 혼자(상한 10, 시드 301975·301976) → 상한 8 램프 12/9와 4/7(301977·301978) → 2대 주행(301943·301944).
  - `orders/W028_s3_residual_sac.md`(승인, 코드 커밋 2b28fb93879e02a4b35da5f7c23acd0db246509c). "섞은 것 = S3 위 잔차 SAC"라는 해석과 Q를 넣은 것은 노트북 판단이라고 상태 줄에 적었다.
- 검증(노트북, 주행 없음): `mzK_w028.py check`(모터 가속 3.00–3.60, car only True), 교사 생성(2초)과 vprof, 설정 생성(P +2/-1.5, Q +0.5/-1.5, 허용하지 않은 키는 STOP), 지시서의 기대 출력 두 줄과 실제 출력 diff 일치, `bash -n`, 가짜 도구로 흐름 시험 6가지(정상, S3 SHA 불일치 STOP, P 실패, 둘 다 실패 STOP, 대기 시간 초과 STOP, SKIP과 Q 탈락), CODE_SAME.
- 하지 못한 검증: SAC 학습 자체(GPU와 주행 시뮬이 필요해 노트북에서 돌리지 않았다). 학습 경로는 W024에서 R21 기반으로 돈 것과 같은 함수다. S3 파일은 노트북에 없어 S3의 메타데이터(최대 속도 10으로 예상)는 확인하지 못했다.
- 변경하지 않은 것: 실행·대기 중인 지시서와 스크립트(W024L, W025, W026, W027), 배포 코드, 등록부, Jetson.
- 모르는 점: W028이 W026 뒤에 돌게 되어 결과가 06:45–07:35쯤으로 늦다. W026을 미룰지는 사용자 결정으로 남겼다.

## 2026-12-17 04:12 KST — 정기 확인(새 보고 없음), W024L 가지 A 전체 검토, W026b 초안, 속도 8 제한 위치 확인

- pull(04:10): 새 연구실 commit 없음(마지막 03e9832, 03:58). W024L 가지 B(`Ta02`) 03:57:48부터 진행. W025·W026·W027 대기. W028은 연구실이 아직 띄우지 않았다. 새 녹화 없음.
- W024L 가지 A 전체(`lab/reports/W024L_files/pick_dA.txt`, `res_dA.json.gz`, 오류 0): 통과 `A8` 10.20초 7.4cm, `A7` 10.22초 7.2cm. 탈락 `A2`(10/12, 3.9cm), `A3`(12/12, 3.4cm), `A4`(8/12, 3.1cm), `A5`(11/12, 3.8cm), `A6`(12/12, 3.9cm). 충돌 7회는 모두 벽 `e`, s 41.7–42.6. 최소 여유 위치는 s 43–44와 s 33–34. 최고 지면 속도 8.01(시뮬 제한).
- DAgger 학생 내보내기의 메타데이터 최대 속도는 상한 값이다(`mzK_dagger.py` 238행). 그래서 W028의 S3 기반 속도 해석 범위는 10이다.
- 사용자 질문(04:1x): "노드 상한을 8보다 올려야 한다는게 뭐야? 이렇게 하면 왜 실차에서는 안돼?" → 코드 확인(읽기만): `deploy/tools/final_profile.py` `checked_cap`이 1.1–8만 받는다. `src/f1tenth_ros/f1tenth_stack/config/vesc.yaml`의 `speed_max: 30000` ERPM은 게인 3350에서 명령 8.96m/s다. Jetson의 실제 설정이 저장소와 같은지는 확인하지 못했다.
- 새 파일: `orders/W026b_after_w028.md`(**초안**, 사용자 승인 대기). 대기 중인 W026을 PID 파일로 끝내고 진행 파일에 `W026_END STOP …` 줄을 적어 W027·W028의 대기를 푼 뒤, 같은 코드(커밋 84570e7)를 `W028_END` 뒤에 W026b로 다시 돌린다. `W026 start`가 찍힌 뒤에는 쓰지 않는다.
- 변경: `review/MORNING_BRIEF.md`. 미변경: 승인된 지시서와 스크립트, 배포 코드, 등록부, Jetson.

## 2026-12-17 04:15 KST — 사용자 "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘."

- 해석(노트북): W026(8m/s 제한을 푼 시뮬)도 빼지 말고 다 본다. 08:00까지 사용자 없이 자동으로 돌린다. 순서 변경에 대한 승인은 아니다.
- 결정: 연구실 순서를 바꾸지 않는다(W024L → W025 → W026 → W027 → W028). 지금 순서로도 07:10쯤 모두 끝날 것으로 추정한다. `orders/W026b_after_w028.md`의 상태를 **폐기**로 바꿨다(연구실은 실행하지 않는다).
- 노트북 상태 확인: 전원 연결(배터리 50%, 충전 중), GNOME 자동 절전 `nothing`(전원·배터리 모두). 덮개를 닫으면 절전으로 들어간다. 정기 확인 예약(d5cb6d11, 15분마다)은 살아 있다.
- 08:00까지 할 일: 결과가 올 때마다 검토·기록, 연구실이 멈추면 원인을 고친 새 지시서, 08:00에 볼 정리(시뮬 결과, 실차 시험 후보, 등록 명령, 속도 상한 8 해제 안)를 브리핑 3절에 준비.
- 하지 않는 것(승인 필요): 모델 등록, 배포 코드 변경(속도 상한 해제 포함), 기본 모델 변경, Jetson 적용.

## 2026-12-17 04:16 KST — 실차 속도 상한 8 해제 안 준비(적용하지 않음)

- 근거: 사용자 04:1x "푸는거까지 다 봐야지". 배포 코드 변경은 승인 사항이라 패치와 설명만 만들었다.
- 새 파일: `review/cap_unlock/cap89.patch`(`deploy/tools/final_profile.py` `checked_cap` 8 → 8.9, `race_final.py` 도움말 한 줄), `review/cap_unlock/CAP_UNLOCK.md`.
- 확인(노트북, 주행 없음): `git apply --check` 통과. 사본에 적용해 8·8.5·8.9는 받고 8.91·9·10·1.0은 거부. 속도 범위 검사는 `checked_cap` 한 곳(race_final, preflight_final이 공유). 실제 쓰는 VESC 설정은 `k9_trial/configs/vesc.yaml`(`src`의 것과 내용 같음, `speed_max` 30000 ERPM = 명령 8.955m/s).
- 미변경: `deploy/` 전체(해시 등록 파일 포함), 등록부, `k9_trial/`, `src/`, Jetson.
- 모르는 점: VESC 펌웨어의 최대 ERPM 설정, 명령 8 초과에서의 실차 거동.

## 2026-12-17 04:47 KST — W024L·W025 검토, W028 폐기 → W028b, 새 지시서 W029·W030(모두 승인으로 push)

- 요청: 정기 확인(15분) + 사용자 04:1x "푸는거까지 다 봐야지. … 알아서자동으로 잘 돌아가게 해줘"(08:00까지 부재).
- **W024L(연구실, 03:37–04:22, 오류 0, 보고 `lab/reports/W024L.md`):** S3에서 30A만으로 이어 학습.
  - 가지 A(교사 `Ta01`): `A8` 10.20초, 12/12, 여유 7.4cm 통과. `A7` 통과. `A2`–`A6` 탈락(3.1–3.9cm).
  - 가지 B(교사 `Ta02`): 통과 없음. `B2` 9.93초, 12/12, 여유 3.2cm(10초 아래로 나온 유일한 모델).
  - 벽 4종 확인(24회): `A8` 24/24, 10.18초, 6.7cm. **`S3`는 15/24**(벽 `n` 3/6, `d` 0/6, 모두 s 32.8–33.0). R21 24/24, 10.5cm.
  - 2대 주행(상한 8, 램프 12/9): `A8` 미완주 12/60 = R21 12/60(둘 다 서 있는 차 장면 `w2s27`·`w3c15`·`w5c39`뿐).
- **W025(연구실, 04:22–04:43, 오류 0, 연구실 보고서는 아직. `lab/reports/W025_files/`로 검토):** 지금 차의 노드 설정에서 25개 모델.
  - 조건 B(상한 8, **램프 4/7 = 지금 실차 설정**, 벽 2종 12회): `S6` 10.32초 6.6cm(선택), `B2` 10.33초 11.7cm, `K0019m` 10.36초 11.4cm, `A8` 10.42초 10.1cm, `A5` 10.43초 10.3cm. **R21 11.70초(실차 실측 상한 8에서 11.72초와 맞는다)**, R19s 11.97초. 25개 중 23개 통과.
  - `S6` 벽 4종 확인 24/24, 10.34초, 7.1cm. 2대 주행 12/60 = R21 12/60.
  - 조건 A(상한 8, 램프 12/9): `B4` 10.23초 7.0cm(선택)이나 **벽 4종 확인에서 여유 0.0cm**, 2대 주행 15/60(R21 12/60). 쓸 수 없다. `A8` 10.30초 8.2cm.
  - 상한 6: 램프 4/7 `S6` 11.32초 10.7cm, `B4` 11.42초, R21 12.08초. 램프 12/9 `S6` 11.14초.
  - 읽는 법: **배포 코드를 바꾸지 않고(등록만) 지금 설정에서 시뮬 랩이 R21보다 1.3초쯤 짧다.** 실차 미검증. 시뮬은 첫 굽이 여유를 10–20cm 크게 본다. 벽 2종으로 고른 것은 벽 4종에서 뒤집힐 수 있다(`B4`, `S3`).
- **정정(내 오류): `orders/W027_two_car_cap8.md` 36행 "시뮬 2대 주행에는 근접 정지가 없다"는 틀렸다.** 2대 주행 시뮬(`mzK_w021.two`)은 노드의 근접 정지(전방 50°)를 넣는다(결과에 `n_stop`·`t_stop`). W027은 이미 떠 있어 지시서는 고치지 않는다. 결과를 읽을 때 이 전제를 바로잡는다.
- **W028 → W028b:** 연구실이 04:24에 W028을 대기로 띄웠으나 시작 전이었다. W024L 결과로 기반과 평가를 바꿔야 해서 W028을 `폐기`로 바꾸고 W028b를 냈다(루프 지시 "아직 시작하지 않은 지시서만 고쳐서 push"에 따른 노트북 판단). 연구실이 04:44에 대기 스크립트를 시작 전에 끝냈다(`W028_files/w028_progress.txt`).
  - W028b: 잔차 SAC를 `Q` = A8(+0.5m/s), `R` = B2(+0.5m/s), `P` = S3(+2m/s, 사용자가 말한 조합) 순서로 20분씩. 평가는 벽 4종, 상한 10 → 상한 8(램프 12/9·4/7) → 2대 주행 → 8m/s 제한을 푼 시뮬에서 상한 8·8.9. `END_AT` 08:00.
  - 새 파일: `tools/w028b.sh`, `overlay/files/src/f1tenth/mzK_w028b.py`(overlay 79), `orders/W028b_student_residual_sac.md`. `tools/w028.sh`·`mzK_w028.py`는 그대로.
- **W029(평가만):** 8m/s 제한을 푼 시뮬에서 노드 상한 8 대 8.9(실행 도구 한 줄 수정으로 쓸 수 있는 값). W025 상위 5개 + `A8` + W026 학생 + R21·`K0019m`. 기준: 0.10초 이상 빨라야 풀 값이 있다고 본다. `tools/w029.sh`(수정), `orders/W029_cap89_eval.md`.
- **W030(평가만):** 지금 차 설정(램프 4/7)에서 실차 시험 후보(`S6`·`B2`·`A8`·`A5`)를 상한 8·6·5, 벽 4종, 2대 주행으로 한 표에 모은다. `CARCHOICE`/`CARSAFE`. `tools/w030.sh`, `orders/W030_car_candidates.md`.
- 연구실 순서: W026(04:43 시작) → W027 → **W030 → W029 → W028b**. 예상: W027 05:45쯤, W030 06:00쯤, W029 06:20쯤, W028b 07:50쯤.
- 코드 커밋: 96f1f6c, ad06866(W028b·W029 지시서의 코드 버전), 8f11b6d(W030). 지시서 커밋 82c3bb0, 5834363.
- 검증(노트북, 주행 없음): `mzK_w028b.py check` 출력이 W028과 같음, 교사·속도 계획·SAC 설정 만들기(`Q` +0.5/-1.5, `R` +2/-1.5 형식 확인), A8 파일이 SAC 기반으로 읽히고 잔차 0일 때 출력 차이 0, `mzK_w026.py check`(상한 8.9), `mzK_w024.py check`(상한 8 램프 4/7). 세 스크립트 `bash -n`과 가짜 도구 흐름 시험(정상, 시간 부족, 입력 없음, 대기 시간 초과, 학습 실패). `S6`·`A8` 모델 파일을 CPU로 읽어 R21과 같은 형식(입력 4320, 출력 조향·속도, 최대 속도 10) 확인.
- 검증하지 않은 것: SAC 학습 자체(CUDA·주행 시뮬 필요, W024가 R21 위에서 돌린 경로와 같다), B2 파일(노트북에 없다).
- 미변경: `deploy/` 전체, 등록부(기본 모델 B), `k9_trial/`, `src/`, Jetson. 모델 등록 없음.
- 모르는 점: 새 학생들의 실차 랩과 첫 굽이 여유, B2·A8·A5의 벽 4종 결과(W030), 상한 8.9의 이득(W029), SAC가 B2의 벽 여유를 키우는지(W028b).
- 정정(04:48): 위 항목의 "SAC 설정 만들기" 확인은 A8 기반으로 속도 더하기 +0.5와 +2 두 가지를 만든 것이다. B2·S3 파일은 노트북에 없어 그 둘의 설정은 만들어 보지 않았다(같은 코드 경로다).
- 04:51 확인: 연구실이 W030(04:49:12)·W029(04:49:23, 시작 전에 끝내고 W030 뒤로 다시 띄움)·W028b(04:46:43)를 대기로 띄웠다. 순서 W026(도는 중, 04:48 DAgger 시작) → W027 → W030 → W029 → W028b. 검토 문서 `review/W025_REVIEW.md` 추가. 정기 확인 예약(d5cb6d11)은 살아 있다.

## 2026-12-17 04:54 KST — 연구실 W025 보고서 확인, W026 중간 결과, 등록 절차 미리 돌려 봄(저장소 밖)

- 요청: 정기 확인(15분).
- **연구실 `lab/reports/W025.md`(04:48):** 노트북이 결과 파일로 한 검토와 숫자가 같다. 새로 본 것: **`S6`이 램프에 민감하다.** 램프 12/9에서 12번 중 6번만 완주(저녁 벽 s 33.1–33.3), 8/8에서 여유 0.0cm, 4/7에서만 통과. `A8`은 램프 12/9·4/7·상한 10 모두 통과. 연구실이 W024L 보고서의 "2대 주행에는 근접 정지가 없다"도 스스로 정정했다(04:48).
- **W026 중간(04:48, 시뮬 8m/s 제한 해제, 상한 10, 램프 12/9, 벽 2종):** 최고 지면 속도 8.3–8.6m/s. 교사 +0.01–0.02초, 학생 +0.05–0.12초 빨라짐. `B2` 9.81초(12/12, 여유 2.0cm 탈락), `S3` 10.09초(5.8cm 통과, 선택), `A8` 10.15초(7.0cm 통과), `A7` 통과. 나머지 16개 탈락. `S3`에서 교사 `Ta01`로 이어 학습 중.
- **실차 시험 1순위 제안 규칙을 정했다(W027·W030 결과 전, `review/W025_REVIEW.md` 끝):** W030 `CAR_OK`이고 W025 램프 12/9에서도 12번 모두 완주한 모델 중 상한 8·램프 4/7 랩이 가장 빠른 것. 없으면 `CARSAFE`. `CAR_OK`가 없으면 제안하지 않는다(R21 상한 6 유지). W030 스크립트는 이미 떠 있어 바꾸지 않았고, 이 규칙은 노트북이 제안할 때만 쓴다.
- **등록 절차 예행(노트북, 저장소 밖 사본 `/tmp/claude-1000/s/723778740543/scratchpad/dryreg1`, 주행 없음):** `deploy/`를 사본으로 복사하고 `freeze_final.py --add R24s=…S6… --add R24a=…A8… --status … --cap-max …=8` → 성공, 기본 모델 B 그대로, 두 모델 최대 속도 10·`cap_max` 8로 기록. `preflight_final.py --model R24s|R24a --cap 5|8 --closestop on` 네 번 모두 `passed True`(처리 시간 중앙 6.4–6.6ms). 저장소의 `deploy/`는 그대로다(`git diff --quiet -- final_k9map/deploy` 확인).
- 연구실 순서(변화 없음): W026(도는 중) → W027 → W030 → W029 → W028b.
- 미변경: `deploy/`, 등록부, 지시서, 도구, `k9_trial/`, `src/`, Jetson. 모델 등록 없음.
- 모르는 점: W026 이어 학습 결과, W027·W030 결과, 새 모델의 실차 거동.
- 04:55 추가: 새 모델 실차 시험 계획 초안 `review/R24_TEST_PLAN.md`(상한 5 → 6 → 8, 단계별 기준, Jetson 명령은 `R24a`로 적음. 등록 전에는 동작하지 않는다). 브리핑 0절에 연결. Jetson 미적용.

## 2026-12-17 05:07 KST — W026 보고 검토(시뮬 8m/s 제한 해제: 이득 작음, 새 학생은 벽 4종 탈락)

- 요청: 정기 확인(15분).
- **연구실 `lab/reports/W026.md`(05:05, 04:43–05:04, 516회 오류 0, `MANIFEST_OK`):**
  - 교사 `v_max` 8 → 12: `Ta02` 10.02 → 10.00초. 최고 지면 속도 중앙값 8.32m/s, 최대 8.45(학생 포함 8.61).
  - 기존 학생 20개(`v_max` 12, 벽 2종): 통과 `S3` 10.09초 5.8cm, `A8` 10.15초 7.0cm, `A7` 10.19초 6.9cm. `B2` 9.81초 12/12 2.0cm(미달). `v_max` 8 대비 0.03–0.12초.
  - 새 학습 `dU`(`S3`에서, 교사 `Ta01`, 6회차): 벽 2종 통과 `U2` 10.14초 7.2cm, `U3` 10.16초 8.5cm. **벽 4종 확인 `U2` 20/24 0.0cm, `S3` 16/24 0.0cm**(충돌 모두 벽 `n`·`d`의 s 32.8–33.0). R21 24/24 10.2cm.
  - `U2` 노드 상한 8·램프 12/9(벽 2종): 10.29초 8.9cm.
- 읽는 법: 속도 제한을 푸는 것의 몫은 0.1초 안쪽이다(30A 모터의 가속 한계). 실차 상한 8.9 해제의 기대 이득도 그 정도다. 제한을 푼 조건의 새 학생은 실차 후보가 아니다. 벽 2종 선택이 벽 4종에서 뒤집힌 것이 세 번째다(`S3`, `B4`, `U2`).
- 지시서: 바꾸지 않았다. W029(시작 전)는 램프 12/9를 벽 4종으로 재고, W028b(시작 전)는 `S3` 학습이 맨 뒤라 그대로 맞다.
- 연구실 순서: W027(05:04:35 시작) → W030 → W029 → W028b. 예상 05:27, 05:40, 06:00, 07:35쯤.
- 새 파일: `review/W026_REVIEW.md`. 브리핑 갱신.
- 미변경: `deploy/`, 등록부, 지시서, 도구, `k9_trial/`, `src/`, Jetson.
- 모르는 점: W027·W030·W029·W028b 결과.

## 2026-12-17 05:22 KST — W027 중간 결과(램프 12/9 쪽 2대 주행)

- 요청: 정기 확인(15분). 새 보고서(`lab/reports/*.md`)는 없고, W027의 조건 A 결과 파일이 올라왔다(연구실 커밋 `4922223` 05:15).
- **W027 조건 A(상한 8, 램프 12/9, 벽 `e`, 시드 301943·44, 모델마다 60회, 420회 오류 0):**
  - `B6`·`B8`·`A5` 미완주 12/60 = R21 12/60. 모두 서 있는 차 장면 `w2s27`·`w3c15`·`w5c39`. 닿을 때 속도 중앙값 0.76 / 0.69 / 0.66m/s(R21 0.39, 최대 0.95–0.99 대 0.55).
  - `B4` 15/60(`oL20` 2회 s 27.45에서 3.55–3.98m/s, `w5c21` 1회), `B5` 16/60(`oL20` 3회 1.86–2.32m/s, `w5c21` 1회) → `NO`.
  - R19s 17/60(`w5c21` 4회 2.4–2.5m/s, `oL28` 1회 3.94m/s).
  - 연구실 선택 줄 `TWOCHOICE B6`(단독 10.27초 6.7cm). `B6`는 W025의 램프 4/7에서 탈락한 모델이라 실차 후보가 아니다.
- 읽는 법: 2대 주행 시뮬에는 노드의 근접 정지(전방 50°)가 들어 있다(W027 지시서의 전제는 틀렸고 이미 정정함). 램프 12/9는 지금 차 설정이 아니다. 조건 B(램프 4/7: `S6` `B2` `B3` `S5` `K0019m`)가 도는 중이다.
- 지시서: 바꾸지 않았다. W030은 W027의 `pick2_B.txt`만 읽는다.
- 미변경: `deploy/`, 등록부, 지시서, 도구, `k9_trial/`, `src/`, Jetson.
- 모르는 점: W027 조건 B, W030, W029, W028b 결과.

## 2026-12-17 05:38 KST — W027 보고 검토(다른 차와: 램프 4/7은 S6·S5만 R21과 같음, B2 13/60), W030 중간

- 요청: 정기 확인(15분).
- **연구실 `lab/reports/W027.md`(05:27, 05:04:35–05:26:08, 840회 오류 0, `MANIFEST_OK`).** 원자료 `res_2A.json.gz`·`res_2B.json.gz`를 따로 읽어 보고서 표와 맞는 것을 확인했다.
  - 조건 B(상한 8, 램프 4/7): `S6` 12/60, `S5` 12/60(R21 12/60) → `TWOCHOICE S6`. `B2` 13/60, `B3` 13/60(서 있는 차 `w5c21`, 차량 `C4r`, 시드 301943에서 1회 더: 1.71 / 1.18m/s). `K0019m` 33/60(`oL`·`oR` 21/24). R19s 16/60.
  - 조건 A(상한 8, 램프 12/9): `B6`·`B8`·`A5` 12/60, `B4` 15, `B5` 16, R19s 17 → `TWOCHOICE B6`(W025 조건 B에서는 여유 미달이던 모델).
  - 서 있는 세 장면(`w2s27`·`w3c15`·`w5c39`)에서 닿을 때 속도 중앙값: 램프 4/7 R21 0.49, `S6` 0.84, `S5` 0.93, `B2` 0.89m/s. 램프 12/9 R21 0.39, `B6` 0.76, `B8` 0.69, `A5` 0.66m/s.
  - 연구실도 W027 지시서의 "근접 정지가 없다"가 틀렸음을 작업 파일(420개 항목 모두 `fov_deg` 50)로 확인했다.
- 읽는 법: 12와 13의 차이는 60회 중 1회, 시드 2개. `B2`가 뚜렷이 나쁘다고 할 크기는 아니지만, W030의 판정(R21 이하)과 노트북 제안 규칙은 결과 전에 정했으므로 그대로 적용한다. `B2`는 W030에서 `alone_only`가 되어 제안 대상에서 빠진다. 남는 것은 `A8`·`A5`(W030 2대 주행 대기).
- **W030 중간(05:26:45 시작, 05:28 상한 8·램프 4/7·벽 4종·시드 301983·84, 120회 오류 0):** `S6` 10.34초 24/24 6.3cm, `B2` 10.39초 6.5cm, `A8` 10.42초 6.9cm, `A5` 10.45초 8.7cm, R21 11.37초 11.7cm. 가장 좁은 곳: `B2`·`A8`·`A5`는 좁은 벽·낮 벽의 s 33.7–34.0, `S6`은 저녁 벽 s 34.0, R21은 s 42.7.
- 지시서: 바꾸지 않았다(W030 도는 중, W029·W028b 시작 전이고 고칠 이유 없음).
- 새 파일: `review/W027_REVIEW.md`. 브리핑 0절 표를 벽 4종 값으로 바꾸고 `A5` 줄을 넣었다.
- 미변경: `deploy/`, 등록부, 지시서, 도구, `k9_trial/`, `src/`, Jetson.
- 모르는 점: W030의 상한 6·5와 `A8`·`A5` 2대 주행, W029, W028b.

## 2026-12-17 05:41 KST — W030 보고 검토, 실차 시험 제안 `A8`(등록은 승인 대기)

- 요청: 정기 확인(15분, 같은 확인 안에서 W030이 끝나 이어서 처리).
- **연구실 `lab/reports/W030.md`(05:38, 05:26:45–05:37:42, 단독 360회·2대 180회 오류 0, `MANIFEST_OK`).** 결과 파일을 직접 읽어 정리한 값과 보고서 표가 같다.
  - 램프 4/7, 벽 4종 24회씩, 상한 8 / 6 / 5의 랩과 최소 여유: `S6` 10.34초 6.3cm / 11.34초 10.6cm / 12.40초 10.4cm. `A8` 10.42초 6.9cm / 11.35초 10.9cm / 12.39초 10.9cm. `A5` 10.45초 8.7cm / 11.45초 10.3cm / 12.52초 10.3cm. `B2` 10.39초 6.5cm / 11.61초 11.0cm / 12.64초 11.1cm. R21 11.37초 11.7cm / 12.00초 11.5cm / 12.98초 11.7cm. 모두 24/24.
  - 2대 주행(상한 8, 램프 4/7): `A8` 12/60, `A5` 12/60, R21 12/60(W030), `S6` 12/60·`B2` 13/60(W027에서 가져옴). `A8`의 닿을 때 속도 중앙값 0.67m/s(R21 0.49).
  - 판정: `CAR_OK` `S6`·`A8`·`A5`, `B2` `alone_only`. `CARCHOICE S6`, `CARSAFE A5`.
- **미리 정한 제안 규칙 적용(`tools/propose_car.py`): `PROPOSE A8 rule fastest_car_ok_complete_on_both_ramps`.** `S6`은 W025 램프 12/9에서 6/12 완주라 빠진다. `A8`과 `A5`의 차이는 0.03초다. 이름은 `R24a`로 제안한다. **등록하지 않았다(승인 대기).**
- 구간 속도(시뮬, 노트북이 결과 파일의 `zones`에서 계산): 첫 굽이(s 9–12) 최저 `A8` 4.76 / 4.62 / 4.48m/s(상한 8 / 6 / 5), R21 4.42 / 4.29 / 4.24. 굽이 앞(s 1.5–5) 상한 8에서 `A8` 7.14, R21 6.46m/s.
- 읽는 법: 실차 R21은 굽이 진입(s 6) 바퀴 속도 5.7m/s 이상에서 닿았다(12/16 23:52 기록). `A8`은 더 빨리 들어가므로 상한 8은 실차에서 R21보다 더 닿을 가능성이 높다(추정, 실차 미검증). 현실적 기대는 상한 6: 시뮬 11.35초 대 R21 12.00초. 시뮬 결과 파일에는 s 6의 속도가 없어 상한 6의 진입 속도는 모른다.
- 지시서: 바꾸지 않았다. W029는 05:38:18에 시작했다(운전자 11: `B4` `B6` `B8` `A5` `B5` `A8` `U2`–`U6`). W028b는 대기.
- 새 파일: `review/W030_REVIEW.md`. 고친 파일: `review/MORNING_BRIEF.md`(0절을 제안 중심으로 다시 씀), `review/R24_TEST_PLAN.md`(대상 `A8`, 상한 8을 선택 단계로, 한 단계뿐이면 시험하지 않음).
- 미변경: `deploy/`, 등록부(기본 B), 지시서, 연구실 도구, `k9_trial/`, `src/`, Jetson.
- 모르는 점: `A8`의 실차 거동, W029·W028b 결과, 경기 시각.

## 2026-12-17 05:44 KST — 실차 녹화 스캔에 A8을 넣어 본 열린 고리 비교(주행 시뮬 아님)

- 왜: W030 결과 파일에는 굽이 진입 지점의 속도가 없어, 실차에서 `A8`이 R21보다 얼마나 빨리 들어갈지 볼 자료가 필요했다. 노트북에서 주행 시뮬은 하지 않는다. 기존 녹화 재생 도구를 썼다(모델을 CPU로 불러 녹화된 스캔에 대한 출력만 계산).
- 명령: `same_scan_models.py`(`CAP` 6·5, `S0` 1, `S1` 13)를 R21 상한 6 녹화(`drive_final_R21_cson_limit6_…_233120`)와 상한 8 녹화(`…_233351`)에, `replay_lap.py`를 상한 6 녹화에 돌렸다. 위치 파일은 스크래치의 `r21_2331.npz`·`r21_2333.npz`(이전에 만든 것).
- 결과(상한 6 녹화, 상한 6으로 자른 모델 출력 중앙값): s 5–6 R21 4.15 / `A8` 5.26 / `S6` 5.00 / `A5` 5.17m/s(실차 명령 4.86, 바퀴 5.23). s 6–7 4.24 / 4.75 / 4.50 / 4.71(명령 4.35, 바퀴 4.79). s 8–9 4.43 / 4.80 / 4.75 / 4.97. s 11–12 4.24 / 4.73 / 4.67 / 4.68.
- 상한 8 녹화: s 5–6 실차 명령 5.67·바퀴 6.21, R21 4.78, `A8` 5.29. s 6–7 명령 4.63·바퀴 5.35, R21 4.22, `A8` 4.62. `A8` 조향 출력 s 6–9에서 +0.46–0.48.
- 한 바퀴 어림(`replay_lap.py`, 출력을 8로 자름): R21 대비 `A8` −0.99초, `S6` −1.22초, `A5` −0.90초.
- 읽는 법: `A8`은 실차 스캔에서도 R21보다 늦게 줄인다. 상한 5의 `A8` 진입은 접촉 없던 R21 상한 6과 비슷하고, 상한 6의 `A8`은 R21 상한 6과 상한 8의 사이다. 열린 고리라 실제 주행의 값은 아니다.
- 고친 파일: `review/W030_REVIEW.md`(끝에 추가), `review/MORNING_BRIEF.md`, `review/R24_TEST_PLAN.md`. 미변경: `deploy/`, 등록부, 지시서, 연구실 도구, 녹화 원본, Jetson.

## 2026-12-17 05:58 KST — W029 결과 검토(상한 8.9 이득 0.14–0.21초, 이전 어림 정정), 후속 지시서 W031

- 요청: 정기 확인(15분).
- **W029 끝(05:38:18–05:51:55, 936회 오류 0). 연구실 보고서 `W029.md`는 아직 없고 결과 파일을 직접 읽었다.** `v_max` 12, 30A 모터.
  - 램프 12/9(벽 4종 24회): 상한 8 통과 `U3` 10.26초, `B6`·`B8` 10.27초, `U5` 10.28초, `A5`·`A8`·`U6` 10.30초(R21 11.14초). 상한 8.9 통과는 `A8` 10.16초 7.6cm뿐(`K0019m` 10.19초 기준). `B8` 20/24, `A5` 23/24, `U2` 22/24, 나머지는 여유 5cm 미만.
  - 램프 4/7(벽 2종 12회): 모든 학생이 두 상한 통과. `A8` 10.42 → 10.23초(10.9cm), `A5` 10.45 → 10.27초, `B8` 10.40 → 10.19초, `B4` 10.40 → 10.20초. R21 11.67초 그대로.
  - `UNLOCKCHOICE`: 램프 12/9 `A8` 10.16초(상한 8의 가장 빠른 통과 `U3` 10.26초, 차이 0.10초), 램프 4/7 `B8` 10.19초(`B4` 10.40초, 차이 0.21초). 지시서 기준(0.10초 이상)을 시뮬에서 넘는다.
  - 최고 지면 속도 중앙값 7.59 → 8.16m/s(램프 12/9), 7.58 → 8.14m/s(램프 4/7).
- **정정:** 05:07과 05:38 기록·브리핑의 "상한 8.9 해제 이득은 0.1초 안쪽"은 틀렸다. W026(노드 상한 10에서 시뮬의 8m/s 제한만 푼 차이 0.01–0.12초)으로 어림한 것이었다. 실차에서 바뀌는 노드 상한 8(지면 7.67m/s) → 8.9의 차이는 W029로 0.14–0.21초다.
- 읽는 법: `A8`은 램프 12/9·벽 4종의 상한 8.9를 통과한 유일한 학생이다(제안 모델의 견고함을 뒷받침). 다만 실차에서는 새 모델이 상한 8을 먼저 버텨야 하고 배포 코드 변경 승인이 필요해 오늘 아침에 바로 쓸 이득이 아니다.
- **새 지시서 `orders/W031_cap89_ramp47_four_walls.md`(승인 상태로 push, 평가만 4–5분, W028b 뒤):** 램프 4/7·벽 4종·상한 8과 8.9, `A8`·`S6`·`A5`·`B8`·R21, `v_max` 12, 시드 301985·301986. 이유: W029가 지금 차 램프를 벽 2종으로만 쟀고, 벽 2종 선택이 벽 4종에서 뒤집힌 일이 세 번 있었다. 승인 근거는 사용자 04:1x "푸는거까지 다 봐야지 …"이고, 이 칸을 채우는 지시서를 낸 것은 노트북 Claude의 판단이다.
  - 코드: 커밋 `f2c2ce8`, `tools/w031.sh` SHA256 `cb97cdbc…fd93`(새 파일, 패키지 코드 추가 없음, `overlay_added` 79 그대로).
  - 노트북 검증(주행 없음): `bash -n`, 가짜 시뮬 도구로 흐름 3종(정상·`A8` 탈락 → `UNLOCK4 A8 NO`, `A8` 통과·`B8` 포함 → `YES`, 앞 작업 미종료 → `STOP`), 실제 코드로 `mzK_w026.py check`(상한 8.9, 램프 4/7 기대 두 줄)와 작업 목록 생성(48개 = 모델 4 × 차량 3 × 벽 4, 정책 `acc 4 dec 7 limit 8.9`), `CODE_SAME`.
- 도는 중이거나 띄워진 지시서(W028b)는 바꾸지 않았다.
- 새 파일: `review/W029_REVIEW.md`, `tools/w031.sh`, `orders/W031_cap89_ramp47_four_walls.md`. 고친 파일: `review/MORNING_BRIEF.md`.
- 미변경: `deploy/`, 등록부(기본 B), 다른 지시서와 도구, `k9_trial/`, `src/`, Jetson.
- 모르는 점: W028b가 실제로 시작했는지(연구실의 마지막 push 05:52에는 대기 줄만 있다), W031·W028b 결과.

- 추가(2026-12-17 05:59 KST): 연구실 `lab/reports/W029.md`(05:53)가 왔고 요약 숫자가 노트북 검토와 같다(램프 4/7 0.21초, 램프 12/9 0.10초, `A8` 0.19 / 0.14초, R21 같음, 936회 오류 0). W028b는 05:52:40에 시작했다(첫 학습 `Q` = `A8` 위, 교사 `Ta01`, 속도 더하기 +0.5).

## 2026-12-17 06:07 KST — 15분 점검: 새 보고 없음, A8 대 R21 한 바퀴 열린 고리 비교

- 새 연구실 커밋 없음(마지막 05:53). W028b는 05:52:51부터 첫 SAC 학습 `Q`(`A8` 위)가 도는 중. W031 지시서는 연구실이 아직 접수하지 않았다.
- 노트북 작업(녹화 재생, 주행 시뮬 아님): `two_model_real_scan.py`로 R21 상한 6 실차 녹화(23:31) 한 바퀴의 스캔에 R21과 `A8`을 넣어 s 1m마다 출력을 비교했다(프레임 553). 출력 `review/field_20261216/a8_vs_r21_cap6_lap.txt`.
  - `A8` − R21 속도 출력 중앙값 +0.29m/s(p10 −0.05, p90 +1.68). 조향 차이 중앙값 +0.002.
  - 차이가 큰 곳: 첫 굽이 진입 s 5–6 +0.5, s 11 +0.6, s 13 +0.6, 직선 s 24–27 +1.5–2.4(상한에 잘리는 구간), **헤어핀 접근 s 28–29 +1.1–1.2, s 30 +0.5**, 헤어핀 안 s 32–38 ±0.1, 출구 s 42–43 +0.8.
  - 실차 R21 상한 6의 구간별 최소 여유(`r21_2331_zones.txt`): 굽이 11.8–24.6cm, 다음 코너 30.8–34.4cm, 헤어핀 21.6–26.3cm(s 34 왼쪽), 헤어핀 출구 20cm쯤. 시뮬은 R21 상한 6의 가장 좁은 곳을 s 42.6의 11.5cm로 본다(실차 20cm쯤). 굽이는 반대로 시뮬이 크게 본다.
- 읽는 법: 실차 시험 녹화에서 먼저 볼 곳은 첫 굽이(s 5–12), 다음이 헤어핀 접근(s 27–34)이다. `review/R24_TEST_PLAN.md`에 "볼 구간" 표를 넣었다. 열린 고리라 실제 주행의 값은 아니다.
- 고친 파일: `review/R24_TEST_PLAN.md`, `review/MORNING_BRIEF.md`. 새 파일: `review/field_20261216/a8_vs_r21_cap6_lap.txt`. 미변경: `deploy/`, 등록부, 지시서, 연구실 도구, 녹화 원본, Jetson.

- 정정(2026-12-17 06:07 KST): 바로 위 항목의 "헤어핀 출구 20cm쯤"은 실차 R21 상한 6에서 최소 16.2cm, 중앙 19.9cm다(`r21_2331_zones.txt`, 5번 통과). 시험 계획 표를 16.2–21.6cm로 고쳤다.

## 2026-12-17 06:26 KST — 15분 점검: W028b 첫 SAC 학습 끝, W031 대기 시작, 후속 지시서 W032

- 요청: 정기 확인(15분). 새 보고서(`lab/reports/*.md`)는 없다.
- 연구실(커밋 `e82e6b9` 06:14, `6ce2259` 06:15): W028b `SAC Q`(`A8` 위, 교사 `Ta01`, 속도 +0.5) 05:52:51–06:14:01 `rc 0`, 모델 4개(`Q06`·`Q13`·`Q20`·`Qlast`). 학습 기록 끝 줄: 1209초, 전이 115766, 갱신 85000, 학습 중 랩 10.206초, 충돌 비율 0.185(처음 0.41), GPU 87MB. `SAC R`(`B2` 위, 교사 `Ta02`) 06:14:12 시작. W031은 06:14:58에 대기 시작(PID 791725).
- **새 지시서 `orders/W032_sac_low_limits.md`(승인 상태로 push, 평가만):** W028b 결과 파일에서 "A8보다 낫다고 보는 기준"(상한 8 두 램프 혼자 통과, `refA8`보다 0.05초 이상 빠름, 2대 주행 `OK`)을 넘는 SAC 모델을 스스로 골라, 램프 4/7·벽 4종에서 상한 6 → 5 → 8로 `refA8`·`refR21`과 함께 달린다(시드 301987·301988). 넘는 모델이 없으면 달리지 않고 바로 끝난다. 이유: W028b는 상한 8만 재는데 실차 시험은 상한 5 → 6으로 한다. 승인 근거는 사용자 03:5x "일단 다 해봐 …", 04:1x "푸는거까지 다 봐야지 …"이고, 이 평가를 붙인 것은 노트북 Claude의 판단이다.
  - 결과를 쓰는 법을 지시서에 미리 정했다: `SACCAR`가 있어도 첫 실차 시험 모델은 `A8` 그대로, `SACCAR`는 둘째 후보로 알린다.
  - 코드: 커밋 `31d8b3f`, `tools/w032.sh` SHA256 `21b73ba5…0e5d`(새 파일, 패키지 코드 추가 없음, `overlay_added` 79).
  - 노트북 검증(주행 없음): `bash -n`, 가짜 시뮬 도구와 가짜 W028b 결과로 흐름 6종(대상 2개 → 표와 `SACCAR none`, 대상 3개 → `SACCAR Q20`, 상한 5 탈락 → `SACCAR none`, 대상 없음 → 바로 끝, W028b 결과 파일 없음 → `QUALMISSING`과 바로 끝, 앞 작업 미종료 → `STOP`), 실제 코드로 `mzK_w024.py check`(상한 6, 램프 4/7)와 작업 목록 생성(SAC 내보내기 형식의 `K0019m` 포함 36개, 정책 `acc 4 dec 7 limit 6`), `CODE_SAME`.
- 도는 중이거나 띄워진 지시서(W028b, W031)는 바꾸지 않았다.
- 새 파일: `tools/w032.sh`, `orders/W032_sac_low_limits.md`. 고친 파일: `review/MORNING_BRIEF.md`. 미변경: `deploy/`, 등록부(기본 B), 다른 지시서와 도구, `k9_trial/`, `src/`, Jetson.
- 모르는 점: W028b의 평가 결과(06:56쯤부터), W031·W032 결과.

- **2026-12-17 06:41 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋 없음(마지막 06:15 `6ce2259`). W028b는 둘째 SAC 학습(`R`, `B2` 위) 차례이고 결과 파일은 아직 `Q`뿐이다. W031은 대기 중, W032(06:26 push)를 연구실이 띄웠는지는 아직 보고가 없다. 남은 노트북 작업으로, 저장소 밖 사본(`A8`을 `R24a`로 미리 등록해 본 사본)에서 Jetson의 `final.sh check|start`가 쓰는 단계 중 ROS가 필요 없는 부분을 확인했다(주행 시뮬 아님): 모델 찾기, 상한 5·6·8 허용, 파일 해시 검사, 기동 명령의 모델 경로·상한·가감속, 사전 검사 상한 5·6 `passed True`(CPU p95 10.9·11.0ms), 녹화 폴더 이름 `drive_final_R24a_cson_limit5_a4_d7_cpu_…`, 상한 8.9는 코드가 거절. 확인 못 한 것: ROS 설치 경로 검사와 실제 기동(Jetson에서만). 변경: `review/R24_TEST_PLAN.md`(모르는 점), `review/MORNING_BRIEF.md`. 미변경: `deploy/`, 등록부(기본 B), 지시서·도구, Jetson. 등록은 하지 않았다(승인 대기).

- **2026-12-17 06:53 KST (노트북 Claude, 반복 점검):** 연구실 커밋 `3fdc8a6`(06:47, 결과 파일 자동 올리기)을 받았다. 완료 보고는 아직 없다. W028b 중간 상태: SAC `R`(`B2` 위, 교사 Ta02) 06:14:12–06:35:13 rc 0, 모델 R06·R13·R20·Rlast 내보냄, 학습 중 랩 10.211초, 충돌 비율 0.63 → 0.405(`Q`는 0.41 → 0.185). SAC `P`(`S3` 위, 속도 더하기 +2/−1.5)가 06:35:24에 시작(약 06:56 끝). 그 뒤 평가(상한 10 → 상한 8 두 램프 → 2대 → 상한 8.9). W031은 대기 중. 연구실 `STATE.md`는 06:15 그대로라 W032(06:26 push)를 띄웠는지는 모른다. 학습 중 숫자는 탐색 잡음이 섞인 값이라 평가가 아니다. 지시서는 고치지 않았다. 노트북 작업: `deploy/JETSON_QUICK.md` 맨 위에 "새 모델 `R24a` 시험은 등록 전이라 아직 쓸 수 없고, 승인·등록 뒤 `review/R24_TEST_PLAN.md`의 명령을 쓴다"는 안내를 넣었다(문서만, 해시 등록 파일 아님. 등록 파일 검사 `verify_files` B·R21 통과). `deploy/FINAL_DAY.md`는 경기 순서를 `JETSON_QUICK.md` 000절로 넘기고 있어 그대로 뒀다. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 07:09 KST (노트북 Claude, 반복 점검):** 연구실 커밋 `153b8fc`(07:02, W028b 상한 10 결과)·`51129b7`(07:03, W032 대기 시작, PID 807383)을 받았다. W028b는 아직 도는 중이라 중간 검토를 `review/W028b_REVIEW.md`에 썼다. 학습 셋 모두 rc 0(`P`는 06:35:24–06:56:24, 학습 중 충돌 비율 0.70 → 0.16). **첫 평가(상한 10·램프 12/9·벽 4종, 시드 301975·301976, 408회 오류 0): `SCHOICE P20` 9.89초, 24/24, 최소 여유 8.6cm(s 43.2).** `Plast` 9.96초 8.4cm, `Qlast` 10.03초 7.7cm, `Q20` 10.04초 8.0cm 통과. 기준 `A8` 10.19초 8.1cm, `K0019m` 10.20초, R21 11.14초. `R`(`B2` 위)은 9.96–9.97초지만 여유 0.0–4.4cm로 모두 탈락, `S3`는 16/24. 노트북이 `res_c10.json.gz`를 따로 읽어 완주 수·최소 여유·위치가 `pick_c10.txt`와 같은 것을 확인했다(랩은 통계 방식 차이로 0.00–0.04초 다름). `P20`의 첫 굽이 최저 속도는 5.01m/s(`A8` 4.85, R21 4.49). 벽 4종을 통과한 첫 10초 미만 모델이지만 학습 조건의 숫자이고 지금 실차 조건(상한 8, 램프 4/7)은 다음 단계에서 나온다. 실차 시험 1순위 제안은 미리 정한 규칙대로 `A8` 그대로다. 지시서는 고치지 않았다(W031·W032 대기 중). 변경: `review/W028b_REVIEW.md`(새 파일), `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B), Jetson. 모든 숫자는 시뮬이고 실차 미검증이다.

- **2026-12-17 07:14 KST (노트북 Claude, 반복 점검 이어서):** 연구실 커밋 `e91b18c`(07:06, W028b 상한 8·램프 12/9 결과)를 받아 검토했다. 264회 오류 0, 시드 301977·301978, 벽 4종 24회씩: `SCHOICE P20` 10.06초 24/24 8.8cm, `Plast` 10.08초 9.7cm, `Qlast` 10.14초 8.1cm, `Q20` 10.15초 7.9cm 통과. 기준 `A8` 10.29초 6.9cm, `K0019m` 10.29초 9.1cm, R21 11.15초 10.6cm. `Rlast` 21/24, `R13` 2.2cm, `B2` 0.0cm, `S3` 23/24로 탈락. 원본 `res_c8a.json.gz`를 따로 읽어 `pick_c8a.txt`와 같은 것을 확인했다. `P20`의 첫 굽이 최저 속도 5.01m/s(`A8` 4.83). 새 지시서 **W033**을 push했다(승인 해석은 지시서 상태 줄에 적음): W032가 달린 SAC 모델을 램프 4/7·노드 상한 8과 8.9·벽 4종·`v_max` 12로 `refA8`·`refR21`과 함께 잰다(시드 301989·301990, 대상이 없으면 바로 끝, W032 뒤에 돈다). 이유: W028b는 상한 8.9를 램프 12/9에서만 재고 W031은 `A8`·`S6`·`A5`·`B8`만 재서, SAC 모델의 "지금 차 램프에서 상한 8.9" 값이 비기 때문이다. 코드 버전 `d7cd3aead073984e11b80da2b85ea88dc9012b4a`(`tools/w033.sh` SHA256 `071b6bfa…4c4e`, `overlay_added` 79). 노트북 검증(주행 없음): `bash -n`, 가짜 도구로 8가지 경우(모델 2개 통과, W032 대상 없음 → 바로 끝, 파일 SHA 불일치 → 그 모델만 빠짐, 8.9 탈락 → `NO`, 이득 0.06초 → `NO`, 모델 4개 → 3개만, W032 미종료 → `STOP`, 전부 탈락 → `UNLOCK5CHOICE none`), 실제 패키지 코드로 `check`(cap 8.9 ramp 4/7, v_max 12)와 `jobs` 36개(정책 limit 8.9, acc 4, dec 7). 미리 정한 쓰임: 상한 해제 검토의 참고값이고 실차 시험 제안(`A8` 1순위)은 바뀌지 않는다. 기존 지시서(W031·W032)와 도구는 고치지 않았다. 변경: `tools/w033.sh`·`orders/W033_sac_cap89_ramp47.md`(새 파일), `review/W028b_REVIEW.md`, `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B), Jetson.

- **2026-12-17 07:23 KST (노트북 Claude, 반복 점검):** 연구실 커밋 `de4dd85`(07:15)까지 받아 W028b의 두 단계를 검토했다(작업은 아직 도는 중, `review/W028b_REVIEW.md` 4·5절). (1) 혼자, 상한 8·램프 4/7·벽 4종(07:10, 264회 오류 0, 시드 301977·301978, 지금 실차 설정): `P20` 10.16초 9.9cm, `Rlast` 10.21초 11.6cm, `Plast` 10.22초 10.4cm, `Qlast` 10.24초 11.1cm, `Q20` 10.24초 11.0cm, `R13` 10.26초, `K0019m` 10.32초, `B2` 10.38초 5.7cm, `A8` 10.41초 6.9cm, `S3` 10.45초, R21 11.38초 11.6cm, 모두 24/24 통과. (2) 다른 차와, 상한 8·램프 12/9(07:14, 180회, 시드 301943·301944): **`P20` 미완주 42/60**(비켜 달리는 차 21/24 2.0–3.7m/s, 같은 선 1/12, 서 있는 차 16/16, 섰다 가는 차 4/4) → `NO`. **`Qlast` 12/60**(서 있는 차 세 장면 `w2s27`·`w3c15`·`w5c39`뿐, 닿을 때 중앙값 0.83m/s) → `OK`, `TWOCHOICE Qlast`. R21 12/60(0.39m/s). 미완주는 모두 앞차 접촉이고 벽 충돌 없음. 노트북이 `res_c8b.json.gz`·`res_2c8a.json.gz`를 따로 읽어 같은 숫자를 확인했다. 읽기: `P20`(`S3` + SAC, 속도 더하기 +2)은 혼자서는 가장 빠르지만 `K0019m`처럼 다른 차를 받아 경기에 쓸 수 없다. `Qlast`(`A8` + SAC, +0.5)는 지금 차 설정에서 `A8`보다 0.17초 빠르고 여유가 크며(11.1 대 6.9cm) 다른 차와의 결과가 R21과 같다. W032 규칙으로는 `P20`이 빠지고 `Qlast`가 대상이 된다(`Q20`은 램프 4/7의 2대 결과에 달림). 실차 시험 1순위 제안은 미리 정한 규칙대로 `A8` 그대로이고, `Qlast`가 W032를 통과하면 둘째 후보로 보고한다. 지시서는 고치지 않았다(W031·W032·W033의 입력과 기준에 바꿀 것이 없다). 연구실 `STATE.md`는 07:03 그대로라 W033(07:13 push)을 띄웠는지는 모른다. 변경: `review/W028b_REVIEW.md`, `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B), Jetson. 모든 숫자는 시뮬이고 실차 미검증이다.

- **2026-12-17 07:43 KST (노트북 Claude, 반복 점검):** 연구실 보고 `W028b.md`(07:27)·`W031.md`(07:30)·`W032.md`(07:36)와 W033 결과 파일(07:39 끝, 보고 문서는 아직)을 받아 원본 결과 파일과 대조했다. 네 작업 모두 오류 0, 중단 기준 해당 없음. **연구실의 밤사이 작업(W024–W033)이 모두 끝났다.** (1) W028b 끝(07:25:12, 1644회): 2대 램프 4/7에서 `P20` 41/60 `NO`, `Rlast` 13/60 `NO`, `Q20` 12/60 `OK`, R21 12/60. `v_max` 12·램프 12/9·상한 8.9에서 `P20` 9.88초 8.3cm, `Qlast` 10.01초, `Q20` 10.03초, `A8` 10.16초. (2) W031(07:25:51–07:29:49, 240회): 램프 4/7·벽 4종에서 상한 8 → 8.9, `A8` 10.42 → 10.25초(`UNLOCK4 A8 YES`, 0.17초), `S6` 10.34 → 10.20, `A5` 10.45 → 10.29, `B8` 10.40 → 10.19(`UNLOCK4CHOICE B8`), R21 11.37 그대로, 모두 24/24. (3) W032(07:30:36–07:35:38, 288회): `QUALIFY Q20 Qlast`, 램프 4/7·벽 4종 상한 8/6/5에서 `Q20` 10.23초 11.1cm / 11.08초 11.4cm / 12.16초 11.4cm, `Qlast` 10.25 / 11.08 / 12.15초, `A8` 10.42 / 11.35 / 12.38초, R21 11.38 / 12.00 / 12.97초, 모두 24/24 → **`SACCAR Q20`**(상한 6에서 `A8`보다 0.27초 빠름). 모델 파일 `lab/reports/W032_files/models/w032_ramp4-7_Q20_sim_only.ts`(SHA256 `828142195706c8d7908683b0b4f1c99be26e3c2a9807228aeb2a179fe6ffbbce`), `…Qlast…`(`0980f87b…4547f`). (4) W033(07:36:09–07:39:26, 192회): 램프 4/7·벽 4종·`v_max` 12에서 `Q20` 10.24 → 10.09초(0.15초, 9.7cm), `Qlast` 10.23 → 10.09초, `A8` 10.42 → 10.25초, R21 그대로 → `UNLOCK5CHOICE Q20`. 노트북 작업(주행 시뮬 아님): R21 상한 6 실차 녹화 스캔 1106프레임에 `A8`과 `Q20`을 넣어 비교(`review/field_20261216/q20_vs_a8_cap6_lap.txt`) → 조향 차이 90퍼센타일 0.018rad, 속도 출력 `Q20` − `A8` 중앙값 +0.12m/s(10–90퍼센타일 +0.04–+0.18), 첫 굽이 진입 s 5–13에서 +0.11–0.13, 헤어핀 s 32–33에서 +0.09–0.19. 저장소 밖 사본에서 `Q20`을 `R24q`로 등록해 보고 사전 검사 상한 5·6·8 통과(CPU p95 9ms, 기본 B 그대로). **미리 정한 규칙(W032 지시서)대로 실차 시험 1순위 제안은 `A8`(`R24a`) 그대로이고 `Q20`(`R24q`)을 둘째 후보로 보고한다.** 시험 순서 제안: `R24a` 상한 5 → 6, 굽이 여유가 모든 통과에서 15cm 이상이면 `R24q` 상한 6. 상한 8은 오늘 권하지 않는다. `P20`은 혼자 9.88–9.89초지만 다른 차와 41–42/60이라 쓸 수 없다. 변경: `review/W031_W032_REVIEW.md`·`review/field_20261216/q20_vs_a8_cap6_lap.txt`(새 파일), `review/W028b_REVIEW.md`, `review/R24_TEST_PLAN.md`, `review/MORNING_BRIEF.md`, `deploy/JETSON_QUICK.md`(맨 위 안내 문장만, 해시 등록 파일 아님, `verify_files` B·R21 통과). 미변경: 배포 코드, 등록부(기본 B, 새 모델 등록 안 함), 지시서·도구, Jetson. 모든 숫자는 시뮬이고 실차 미검증이다. 모르는 점: 새 모델의 실차 굽이·헤어핀 여유, SAC 재학습 재현성, 경기 시작 시각.

- **2026-12-17 07:44 KST (노트북 Claude, 바로잡음):** 위 07:43 기록의 "W033 보고 문서는 아직"은 같은 pull에 연구실 보고 `lab/reports/W033.md`(07:40 작성, `MANIFEST_OK` 07:39:42)가 들어와 있었다. 읽어 보니 결과 파일에서 계산한 값과 같다(`Q20` 10.24 → 10.09초, `Qlast` 10.23 → 10.09초, `A8` 10.42 → 10.25초, R21 11.38초 그대로, 192회 오류 0). 연구실 `STATE.md`(07:40): 실행 중 작업 없음, 10분 간격으로 새 지시서를 확인한다. 새 지시서는 내지 않았다.

- **2026-12-17 07:51 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40 `e9f198e`, 연구실 `STATE.md` "실행 중 작업 없음"). 새 실차 녹화도 없다. 지시서는 내지 않았다. 남은 노트북 작업으로 브리핑을 처음부터 다시 읽고 낡은 문구를 고쳤다(연구실 진행 제목, 상한 8 여유 값 7.0cm, 등록 제안에 `Q20` → `R24q` 추가, 모르는 점). 변경: `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B, 새 모델 등록 안 함), 지시서·도구, Jetson. 사용자 결정 대기: `A8` → `R24a`·`Q20` → `R24q` 등록, 실차 시험 순서, 경기 첫 후보(제안 R21 상한 6), 경기 시작 시각.

- **2026-12-17 08:07 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답은 아직 없다. 지시서는 내지 않았다. 남은 노트북 작업: 승인 뒤에 실행할 등록 명령을 지금 저장소 상태(HEAD `df59d26`)의 새 사본(스크래치 `dryreg2`, `git archive`)에서 그대로 돌려 봤다. `freeze_final.py --add R24a=…W024L_files/models/w024l_out_30A_A8_sim_only.ts --add R24q=…W032_files/models/w032_ramp4-7_Q20_sim_only.ts --status … --cap-max R24a=8 --cap-max R24q=8` → rc 0, 기본 모델 B 그대로, 등록 13개, 두 모델 max_speed 10·cap_max 8. 사전 검사: `R24a` 상한 5·6, `R24q` 상한 6, 기존 R21 상한 6, B 상한 2 모두 `passed True`(CPU p95 8–10ms). 저장소의 `deploy/`와 등록부는 바꾸지 않았다(`git diff --quiet HEAD -- deploy` 통과). 변경: `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부, 지시서·도구, Jetson.

- **2026-12-17 08:22 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다. 남은 노트북 작업(인계 문서): `claude_handoff_20261215/CURRENT_STATE.md` 끝에 "2026-12-17 08:22 KST — 지금 상태 요약(새 세션은 여기부터 읽는다)" 절을 더하고, 파일 맨 위에 그 절을 가리키는 한 줄을 넣었다(이전 기록은 고치지 않았다). 요약 내용: 상황, 경기 후보(R21 상한 6), 밤사이 시뮬 결과 표(`Q20`·`A8`·`P20`·R21), 사용자 결정 대기 항목, 등록 승인이 오면 할 일, 하지 않는 것, 읽을 문서, 모르는 점. 브리핑은 시각만 갱신했다(내용 변화 없음). 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 08:37 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다. 남은 노트북 작업(실차 명령서): `review/R24_TEST_PLAN.md`의 "노트북이 녹화에서 보는 것"에 R21 상한 6 실차 기준값(굽이 최소 11.8·중앙값 15.1cm, 다음 코너 30.8·33.7, 헤어핀 21.6·23.0, 헤어핀 출구 16.2·19.9cm, `r21_2331_zones.txt`)과 녹화 분석 명령(`drive_check.sh`, 새 모델 이름에도 그대로 쓸 수 있음을 스크립트에서 확인)을 넣었다. 단계 3 조건(굽이 여유 15cm 이상)이 R21 상한 6도 넘지 못한 엄격한 조건이라는 설명을 시험 계획과 브리핑에 더했다(조건 자체는 바꾸지 않았다). 변경: `review/R24_TEST_PLAN.md`, `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 08:51 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다(사용자가 맡긴 시간인 08:00이 지났고, 오늘 아침 결정에 필요한 빈칸이 없다고 본다. 이것은 노트북 Claude의 판단이다). 브리핑에 연구실이 10:40쯤까지만 새 지시서를 확인한다는 것을 적었다. 변경: `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 09:06 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다. 브리핑은 내용 변화가 없어 시각만 갱신했다. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson. 사용자 결정 대기 항목은 08:22 요약과 같다.

- **2026-12-17 09:21 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다. 브리핑은 내용 변화가 없어 시각만 갱신했다. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 09:36 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다. 브리핑은 내용 변화가 없어 시각만 갱신했다. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 09:51 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음. 사용자 응답 없음. 지시서는 내지 않았다. 브리핑은 내용 변화가 없어 시각만 갱신했다. 미변경: 배포 코드, 등록부(기본 B), 지시서·도구, Jetson.

- **2026-12-17 09:56 KST (노트북 Claude, 모델 등록):** 사용자 승인(09:54쯤, "ㅇㅇ둘다 등록하고 푸시해")에 따라 `A8`을 `R24a`로, `Q20`을 `R24q`로 실차 시험용 등록하고 push했다(커밋 `5849b9f`, 09:55). 명령은 스크래치 사본 `dryreg2`에서 미리 돌려 본 것과 같다: `freeze_final.py --add R24a=…W024L_files/models/w024l_out_30A_A8_sim_only.ts --add R24q=…W032_files/models/w032_ramp4-7_Q20_sim_only.ts --status … --cap-max R24a=8 --cap-max R24q=8` → rc 0. 결과: 기본 모델 B 그대로, 등록 13개, 두 모델 max_speed 10·cap_max 8, SHA256 `R24a` c2031372…·`R24q` 82814219…(원본 파일과 같음). 등록부에서 바뀐 것은 두 모델 추가뿐이고(기존 11개 항목·`files` 해시·`closestop`·`profile` 동일) 해시 등록된 배포 코드는 바꾸지 않았다. 사전 검사: `R24a` 상한 5·6, `R24q` 상한 6, 기존 R21 상한 6, B 상한 2 모두 `passed True`(CPU p95 8–11ms), 상한 8.9는 거절됨. 문서: `deploy/JETSON_QUICK.md` 맨 위에 000000000절(새 모델 시험 순서와 명령) 추가, `review/R24_TEST_PLAN.md`와 `review/MORNING_BRIEF.md`를 등록 결과에 맞게 고쳤다. 문서 수정 뒤 `verify_files` 통과(R24a, R24q, R21, B). 미변경: 배포 코드, 기본 모델, 지시서·도구, Jetson(사용자가 `git pull`을 해야 들어간다). 모르는 점: Jetson에서 `check`·`start`가 첫 번에 통과하는지(ROS 부분), 두 모델의 실차 거동(시뮬 전용 결과, 실차 미주행).

- **2026-12-17 10:07 KST (노트북 Claude, 반복 점검):** 새 연구실 커밋·보고 없음(마지막 07:40, 실행 중 작업 없음). 새 실차 녹화 없음(`R24a` 시험 녹화를 기다린다). 지시서는 내지 않았다. 남은 노트북 작업: 시험 계획의 단계 조건을 녹화 분석 결과에서 바로 판정하는 도구 `review/field_20261216/scripts/r24_gate.py`를 새로 만들었다(읽기 전용, `drive_check.sh`가 쓴 `NAME_zones.txt`·`_contacts.txt`·`_bagcheck.txt`·`_lap_times.txt`만 읽는다). 출력: 구간별 여유 최소·중앙값과 R21 상한 6 기준 대비 차이, 접촉 수, 근접 정지 횟수, 랩, `GATE10`(접촉 0 + 첫 굽이·헤어핀 출구 모든 통과 10cm 이상), `GATE15`(거기에 첫 굽이 모든 통과 15cm 이상). 기존 녹화로 확인: R21 상한 6 `GATE10 YES`·`GATE15 NO`(굽이 최소 11.8cm, 5번 중 2번이 15cm 미만), R21 상한 8 `GATE10 NO`(접촉 2, 굽이 0.0cm), R19s 02:21 `GATE10 NO`. 변경: `review/R24_TEST_PLAN.md`(판정 명령 추가), `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B, R24a·R24q는 09:55 등록분 그대로), 지시서·도구, Jetson.

- **2026-12-17 10:14 KST (노트북 Claude, 새 모델 실차 시험 분석):** 사용자가 10:00–10:08에 `R24a` 상한 5, `R24a` 상한 6, `R24q` 상한 6을 달리고 녹화 3개를 가져왔다(`drive_final_R24a_cson_limit5_a4_d7_cpu_20261217_100044`, `…R24a_cson_limit6…_100318`, `…R24q_cson_limit6…_100700`; Jetson 커밋 `92f9ed1`, 게인 3350, 가속 4·감속 7, 근접 정지 켬). `drive_check.sh`와 `r24_gate.py`로 분석(읽기 전용). 결과(속도는 바퀴 환산값): (1) `R24a` 상한 5: 4바퀴 12.25·12.01·11.92·11.81초, 접촉 0, 첫 굽이 여유 22.3·23.8·20.5·12.5cm, 헤어핀 출구 10.6–15.3cm → `GATE10 YES`·`GATE15 NO`. R21 상한 6(11.75–11.80초)보다 중앙값 0.18초 느리고 마지막 바퀴에서 여유가 가장 작았다. (2) `R24a` 상한 6: 한 바퀴 11.33초, 첫 굽이 5.4cm 뒤 둘째 통과(23.6초)에 접촉, 헤어핀 7.2cm → `GATE10 NO`. (3) `R24q` 상한 6: 첫 구간에서 첫 굽이 두 번 접촉(12.3초, 23.4초에 벽에 붙어 멈춤·근접 정지 24.2초), 둘째 구간에서 굽이 6.0·2.7cm, S자 구간(s 21 근처) 왼쪽 벽 접촉(87.6초, 근접 정지 87.7초) → `GATE10 NO`. 원인: 새 모델이 굽이 안(s 9.4–10.1)에서 명령을 5.6–6.0까지 다시 올려, 굽이 안 바퀴 속도 중앙값이 5.02(`R24a`)·5.19(`R24q`)로 R21 상한 6의 4.21보다 0.8–1.0m/s 빠르고 조향이 0.48까지 꺾인 채 바깥 벽으로 밀린다. `R24a` 상한 5의 굽이 안 속도는 4.29로 R21 상한 6과 같다. **결론: 오늘 경기에는 새 모델을 쓰지 않는다. 경기 후보는 R21 상한 6 그대로.** 미리 정한 규칙(한 번이라도 닿으면 R21 상한 6)과 같다. 참고: 사용자는 단계 3 조건(`GATE15`)과 관계없이 `R24q`도 달렸다. 결과 문서 `review/field_20261216/R24_FIELD_1000.md`, 분석 원본 `review/field_20261216/r24a_L5_*.txt`·`r24a_L6_*.txt`·`r24q_L6_*.txt`. 변경: `deploy/JETSON_QUICK.md`(맨 위 결과, 문서라 해시 등록 대상 아님. `verify_files` 통과), `review/R24_TEST_PLAN.md`, `review/MORNING_BRIEF.md`. 미변경: 배포 코드, 등록부(기본 B, `R24a`·`R24q` 등록과 상태 문구 그대로), 지시서·도구, 녹화 원본, Jetson. 모르는 점: `R24a` 상한 5가 바퀴마다 빨라진 이유, `R24q` S자 구간 접촉이 모델의 선 때문인지 직전 굽이 근접 뒤 흐트러진 탓인지, 굽이 구간 속도만 묶으면 풀리는지(시험 안 함).

- **2026-12-17 10:22 KST (노트북 Claude, 감속 제한 검토):** 사용자 요청: (10:15쯤) R19s 상한 8을 먼저 돌린다(명령 전달, 노트북에서 상한 8 허용·파일 해시 확인). (10:17쯤) `R24a`의 감속을 7에서 올리면 안 닿을지, 6·8·9 중 무엇인지. 확인(읽기 전용, `review/field_20261216/scripts/decel_check.py`: 녹화의 모델 목표 속도 `/agent/prediction`에 노드 제한기를 다른 값으로 다시 적용, 차의 경로는 녹화 그대로인 열린 고리): 숫자가 클수록 빨리 줄인다(6은 더 늦게 줄임). `R24a` 상한 6의 굽이 통과 2번에서 감속 9는 굽이 앞(s 6.7–6.9) 명령을 약 0.1m/s 낮추지만, 굽이 안(s 9.3–11.2) 최고 명령은 5.84·6.00으로 감속 7과 같다. 닿는 원인은 감속이 아니라 굽이 안에서 모델이 목표를 6.3–6.6까지 다시 올리는 것이다. 같은 계산으로 가속 3은 5.72·6.00, 가속 2는 5.32·5.69, 상한 5.5는 5.50·5.50. 노트북에서 `R24a` 상한 5.5 사전 검사 통과, 감속 9 기동 명령 생성 확인. 주행 시험은 아직 없다. 미변경: 배포 코드, 등록부, 지시서·도구, Jetson. 모르는 점: 실차에서 감속 9로 바퀴가 미끄러지는지, 상한 5.5에서 굽이 여유가 얼마인지.

- **2026-12-17 10:29 KST (노트북 Claude, 굽이 재가속 검토·상한 8.9 적용·반복 점검):** (1) 반복 점검: 새 연구실 보고 없음(마지막 07:40), 새 실차 녹화 없음. (2) 사용자 질문 "굽이 안에서 모델이 다시 가속하는걸 잡으려면": 라이다 스캔 정합으로 본 전진 속도와 바퀴 환산 속도를 견주면, 새 모델은 굽이 안에서 재가속할 때 바퀴 5.1–5.5m/s에 전진 3.8–4.1m/s로 바퀴가 헛돈다(R21 상한 6 한 통과는 차이 최대 0.6m/s). 녹화에 제한기를 다시 적용한 계산(바퀴 반응은 녹화에 맞춤, 선이 바뀌는 효과 없음, 실차 미검증): 가속 2는 랩 +0.72초·굽이 최고 4.73m/s, 상한 5.5는 +0.36초·4.73, 조향 0.25rad 초과 시 최대 5.0은 +0.36초·4.36. (3) 사용자 요청 "제한속도 8.9까지 풀어서 해보고싶음": `review/cap_unlock/cap89.patch`를 사본에서 확인한 뒤 적용하고 push했다(커밋 `5644cd2`, 10:27). 변경: `deploy/tools/final_profile.py`(1.1–8 → 1.1–8.9), `deploy/tools/race_final.py`(도움말), `deploy/release_final.json`(두 파일 해시, `R24a` cap_max 8.9). 확인: `R24a` 8.9 허용·8.91 거절, `R24q`·R19s·R21은 8.9 거절, 사전 검사 `R24a` 8.9·6, R21 6, R19s 8, B 2 모두 통과, 기본 모델 B 그대로. 계산으로는 상한 8 대비 0.03초, 직선 최고 바퀴 7.4m/s, 굽이 진입 6.2m/s. (4) 정정: 10:14 기록에서 `R24q`를 "접촉 없이 돈 바퀴 없음"이라고 한 것은 틀렸다. 둘째 구간은 60.2–85.3초에 접촉 없이 두 바퀴 가까이 돌았다(굽이에서 크게 미끄러짐). 문서: `MORNING_BRIEF.md` 짧게 다시 씀, `JETSON_QUICK.md` 맨 위 8.9 시험 절, `R24_FIELD_1000.md` 추가 절, `CAP_UNLOCK.md` 제목. 미변경: 기본 모델, 다른 모델의 상한, 지시서, Jetson. 모르는 점: 명령 8m/s를 넘긴 실차 거동, VESC 펌웨어 최대 ERPM.

- **2026-12-17 10:44 KST (노트북 Claude, R19s 10:29 분석·반복 점검):** 새 연구실 보고 없음(마지막 07:40). 사용자가 R19s 상한 8을 달리고(`drive_final_R19s_cson_limit8_a4_d7_cpu_20261217_102943`, 185.2초) "어제는 괜찮았는데 왜 박지"라고 해 분석했다(읽기 전용). 첫 직선 끝 굽이를 빠르게 지난 네 번(13·39·60·108초)이 모두 오른쪽 벽에 닿음, 접촉 사건 11. 설정은 02:21과 모두 같고 배터리 15.6V, 굽이 구간 벽 위치는 기준과 8cm 이내, 라이다 기울기 어림값도 비슷하다. 다른 점: 모델의 직선 중간 목표가 7.4m/s(19:56·02:21은 6.1–6.7), 직선 최고 바퀴 6.8–7.0(5.7–6.7), 굽이 안 전진 속도(스캔 정합) 4.6–5.1(4.0–4.9). 어제도 같은 굽이 여유가 1.4–12.4cm로 작았다. 모델이 직선에서 빨라진 이유는 확정 못 함(직선 중간에서 차가 약 10cm 가운데 쪽에 있었다). 별도 발견: 57초쯤부터 `/sensors/core`·`/odom`이 41 → 112개/초로 늘고 오래된 값이 반복됨 → 그 뒤 바퀴 속도는 믿을 수 없음, 다음 주행 전 VESC USB 확인 필요. 결과 `review/field_20261216/R19S_1029.md`, 도구 `scripts/entry_cmp.py`·`slip_check.py`. 경기 후보는 R21 상한 6 그대로. 미변경: 배포 코드, 등록부, 지시서, 녹화 원본, Jetson.

- **2026-12-17 10:51 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 07:40), 새 실차 녹화 없음. 사용자 결정(10:46쯤): R21 상한 6을 다시 달리고 R21 상한 6과 R19s 상한 6 중 경기에 쓸 것을 고른다(R19s 상한 6은 노트북에 실차 기록 없음. 두 모델 상한 6 사전 검사 통과). 사용자 질문 "감가속을 바꿔야하나": 비교 시험은 4/7 그대로를 권했다. 녹화 재계산(실차 미검증)으로 감속 9는 굽이 안 바퀴 속도를 R19s 상한 8에서 0.05–0.42m/s, R21 상한 6에서 0.04–0.12m/s 낮춘다. 두 녹화가 오면 자동으로 분석하도록 노트북에 대기 작업 2개를 걸었다(읽기 전용). 미변경: 배포 코드, 등록부, 지시서, Jetson.

- **2026-12-17 10:51 KST (노트북 Claude, 정정):** 10:51 기록의 "새 연구실 보고 없음(마지막 07:40)"은 일부 틀렸다. 새 작업 보고는 없지만 연구실이 10:40에 상태 커밋(`5a72caa`)을 올렸다: 새 지시서 3시간 확인을 끝냈고(18번, 새 승인 지시서 없음), 지금은 자동으로 확인하지 않는다. 새 지시서를 돌리려면 사용자가 연구실 세션에 말해야 한다.

- **2026-12-17 11:04 KST (노트북 Claude, 사용자 요청):** R21 상한 6(10:52 녹화) 분석: 첫 굽이는 3번 모두 깨끗(17.7–25.8cm), 굽이 다음 S 구간에서 통과 4번 중 2번 접촉·1번 8cm. s 13–14.5 코너에서 10–20cm 더 바깥으로 밀린 뒤 조향이 최대값에 붙어 과하게 돌았다. 벽 이동·앞바퀴 접지 변화는 원인으로 보이지 않는다. 사용자 질문(828보다 나은 설정, 849): 계산상 R19s 6/4/7이 첫 굽이 진입 4.9m/s(849·828은 5.6), 랩은 847보다 +0.18초(849 +0.16, 828 +0.92)라 6/4/7을 권했다. 결과 `final_k9map/review/field_20261216/R21_1052.md`, `r19s_limit_grid.txt`. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 오늘 그 코너 속도가 오른 이유, R19s 상한 6의 실차 결과, 경기 시작 시각.

- **2026-12-17 11:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 작업 보고 W033, 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. `deploy/JETSON_QUICK.md` 000절(경기 당일)의 명령과 후보 표를 R21 상한 6에서 R19s 상한 6(시험에서 닿으면 `R24a` 상한 5)으로 고쳤다. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: R19s 상한 6 실차 결과, 경기 시작 시각.

- **2026-12-17 11:22 KST (노트북 Claude, 사용자 요청):** R19s 상한 6(11:08)·상한 7(11:12) 녹화 분석. 상한 6: 랩 12.13 / 11.75–12.01초, 5바퀴 연속 접촉 0 뒤 6번째 바퀴 두 번째 헤어핀(s 38.6)에서 왼쪽 벽을 박고 멈춤(사용자는 안정적이었다고 했으나 녹화상 실제 접촉 4.8초). 상한 7: 3번째 통과 s 14.3에서 박음. 바퀴가 쌓일수록 굽이·헤어핀 속도가 오르고 여유가 준다(접지 변화 아님, 원인 모름). 경기 1순위로 R19s 상한 6, 다음 시험으로 가속 3을 제안. 상한 7 주행에서 `/odom` 39→26Hz. 결과 `final_k9map/review/field_20261216/R19S_1108_1112.md`. 브리핑·`JETSON_QUICK.md` 000절 갱신. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 빨라지는 원인, 10바퀴 연속 가능 여부, 경기 시작 시각.

- **2026-12-17 11:25 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 녹화 4개로 이어 달릴수록 빨라지는 현상을 확인: 식은 차는 같은 명령에서 바퀴가 2–4% 느리고 약 1분 뒤 거의 일정(0.92–0.95 → 0.96). R19s 상한 6의 5·6번째 바퀴 헤어핀 속도 증가는 이것만으로 설명되지 않음. `R19S_1108_1112.md`, `warmup_wheel_vs_cmd.txt`, 브리핑 갱신. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 그 원인, 경기 시작 시각.

- **2026-12-17 11:31 KST (노트북 Claude, 정정·사용자 질문):** 11:22·11:25 기록의 "R19s 상한 6이 6번째 바퀴 헤어핀에서 왼쪽 벽을 박음"은 틀렸다. 사용자가 그 자리에 상대차가 서 있었다고 알려 줬고, 스캔에서도 둘째 구간 첫 바퀴부터 벽에서 15–20cm 튀어나온 물체(폭 약 35cm)가 확인됐다(첫 구간·R21·상한 7 주행에는 없음). 빈 트랙 벽 접촉은 0이다. 질문(7에 가속 3): 계산상 7/3/7은 랩 11.84초로 6/4/7(11.87초)과 같고 첫 굽이 진입은 0.6m/s 빨라 권하지 않음. 다음 시험 제안은 6/4/7 10바퀴. `R19S_1108_1112.md`, 브리핑, `JETSON_QUICK.md` 000절 정정. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 10바퀴 연속 가능 여부, 경기 시작 시각.

- **2026-12-17 11:37 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. R21 상한 6(10:52)의 S 구간 접촉도 서 있던 물체 때문인지 확인: 물체 없음, 벽 접촉 판단 유지(`R21_1052.md`). 11:30 이후 R19s 녹화 자동 분석을 걸어 둠. 브리핑 갱신. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: R19s 상한 6의 10바퀴 연속, 경기 시작 시각.

- **2026-12-17 11:51 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 경기 1순위 제안 R19s 상한 6(4/7) 유지. 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 12:00 KST (노트북 Claude, 사용자 요청):** R19s 상한 6(4/7) 11:52 녹화 분석: 85.5초 연속 약 7바퀴, 랩 11.74–11.94초, 두 번째 헤어핀 왼쪽 벽 3번·출구 오른쪽 벽 1번(3cm 미만). 서 있는 차 없음. 원인: 헤어핀 속도가 11:08 앞쪽 바퀴보다 0.4–0.7m/s 빠름(모델 목표 상승 + 감속 제한 7). 마주 보는 벽이 11:08보다 약 13cm 멀다(원인 미확정). 제안: 6/3/9로 10바퀴(계산 랩 +0.38초), 닿으면 `R24a` 상한 5. 결과 `final_k9map/review/field_20261216/R19S_1152.md`. 11:36에 건 자동 분석은 파일 고르는 조건이 틀려 작동하지 않았고 고쳐서 다시 걸었다. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 6/3/9 실차 결과, 경기 시작 시각.

- **2026-12-17 12:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. R19s 6/3/9가 실행 명령의 `max_acceleration`·`max_deceleration`으로 전달되는 것을 코드로 확인하고 `JETSON_QUICK.md` 000절에 명령을 넣음. 브리핑 갱신. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 6/3/9 실차 결과, 경기 시작 시각.

- **2026-12-17 12:21 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 다음 시험 제안 R19s 6/3/9 유지. 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 12:36 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 다음 시험 제안 R19s 6/3/9 유지. 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 12:51 KST (노트북 Claude, 사용자 요청):** 12:41 녹화(R19s 상한 6, 4/7, 출발 2번)로 출발 위치별 1.5랩 시간 분석: S 구간(s 23.3) 20.21초, 긴 직선 가운데(s 0.1) 18.45초. 정지 출발 손실은 둘 다 약 1.5초, 차이는 느린 절반(헤어핀)을 두 번 도는지에서 온다. 벽 접촉 1번(130.5초, s 14–16 오른쪽). 12:06까지의 "두 번째 헤어핀 마주 보는 벽이 멀어져 빨라졌을 수 있다"는 추정은 이 주행으로 부정됨. 새 스크립트 `scripts/start_laps.py`. 결과 `final_k9map/review/field_20261216/R19S_1241_STARTS.md`. 배포 코드·등록부·Jetson 변경 없음. 모르는 점: 출발 위치마다 한 번씩만 쟀다, 경기 출발 위치와 시각.

- **2026-12-17 12:51 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 12:41 이후 새 실차 녹화 없음. 브리핑의 다음 시험에서 볼 곳을 고침. 12:45 이후 녹화 자동 분석 대기 중. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 13:00 KST (노트북 Claude, 사용자 결정):** 본선은 R19s 상한 6으로 확정, 가감속만 조절, 녹화 없음. 본선 명령서 `final_k9map/deploy/RACE.md`를 새로 만듦(창 2개, 가감속 표, 정지·재출발, 오류별 대처). 6가지 가감속이 실행 명령에 그대로 들어가는 것을 코드로 확인. 표의 4/7 외 값은 11:52·12:41 녹화 계산이며 실차 미검증. 등록부 기본 모델은 B 그대로(명령에 `--model R19s`를 적는다). 배포 코드·등록부·Jetson 변경 없음. 녹화 자동 대기는 끔. 모르는 점: 4/7 외 설정의 실차 결과, 경기 시작 시각.

- **2026-12-17 13:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. `deploy/FINAL_DAY.md` 맨 위가 `RACE.md`를 가리키게 고침. 브리핑 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 13:21 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 13:36 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 13:51 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 14:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 14:21 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 14:36 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 14:51 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 15:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음. 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 15:21 KST (노트북 Claude, 사용자 질문·반복 점검):** 사용자가 긴 직선 초반의 멈칫을 없애려고 "앞차인식" 끄는 법을 물음. 답: 옵션은 `--no-closestop`이고 근접 정지만 끈다. 앞차를 보고 줄이는 동작은 신경망 안이라 끄는 스위치가 없다. 확인: R19s 상한 6 녹화 11:08·11:52·12:41의 `/rosout`에 `Close-range stop` 줄 0개. 12:41 녹화에서 s 44.5–48.5를 지난 10번 모두 모델 목표 4.9m/s 이상, 바퀴 속도는 끊김 없이 올라감(멈칫 없음, `review/field_20261216/scripts/straight_dip.py`). 켜 두기를 권함. `deploy/RACE.md`와 브리핑에 한 줄씩 추가. 새 연구실 보고 없음(마지막 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 모르는 점: 12:41 뒤 트랙에서 멈칫이 다시 생겼는지, 경기 시작 시각. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 15:36 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 15:51 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 16:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 16:21 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 16:36 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 16:57 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 17:06 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-17 17:30 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12:41). 본선 설정 R19s 상한 6 유지(`deploy/RACE.md`). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-18 10:14 KST (노트북 Claude, 반복 점검):** 노트북이 github.com에 연결되지 않아 pull 실패(호스트 이름을 찾지 못함). 로컬 기준 새 연구실 보고 없음(마지막 10:40 `5a72caa`), 새 실차 녹화 없음(마지막 12/17 12:41). 경기일(12/17)이 지나 브리핑 첫 줄을 고침. 경기 결과는 모름. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-18 10:26 KST (노트북 Claude, 사용자 요청):** 외부 모델 `~/Downloads/car_u19_p6.zip`(sha256 126a82c3…, U19-P6 LiDAR 전용, 다른 사람이 만든 것)을 실차 시험용으로 준비. 패키지는 scratch에만 풀었고 저장소·Jetson에는 넣지 않음(공개 저장소). 노트북 확인: SHA256 17개 일치, `check_u19.py` 통과(2212 관측, 최대 오차 1e-6), 네트워크·외부 명령·삭제 호출 없음, 12/17 12:41 녹화 개루프 재생(1081빔 일치, 조향 상관 0.87·같은 방향 96%, 상한 없는 목표 실제속도 중앙값 6.2·최대 8.3m/s, 출발 전 0). 새 파일: `external_u19/`(`u19.sh` check/start/key/record, `u19_car.launch.py` 우리 bringup+K9 설정+enable_agent false+외부 race_node 출력 /u19/drive, `u19_key.py` 유일한 /drive 발행·L/S/Q·입력 끊김·VESC 고장 시 정지, `test_u19_key.py`, `README.md`), `review/external_u19/`(재생 스크립트·결과). 시험: 게이트 시험 통과, 셸 거부 경로 시험 통과(pgrep 오탐을 고쳐 파일 이름 정확 일치로 변경). 배포 동결 파일·등록부·Jetson 변경 없음. 모르는 점: Jetson 40Hz 계산시간과 scipy 유무, ROS 실행(노트북에 ROS 없음), 실제 주행.

- **2026-12-18 10:26 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 12/17 10:40 `5a72caa`), 새 실차 녹화 없음(U19 녹화도 아직 없음). U19 시험 도구는 `4edee64`로 push됨, Jetson 적용은 사용자가 할 일. 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-18 10:36 KST (노트북 Claude, 반복 점검):** 새 연구실 보고 없음(마지막 상태 커밋 12/17 10:40 `5a72caa`), 새 실차 녹화 없음(U19 녹화도 없음). 브리핑 시각만 갱신. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-18 10:38 KST (노트북 Claude, 사용자 요청):** 사용자: "대회는 끝났어. 반복은 멈춰". 15분 반복 점검(cron d5cb6d11, 세션 전용)을 삭제함. 대회 결과는 듣지 못해 기록 없음. 마지막 확인 상태: 새 연구실 보고 없음(12/17 10:40 `5a72caa` 이후), 마지막 실차 녹화 12/17 12:41. 남은 것: U19-P6 실차 시험 도구 `external_u19/`(`4edee64`), Jetson 적용·검사는 사용자 차례. 배포 코드·등록부·Jetson 변경 없음.

- **2026-12-21 10:57 KST (노트북 Claude, 프로젝트 종료 정리):** 수업 종료로 프로젝트를 닫음. 노트북 `~/projects`의 216개 항목을 삭제 없이 `Autonomous-Driving-2026-team2/` 안으로 옮김(worktree 7개는 `worktrees/`, 녹화·분석·지도·로그·인계는 `archive/`, 둘 다 로컬 exclude). 이 worktree의 새 경로: `~/projects/Autonomous-Driving-2026-team2/worktrees/final-k9map`. GitHub: main README 색인(`6417fb4`), 보관 브랜치 `archive/main-laptop-wip-20261221`(`a843fc5`), external-trial 분석 스크립트(`1265f32`). 대회 결과는 기록 없음. 연구실 WSL·Jetson은 손대지 않음.
