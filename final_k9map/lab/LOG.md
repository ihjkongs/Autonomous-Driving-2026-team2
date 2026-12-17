# 연구실 실행 기록 (시간순)

작성: 연구실 WSL Claude(DESKTOP-G6LDQDH). 시각은 KST.

## 2026-12-15 22:40 — 시작 프롬프트 수신, 폴더 확인, clone

- 사전 확인(22:40:26): `~/projects/Autonomous-Driving-final-k9map`, `~/projects/final_k9map_runs`, `~/projects/final_k9map_inputs`는 모두 없었다.
- clone: `cd ~/projects && git clone --single-branch --branch research/final-k9map-20261215 https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git Autonomous-Driving-final-k9map`
  - HEAD는 `d83aaba431a22174bfd334e4639aa9e55dfc13e7`이다.
- 기존 `~/projects/Autonomous-Driving-final-training`에는 pull·fetch·checkout을 하지 않았다.

## 2026-12-15 22:40–22:42 — W000 연구실 상태 확인(읽기 전용)

- 기록: `~/projects/final_k9map_lab_records/W000_20261215_2242.md`(sha256 `fb24096b5fe6aec4ae0acd8b5aab5143d92edd6a5769ebc67ceb83acb45dfdef`). 같은 내용을 `lab/reports/W000.md`에 복사했다.
- 결론:
  - 실행 중인 작업은 없다.
  - GPU compute 프로세스는 0개다.
  - C: 여유 공간은 119.1GB다.
  - K 패키지 tar와 핵심 파일 5종의 SHA256이 일치한다.
  - 새 작업을 시작할 수 있다.

## 2026-12-15 22:43 — K 패키지를 입력 폴더로 복사

- 명령: `mkdir -p ~/projects/final_k9map_inputs && cp --preserve=timestamps /mnt/c/Users/JiwonMoon/Downloads/k9_knowhow_pkg_261210.tar.gz ~/projects/final_k9map_inputs/`
  - 원본은 그대로 두었다. 이동이나 이름 변경을 하지 않았다.
- 검증: `sha256sum -c final_k9map/transfer/k9_knowhow_pkg_261210.tar.gz.sha256`의 결과는 `OK`다.
  - SHA256: `a5d2c093053a79d13b6f6edf36c7fb9902283c2c66b51aa402cd8f423c5716c5`
  - 크기: 200,016,044 B

## 2026-12-15 22:44 — W000 커밋, push 실패

- 로컬 커밋: `d16abbf`(W000 기록, STATE, LOG)
- `git pull --rebase`는 성공했다.
- `git push`는 실패했다: `fatal: could not read Username for 'https://github.com': No such device or address`. 이 셸에는 HTTPS push 인증이 없다.

## 2026-12-15 22:44–22:56 — W001 실행(커밋 `f56687e`, 실행 폴더 `~/projects/final_k9map_runs/W001`)

- **0단계(22:44:08):** `COMMIT_OK`, `[OK] 연구실 WSL`, load 0.22. clone은 이미 했으므로 건너뛰었다.
- **1단계:**
  - 패키지 `sha256sum -c`의 결과는 `OK`다.
  - `stage_job.sh W001 f56687ed9ef8caa3b7ba5c6dc129c0a1a5dd172a <inputs>/k9_knowhow_pkg_261210.tar.gz`의 결과는 `[OK]`, overlay 14다.
- **2단계:**
  - import 성공. `redirect.txt`는 기대 출력과 diff 결과가 같다.
- **3단계:**
  - K9 재내보내기의 max_abs_diff는 0.0이다.
  - 재내보낸 파일의 SHA256은 `6bf4e201…`로 기준과 다르다. 메타데이터 경로 차이로 추정한다.
- **4단계(22:45:04–22:53:05):**
  - Q 하한 원본·mzK: 8/3/4 B1 12.59초
  - 외곽 하한: 8/4/4 8.89, 8/3/4 9.095, 6/2/3 10.181초
- **5단계(22:53:13–22:54:45):**
  - Q D1 원본: 3/3, 12.18초, 5.79cm
  - 지름길 하한: 3조합 모두 ERROR(`best is None`, 통로 최소 0.09m)
- **6단계(22:54:51–22:56:09):**
  - Q D1 mzK: 원본과 같다.
  - K9를 새 지도에 그대로 넣으면 외곽 0/3(23.9초), 지름길 0/3(4.9초)이다.
- **7단계:**
  - `same_qbound` IDENTICAL, `same_q_d1` IDENTICAL, `MANIFEST_OK`
  - 실행 폴더는 521MB다.
  - 사본 복사에서 `bound_sc/path_*.npz`는 없어서 복사하지 못했다.
- **판정:** 지름길 랩 하한을 뺀 모든 통과 기준을 충족했다. 중단 기준에는 해당하지 않았다.
- 보고: `reports/W001.md`

## 2026-12-15 22:59 — W001 커밋 rebase

- `pull --rebase`가 노트북 커밋(`03ce1d9`…`d6d1b4b`, W004·W005a 승인본)을 받으며 멈췄다.
  - 원인: committer identity가 없어서다(`-c`는 commit 명령에만 적용됐다).
  - 충돌은 없었다.
- 처리: identity 환경변수로 `git commit -C d16abbf` 후 `rebase --continue`를 실행했다.
  - 결과: `9ebeabd`(W000), `5706dcf`(W001)
  - 원격보다 2개 앞서 있다. push는 여전히 인증이 없어 실패한다.

## 2026-12-15 22:59–23:05 — W004 실행(커밋 `6758de7`, 실행 폴더 `~/projects/final_k9map_runs/W004`)

- **0단계:**
  - `pull --ff-only`는 Already up to date다.
  - `COMMIT_OK`, 호스트 `[OK]`, W001 IDENTICAL×2, max_abs_diff 0, 입력 2개 있음, 외곽 8/3/4 정상, load 0.09
- **1단계:** stage `[OK]`, overlay 19
- **2단계:** `patch_check.txt`가 기대 출력과 같다.
- **3단계(22:59:50–23:01:37):**
  - `same_q_d1_patch`는 IDENTICAL이다.
  - 교사선: vm02_v07 8.962초 / 0.1925m, vm03_v07 8.95초 / 0.2123m(infeasible 0)
- **4단계(23:01:45–23:02:33):** 교사 1차 결과
  - vm02 4개: 각 2/6(PCtau.06만 완주)
  - vm03 4개: 0/6
  - 충돌은 8.5–9.5초, (1.3–1.5, 1.2–2.3)에서 났다.
  - X9는 6/6이다.
- **5단계(23:02:48–23:04:27):**
  - 관문 상위 3개 모두 2/16, PF10 0/2다.
  - 선택: `T_out` = vm02_fdec00.8_facc1.5, `teacher_rule_not_met`
- **6단계(23:04:37–23:05:26):**
  - X9 3/3, 14.73초, 17.05cm
  - K9A7 0/3
  - `osc_limit.json`: hp 0.09874 / sign 9.991
- **7단계:** `MANIFEST_OK`, 518MB. `W004_files`는 556KB다.
- **판정:** 통과 기준(생성 기준)을 모두 충족했다. 교사 선택 규칙은 미충족이지만, 지시서에 따라 W005a를 진행한다.
- 보고: `reports/W004.md`

## 2026-12-15 23:07–23:20 — W005a 실행(커밋 `6758de7`, 실행 폴더 `~/projects/final_k9map_runs/W005a`)

- **0단계(23:07:18):** 조건을 모두 충족했다.
  - `grep -i cuda env.txt`는 출력이 없다. 파일에 "cuda" 문자열이 없기 때문이고, 내용상 CUDA는 True다.
  - GPU 여유 6.4GB, RAM 26GiB
- **1–2단계:** stage `[OK]`, overlay 19. `env_check.txt`가 기대와 같다.
- **3단계:** `nohup mzK_dagger.py rounds 1 10 CFG`(PID 330409, 23:07:46 시작, gpu_frac 0.279)
  - 10회차를 23:19:26에 마쳤다.
  - 회차별 빠른 점검은 모두 0/6이다. 수집은 r2부터 60/60 충돌이다.
  - 75분 STOP은 필요 없었다.
- **4단계:** `cands` NONE이라 지시서 규칙대로 S_r9·S_r10 D1만 쟀다(23:19:43–23:19:56).
  - 결과: 둘 다 0/3(8.9–9.0초 충돌), `D1_RANKING []`
  - D2·TM6는 건너뛰었다. `choice.json`(choice null)은 연구실이 직접 썼다.
- **5단계:** `CHOICE none`, `MANIFEST_OK`, 597MB
- **판정:** 중단 기준에는 해당하지 않는다. 모델 자격은 미충족(choice null)이다.
- 보고: `reports/W005a.md`

## 2026-12-16 00:12–00:14 — push 복구

- 2026-12-15 23:32 무렵 이전 Claude 프로세스가 끝나 지시서 감시가 멈췄다. 00:12에 새 세션에서 확인했다.
- clone 로컬 `credential.helper`를 Windows Git Credential Manager로 설정했다. 전역 설정은 바꾸지 않았다.
- `pull --rebase` 후 push가 성공했다(`fc5fe29..1a752e6`). 그때까지 쌓인 W000–W005a 보고가 원격에 올라갔다.

## 2026-12-16 00:15–00:26 — W004b 실행(커밋 `c91e043`, 실행 폴더 `~/projects/final_k9map_runs/W004b`)

- **0단계(00:15:14):** `COMMIT_OK`, 호스트 `[OK]`, 교사선 두 파일, W004 `IDENTICAL`
  - W005a(PID 330409)는 이미 23:19:26에 끝나 있었다. 그래서 STOP 파일은 만들지 않았다.
- **1–2단계:** stage `[OK]`, overlay 19. `patch_check.txt`가 기대와 글자 단위로 같다.
- **3단계(00:15:50–00:18:35):** 39 jobs. 12개 변형 모두 6/6 완주했다.
  - 여유가 가장 작은 것은 g90ep 두 개(2.19·2.67cm)다.
- **4단계(00:19:53–00:24:51):** 관문 상위 6개 모두 16/16, PF10 2/2였다. osc 조건 때문에 통과는 0개다.
  - `T_out` = vm03_fdec00.8_facc1.5_varKu11(`teacher_rule_not_met`)
- **5단계(00:24:57–00:25:47):** X9 3/3, 14.73초, hp_rms 0.0402, 반전율 7.138
  - `osc_limit`: hp 0.0603 / sign 10.707
- **6단계:** `MANIFEST_OK`. 실행 폴더 519MB, `W004b_files` 576KB
- **판정:** 통과 기준을 충족했다(`teacher_rule_not_met`이지만 관문 16/16·PF10 2/2). → W005a2 시작
- 보고: `reports/W004b.md`

## 2026-12-16 00:27–00:53 — W005a2 실행(커밋 `c91e043`, 실행 폴더 `~/projects/final_k9map_runs/W005a2`)

- **0단계(00:27:51):** 조건을 모두 충족했다. GPU 여유 6.4GB, RAM 여유 26GiB, W005a 종료됨.
- **1–2단계:** stage `[OK]`, overlay 19. `env_check.txt`가 기대와 같다.
- **3단계:** `nohup mzK_dagger.py rounds 1 10 CFG`(PID 348855, 00:28:13 시작, gpu_frac 0.279)
  - 10회차를 00:51:21에 마쳤다. 예외 없음.
  - 수집 완주는 회차마다 20–31/60이다.
  - 빠른 점검 부분 완주: r2 PF 2/2, r3 TM 1/2, r9 TM 2/2. 6개 모두 완주한 회차는 없다.
- **4단계(00:51:37–00:52:00):** `cands` NONE이라 지시서 규칙대로 S_r9·S_r10 D1만 쟀다.
  - 결과: 둘 다 0/3, (−9, 2.8) 부근에서 충돌
  - `D1_RANKING []`이라 D2·TM6는 건너뛰었다. `choice.json`(null)은 연구실이 썼다.
- **5단계:** `CHOICE none`, `MANIFEST_OK`, 698MB(데이터 132MB)
- **판정:** 중단 기준에는 해당하지 않는다. 모델 자격은 미충족(choice null)이다. 지시서에 따라 W005b로 넘어간다.
- 보고: `reports/W005a2.md`

## 2026-12-16 00:53–00:55 — W005b 중단(커밋 `db6a0d4`, 실행 폴더 `~/projects/final_k9map_runs/W005b`)

- 지시서는 00:40 개정판(`choice_osc`)을 썼다. 시작 직전에 pull했다(HEAD `9bf4006`).
- **0단계(00:53:58):** 조건을 모두 충족했다.
- **1단계:** stage `[OK]`, overlay 20
- **2단계:** `env_check.txt`가 기대와 같다.
  - A2 선택 결과는 `[STOP] no W005a2 student`다. 네 가지 규칙(choice, rank_d1, 진동 대체, cands.txt)이 모두 비었다.
- 지시서 문구("A2PT·A2TS가 없으면 멈추고 보고")대로 멈췄다. 시뮬·학습은 없다. 실행 폴더는 `MANIFEST_OK`, 516MB
- 사용자 지시에 따라 W007은 시작하지 않는다. 노트북 지시서를 10분 간격으로 기다린다.
- 보고: `reports/W005b.md`

## 2026-12-16 00:55–01:05 — 지시서 대기

- 00:55:23부터 10분 간격으로 pull했다.
- 01:05:24 첫 pull에서 노트북 지시서가 올라와 있었다: `8990de4` W005c·W005b2 신규, W007·W008 입력 변경, `4777b77` 순서 W005c → W005b2 → W007 → W008

## 2026-12-16 01:05–01:44 — W005c 실행(커밋 `c91e043`, 실행 폴더 `~/projects/final_k9map_runs/W005c`)

- **0단계(01:05:35):** 조건을 모두 충족했다. 교사선 sha256 일치
- **1–2단계:** stage `[OK]`, overlay 19. `env_check.txt`가 기대와 같다. `osc_limit.json`은 W004b 것을 복사했다.
- **3단계(01:05:56–01:08:04):** `teach_jobs_check.txt`가 기대와 같다.
  - 교사 Ku12v6: 관문 16/16, PF10 2/2, 여유 14.32cm, `passed`
- **4단계:** DAgger(PID 359469, 01:08:12–01:41:31), 10회차. 예외 없음
  - 빠른 점검은 r3–r10이 모두 6/6이다.
- **5단계(01:41:39–01:43:35):** cands S_r7–S_r10(대체 아님)
  - D1: 모두 3/3, 10.35–10.38초. hp 0.0633–0.0655가 한계 0.0603을 넘었다.
  - `D1_RANKING []` → `cp rank_d1.json choice.json`. D2·TM6는 재지 않았다.
- **6단계:** `CHOICE none`, `MANIFEST_OK`, 779MB
- **판정:** 중단 기준에는 해당하지 않는다. 모델 자격은 미충족이다(직선 진동만 초과). 지시서에 따라 W005b2로 넘어간다.
- 보고: `reports/W005c.md`

## 2026-12-16 01:45–02:32 — W005b2 실행(커밋 `db6a0d4`, 실행 폴더 `~/projects/final_k9map_runs/W005b2`)

- **0단계(01:45:18):** 조건을 모두 충족했다.
- **1–2단계:** stage `[OK]`, overlay 20. `env_check.txt`가 기대와 같다.
  - A2 = W005c S_r7(`d1_osc_only_first`)
- **3단계(01:45:41–01:46:10):** 작동 확인 조건을 모두 충족했다.
- **4단계(01:46:15–01:48:22):** `OPP_PASS T`(28/28). A2 기준값은 4/28, 접촉 22다.
- **5단계:** 앞차 DAgger(PID 371891, 01:48:31–02:23:22), 10회차. 예외 없음
  - 빠른 점검은 모두 6/6이다.
  - 앞차 접촉 비율이 줄었다.
- **6단계(02:23:30–02:32):** D1 5개 모두 3/3이나 hp가 한계를 넘었다 → `osc_fallback`
  - 2대 관문 통과 0(S_r7 22/28이 최고) → `TOP` 빈 값. D2·TM6는 건너뛰었다.
  - `choice.json`(null)과 `choice_osc.txt`(미계산)는 연구실이 썼다.
- **7단계:** `CHOICE none`, `MANIFEST_OK`, 764MB
- **판정:** 중단 기준에는 해당하지 않는다. 모델 자격은 미충족이다. 지시서에 따라 W007로 넘어간다.
- 보고: `reports/W005b2.md`

## 2026-12-16 02:33–02:44 — W007 실행(커밋 `48beeaf`, 실행 폴더 `~/projects/final_k9map_runs/W007`)

- **0단계(02:33:13):** 조건을 모두 충족했다.
- **1–2단계:** stage `[OK]`, overlay 21. `env_check.txt`가 기대와 같다.
  - targets: B none, A2 = W005c S_r7. X9 sha256 일치
- **3단계:** A2 계약 `ok`
- **4단계(02:33:50–02:43:56):** 판정 시드를 1회 사용했다. A2·X9f 각 35회, 오류 0
  - 결과: `JUDGE_PASS A2 X9f`
- **5단계:** A2 TS 사본(sha 일치, max_speed 8). `MANIFEST_OK`
- 보고: `reports/W007.md`

## 2026-12-16 02:45–02:56 — W008 실행(커밋 `48beeaf`, 지시서 02:39 개정판, 실행 폴더 `~/projects/final_k9map_runs/W008`)

- **0단계(02:45:09):** 조건을 모두 충족했다. W007 B none, A2 계약 True
- **1–2단계:** stage `[OK]`, overlay 21. `env_check.txt`가 기대와 같다. `drivers.txt` A2 = W005c S_r7
- **2b단계(02:45:42–02:50:05):** BEXTRA = W005b2 S_r7(기대와 같음). 계약 `ok`. 단독 판정 35회 → `JUDGE_PASS B`
- **작동 확인(~02:50:23):** 88작업, 결과 4줄, Traceback 0
- **3단계(02:50:32–02:54:33):** 4묶음 176회, 오류 0. `JUDGE2_PASS` 빈 값(B 18/40, A2 4/40)
- **4단계(02:55:40):** `DEPLOY B best_effort_2car_failed`
- **5단계:** `MANIFEST_OK`, 사본 2.6MB(B TS 포함)
- **기타:** 0단계 `ps` 출력의 VS Code 서버 `--connection-token` 값이 W005a2–W007 보고로 push돼 있었다. lab 파일에서 `<REDACTED>`로 가렸다(이력에는 남음).
- **판정:** 중단 기준에 해당하지 않는다. 사용자 지시 순서의 마지막 지시서다. 새 지시서를 기다린다.
- 보고: `reports/W008.md`

## 2026-12-16 05:25 — 사용자 지시

- "이력 정리는 나중에 하고, 모델 만드는 작업을 계속 돌리자." 토큰 이력 정리(force-push)는 보류했다. scratchpad 임시 복제본에서 시작했던 정리 작업은 중단됐고 원격·조정용 clone은 바뀌지 않았다. 새 승인 지시서(W009~)를 같은 규칙으로 이어서 실행한다.

## 2026-12-16 05:26–05:37 — W009 실행(커밋 `48beeaf`, 실행 폴더 `~/projects/final_k9map_runs/W009`)

- **0단계(05:26:15):** 조건을 모두 충족했다. 상태 `승인(사용자, 05:21)`, B SHA256 일치
- **1–2단계:** stage `[OK]`, overlay 21. `env_check.txt`·`jobs_cap.txt`가 기대와 같다. 작동 확인 2줄, Traceback 0
- **3단계(05:26:54–05:37:04):** 5묶음 300회, 오류 0
- **4단계:** `CAP_SIM 5`. 상한 3·4·5 완주 30/60(접촉은 정지 차만), 6 25/60, 8 27/60
- **5단계:** `MANIFEST_OK`, 사본 192KB
- 보고: `reports/W009.md`

## 2026-12-16 05:38–05:41 — W010 실행, 4단계 중단(커밋 `3339450`, 실행 폴더 `~/projects/final_k9map_runs/W010`)

- **0단계(05:38:46):** 조건을 모두 충족했다. GPU 여유 6454MiB, W009 보고 커밋됨
- **1–2단계:** stage `[OK]`, overlay 21. `env_check.txt` 기대와 같음, `extra_dirs` 10줄
- **3단계(05:39:01–05:39:27):** 작동 확인 조건 충족(작업 18, 결과 2줄, `wait`·`at_rel`, rows 135, `tb` null)
- **4단계(05:39:34–05:41:10):** 교사 dev2 23/36, 접촉 12, **벽 1** → 중단 기준. DAgger 시작 안 함
- `MANIFEST_OK`, 사본 68KB. 판정 시드 안 씀
- 보고: `reports/W010.md`. 10분 간격 `git pull`로 고친 지시서를 기다린다.

## 2026-12-16 05:52– — W011 실행 중(커밋 `3339450`, 실행 폴더 `~/projects/final_k9map_runs/W011`)

- **0단계(05:52:49):** 조건을 모두 충족했다. 교사선 sha `cba39c1a…824d` 일치, W010 실행 중 아님, GPU 여유 6454MiB
- **1–2단계:** stage `[OK]`, overlay 21. `env_check.txt` 기대와 같음. `W010_DEPLOY missing` → REF = B, `REF_OK`. STATE level null
- **3단계(05:53:14–05:59:18):** 작업 64·9, `teach_jobs_check` 기대와 같음(`TP_DIFF ['plan_plant', 'vmax']`). 교사 8종 모두 관문 16/16·PF10 2/2
  - PF10 랩: Ku11 v6.5/7.0/7.5/8.0 = 9.82/9.62/9.47/9.40초(여유 4.46/6.39/6.39/6.39cm), Ku12 = 9.97/9.80/9.70/9.63초(여유 14.4–15.2cm)
  - `LEVEL` 4줄, 단계마다 Ku11이 먼저
- **4단계(05:59:23–05:59:32):** 작동 확인 조건 충족(T1 Ku11v65, `collision`, rows 114, `wait`, `tb` null)
- **5단계:** 사다리 05:59:37 시작(PID 430663). 연구실 감시가 1분마다 GPU·RAM을 기록하고, DAgger 45분 STOP, 단계 결과 push, 240분 상한(09:52)을 맡는다.
- **사다리(05:59:37–06:27:04):** 6.5 단계 교사 Ku12v65(Ku11v65는 2대 벽 3). DAgger 6회차 20분 56초. 후보 S_r4 1개(D1 10.05초)가 2대 dev 벽 4·완주 14 < 16 → `STAGE_FAIL 6.5 no_dev_pick`, `LADDER_END DEPLOY B keep`. 06:27 중간 결과 push(`7da8927`)
- **6단계(06:28:24):** `MANIFEST_OK`, 692MB, 사본 228KB(+ 연구실이 `L65/` 기록 복사)
- **판정:** 중단 기준에 해당하지 않는다(사다리 규칙대로 끝). 판정 시드 안 씀. 보고: `reports/W011.md`. 새 지시서를 기다린다.

## 2026-12-16 06:50 — W011b 0단계, 해당 없음

- W013 알림(06:50)을 받고 지시서 목록을 보니 W011b(06:13)·W012(06:06)·W011c(06:43)가 있었다. 순서는 W011b → W012 → W011c → W013
  - 연구실 감시가 감시 시작 뒤 바뀐 지시서만 봐서 W011b·W012를 06:28에 바로 시작하지 못했다(약 20분 늦음).
  - 이제부터는 지시서가 끝날 때마다 승인 지시서 전체를 확인한다.
- 0단계: 조건 충족(`COMMIT_OK`, `TOOLS_SAME`, `LADDER_NOT_RUNNING`). 판단 `W011B_SKIP W011 level 6.5 already used Ku12v65` → 실행 폴더 없이 끝. 보고 `reports/W011b.md`

## 2026-12-16 06:51–07:11 — W012 완료(커밋 `3339450`, 실행 폴더 `~/projects/final_k9map_runs/W012`)

- **0단계(06:51:11):** 조건 모두 충족(`COMMIT_OK`, `OVERLAY_SAME`, `LADDER_NOT_RUNNING`, `W011B_NOT_RUNNING`, B sha 일치)
- **1–2단계(06:51):** stage `[OK]`, overlay 21. `env_check.txt` 기대와 같음. `LAD none no_file`. `jobs_gap.txt` 224 jobs, 시나리오 14종, gap 4종. 작동 확인 2줄, Traceback 0
- **3단계(06:51:51–07:07:23):** g10 → g05 → g08 → g12, 448회, Traceback·`outcome: error` 0
- **4단계(07:07:28–07:07:31):** 거짓 정지 모두 0. T 접촉 30/14/10/10, B 38 그대로. `GAP_OK g05 g08 g10 g12`, `GAP_SIM g05`, `REPRO_W009 same 23 23`
- **5단계(07:08:49):** `MANIFEST_OK`, 실행 폴더 538MB, 사본 256KB
- 판정 시드 안 씀. 보고: `reports/W012.md`. 다음은 W011c(선행 조건 `W012.md`)

## 2026-12-16 07:11– — W011c 실행 중(커밋 `3339450`, 실행 폴더 `~/projects/final_k9map_runs/W011c`)

- **0단계(07:11:37):** 조건 모두 충족(`COMMIT_OK`, `TOOLS_SAME`, `ladder_level.sh` sha `8373b0ec…22a8` 일치, `W011.md`·`W011b.md`·`W012.md` 있음, W011·W011b `NOT_RUNNING`, W011 입력 파일 모두 있음, 07:11 < 09:00, GPU 계산 프로세스 0)
- **1–2단계(07:11–07:12):** stage `[OK]`, overlay 21. `env_check.txt`는 W011과 경로만 다름. `W011C_LADDER 6.5:Ku12v65 7.0:Ku12v70 7.5:Ku12v75 8.0:Ku12v80`, `REF B PREV B None 10.35`, B sha 일치, `EXTRA0 6 dirs [60, 60, 60, 60, 60, 60] episodes`, `OUTF` = `W011c_files`
- **3단계:** 사다리 07:12:13 시작(PID 447580). 첫 줄 `LADDER start levels [6.5 7.0 7.5 8.0] rounds 6 stop_after 0900 gpu_frac 0.279 seed0 301500000 tm_share 0.7 tm_w 1.0 init0 …/W011/out/dagger/dL65/ts/S_r4.ts extra0 [6개]`. 연구실 감시(1분 자원 기록, DAgger 45분 STOP, 단계 결과 push, 200분 상한 10:32)
- **사다리(07:12:13–07:41:19):** 교사 Ku12v65 `TCHECK ok`(벽 2). DAgger 07:14:05–07:35:53, r1 수집 error 0·TM 38/60. 후보 S_r3·S_r5·S_r6(dev D1 10.10–10.12초). dev2 S_r6 17/36 벽 1, S_r3 15/36 벽 3 → `STAGE_FAIL 6.5 no_dev_pick`, `LADDER_END DEPLOY B keep`. 07:41 단계 결과 push(`16a6c5f`)
- **4단계(07:41:58):** `MANIFEST_OK`, 694MB, 사본 152KB
- **판정:** 중단 기준 해당 없음(사다리 규칙대로 끝). 판정 시드 안 씀. 보고: `reports/W011c.md`
- pull에서 W013 수정(`37e96bb`)을 받았다. W013은 W014(노트북 작성 중) 보고까지 기다린다. W014 지시서가 올라오면 이어 간다.

## 2026-12-16 07:54– — W014 실행 중(커밋 `2e313b9`, 실행 폴더 `~/projects/final_k9map_runs/W014`)

- 07:54 감시 pull에서 W014 지시서(승인, `5432831`)를 받았다.
- **0단계(07:54:33):** 조건 모두 충족(`COMMIT_OK`, `OPP_SAME`, `W011C_NOT_RUNNING`, W012 `res_all.json` 있음, B sha 일치)
- **1–2단계(07:54–07:55:08):** stage `[OK]`, overlay 23. `jobs_slow.txt` 기대와 같음(140 jobs, 5변형). 작동 확인 2줄, Traceback 0
- **3단계:** 07:55 시작(`a15g10` → `g05` → `a15g05` → `a10g05` → `g10`)
- **3단계(07:55:14–08:02:24):** 280회, Traceback·`outcome: error` 0
- **4단계(08:02:30–08:02:34):** 서 있는 차 접촉 사전 감속 3변형 36, 근접 정지만 36. 거짓 감속·거짓 정지 0. `SLOW_BEST B B@a10g05 standing 36 contact 37`, `REPRO_W012 g05/g10 same 56 56`
- **5단계(08:03):** `MANIFEST_OK`. 사본 명령 하나가 `res_all.json`을 잡아 `KeyError: 'summary'` → `res_all.json`만 빼고 다시 실행(보고에 적음). 사본 316KB
- 판정 시드 안 씀. 보고: `reports/W014.md`. 다음 W011d

## 2026-12-16 08:05– — W011d 실행 중(커밋 `3339450`, 실행 폴더 `~/projects/final_k9map_runs/W011d`)

- **0단계(08:05:09):** 조건 모두 충족(`COMMIT_OK`, `TOOLS_SAME`, `ladder_level.sh` sha 일치, `W011c.md`·`W014.md` 있음, W011·W011b·W011c `NOT_RUNNING`, 입력 파일 모두 있음, 08:05 < 09:30, GPU 계산 프로세스 0)
- **1–2단계(08:05:3x):** stage `[OK]`, overlay 21. `env_check.txt`는 W011c와 경로만 다름. `W011D_LADDER 6.5:Ku12v65 7.0:Ku12v70 7.5:Ku12v75 8.0:Ku12v80`, `REF B PREV B None 10.35 … history 2`, B sha 일치, `EXTRA0 12 dirs […] episodes 720`, `OUTF` = `W011d_files`
- **3단계:** 사다리 08:05:44 시작(PID 460145). 첫 줄 `LADDER start levels [6.5 7.0 7.5 8.0] rounds 6 stop_after 0930 gpu_frac 0.279 seed0 301700000 tm_share 0.7 tm_w 1.0 init0 …/W011c/out/dagger/dL65/ts/S_r6.ts extra0 [12개]`
- 시각 정정: 보고 머리의 작성 시각을 실제 커밋 시각에 맞게 고쳤다(W012 07:12 → 07:10, W011c 07:50 → 07:44, W014 08:10 → 08:04). 결과 값은 바뀌지 않았다.
- **사다리(08:05:44–08:42:04):** 교사 Ku12v65 `TCHECK ok`. DAgger 08:07:34–08:29:55, r1 error 0·TM 38/60. 후보 S_r3–S_r6, dev2 S_r3·S_r6 벽 0 → `SPICK S_r3`. 판정 시드로 D65 판정: 단독 `JUDGE_PASS`, 2대 18/40 벽 2(TM `opp5` s 16.75) → `STAGE_FAIL 6.5 D65 judge2 wall 2`, `LADDER_END DEPLOY B keep`. 08:42 단계 결과 push(`0e36963`)
- **4단계(08:42:29):** `MANIFEST_OK`, 703MB, 사본 200KB
- **판정:** 중단 기준 해당 없음. 판정 시드는 D65 하나에 1회. 보고: `reports/W011d.md`. pull에서 W014b 지시서(승인, W011d 뒤·W013 앞)를 받았다. 다음 W014b

## 2026-12-16 08:44– — W014b 실행 중(커밋 `a9231af`, 실행 폴더 `~/projects/final_k9map_runs/W014b`)

- **0단계(08:44:32):** 조건 모두 충족(`COMMIT_OK`, `SIM_SAME`, `W014.md`·`W011d.md` 있음, `W011D_NOT_RUNNING`, W014 `res_all.json` 있음, B sha 일치, GPU 계산 프로세스 0)
- **1–2단계(08:44:40–08:45:03):** stage `[OK]`, overlay 23. `env_check.txt`는 W014와 같고 끝에 `'arcs_extra': (), 'corr_k': 0.0, 'iso_sides': 2`만 더해짐. `jobs_slow.txt` 기대와 같음(168 jobs, 6변형). 작동 확인 2줄, Traceback 0
- **3단계:** 08:45 시작(`ab3g05` → `ab1g05` → `g05` → `ab3d15g05` → `ab3g10` → `a10g05`)
- **3단계(08:45:17–08:54:09):** 336회, Traceback·`outcome: error` 0
- **4단계(08:54:24–08:54:28):** `SLOW_BEST B B@ab3g10 standing 35 contact 36`, `REPRO_W014 g05/a10g05 same 56 56`. 거짓 감속·거짓 정지 0
- **5단계(08:54:35):** `MANIFEST_OK`. 사본 명령이 W014와 같은 `KeyError` → `res_all.json`만 빼고 다시 실행(보고에 적음). 사본 380KB
- 판정 시드 안 씀. 보고: `reports/W014b.md`. 다음 W013(선행 조건 확인)

## 2026-12-16 09:06–09:44 — W011e(커밋 `3339450`, 사다리 도구 `ladder_level_e.sh` `b5cc529`, 실행 폴더 `~/projects/final_k9map_runs/W011e`)

- 08:56 감시 시작, 09:06 pull에서 W011e 지시서(승인, `ccf74b9`)를 받았다. W013은 W011e 보고를 기다린다(`a939ad6`).
- **0단계(09:06:23):** 조건 모두 충족(`COMMIT_OK`, `TOOLS_SAME`, `ladder_level_e.sh` `5e387f70…8d65`·`ladder_level.sh` `8373b0ec…22a8`·`S_r3.ts` `51700f79…8e2` 일치, `W011d.md`·`W014b.md` 있음, W011–W011d `NOT_RUNNING`, 입력 18폴더 있음, 09:06 < 10:00, GPU 계산 프로세스 0)
- **1–2단계(09:06:33–09:06:40):** stage `[OK]`, overlay 21. `env_check.txt`는 W011d와 경로만 다름. `W011E_LADDER` 4단계, `REF B PREV B None 10.35 … history 3`, `EXTRA0 18 dirs … 1080`, `OPP_SPEC_CHECK … pp 0.417 pp_v>=4.5 0.141 … wait 0.307`, `OUTF` = `W011e_files`
- **3단계:** 사다리 09:06:45 시작(PID 474243). 첫 줄 `… stop_after 1000 … seed0 301800000 tm_share 0.7 tm_w 1.0 opp_spec {"p_wait": 0.3, "v": [2.5, 5.5]} init0 …/W011d/…/S_r3.ts extra0 [18개]`
- STATE 저장공간 합계 정정: 10.5GB → 10.7GB(`du -s` 10717MB, 08:56)
- **세션 재시작(09:34쯤):** 연구실 Claude 세션이 다시 시작되면서 감시·자원 기록 프로세스가 죽었다(마지막 자원 기록 09:34:05). 사다리는 `nohup`이라 그대로 끝났다. 09:53에 확인했고, 09:44:44–09:54:44에는 아무것도 돌지 않았다.
- **사다리(09:06:45–09:44:44):** 교사 `TCHECK ok`. DAgger 09:08:36–09:33:10, r1 error 0·TM 42/60. 후보 S_r3·S_r5·S_r6, dev2 벽 0 → `SPICK S_r3`. 판정 시드로 D65 판정: 단독 `JUDGE_PASS`, 2대 18/40 벽 2(TM `opp5` s 16.84·16.34) → `STAGE_FAIL 6.5 D65 judge2 wall 2`, `LADDER_END DEPLOY B keep`. 단계 결과 push 09:54(`fa8ce10`, 위 공백으로 약 10분 늦음)
- **4단계(09:54:44):** `MANIFEST_OK`, 720MB, 사본 208KB
- **판정:** 중단 기준 해당 없음. 판정 시드는 D65 하나에 1회. 보고: `reports/W011e.md`(09:56). 다음 W013

## 2026-12-16 09:56–11:12 — W013(커밋 `3339450`, 실행 폴더 `~/projects/final_k9map_runs/W013`)

- **0단계(09:56:55):** 조건 모두 충족(`COMMIT_OK`, `LADDER_PY_SAME`, 보고 8개 있음, W011–W011e `NOT_RUNNING`, `vprof` 10개, GPU 계산 프로세스 0)
- **1–2단계(09:57:02–09:57:12):** stage `[OK]`, overlay 21. `env_check.txt`·`cfg.txt` 지시서 기대와 글자까지 같음. `BASE B level None d1_lap 10.35 teacher W005c ref B from W011e_files`, B sha `bd0f841a…065b`
- **3단계:** `w013_sac.sh` 09:57:24 시작(PID 485802). 자원 기록은 세션과 분리해(`setsid`) 돌린다.
- 세션이 다시 시작돼 W013 감시가 죽었고 10:57에 다시 걸었다. 학습과 자원 기록은 끊기지 않았다(`Traceback` 0). 체크포인트 이름이 지시서의 `ck_0020m`·`ck_0040m`이 아니라 `ck_0019m`·`ck_0039m`이다(스크립트가 이름의 분으로 라벨을 붙인다).
- **학습·판정(09:57:24–11:11:48):** SAC rc 0. 후보 4개 내보냄(`S_r59`와 `S_r60`은 같은 가중치). dev2 벽 0 → `SPICK S_r60`. 판정 시드로 R1 판정: 단독 `JUDGE_PASS` 9.95초, 2대 15/40 벽 2 → `STAGE_FAIL`, `R1_END DEPLOY B keep`. 단계 결과 push 11:12(`830b75f`)
- **4단계(11:12:29):** `MANIFEST_OK`, 658MB, 사본 184KB. 중단 기준 해당 없음. 보고: `reports/W013.md`(11:13)

## 2026-12-16 10:57–11:14 — W015(커밋 `2162a5d`, 실행 폴더 `~/projects/final_k9map_runs/W015`)

- **0단계(10:57:48):** 조건 모두 충족(`COMMIT_OK`, `SIM_SAME`, 호스트 `[OK]`). `W013_RUNNING` → `WK=2`. pull에서 바뀐 도구는 새 파일 2개뿐이고 `w013_sac.sh`·`ladder.py`는 그대로다
- **1–2단계(10:57:5x–10:58:32):** stage `[OK]`, overlay 24. 모델 SHA256 3개, `env_check.txt`, `jobs.txt` 모두 기대와 같음. 작동 확인 `done 2 runs 20.3 s errors 0`
- **3단계:** 10:58:44 시작(PID 499701, 워커 2, `c1` → `c2` → `c4` → `c3`)
- **`c1`(10:58:44–11:00:07):** 36회, 오류 0. B는 R16a·R16b에서 상한 2.0–5.0 모두 완주 0/3 → `REAL_PICK_NOCODE none`, `PLANT_CHECK` 4줄 `consistent`. `W015_files/early_c1/` 11:00 push(`dd7a282`)
- **`c2`·`c4`·`c3`(11:00:07–11:14:16):** 오류 0, 합계 198회. 워커 2를 끝까지 씀
- **4단계(11:14:25):** `REAL_PICK_NOCODE X9@L2.0@none(25.00; 24.78/25.00)`, `REAL_PICK_SC none`, `QUALIFIED 1 of 31`. `MANIFEST_OK`, 540MB, 사본 356KB. 전체 결과 push 11:15(`1007580`)
- 중단 기준 해당 없음. 판정 시드 안 씀. 보고: `reports/W015.md`(11:15)

## 2026-12-16 11:25–11:54 — W015b(커밋 `0be05e0`, 실행 폴더 `~/projects/final_k9map_runs/W015b`)

- 11:25 pull에서 W015b 지시서(승인)와 W016 초안(승인 대기)을 받았다. W016은 실행하지 않는다.
- **0단계(11:25:47):** 조건 모두 충족(`COMMIT_OK`, `SIM_SAME`, `W015_DONE`). `W013_NOT_RUNNING` → `WK=4`(2단계 블록의 `WK=2`만 4로 바꿈)
- **1–2단계(11:25:5x–11:26:21):** stage `[OK]`, overlay 25. B SHA256·`env_check.txt`·`jobs.txt`(35 jobs, 765 jobs·poses 153·track 50.9) 기대와 같음. 작동 확인 두 줄 모두 `errors 0`
- **3–5단계:** 11:26:42 시작(PID 507301)
- **A(11:26:42–11:33:29):** 105회 오류 0, `CALIB_MATCH C3 C4`. `early_A/` 11:33 push(`9082355`)
- **B(–11:45:34):** 114회 오류 0. `FIELD_PICK_NOCODE B@L2.6@none(19.63 s)`, `FIELD_PICK_SC B@L5.0@sc20n(15.31 s)`, `QUALIFIED 20 of 22`
- **C(–11:54:31):** 765회 오류 0. 모든 변형 `locked` 0, 충돌 18 → `RESTART_BEST cs0`(동점). 현장 잠김 재현 안 됨
- **6단계(11:54:40):** `MANIFEST_OK`, 541MB, 사본 880KB. 전체 결과 push 11:55(`a58aa1c`). 중단 기준 해당 없음. 보고: `reports/W015b.md`(11:56)
- W016은 초안(승인 대기)이라 실행하지 않았다.

## 2026-12-16 13:37–14:12 — W016(커밋 `ffbe4fd`, 실행 폴더 `~/projects/final_k9map_runs/W016`)

- 11:56에 건 지시서 감시가 13:16–13:26 사이 세션 재시작으로 죽었다. 13:37에 사용자가 확인을 요청해 pull했고 W016 승인(13:35, `7ad039e`)을 받았다.
- **0단계(13:37:22):** 조건 모두 충족(`COMMIT_OK`, `SIM_SAME`, `W015B_DONE`, `CALIB_MATCH` C3·C4, B SHA256 일치, 다른 작업 없음)
- **1–2단계(13:37:2x–13:37:35):** stage `[OK]`, overlay 25. `env_check.txt`·`plant_dr.txt`·`teachers_preview.txt` 기대와 같음. `SMOKE_COND R 910 TM 90 loss 0.72`
- **3단계:** 13:37:58 시작(PID 535020). 자원 기록과 시간 규칙(DAgger 60분·전체 120분 STOP)은 세션과 분리한 프로세스로 돌린다.
- **교사(13:38–13:39:13):** 18회 오류 0, `TCHOICE T_R1`. 13:39 push(`6d7ef36`)
- **DAgger(13:39:13–14:05:52):** 6회차 rc 0, 오류 0. STOP 만들지 않음
- **평가·dev2(–14:12:35):** 54회 모두 완주 → `REF B@L2.6@none 19.63`, `RPICK S_r6@L8.0@none 12.07`. dev2 16/36 벽 0. `W016_END`
- **4단계(14:12:45):** `MANIFEST_OK`, 737MB. 결과·모델 push 14:13(`61699ff`). 중단 기준 해당 없음. 보고: `reports/W016.md`(14:14)

## 2026-12-16 14:14–14:19 — W016b(커밋 `ffbe4fd`, 실행 폴더 `~/projects/final_k9map_runs/W016b`)

- 14:14 W016 보고를 push할 때 W016b 승인(14:13, `8684315`)을 받았다.
- **0–1단계(14:14:29):** 조건 모두 충족(`W016_END`, 후보 3개, `res_e.json` 있음, 다른 작업 없음). stage `[OK]`, overlay 25
- **2단계(14:14:37–14:19:01):** 18 jobs, 54회 오류 0. 9조합 모두 `FULL` → `FIELD_CAND S_r6@L8.0@none FULL 12.15`. `MANIFEST_OK`, 540MB, 사본 112KB
- 중단 기준 해당 없음. 판정 시드 안 씀. 보고: `reports/W016b.md`(14:19)

## 2026-12-16 15:24–15:40 — W017(커밋 `6091d85`, 실행 폴더 `~/projects/final_k9map_runs/W017`)

- 15:24 지시서 감시가 W017 승인(`0c9e483`)을 받았다.
- **0–2단계(15:24:48–15:25:1x):** 조건 모두 충족(`COMMIT_OK`, `SIM_SAME`, R16·B·지도 SHA256 일치, 다른 작업 없음). overlay 31, `env_check.txt` 기대와 같음
- **3단계:** 15:25:20 시작(PID 558067)
- **A(–15:26:58):** 72회 오류 0, `PLANTS C4`. R16 상한 8의 s 12.5–18.5 충돌은 0/12. 15:27 push(`7198b0b`)
- **B(–15:27:50):** 교사선 rc 0, 24회 오류 0, `TCHOICE T2`. 15:28 push(`7e19fde`)
- **C(–15:37:52):** DAgger 5회차 rc 0, 오류 0. STOP 만들지 않음
- **D(–15:39:42):** 108회 오류 0, C3·C4 54/54, C1·C2 0/54 → `PICK none`, `W017_END`. 15:40 push(`a1130ad`)
- **4단계(15:40:04):** `MANIFEST_OK`, 670MB. 중단 기준 해당 없음. 보고: `reports/W017.md`(15:41)

## 2026-12-16 17:16 — W017c(복사만)

- 17:16 사용자가 확인을 요청해 pull했고 W017c·W018 승인(17:15, `c6d0d74`)을 받았다. W017b는 폐기라 실행하지 않았다.
- 17:16:39 `S_r5.ts` 복사, SHA256 일치(`4cc9f375…d21bf0ca`), 17:16:44 push(`d5bb3b1`). 보고: `reports/W017c.md`

## 2026-12-16 17:16–17:34 — W018(커밋 `6091d85`, 스크립트 `800e06e`, 실행 폴더 `~/projects/final_k9map_runs/W018`)

- **0–2단계(17:16:50–17:17:00):** 조건 모두 충족(`COMMIT_OK`, `OVERLAY_SAME`, `w018.sh`·R16·지도 SHA256 일치, 다른 작업 없음). overlay 31, `env_check.txt` 기대와 같음
- **3단계:** 17:17:15 시작(PID 581485)
- **교사(–17:18:02):** 30회 오류 0, `TCHOICE T7`. 17:18 push(`c6643ad`)
- **DAgger(17:18:03–17:29:23):** 5회차 rc 0, 오류 0. STOP 만들지 않음
- **평가(–17:32:08):** 108회 오류 0 → `PICK_SAFE S_r4@L8.0@none` 11.40, `PICK_FAST S_r5@L8.0@none` 11.12. 모델 push 17:32(`b035bcc`), 17:33(`b61789f`)
- **2대 dev2(–17:34:18):** R17s 17/36 벽 1, R17f 20/36 벽 0, R16 9/36 벽 0. `W018_END`. 17:34 push(`17d7057`)
- **4단계(17:34:31):** `MANIFEST_OK`, 702MB. 중단 기준 해당 없음. 보고: `reports/W018.md`(17:35)

## 2026-12-16 18:36–19:08 — W019(커밋 `ad85a21`, 실행 폴더 `~/projects/final_k9map_runs/W019`), W019c(복사)

- **0–2단계(18:36:15–18:36:5x):** 조건 모두 충족(`COMMIT_OK`, `CODE_SAME`, `w019.sh`·R17f·R17s·지도 SHA256 일치, 다른 작업 없음). overlay 31, `env_check.txt` 기대와 같음
- **3단계:** 18:36:52 시작(PID 598980)
- **부모 2대(–18:39:31):** `off2` R17f 13/28, R17s 17/28. push `d6aff3a`
- **가지 f(18:39:31–18:52:05):** DAgger 4회차 rc 0 오류 0, 단독 72회 오류 0 → `PICK_f R19f_S_r3`. push `0f6b1a8`
- **가지 s(18:52:05–19:07:34):** DAgger 4회차 rc 0 오류 0, 단독 72회 오류 0 → `PICK_s R19s_S_r4`. `W019_END`. push `0e09da9`
- **4단계(19:07:48):** `MANIFEST_OK`, 827MB. STOP 만들지 않음. 중단 기준 해당 없음. 보고: `reports/W019.md`(19:09)
- **W019c(19:08:03):** 후보 3개 복사, SHA256 검사 OK. push `c22fb32`. 보고: `reports/W019c.md`
- W018 보고 정정(18:4x): R17f는 17:22–17:40에 실차를 달렸다(처음에 실차 주행이 없다고 적은 것이 틀림)

## 2026-12-16 21:07–21:29 — W020(커밋 `e8fe259`, 실행 폴더 `~/projects/final_k9map_runs/W020`)

- 지시서는 21:00에 올라왔으나 세션이 다시 시작되며 감시가 꺼져 21:07에 사용자 메시지로 확인했다
- **0–2단계(21:07:34–21:08:2x):** 조건 모두 충족(`COMMIT_OK`, `CODE_SAME`, SHA256 일치, 다른 작업 없음). overlay 48, `env_check.txt` 기대와 같음
- **3단계:** 21:08:22 시작(PID 631982)
- **교사(–21:09:51):** 144회 오류 0, `s TCHOICE T1 RELAXED`, `f TCHOICE none`. push `b6ccb65`. 2대(–21:10:34) PF 22/22, TM 1/22. push `4513d77`
- **가지 s(21:10:34–21:28:45):** DAgger 8회차 rc 0(`error`로 센 회차 1, 기록 5줄 미만), 단독 96회 오류 0 → `PICK s none`. 가지 f 시작 안 함 → `PICK f none`. `W020_END`. push `e87b4ff`
- **4단계(21:29:11):** `MANIFEST_OK`, 790MB. STOP 만들지 않음. 중단 기준 해당 없음. 보고: `reports/W020.md`(21:30)
- **21:37(사용자 요청, 복사만):** `S_r8`을 `W020_files/models/final_sc_R20s_S_r8_field_test.ts`로 복사했다. 규칙 미통과 모델이고 등록은 하지 않았다

## 2026-12-16 22:01–22:36 — W022(커밋 `41729d8`, 실행 폴더 `~/projects/final_k9map_runs/W022`)

- **0–2단계(22:01:39–22:02:0x):** 조건 모두 충족(`COMMIT_OK`, `CODE_SAME`, SHA256 일치, 다른 작업 없음). overlay 67, `env_check.txt` 기대와 같음, 레이스라인 6개 OK
- **3단계:** 22:02:11 시작(PID 646335)
- **교사(–22:08:32):** 648회 오류 0 → `TCHOICE C20`. push `48f8726`
- **DAgger(22:08:32–22:30:23):** 9회차 rc 0, 오류 0
- **단독(–22:33:46):** 216회 오류 0, `V8`·`V5` 통과. push `53f1a9f`
- **2대(–22:35:57):** 88회 오류 0 → `PICK none`, `V8`을 `_not_picked`로 복사. `W022_END`. push `e8d605d`
- **4단계(22:36:14):** `MANIFEST_OK`, 961MB. STOP 만들지 않음. 중단 기준 해당 없음. 보고: `reports/W022.md`(22:37)

## 2026-12-17 00:27–00:34 — W023b(커밋 `d09a5d0`, 실행 폴더 `~/projects/final_k9map_runs/W023b`)

- **0–2단계(00:27:49–00:28:19):** 조건 모두 충족(`COMMIT_OK`, `CODE_SAME`, SHA256 3개 일치, 다른 작업 없음). overlay 74, `env_check.txt` 기대와 같음. PID 678359
- **시뮬(00:28:19–00:34:04):** 먼저 9회 오류 0, 본 396회 오류 0(완주 287, 벽 충돌 109). `W023b_END`. 결과 push `c06cf34`
- **끝(00:34:29):** `MANIFEST_OK`, 595MB. 중단 기준 해당 없음. 보고: `reports/W023b.md`(00:35)

## 2026-12-17 02:16–03:37 — W024(커밋 `9738380`, 실행 폴더 `~/projects/final_k9map_runs/W024`)

- **02:47–02:48 사용자 결정:** "전류 상한은 풀지마." 모터 전류 상한 30A 유지. `amp` 결과는 쓰지 않는다. 도는 작업은 그대로 끝내고 `car` 결과만 본다
- **02:55쯤 사용자 지시:** "S3에서 30A 조건으로 이어서 학습시키자" → W024L 준비(02:57): 실행 폴더 `~/projects/final_k9map_runs/W024L`(커밋 `9738380`, overlay 76), 계획 `reports/W024L_plan.md`. W024 종료를 기다리는 상태로 걸어 둠(PID 712111)
- **교사(–02:25:41):** 외곽 `Tb02`, 지름길 통과 없음. push `56ccb44`
- **DAgger·학생(02:25:41–02:46:20):** 8회차 rc 0, `SCHOICE none`. push `a2d1a86`
- **SAC(02:46:24–03:34:32):** rc 0, `RCHOICE K0019m`. push `cedbdd3`
- **2대·끝(03:37:07):** `K0019m` 접촉 41/60, R21 12/60. `W024_END`. push `2d650ab`. `MANIFEST_OK` 03:37:30, 1.1GB. 중단 기준 해당 없음. 보고 `reports/W024.md`(03:38)

## 2026-12-17 03:37–04:22 — W024L(커밋 `9738380`, 실행 폴더 `~/projects/final_k9map_runs/W024L`)

- 03:37:10 자동 시작(PID 712111). 03:35 W025 준비·대기(PID 723060)
- **가지 A(03:37:16–03:57:48):** 교사 `Ta01` 8회차 rc 0. 통과 `A8` 10.20초 7.4cm, `A7` 10.22초 7.2cm. push `4b1d44d`
- 03:39:15 W026 대기 시작, 03:58 W027 대기 시작(각각 앞 작업이 끝나면 자동 시작)
- **가지 B(03:57:48–04:18:05):** 교사 `Ta02` 8회차 rc 0, 통과 없음. `PICK A8`
- **확인·2대(–04:22:25):** `A8` 24/24 10.18초 6.7cm, 2대 접촉 12/60(R21과 같음). `W024L_END`. push `dba9b7e`. `MANIFEST_OK` 04:22:55, 1.3GB. 보고 `reports/W024L.md`(04:23)

## 2026-12-17 04:22–04:43 — W025(커밋 `64ffe06`, 실행 폴더 `~/projects/final_k9map_runs/W025`)

- 04:22:29 자동 시작(PID 723060), 모델 25개
- 04:24 W028 대기 시작(PID 741508). W026b는 폐기 상태라 실행하지 않음. 연구실 세션이 끊길 때를 위한 예비 자동 push를 켬(10분 넘게 push되지 않은 W025–W028 결과 파일만)
- **조건 A·B(–04:32:36):** A `B4` 10.23초 7.0cm, B `S6` 10.32초 6.6cm. push `a7f5a5c`, `ba23c54`
- **다른 설정·확인·2대(–04:43:13):** `S6` 확인 24/24 10.34초 7.1cm, 2대 12/60. `B4` 확인 여유 0.0cm, 2대 15/60. `W025_END`. push `791d328`. `MANIFEST_OK` 04:43:35, 601MB. 보고 `reports/W025.md`(04:48)
- `reports/W024L.md`의 근접 정지 문장을 정정했다(2대 시뮬에 근접 정지가 들어 있다)

## 2026-12-17 04:43–05:04 — W026(커밋 `84570e7`, 실행 폴더 `~/projects/final_k9map_runs/W026`)

- 04:43:19 자동 시작(PID 724725). 04:44:47 `TEACHER`, push `5b15000`
- **W028 정리(04:44):** 지시서 W028b `0-a`대로 확인했다. `W028 start` 0줄이고 PID 741508이 `bash`로 살아 있어서 끝냈다. 시뮬이나 학습은 시작되지 않았다
- 04:46:40 W029 대기 시작(PID 751984), 04:46:43 W028b 대기 시작(PID 752077, `END_AT` 08:00). 예비 자동 push를 W029·W028b까지 넓혀 다시 켰다
- 04:48:16 기존 학생 평가 끝(차량 제한 12): `S3` 10.09초 5.8cm 통과. 새 학습(`dU`, `S3`에서 교사 `Ta01`) 시작
- 04:49:12 W030 대기 시작(PID 753660). 같은 지시서대로 시작 전이던 W029(PID 751984)를 끝내고 04:49:23에 W030 뒤로 다시 띄웠다(PID 753818, `AHEAD`에 W030 추가). 예비 자동 push에 W030을 넣었다
- **새 학습 `dU`(04:48:16–05:01:30):** 6회차 rc 0. 선택 `U2` 10.14초 7.2cm. push `3214359`
- **확인(–05:03:50):** 벽 4종에서 `U2` 20/24, `S3` 16/24(좁은 벽·낮 벽 s 32.8–33.0). 노드 상한 8·램프 12/9에서 `U2` 10.29초 8.9cm
- 05:04:17 `W026_END`. push `8d12b40`. `MANIFEST_OK` 05:04:35, 834MB. 보고 `reports/W026.md`(05:05)

## 2026-12-17 05:04–05:26 — W027(커밋 `ccbfbe9`, 실행 폴더 `~/projects/final_k9map_runs/W027`)

- 05:04:35 자동 시작(PID 731438)
- **램프 12/9(–05:15:31):** 선택 `B6` 12/60. push `4922223`
- **램프 4/7(–05:26:08):** 선택 `S6` 12/60, `B2` 13/60 NO. `W027_END`. `MANIFEST_OK` 05:26:30, 604MB. 보고 `reports/W027.md`(05:27)

## 2026-12-17 05:26–05:37 — W030(커밋 `8f11b6d`, 실행 폴더 `~/projects/final_k9map_runs/W030`)

- 05:26:45 자동 시작(PID 753660)
- **혼자 주행(–05:32:48):** 상한 8·6·5에서 후보 4개와 R21 모두 24/24 통과. push `81f107b`
- **2대(–05:37:42):** `A8`·`A5`·R21 각 12/60. `CARCHOICE S6`, `CARSAFE A5`. `W030_END`. push `18c3e7f`. `MANIFEST_OK` 05:38:00, 612MB. 보고 `reports/W030.md`(05:38)

## 2026-12-17 05:38–05:51 — W029(커밋 `ad06866`, 실행 폴더 `~/projects/final_k9map_runs/W029`)

- 05:38:18 자동 시작(PID 753818)
- **램프 12/9(–05:47:18):** 상한 8.9 통과는 `A8`(10.16초)뿐. push `5f27c21`
- **램프 4/7(–05:51:55):** 13개 모두 통과, `B8` 10.19초. `W029_END`. push `68d7142`. `MANIFEST_OK` 05:52:17, 606MB. 보고 `reports/W029.md`(05:53)

## 2026-12-17 05:52–07:25 — W028b(커밋 `ad06866`, 실행 폴더 `~/projects/final_k9map_runs/W028b`)

- 05:52:40 자동 시작(PID 752077), `END_AT` 08:00
- 05:52:51–06:14:10 학습 `Q`(기반 `A8`, 교사 `Ta01`) rc 0, 모델 4개. push `e82e6b9`. 06:14:12 학습 `R`(기반 `B2`) 시작
- 06:14:58 W031 대기 시작(PID 791725). 예비 자동 push에 W031을 넣었다
- 06:35:22 학습 `R`(기반 `B2`) 끝, 06:56:33 학습 `P`(기반 `S3`) 끝. 모두 rc 0, 모델 4개씩
- **상한 10·램프 12/9, 벽 4종(–07:02:31):** 선택 `P20` 9.89초 24/24 8.6cm(`refA8` 10.19초). `R`은 통과 없음. push `153b8fc`
- 07:03 W032 대기 시작(PID 807383). 예비 자동 push에 W032를 넣었다
- **상한 8, 벽 4종:** 램프 12/9(–07:06:31) `P20` 10.06초, `Qlast` 10.14초. 램프 4/7(–07:10:31) `P20` 10.16초, `Q20`·`Qlast` 10.24초. push `e91b18c`
- **2대(–07:20:48):** `P20` 42/60·41/60 NO, `Qlast`(12/9)·`Q20`(4/7) 12/60 OK. push `de4dd85`
- 07:25:12 `W028b_END`. push `b3d103a`. `MANIFEST_OK` 07:25:33, 955MB. 보고 `reports/W028b.md`(07:27)
- 07:25:59 W033 대기 시작(PID 816812). 예비 자동 push에 W033을 넣었다

## 2026-12-17 07:25–07:29 — W031(커밋 `f2c2ce8`, 실행 폴더 `~/projects/final_k9map_runs/W031`)

- 07:25:51 자동 시작(PID 791725)
- 07:29:49 `W031_END UNLOCK4 A8 YES`. 다섯 모델 모두 24/24. push `a8d1107`. `MANIFEST_OK` 07:30:11, 630MB. 보고 `reports/W031.md`(07:30)

## 2026-12-17 07:30–07:35 — W032(커밋 `31d8b3f`, 실행 폴더 `~/projects/final_k9map_runs/W032`)

- 07:30:36 자동 시작(PID 807383)
- 07:30:36 `QUALIFY Q20 Qlast`. 07:35:38 `W032_END SACCAR Q20`. push `9caf8e1`. `MANIFEST_OK` 07:35:57, 631MB. 보고 `reports/W032.md`(07:36)

## 2026-12-17 07:36–07:39 — W033(커밋 `d7cd3ae`, 실행 폴더 `~/projects/final_k9map_runs/W033`)

- 07:36:09 자동 시작(PID 816812)
- 07:39:26 `W033_END UNLOCK5CHOICE Q20 lap 10.09`. push `b264f08`. `MANIFEST_OK` 07:39:42, 631MB. 보고 `reports/W033.md`(07:40)
- 대기 중인 지시서 없음. 새 지시서 확인을 10분 간격으로 다시 시작(최대 3시간)

## 2026-12-17 10:40 — 새 지시서 확인 끝(3시간, 새 지시서 없음)

- 07:40–10:40에 10분 간격으로 18번 pull했다. 새로 올라오거나 바뀐 승인 지시서 없음, pull 실패 없음. 사용자 지시("3시간 동안 새 지시서가 없으면 멈추고 기다려")대로 멈췄다
- 확인한 마지막 커밋 `aabee84`. 노트북의 실차 시험 분석(`review/field_20261216/R24_FIELD_1000.md`)은 읽기만 했다
