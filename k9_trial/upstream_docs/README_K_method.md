# "K 방식" 학습법 상세 (12/9 작성, 12/10 정정판)

> 12/10 정정: K9 실차 랩 수정(7절), 12/9 결선 루프(F)·결선 레시피 내용 삭제, 구간 정의는 `refs/qsections/`. 먼저 `AGENT_README.md`를 읽는다. 아래에 남은 12/9 스모크 테스트(12절)는 12/9 묶음 기준이다.

받는 사람: 팀원. 본인 노트북(RTX 3050)에서 본인 Claude Code로 돌리는 것을 전제로 썼다.
만든 사람의 작업(hj, 12/4–12/9)을 그대로 따라 할 수 있도록 **코드·모델·지도·지시서·결과표**를 한 폴더에 모았다.
모든 수치는 따로 적지 않으면 **시뮬레이션 값**이다. 실차 값은 12/8 기록뿐이다(7절).

| 파일 | 용도 |
|---|---|
| `README.md` (이 파일) | 시스템이 어떻게 돌았는지, 단계별 스크립트, 배포 방법, 시간·자원, 교훈, 스모크 테스트 결과 |
| `PROMPT_qual_K.md` | 지도 하나와 한계 조합 하나에 맞춘 K 모델을 다시 만드는 짧은 프롬프트(지도를 미리 얻을 수 있을 때만) |
| `files/` | 원래 레포와 **같은 폴더 배치**로 놓은 코드·데이터(= 작은 레포 루트). `files/env_pkg.sh` 하나만 source 하면 된다 |

> ⚠️ **실차 안전 규칙은 모든 작업에 그대로 적용된다(6절 끝, 두 프롬프트에도 들어 있음).** `vesc.yaml`·`agent.yaml`·bringup·mux·`agent_node`·`speed_limiter`를 고치지 않는다. 모터 상한 32000 rpm, 명령 상한 ≤ 8 m/s(gain 3350에서 26,800 ERPM), 속도 하한 ≥ 1.0(권장 1.1), 조향 ±0.48. 노드 한계값 변경은 **사람이 launch 인자로 직접** 정한다.

---

## 1. 설치 — 따로 풀어서 쓴다 (본인 체크아웃에 덮어쓰지 말 것)

`files/`는 원래 레포 루트와 같은 배치다(`files/src/f1tenth/hj_*.py`, `files/.local/hj/...`). 스크립트는 자기 위치에서 `REPO = Path(__file__).parents[...]`로 레포 루트를 찾으므로, **`files/`를 통째로 아무 곳에 풀어 그 자체를 레포 루트로 쓰는 방식을 권한다.**

- 본인 체크아웃 위에 덮어쓰면 안 되는 이유: 이 패키지의 `src/f1tenth/utils/`, `algorithm/`, `installation/f1tenth_gym/`은 만든 사람의 작업 트리(브랜치 `hj/il`, 커밋 안 된 변경 포함) 판이다. origin/main(fc62e01)과 다르다(`utils/policy_evaluation.py` +160줄, `f110_env.py`·`action.py` 수정, 추적 안 되는 utils 다수). 덮어쓰면 본인 코드가 바뀐다.
- `hj_*.py`는 git에 하나도 올라가 있지 않다(`git ls-files`로 0개). 그래서 이 패키지가 유일한 사본이다.
- `reference_codes/`(다른 사람 코드)는 넣지 않았다.

```bash
cd ~/hj_pkg/teammate_pkg
```

## 2. 파이썬 환경

원래 PC: Python 3.10, `torch 2.5.1+cu121`(venv), 나머지 패키지는 `--target .local/hj/sim_site_packages`로 따로 깔아 `PYTHONPATH`에 얹었다.

```bash
python3.10 -m venv ~/venvs/f1sim && source ~/venvs/f1sim/bin/activate
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121     # RTX 3050도 cu121로 된다
pip install --target ~/hj_pkg/teammate_pkg/files/.local/hj/sim_site_packages -r ~/hj_pkg/teammate_pkg/files/requirements_pkg.txt
export PY=~/venvs/f1sim/bin/python
source ~/hj_pkg/teammate_pkg/files/env_pkg.sh      # REPO, SRC, PYTHONPATH(.:installation:sim_site_packages), 스레드=1, cd $SRC
```

- `requirements_pkg.txt`는 원래 PC에 깔린 버전 그대로다(numpy 1.24.4, numba 0.58.1, scipy 1.10.1, gymnasium 0.29.1, shapely 2.0.7 …). `f1tenth_gym`은 깔지 않는다 — `installation/f1tenth_gym`을 `PYTHONPATH`로 쓴다.
- **모든 hj 스크립트는 cwd = `$SRC`(= `files/src/f1tenth`)에서 돈다.** 단 하나의 예외: `hj_train94c.py`는 cwd = `$MS`(= `files/.local/hj/disposable/261204/94c/main_src/src/f1tenth`, origin/main 사본)에서 돌아야 한다(아니면 `No module named 'train_recovery'`).
- 첫 실행은 numba 컴파일 때문에 약 20 s 더 걸린다(같은 잡이 원래 PC 캐시로 4 s, 새 폴더에서 23 s).
- 패키지 안 스크립트·env.sh·JSON에 있던 원래 PC 절대경로는 고쳐 두었다: 셸은 `${REPO}`/`${PY}`, 파이썬 리터럴은 `os.environ['REPO']`(env_pkg.sh가 설정), JSON·SAC 체크포인트의 cfg는 `../../...`(cwd = `src/f1tenth` 기준 상대경로). 고친 파일은 MANIFEST에 `patched`로 표시했다. TorchScript(.ts) 안 metadata에 남은 원래 경로는 기록용이라 그대로 두었다(sha256을 실차 배포본과 같게 유지).

## 3. 일이 어떻게 돌았나 — 갈래(loop)·지시서·판정

### 3.1 구조
- 사용자(메인 세션)가 **지시서 BRIEF_*.md**를 쓰고, 갈래마다 **별도 Claude 세션**을 띄워 그 지시서만 보고 일하게 했다. 갈래는 동시에 2–4개가 돌았다(예: 98a·98c 빌드 + 98j 판정).
- 지시서는 사슬로 이어진다: 앞 회차 COMMON을 "그대로 따른다"고 쓰고 바뀐 것만 적는다. 읽는 순서:
  `.local/hj/261204/BRIEF_94_COMMON.md` → `261205/BRIEF_95_COMMON.md` → `BRIEF_96_COMMON.md` → `BRIEF_97_COMMON.md` → **`BRIEF_97_RULES_v2.md`(우선)** → `BRIEF_97s_sac.md`, `BRIEF_97b_bound.md`, `BRIEF_97j_judge.md` → `261206/BRIEF_98_COMMON.md`, `BRIEF_98_build.md`, `BRIEF_98j_judge.md` → `BRIEF_99_COMMON.md`, `BRIEF_99_build.md` → `261207/BRIEF_99d_K9.md`, `BRIEF_99c2_K10_12.md`. 결선 갈래: `261204/BRIEF_94c_final.md`, `261205/BRIEF_96c_final.md`.
- **판정 갈래(judge, 97j·98j·99j)는 학습을 하지 않는다.** 빌드 갈래가 결과를 보기 전에 관문 정의·시드를 `GATE.md`와 progress.log에 고정하고, 빌드 갈래는 `REGISTRY.md`에 한 줄로 후보를 등록한다(`시각 | 갈래 | 조합 | TS 경로 | sha256 | 설명`, 조합당 최대 3개). 판정 갈래만 자기 전용 시드로 관문을 돈다.

### 3.2 모든 갈래가 지킨 규칙 (BRIEF_94 0장 + 97 규칙 v2)
| 규칙 | 이유·사례 |
|---|---|
| git 쓰기 금지(`git show`/`log`만) | 여러 세션이 한 체크아웃을 공유 |
| 남의 코드·다른 갈래 파일은 **읽기 전용 import 또는 사본**으로만 | 98j 파일을 다른 갈래가 고친 일이 있어 래퍼가 sha 변경을 기록했다(99j:33) |
| **삭제 금지** — 잘못 만든 것은 `_superseded` 새 이름 + progress.log | 94a가 빈 오류 폴더를 지운 일 |
| **판정 기준·시드는 결과를 보기 전에 고정**, 사후 추가 시험은 "정보용" | dev로 고른 s4·s6가 관문 Qreverse에서 실패(94c) — dev와 관문을 분리해야 보인다 |
| **내보낸 TS 그대로 판정**(PyTorch 가중치로 판정 금지) | pt/TS 경계 조건에서 결과가 갈린 적이 있음 |
| 같은 관문·같은 시드로 기준선을 나란히 | "나아졌다"는 같은 조건 비교에서만 |
| 정직하게: 못 미치면 "개선 실패" | 96c는 관문 규칙상 새 후보 없음으로 보고(결선은 s1hyb 유지) |
| 프로세스 종료는 PID로만, **`pkill -f` 금지** | 98a에서 자기 셸을 두 번 죽임 |
| 루프 일시정지에 SIGSTOP 쓰지 않음 → flock/플래그 | 94c에서 하네스가 학습 루프를 죽임 |
| 자원 상한(워커 수·GPU GB)을 갈래별로 나눔, `OMP/OPENBLAS/MKL/NUMBA_NUM_THREADS=1` | 12/7 과열·정전 |

### 3.3 시드 대역 (겹치지 않게; 판정 대역은 학습·dev·선택에 쓰지 않음)
| 회차 | 빌드 학습·dev | 판정 전용 |
|---|---|---|
| 94c | 9441xx(dev 지도)·9442xx(Q dev)·9443xx(2대 dev) | 943100–943402 |
| 96c | 9639xx(dev), 수집 6e6–8e6 | 963100–963415(1차·재관문) |
| 97 | 97b 971xxx, 97p 972xxx, 97s 973xxx | **979xxx(97j)** |
| 98 | 98a 981xxx, 98c 982xxx | **989xxx(98j)** |
| 99 | 99a 991xxx, 99c 992xxx, 99d 993xxx | **999xxx(99j)** |

### 3.4 progress.log 규율
- 갈래마다 `progress.log`(시각 포함). 시작 때 읽은 문서, 규칙, **관문 고정 줄**(정의 + 고정 시각 + 관련 파일 sha256), 결정마다 한 줄, dev 수치, 규칙 위반·정정(예: 워커 상한을 잠깐 넘음)을 적는다.
- 시각을 손으로 잘못 적으면 고치지 않고 "정정" 줄을 덧붙인다(94c·97s·98a·99d에 실제 사례).
- 예: `files/.local/hj/disposable/261204/94c/progress.log`(관문 고정 블록), `.../261206/99a/progress.log`.

## 4. 시뮬 차량 모델과 "조합을 시뮬에 넣는 법"

- **PF plant**(12/1·12/3 실차 bag 9개로 식별, BRIEF_94_COMMON 2장): 조향 `k 1.30, b −0.025, Ku 0.09(언더스티어), s 1.07(속도 배율), steer_tau 0.04` + 시뮬 50 ms 조향 버퍼 + LiDAR 지연 1프레임, 종방향 `LON acc 2 / dec 3 / tc 0.18 / delay 0.075`. 정의: `files/.local/hj/disposable/261204/plant/gen_jobs.py`, `src/f1tenth/hj_fd94c.py`(`PLN`, `plant()`).
- **관문용 8 plant**: PF, Ku.08, s1.08, s1.04, PC(조향 지연 1), PCtau.06, k1.35, **TM**(12/3 결과 plant, 종방향이 에피소드마다 무작위: 가속 U[1.5,2.5], 감속 U[2,3.5], tc U[.15,.4], 지연 U[.05,.2]). 스트레스: worst.
- 무응답 빔 주입(`drop rmax 9.5`)을 항상 켠다(실차 긴 직선의 65.5 m 무응답 재현).
- 시뮬은 상한 ≤ 6·가속 2/감속 3에서 실차 랩을 **1–9 % 빠르게** 본다(`files/src/f1tenth/results/hj/261205/97j_judge/simreal_table.md`). 12/8에는 차이가 더 컸다(7절).
- **조합(K) = (명령 상한, 가속, 감속)을 시뮬에 넣는 방법(98·99·F 모두 같음)**:
  1. 정책 뒤 속도 제한기 `Lim(a, d)`(응답 보정 guard도 같은 Lim).
  2. PF와 LON을 쓰는 plant의 `acceleration / command_acceleration = a`, `deceleration / command_deceleration = d`. 시정수 0.18·지연 0.075와 조향 쪽은 그대로.
  3. TM: 에피소드마다 뽑힌 무작위 LON에 가속 ×a/2, 감속 ×d/3.
  4. 하네스 cap = 정책 limit = 조합 상한. `hj_eval_qual88.drive`의 cap>6 검사는 실행 중 사본으로 8까지 허용(98j `GATE.md` 0절).
  - 구현: `hj_gate98j.py`(`COMBOS`, `combo_lon()`, TM 스케일), `hj_sim98a/99a.py`(`COMBOS`), `hj_sim98c/99c.py`(`COMBO`), `files/.local/hj/disposable/261208/finalK/fdk.py`(`KPol`, `prep`).
  - 새 사본을 만들면 **K0(6/2/3)에서 원본과 결과가 비트 단위로 같은지** 먼저 본다(98a·98c·98j·99a·99d·finalK 모두 그렇게 했다).
  - 이 차량 모델은 가속 2/감속 3 bag으로만 맞췄다. 그 밖의 조합은 외삽이므로 결과를 "예비"로 표시한다.

## 5. 파이프라인 — 단계와 스크립트 (모두 `files/src/f1tenth/` 기준, cwd = `$SRC`)

### 5.1 K 방식(예선 지도 하나 + 조합 하나)
| 단계 | 스크립트 | 무엇을 | 참고 결과 |
|---|---|---|---|
| 0 plant·하네스 | `.local/.../panel/m8comp/sim.py`, `hj_eval_qual88.py`, `hj_sim99c.py`(조합판) | PF + 제한기 + 무응답 주입. `python sim.py OUT.json WORKERS LAPS SEEDS JOBS.json` | BRIEF_94 2장 |
| 1 랩 하한·레이스라인 | `hj_bound97b.py`(`python hj_bound97b.py OUT 6`), 조합 격자 `hj_bound98g.py` + `.local/.../98g/cross98g.py`, 요약 `hj_boundsum97b.py` | 점유 지도 → 통로(차체 여유 5 cm) → 최소시간 경로+속도(B0 점질량, B1 조향 속도 포함) | `results/hj/261205/97b_bound/README.md`, `261206/98g_grid/README.md`(상한·가속·감속별 하한표) |
| 2 직선 다듬기 | `hj_tline97b.py straight`, 조합판 `hj_tline98a.py`/`98c` | 속도 상한 구간의 곡률 잔물결 제거(직선 조향 진동 원인) | 97b README 2절 |
| 3 특권 교사 | `hj_teacher97b.py`(`Teacher97`), 교사 탐색 `hj_tsim98a/99a/99da.py` + `W/mk_tsweep.py` | 곡률 FF + 횡/방향 오차 피드백 + plant 역모델 + 전후진 속도 프로파일. plant 무관 라벨, LON 인지 미리보기(TM 대응) | 교사 JSON: `.local/.../99d/teach/T_K9da.json`, `99c/teacher_K12.json` |
| 4 LiDAR 학생 DAgger | `hj_dagger97b.py rounds …`, 조합판 `hj_dagger98a/98c.py` | 회차당 60 에피소드 × 3랩(절반 무작위 시작), 5000 업데이트, AdamW 1e-4, β r1 1.0 → r2 .5 → 0, TM 비중 .5, 넓은 LON DR .5 | 97b README 3절 |
| 5 SAC 잔차(RLPD) | `hj_sac97s.py` → 조합판 `hj_sac98a/98c/99a/99c/99da/99dc.py` (`train CFG.json OUTDIR`) | 고정 기반 TS + 유계 잔차(조향 ±.12, 속도 −1.5…**+2.0**), REDQ식 LayerNorm critic 5개, 3스텝 유지, γ .97, n=2, 시연 50/50, 보상 = 진행 − |Δ조향| − 벽 근접(10 cm) − 근접 종료, 20분마다 체크포인트 | 97s README, `99d/sac/A7/cfg.json` |
| 6 내보내기·계약 | `hj_sac99c.py export CK OUT.ts`(기반+잔차를 상태 없는 TS 하나로), 계약 `hj_contract99c.py`, `hj_check94a.py` | 4×1080 입력, 10 m clamp, 하한 1.1, 조향 ±0.48, 모델 8 metadata(+max_speed), 상태 없음, main `StandalonePolicy` 로더 | 6절 |
| 7 dev·판정 | dev `.local/.../99c/run_dev.sh NAME TS COMBO WORKERS`(→ `hj_jobs99c.py`·`hj_sim99c.py`) + 표 `hj_dev99c.py table`, 판정 `hj_gate97j/98j/99j.py`(G1-PF 10랩×5시드, G2 8 plant, G3 교란 25종 `hj_robust95r.py`, G4 실제 스캔 `hj_realscan95r.py`, G5 감사) | | 99j `final_table.md` |

## 6. 배포 계약 (모든 TS가 지켜야 함 — 노드를 바꾸지 않고 돌아가야 하므로)
- 입력 4320 = 1080 빔 × 4프레임(oldest→newest, m). 출력 `[조향 rad, 속도 m/s]`. **상태 없는** TorchScript.
- metadata 키는 모델 8과 같게(`format f1tenth-physical-lidar-v1`, `max_range_m 30`, `min_speed 1.0`, `max_speed` …) + 추가 키 허용. 노드는 출력이 metadata `max_speed`보다 크면 예외를 던진다 → 상한 8 모델은 `max_speed`를 맞춘다(98a:16).
- TS 안에서 입력 clamp 10 m(실차 무응답 65.5 m가 직선 감속·흔들림 원인이었다). 결선형은 spike_filter를 **clamp 앞**에 둔다(무응답 판정 ≥ 29.9 m).
- 출력 속도 ≥ 1.1(노드는 1.0 미만이면 정지, 실차는 1.0에서 덜컹), 조향 ±0.48 clamp.
- 계약 검사: `python hj_check94a.py OUT.json TS…`(main `StandalonePolicy` 로더 사본 = `.local/.../finetune/main_src/src/f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py`), K 쪽 `hj_contract99c.py OUT.json K12 TS`.
- 판정은 내보낸 TS 그대로.

## 7. 실차 배포 (12/8, 예선 지도)
- 번들: `files/.local/hj/261208/deploy_1208K/` = K TS 10개 + `SHA256SUMS` + 터미널별 명령서 `COMMANDS.md`(K0→K2→K3→K9 단계표) · `COMMANDS_part2.md`(K1·K5·K10·K12·K6·K4). (ssh 키 파일 이름만 가렸다.)
- 방식: PC에서 배포 전용 브랜치에 모델 폴더만 올리고(사람이 git 함), Jetson에서 그 폴더만 체크아웃 → `sha256sum -c SHA256SUMS` → `vesc.yaml`의 `speed_to_erpm_gain 3350`·`speed_max 30000` 확인 → launch:
  `ros2 launch f1tenth_stack bringup_launch.py … policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY`
- 터미널: T1 PC, T2 Jetson 준비·확인, T3 launch, T4 키보드(`l` 출발 / `s` 정지), T5 `ros2 bag record`, T6 주기 확인. **터미널마다 붙여 넣을 블록 하나씩**. 순서: 바퀴 띄움(dry) → 상한 3·2랩 → 4 → 5 → 6·10랩 → 그다음 한계를 **한 번에 하나씩** 올림. 닿으면 직전 단계로.
- 결과(`extras/hj1208_rosbag_summary.md`):

| 모델(학습 조합) | 노드 상한/가속/감속 | 실차 랩 (s) | 시뮬 G1-PF 랩 |
|---|---|---|---|
| K9 99d_K9_A7 (8/4/4) | 8/4/7 | **완주 12랩 15.41–15.71, 중앙값 15.51** (랩 13–14는 사용자가 놓은 장애물에 접촉; `refs/k9_real_1208/k9_847_laps.csv`) | 12.20 |
| 〃 | 8/4/4 | 15.27 1랩, **약 21 s에 스캔 0.00 m → 접촉 추정** | |
| 〃 | 8/4/5 | 15.45, 끝에 전방 0.07 m | |
| K12 99c_K12_S12b (8/2/5) | 8/2/5 | 16.33–16.60 (11랩), 6/2/5에서 16.10–16.30 | 13.28 |
| K0 97s_B9 (6/2/3) | 6/2/5 | 16.30–16.53 (9랩); 5/2/3 16.5–16.8 | 13.78 |
| 팀원 모델 24 | 상한 6–8(14:31판은 6/3/6) | 17.7–19.7(설정별; 상한 8 exit판 17.8–18.6) | – |
  - 12/8 실차/시뮬 비는 1.18–1.29로, 12/3 비(1.01–1.09)보다 컸다(트랙·바닥 차이 등 원인 미확정). **감속을 학습값보다 크게(4→6–7) 준 K9가 오히려 깨끗했다** — 노드 감속 여유가 제동 지연을 덮은 것으로 보인다(추정).
  - 상한 8을 줘도 K12의 실제 최고 속도는 5.9 m/s였다.

## 8. 측정된 시간·자원 (원래 PC: 24 스레드, RTX 3080 Ti 12 GB; 갈래 2–4개 동시)
| 항목 | 값 | 출처(progress.log:줄) |
|---|---|---|
| 시뮬 10랩 에피소드 1개(Q) | 정상 약 24 s, 과부하 때 140–300 s | 99d:40, 99a:45 |
| DAgger 1회차(60 ep × 3랩 수집 + 5000 업데이트) | 수집 60–330 s(워커 3–4) + 학습 20–45 s, 회차 간격 약 5–6분 | 97b:17–35, 98a:45–79 |
| 97b H2 학생(등록 모델) | 4회차 약 22분 | 97b:273 |
| 94c 일반화 루프 s0–s3 | 약 18분(워커 7) | 94c:20–23 |
| 96c 회차(수집 + 12k 업데이트 + dev) | 9–15분 | 96c:21–56 |
| SAC 런 | 체크포인트 20분마다; 20–40분 ck가 쓸 만한 경우 많음. 런 길이 1–3.3 h | 97s:31, 99a:31 |
| SAC 처리량 | 업데이트 약 100–130/s, 워커 1개 약 68 결정/s(≈200 시뮬 스텝/s) | 97s:26,108,134 |
| 관문 G1-PF(10랩×5시드) | 후보 1개 1–2분(워커 5) | 97j:28–31 |
| G2(8 plant × 3시드) | 5–8분(워커 2–5) | 98j:14, 99j:81–87 |
| 교란 배터리(26조건 × 상한 2 × 5시드) | 28–41분 | 96c:52–68 |
| 랩 하한 계산 | 조합 하나 4–13분(워커 6) | 98a:17–23, 98c:12–16 |
| 추론 지연 p50 | 0.3–1.5 ms(PC 1스레드; 필터 포함 1.2–1.8 ms) | 98a:127, 99a:41, 96c README |
| GPU | SAC 학습기 프로세스당 `gpu_frac` .09–.12(≈1.5 GB 상한), 실제 사용 수백 MB(스모크 124 MB) | 99c:11 |
| 이 패키지 스모크(1워커) | 2대 1랩 잡 2개 23 s(첫 실행), 수집 2 ep 5 s, 학습 20 업데이트 1.6 s, SAC 103 s 19,600 업데이트 | 12절 |

노트북(RTX 3050, 보통 4–6 GB VRAM)이라면: 시뮬 워커 = 물리 코어 − 2(보통 4–6), 학습 프로세스 1개, GPU 프로세스당 ≤ 2.5 GB, 온도 85 °C 넘으면 워커를 줄인다. 위 시간은 워커 수에 거의 비례해 늘어난다.

## 9. 교훈·함정 (progress.log·README에서 추림)
1. **예선 지도 과적합**: K 모델 12개는 처음 보는 지도 13개에서 상한 3 완주 0–3/26(s1hyb 24/26). K를 결선에 그대로 쓰면 안 된다(`finalK/README.md`). Q 라벨 비중을 높이면 Qreverse가 0/6이 된다(96c t4).
2. **복사한 시뮬에 기본값이 남는다**: 98a 사본에서 cap 기본값 6이 남아 K3 교사 탐색이 상한 6으로 돌았다. 결과의 v_max가 6.0으로 찍혀 알았다. 사본을 만들면 기본값부터 점검(98a:22–31).
4. **이어 학습에서 잔차 속도 상한 +1 → +2가 필요**했다(늦은 제동). 단 시연 교사도 늦은 제동을 해야 효과가 있다(99a:26–46, 98a:148).
5. **TM의 무작위 종방향 응답**이 헤어핀 과속 진입의 주원인. 분해 시험으로 찾았고, LON 인지 교사 + 넓은 LON DR로 잡았다(대가 PF 랩 +0.18 s)(97b:193–313).
6. **직선 조향 진동**: 최소시간 라인의 2–6 m 파장 잔물결 + 고정 Lp 피드백. 속도 비례 Lp·FF 창 + 직선 구간 재작성으로 해결(97b:32–64).
7. **SAC 초기 불안정**: 큐 적체(수 분 전 데이터), 엔트로피로 log σ 증가, 40 Hz 한 스텝 행동의 Q 영향이 작음 → 큐 24, log σ 상한 −1.6, 3스텝 유지, γ .97, n=2, critic 예열(97s:12–20).
8. **SAC 보상을 바꿔 분기하면 불안정**(c_dd 벌점 → "일찍 끝내기" 유리, 실패율 31–44 %). 같은 보상으로 이어 학습하고, 진동은 내보낼 때 조향 잔차 ×0.6으로 통과시킨 예가 있다(97s:68–73, 99d:47–56).
9. **`pkill -f`가 자기 셸을 죽인다**(98a:33, 88). **pgrep 자기 매칭**으로 대기 스크립트가 엉뚱한 PID를 기다려 워커가 상한을 넘거나 11분 놀았다(97j:9, 98c:111). → PID 파일로만.
10. **SIGSTOP이 DAgger 루프를 죽였다**(94c:20) → flock. (SAC 런은 15–30 s SIGSTOP에 문제없었다.)
11. **torch/OpenMP 스레드 생성 뒤 fork → libgomp 교착**(워커 CPU 0 %로 9분). 계약 검사·G4는 별도 인터프리터로(97j:33).
12. **충돌 검사 사각**: 고속에서 차체 뒤쪽 스침을 하네스가 놓친다(6 m/s 7/181, 8 m/s 7/253) → G5 스윕 감사, dev에서도 감사 실패 = 미완주(97j:6–16, 98j:12).
13. 7–8 m/s에서 iTTC 오판(벽 10 cm 안이면 충돌로 판정) — 실제 원인은 교사 추종이었다(98a:33–39).
14. **plant마다 다른 라벨을 주는 특권 교사**는 학생이 평균을 배워 TM에서 실패 → plant 무관 라벨(97b:162).
15. 교사 γ 1.0(횡 한계 100 %)은 학생 오차를 받아줄 여유가 없다 → γ .95(98c:64–83).
16. **교란 상태에서 학생이 모은 데이터는 속도 라벨을 느리게 만든다** → 라벨은 교사(깨끗한 시야) 기준, 교란은 학생 시야에만(95a, 96c).
17. **Qreverse 지도의 1픽셀 잡티(17.05, −1.35)**에서 가드가 1.1 m/s로 누른 채 스친다. 지도 전체에 1–5픽셀 고립 점 33개. 원본 판정은 그대로, 점 지운 사본은 정보용(96c).
18. **dev 선택이 관문과 어긋남**: 생성 지도 dev가 포화(16/16)되면 변별력이 없다 → devhard(worst/s1.08/PCtau.06)로 골랐다(94c).
19. **한계만 올리고 재학습하지 않으면 랩은 ±0.1 s 그대로**(정책이 6 m/s까지만 명령), 여유만 줄었다(98j, 99j).
22. 과열·정전: 12/7 05:45 전원 꺼짐(체크포인트·jsonl은 무사, 돌던 에피소드만 잃음). Tctl 87–91 °C에서 워커를 2–3개로 줄이고 taskset으로 코어를 묶었다(99c:175–261).
23. 횡가속 위험: 빠른 K일수록 횡가속 p99가 크다(K11 15.7 m/s², 실차 기준 모델 12.3). 시뮬에는 타이어 포화가 없다(99j README).

## 10. 지금 결과 요약
- **예선(Q) K 최선(99j·98j 판정, 시뮬 G1-PF 랩)**: K0 6/2/3 13.78 s, K1 8/2/3 13.55, K2 6/3/4 13.05, K3 8/3/4 12.70, K4 8/4/5 12.35, K5 8/2/4 13.30, K6 8/3/5 12.57, K9 8/4/4 12.20, K10 8/3/3 13.23, K11 8/5/5 12.30, K12 8/2/5 13.28 (`results/hj/261206/99j_judge/final_table.md`, `98j_judge/final_table.md`). 하한표 `98g_grid/README.md`.

## 11. 폴더 지도 (자주 쓰는 것)
| 경로(`files/` 기준) | 내용 |
|---|---|
| `src/f1tenth/hj_*.py`, `hj_*.sh` | 단계 스크립트와 그 import 폐포(12/9의 111개에서 F 스냅샷 2개를 뺌) + 셸 2개 |
| `src/f1tenth/results/hj/...` | 결과 README·관문표·등록 TS(배포형) |
| `.local/hj/2612xx/BRIEF_*.md` | 지시서 전부(12/4–12/7) + `261209/BRIEF_F_final.md` |
| `.local/hj/disposable/261204/final2/` | 2대 하네스 `fd2.py`, 지도 생성기, **held-out 지도 8개** |
| `.local/hj/disposable/261204/94c/` | 학습 지도 104개(`maps/`), 회전 시작 지도(`evalmaps/`), **s1 체크포인트**(`runs/s1/weights.pt`), main 학습 코드 사본(`main_src/`) |
| `.local/hj/disposable/261205/96c/` | **v1 체크포인트**(`runs/v1/weights.pt`), 수집용 학생 TS(`ts/*_filt_student.ts`), 루프 스크립트, progress.log |
| `.local/hj/disposable/261207/99d/`, `261206/99c/` | K9·K12 SAC 체크포인트 + cfg + 기반 TS + 교사(cfg 경로는 상대경로로 고침) |
| `.local/hj/261208/deploy_1208K/` | 12/8 실차 번들(TS 10개, SHA256SUMS, 명령서) |
| `src/f1tenth/installation/maps/` | Q + held-out OLD 5 + HJ 학습 40 (그 밖의 지도는 뺐다) |

## 12. 스모크 테스트 (12/9, 이 PC, 다른 작업과 병행이라 1–2 워커·코어 2개로 제한)
방법: 패키지를 새 임시 폴더에 풀고 `PY`=원래 venv, `EXTRA_PYTHONPATH`=원래 sim_site_packages(서드파티만)로 `files/env_pkg.sh`를 source. 모든 파이썬 프로세스에 감사 훅(sitecustomize, `sys.addaudithook`)을 걸어 **원래 레포 경로의 파일을 여는지** 기록했다 → **(a)(b)(c) 전체에서 0건**(서드파티 sim_site_packages 제외). 즉 패키지 밖 파일 없이 돈다.

| 시험 | 결과 |
|---|---|
| (a0) 패키지 안 .py 494개 문법 | 488 통과. 실패 6개 = `algorithm/ppo|sac/agent.py`(강의 뼈대, 원래부터 빈칸 — 파이프라인 미사용) |
| (a) 단계 스크립트 import (hj_* 109개 + fd2·gen_gate·mapgen·sim·gen_jobs·fdk·fdt, 모듈마다 새 프로세스) | **113/116 통과**. 실패 3개는 예상된 것: `hj_jobs94a.py`·`plant/gen_jobs.py`는 import 때 `sys.argv`를 읽는 CLI 스크립트, `hj_train94c.py`는 cwd = `$MS`에서만 돈다((c)에서 통과) |
| (b) 2대 1랩 잡 2개(`fdt.py`, `TACAR=ta`, 워커 1): s1hyb stopC Q / v1 slow25 narrow_01 | 통과. collision_car(11.1 s) / complete. **원래 레포에서 같은 잡을 돌린 결과와 모든 필드가 같다**(벽 시각 제외). 첫 실행 23 s(numba 컴파일) |
| (b2) `hj_tacar.sample(rng)` 모양 DR 후 같은 잡 | 통과(예: L .415, W .176, dx −.019, Wf .276) |
| (b3) `validate.py <조교차 bag 폴더>`(지금은 `tacar_scans/bags`) | 통과. 다시 쓴 `validate.json`이 원본과 바이트 단위로 같다(1 m 뒤 점 수 실측 40 / 조교차 39 / 상자 59) |
| (c1) 수집 `hj_jobs96c.py gen` → `hj_collect96c.py`(1랩 2 ep, 워커 1) | 통과. 2635행, 5 s |
| (c2) 앞차 있는 수집: `hj_jobs94c.dagger_opp` 잡 1개 + `hj_tacar.install()` 후 `hj_collect94c.py` | 통과. 986스텝 완주, teacher_frac .22 |
| (c3) 학습 `hj_train94c.py --init $S1PT --updates 20`(cwd `$MS`, GPU) | 통과. 1.6 s, 내보내기 3종(TS·clip10f11) + 내부 assert 통과 |
| (c4) `hj_export96c.py guard`(필터+hyb) → `hj_check94a.py` 계약 | 통과(main StandalonePolicy 로더 OK, 모델 8 metadata 키 같음). **v1 base에서 다시 내보낸 TS의 출력이 배포된 `v1_filt_hyb.ts`와 차 0.0** |
| (c5) K9·K12 SAC 체크포인트에서 `export` | 통과. **배포된 K9·K12 TS와 출력 차 0.0**(512개 무작위 입력). `deploy_1208K` `sha256sum -c` 모두 OK |
| (c6) SAC 이어 학습 `hj_sac99c.py train`(K12 cfg, 0.03 h, 워커 1, gpu_frac .1) | 통과. 103 s, 19,600 업데이트, 30 ep, ck 저장, 오류 0, GPU 124 MB |

확인하지 못한 것: 노트북(RTX 3050)·다른 파이썬 설치에서의 동작(이 PC의 venv·패키지로만 시험), 관문 전체 길이 실행, DAgger 여러 회차, 지도 생성기 새 시드 실행(기존 출력 폴더를 덮어쓰므로 돌리지 않음), `hj_realscan95r.py` G4 실행(데이터 npz는 넣었다).

## 13. 빠진 것·불확실한 것
- **학습 데이터셋은 넣지 않았다**(94c data base 1.6 GB, d1–d7 각 1–1.5 GB, finetune Q data 297 MB, 96c data). K 방식은 지도마다 새로 수집하므로 필요 없다고 판단. 예전 데이터를 리플레이로 섞고 싶으면 MANIFEST "뺀 것" 목록의 경로를 사용자에게 받는다.
- 다른 SAC 체크포인트(97s·98·99a·99c의 나머지), 12/1·12/3 다른 실차 npz(G4 대체 런, 약 180 MB), `real1201_leftassist.npz`(83 MB)도 뺐다.
- 12/8 실차/시뮬 비(1.18–1.29)의 원인은 확인되지 않았다. 가속·감속 2/3 밖의 시뮬은 외삽이다.
- `PROMPT_*`의 자원 수치(워커·GPU)는 노트북 사양을 정확히 모르고 쓴 권장값이다.

## 14. 12/10 묶음에서 달라진 파일 (위 본문을 읽을 때 주의)
- K12 SAC 체크포인트(`99c/runs/S12b/ck_0060m.pt`)는 뺐다 → 12절 (c5)·(c6)의 K12 부분은 이 묶음에서 다시 못 돌린다. K9 체크포인트(`99d/sac/A7/ck_0039m.pt`)와 cfg는 있다.
- `deploy_1208K/`에는 실차에서 달린 TS 3개(K9, K12, K0)만 남겼다 → `sha256sum -c SHA256SUMS`는 나머지 7개를 "없음"으로 보고한다.
- 조교차 bag은 `extras/opp_scan/` 대신 `tacar_scans/bags/`에 있다(잘못 잰 1개 제외, 검증 README 포함).
- `extras/hj1208_rosbag_summary.md`(Jetson 쪽 요약)의 K9 랩은 bag마다 다른 랩 선으로 센 값이다. 정확한 값은 `refs/k9_real_1208/k9_847_laps.csv`.
- `MANIFEST.md`는 새로 만든 `MANIFEST.sha256`(전체 파일 sha256)으로 대신했다.
