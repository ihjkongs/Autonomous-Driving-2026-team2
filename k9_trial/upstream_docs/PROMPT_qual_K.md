# (붙여 넣기용) K 레시피 재현 — 아는 지도 하나 + 한계 조합 하나

> 지도를 미리 얻을 수 있을 때만 쓴다(예선 지도 Q, 또는 연습 지도). **결선(처음 보는 지도)에는 쓰지 않는다** — K 모델은 처음 보는 지도 13개에서 0–3/26 완주였다. `<PKG>`, `<MAP>`, `<COMBO>`를 바꿔 붙여 넣는다. 문서·보고는 한국어.

---

너는 지도 `<MAP>` 하나와 한계 조합 `<COMBO>` = (명령 상한 / 가속 / 감속, 예: 8 / 2 / 5) 하나에 맞춘 빠른 LiDAR 정책을 시뮬레이션에서 만드는 갈래다. 실차·ROS·ssh는 하지 않는다.

## 1. 먼저 읽기 (`<PKG>` 안)
`README.md`(특히 4·5·6·9절), `files/.local/hj/261205/BRIEF_97_COMMON.md`, `BRIEF_97_RULES_v2.md`, `261206/BRIEF_98_COMMON.md`, `BRIEF_99_COMMON.md`, 결과 `files/src/f1tenth/results/hj/261205/97b_bound/README.md`, `97s_sac/README.md`, `261206/98g_grid/README.md`, `98j_judge/GATE.md`, `99j_judge/README.md`, `99d_build/README.md`, 진행 기록 `files/.local/hj/disposable/261205/97b/progress.log`, `261206/99a/progress.log`, `261207/99d/progress.log`.

## 2. 환경
`source ~/venvs/f1sim/bin/activate; export PY=$(which python); source <PKG>/files/env_pkg.sh` (cwd = `$SRC`). 처음에 README 12절 (c5)처럼 K9 체크포인트를 다시 내보내 배포본과 출력이 같은지 확인하고 progress.log에 적는다.

## 3. 안전 (반드시)
- `vesc.yaml`·`agent.yaml`·bringup·mux·`agent_node`·`speed_limiter`를 고치지 않는다. 모터 상한 32000 rpm, 명령 상한 ≤ 8 m/s(gain 3350에서 26,800 ERPM), 속도 하한 ≥ 1.0(권장 1.1), 조향 ±0.48.
- 노드 `speed_limit`·`max_acceleration`·`max_deceleration`은 **사람이 launch 인자로** 정한다. 학습 조합과 노드 값이 같아야 한다(12/8에는 감속만 학습값보다 크게(4→6–7) 준 쪽이 깨끗했다 — 사람 판단 영역). 안내문마다 강한 경고.
- git commit/push 금지. 남의 파일·원본 수정 금지(사본), 삭제 금지(`_superseded`), `pkill -f` 금지(PID로만).

## 4. 규칙
결과 전에 dev·판정 시드와 선택 규칙을 progress.log·`GATE.md`에 고정, 내보낸 TS로만 판정, 같은 시드로 기준선(X9 = `results/hj/261205/95a_main/driving_policy_m8dagger95a_x9_off.ts`, 그리고 가장 가까운 기존 K)과 나란히, 사후 시험은 정보용. 시드: 학습·dev 3011xx–3019xx, 판정 3099xx(학습·선택에 안 씀). 자원: 시뮬 워커 ≤ 코어 − 2, 학습 1개, GPU ≤ 2.5 GB.

## 5. 조합을 시뮬에 넣는 법 (모든 단계 같게)
정책 뒤 `Lim(a, d)`, PF·LON plant의 가속/명령 가속 = a, 감속/명령 감속 = d(tc .18·지연 .075·조향 쪽 그대로), TM 무작위 LON ×a/2·×d/3, 하네스 cap = 정책 limit = 상한(`hj_eval_qual88.drive`의 cap 검사 6 → 상한, 실행 중 사본). 구현: `hj_sim99c.py`(`COMBO`), `hj_env99c.py`, `hj_gate98j.py`(`COMBOS`, `combo_lon`). 새 조합은 사본의 `COMBOS`에 더한다. **사본을 만들면 기본값(특히 cap 6)이 남았는지 먼저 본다**(98a 사고). 2/3(K0)에서 원본과 비트 단위로 같은지 확인. 2/3 밖은 외삽 → "예비".

## 6. 지도가 Q가 아니면
K 스크립트는 Q에 고정돼 있다: `hj_eval_qual86.py`(`MAP`), `hj_eval_qual88.py`(중심선 `_cl`), `hj_bound97b.py`(`MAPD`), `hj_sim99c.py`, `hj_env99c.py`, `hj_gate98j.py`, 진동 지표의 "윗직선 s 2–13 m" 구간. 사본(`mzK_*.py`)에서 지도 이름·중심선·직선 구간을 인자로 바꾸고, Q로 돌려 원본과 비트 동일을 먼저 확인한다. 지도 폴더 형식: `<name>_map.png`(0.05 m/px), `<name>_map.yaml`, `<name>_centerline.csv`(Q 예: `files/src/f1tenth/installation/maps/Qualifying_20261201/`). 1–5픽셀 고립 잡티는 지우지 말고 그대로(실물일 수 있음), 지운 사본은 정보용.

## 7. 단계 (cwd `$SRC`)
1. **랩 하한·레이스라인**: `hj_bound97b.py` 방식(차체 여유 5 cm, B0 점질량 / B1 조향 속도 포함), 조합 격자는 `hj_bound98g.py` + `.local/.../98g/cross98g.py`(교차 평가로 국소 최적 제거). Q라면 `results/hj/261206/98g_grid/README.md` 표를 그대로 쓴다(예: 8/2/5 13.10 s, 8/4/6 12.00 s).
2. **직선 다듬기**: `hj_tline97b.py straight`(조합판 `hj_tline98a.py`) — 속도 상한 구간의 곡률 잔물결 제거(안 하면 직선 조향 진동을 학생이 배운다).
3. **특권 교사**: `hj_teacher97b.Teacher97` + 교사 JSON(`tp`: gamma .95–1, fdec/facc, vmax, Lp, Th, path=라인 npz). 예: `files/.local/hj/disposable/261207/99d/teach/T_K9da.json`, `261206/99c/teacher_K12.json`. 탐색 `hj_tsim99a.py OUT W 3 SEEDS JOBS`(잡: `.local/.../99a/mk_tsweep.py`). 기준(결과 전 고정): 8 plant × 2시드 × 3랩 완주, 최소 여유 ≥ 3 cm, 진동 ≤ 1.5 × X9. plant 무관 라벨, LON 인지 미리보기(TM 대응), 횡 한계 γ .95.
4. **DAgger 학생**: `hj_dagger98c.py rounds 1 N 'CFG'` — CFG 예(98c progress.log): `{"upd":5000,"lr":1e-4,"bs":256,"teacher_file":…,"tm_share":.35–.5,"laps":3,"n_ep":60,"recent_w":2,"p_rand":.5,"beta":{"1":.5,"2":.3,"default":0},"init_path":<학생 .pt>,"init_ts":<학생 .ts>}`. 시작 가중치는 X9(`.local/.../95a/students/X9.pt`, `ts/X9.ts`) 또는 가까운 조합 학생.
5. **SAC 잔차(RLPD)**: `hj_sac99c.py train CFG.json OUTDIR`. CFG 예 `files/.local/hj/disposable/261206/99c/runs/S12b/cfg.json`(K12), `261207/99d/sac/A7/cfg.json`(K9): 잔차 조향 ±.12, 속도 −1.5…**+2.0**, 시연 RLPD(teacher, demo_steps 15000), REDQ 5·LayerNorm·hid 384, batch 512, UTD .75–1.5, γ .97, n 2, 3스텝 유지, 보상 c_dst .5 / 벽 10 cm 가중 .5 / 근접 종료 4.5 cm / 벌점 10, tm_w .1–.2, ck 20분. **이어 학습**이 빠르다: 가까운 조합 체크포인트를 `init_actor`/`init_critic`에 넣는다 — 패키지에 K9(8/4/4) `99d/sac/A7/ck_0039m.pt`, K12(8/2/5) `99c/runs/S12b/ck_0060m.pt`가 있다(cfg의 경로는 cwd 기준 상대경로로 고쳐 둠; 원래 init 체크포인트 A4·K5c는 패키지에 없으니 이어 학습 시 위 두 파일로 바꾼다). 감속을 **줄이는** 방향 출발은 제동이 늦어 위험(99c2 지시서). 보상을 중간에 바꿔 분기하지 않는다.
6. **내보내기·계약**: `python -c "import hj_sac99c as H;H.export(CK, OUT)"`(기반+잔차 → 상태 없는 TS 하나), `hj_contract99c.py OUT.json <COMBO 이름> TS`. 4×1080 입력, 10 m clamp, 하한 1.1, 조향 ±0.48, 모델 8 metadata + `max_speed` = 상한.
7. **dev → 판정**: dev는 `files/.local/hj/disposable/261206/99c/run_dev.sh NAME TS COMBO WORKERS`(= `hj_jobs99c.py ts` 잡 + `hj_sim99c.py` D1 PF 10랩 × 3시드, D2 8 plant) 방식 — 사본을 만들어 시드를 자기 dev 대역으로 바꾼다. 표는 `hj_dev99c.py table COMBO OUT.md`. 새 조합 이름은 `hj_sim99c.py`의 `COMBO` 사전(K0–K12)에 사본에서 더한다. 판정은 98j/99j 관문 그대로(`hj_gate99j.py` 래퍼 방식): G1-PF 10랩 × 5시드(5/5, 스윕 여유 ≥ 3 cm, G5 감사, 진동 ≤ 1.5 × X9, 랩 = 2–10랩 중앙값), G2 8 plant × 3시드(≥ 23/24), G3 교란 25종(보고), G4 실제 스캔(보고), 횡가속 p99(보고). 조합별 최선 = 자격 중 랩 최저.

## 8. 산출 (`$SRC/results/mz/K_<COMBO>/`)
등록 TS(최대 3개) + `SHA256SUMS` + 계약 json, 하한 값, 교사 랩 표, dev 표, 판정 표, README(짧게, 시뮬 전용·실차 미검증·외삽 경고, 노드 launch 값). 실차 안내가 필요하면 터미널별 붙여 넣기 블록(`files/.local/hj/261208/deploy_1208K/COMMANDS.md` 형식, 단계마다 통과 기준과 경고). 최종 보고 50줄 이내.

참고 수치(Q, 시뮬 G1-PF): K12 8/2/5 13.28 s, K9 8/4/4 12.20 s, K0 6/2/3 13.78 s. 12/8 실차: K9(노드 8/4/6–7) 15.1–15.7 s, K12 16.1–16.6 s, K0(6/2/5) 16.3–16.5 s — 실차/시뮬 1.18–1.29.
