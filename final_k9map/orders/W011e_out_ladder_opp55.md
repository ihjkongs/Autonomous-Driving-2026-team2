# W011e — 6.5 단계 네 번째: W011d D65(S_r3)에서 DAgger, 앞차 속도 2.5–5.5m/s로 수집(5m/s 앞차 따라가기 추가)

| 항목 | 값 |
|---|---|
| 작업 ID | W011e |
| 상태 | 승인(사용자, 2026-12-16 05:21 KST "오전 11시까지 자동으로 높은 성능의 모델을 만들도록" + 05:35–05:41 KST "학생이 따라갈 수 있는 가장 빠른 교사로 DAgger … 11시까지 이 방식으로 계속 지시서를 내" + 05:53–05:56 KST "지금 W011 사다리는 경기용 후보로 계속 돌리고 … 자원이 겹치면 사다리를 먼저 끝내"). **W014b가 끝난 뒤(`W014b.md`가 있을 때)에만 시작한다. W013보다 먼저 한다**(W013은 `W011e.md`를 기다리게 고쳤다, 커밋 a939ad6) |
| 작성 | 노트북 Claude, 2026-12-16 08:57 KST(W011d 보고 08:44를 본 뒤, W013 시작 전) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W011d D65(S_r3)는 단독 판정을 통과했고(D1 10.07초, B 10.35초) 2대 판정 완주 18/40으로 B와 같았다. 그러나 **TM `opp5`(반 바퀴 앞 5m/s 앞차) 두 시드 모두 가장 좁은 굽이 s 16.75 (−2.50, 5.24)에서 벽**에 닿아 실패했다. DAgger 수집의 앞차 속도는 1.5–4.5m/s뿐이라, 자기 랩 평균 속도(약 5m/s)와 비슷한 앞차를 가까이 따라가며 좁은 굽이를 도는 상태가 수집에 없었다. 앞차 속도 범위만 2.5–5.5m/s로 넓혀 그 상태를 모으고 6.5 단계를 다시 판정한다 |
| 코드 버전 | 시뮬 코드: 커밋 `3339450526842a6f884988427d99f4755e511958`(W011·W011c·W011d와 같다, `stage_job.sh`로 준비) |
| | 사다리 도구: `final_k9map/tools/ladder.py`(`e3c372d`, 그대로), **`final_k9map/tools/ladder_level_e.sh`(새 파일, 커밋 `b5cc529693c674a218a959f7864e304975f839b2`, SHA256 `5e387f703db26b2184846e7d0105bc1eeb65e1af7c602a247fcd7674daa28d65`)**. `ladder_level.sh`(SHA256 `8373b0ec…0722a8`)의 사본에 환경 변수 `OPP_SPEC`(DAgger 앞차 샘플러 `mzK_opp.sample_opp` 설정) 하나만 더했다. 기본값은 `ladder_level.sh`와 같다(`{"p_wait": 0.5}`) |
| 입력(읽기만) | W011d 실행 폴더 `~/projects/final_k9map_runs/W011d/out/`: `ref.json`, `ladder/state.json`, `teach/lad/ladder.json`, `dagger/dL65/students/S_r3.pt`, `dagger/dL65/ts/S_r3.ts`(SHA256 `51700f7959887959499389b62c3251165bc29e727f18d8386d934a1d3fffd8e2`), `dagger/dL65/data/r1` … `r6` |
| | W011c·W011 실행 폴더: `dagger/dL65/data/r1` … `r6`, W011 `teach/lad/T_Ku12v*.json`(교사) |
| 학습 조합 / 노드 값 | W011d와 같다(학습 8/4/4(K9), 시뮬 근접 정지 `lidar`, 회차마다 업데이트 5000회 고정). 다른 것은 아래 "W011d와 다른 점"뿐이다 |
| 시드 | 수집 시드 `seed_base` = 301800000 + 10000 × 단계 순번 → 6.5 단계 301810000(W011 3014…, W011c 3015…, W011d 3017…와 겹치지 않는다) |
| | 빠른 점검 301801–02, 교사 2대 점검·2대 dev 301941–42, dev D1 301901–03, 판정 3099xx(W011d와 같다. 단계마다 그 단계 모델 하나만 잰다) |
| 시간 상한 | 120분(벽시계). **10:00 KST가 지나면 새 단계를 시작하지 않는다**(`STOP_AFTER=1000`). 6.5 단계는 약 37분(W011d 36분) |
| 자원 상한 | W011d와 같다(수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 시뮬 워커 ≤ 4, 새 폴더 합계 ≤ 30GB). 추가 데이터가 18폴더(약 115만 행)라 RAM이 W011d 최대 4.6GB보다 1–3GB 더 들 수 있다(31GB 중) |
| 결과 경로 | `~/projects/final_k9map_runs/W011e/out/`, 보고 `final_k9map/lab/reports/W011e.md`, 결과 사본 `final_k9map/lab/reports/W011e_files/`(단계마다 `stage_D<v>/`를 바로 push) |

## 배경(노트북, 2026-12-16 08:57 KST)

- W011d(연구실 보고 08:44): 6.5 단계에서 처음으로 dev 선택을 통과한 학생이 나왔다.
  - S_r3·S_r6 dev2 완주 18/36, 접촉 18, 벽 0(REF B 16/36, 20, 0) → `SPICK S_r3` → D65
  - D65 단독 판정 `JUDGE_PASS`: D1 5/5 10.07초(여유 11.23cm), D2 24/24, TM6 6/6
  - 2대 판정: 완주 18/40(REF 18), 접촉 20, **벽 2**, 거짓 정지 0 → `STAGE_FAIL 6.5 D65 judge2 wall 2` → `DEPLOY B keep`
  - 벽 2회: **TM `opp5` 309941·309942, s 16.75·16.77, (−2.50, 5.24)·(−2.52, 5.25)**, 앞차와 간격 2.73–2.77m. PF `opp5`는 2/2 완주
  - B는 같은 판정 시드에서 PF·TM `opp5`를 모두 완주했다(W008). dev 시드에서는 B도 TM `opp5` 301952에서 s 16.69 벽이 있었다(W012·W014).
- `opp5` = 순수 추종 앞차 5.0m/s, 횡가속 6, 반 바퀴 앞(`mzK_opp.SETS['judge2']`). 자기 차 랩 평균 속도(50.9m / 10.07초 ≈ 5.05m/s)와 비슷해서, 코너마다 앞차 2–3m 뒤에 붙어 좁은 굽이를 돈다.
- **수집 분포:** `sample_opp` 기본값은 앞차 속도 1.5–4.5m/s다. 5m/s 앞차를 가까이 따라가는 상태는 6.5 단계 수집 18회차(W011·W011c·W011d) 어디에도 없다. dev2 시나리오(`pp2`·`pp3`·`pp45`·`sg3a`·서 있는 차)에도 없어서 dev 선택이 이 약점을 볼 수 없었다.
- **이번 변경(결과 전 고정):** `OPP_SPEC={"p_wait": 0.3, "v": [2.5, 5.5]}`
  - 앞차 속도 2.5–5.5m/s. 서 있는 차 비중 `p_wait` 0.5 → 0.3(그만큼 달리는 앞차 에피소드가 늘어난다)
  - 예상 비중(회차 60에피소드): 앞차 있음 60%(그대로) 중 달리는 앞차 42%, 그중 4.5m/s 이상이 1/3 → 회차당 약 5에피소드(지금까지 0). 서 있는 차 18%(30%에서), 섰다 가는 앞차는 그대로
  - 서 있는 차 비중을 줄여도 판정에 불리하지 않을 것으로 본다. B·D65 모두 2대 판정의 서 있는 차 시나리오는 이미 모두 접촉(0/2)이었다.
- 시작 학생은 W011d D65(S_r3)다. 단독 판정과 dev2를 통과한 학생이라 가장 가까운 출발점이다. 직전 통과 모델(PREV)은 여전히 B(10.35초)다.
- W011d의 데이터 6회차를 더해 추가 데이터는 18폴더다(모두 같은 교사 Ku12v65 라벨).
- 단계 통과 규칙과 선택 규칙은 그대로다(`ladder.py`). 판정 기준을 이 결과를 보려고 바꾸지 않는다.
- 이번에도 `opp5` 벽이 남으면 6.5 단계는 오늘 더 하지 않는다. B를 유지하고 W013으로 간다.

### W011d와 다른 점(이것 말고는 같다)

| 항목 | W011d | W011e |
|---|---|---|
| 사다리 스크립트 | `ladder_level.sh` | **`ladder_level_e.sh`**(`OPP_SPEC`만 추가) |
| 앞차 샘플러(`opp_spec`) | `{"p_wait": 0.5}`(속도 1.5–4.5) | **`{"p_wait": 0.3, "v": [2.5, 5.5]}`**(모든 단계) |
| 교사 목록·이어받기 | W011c `ladder.json`·`ref.json`·`state.json` 복사 | **W011d** 것 복사(같은 Ku12 목록, PREV B) |
| 첫 단계(6.5) 시작 학생 | W011c `dL65` S_r6 | **W011d `dL65` S_r3(D65)** |
| 첫 단계 추가 데이터 | W011 + W011c(12폴더) | **W011 + W011c + W011d(18폴더)**, 가중 1 |
| 수집 시드 / 새 단계 시작 마감 | 301700000 + 10000k / 09:30 | **301800000 + 10000k / 10:00** |

- `tm_share` 0.7, `tm_w` 1.0, 회차 수 6, 판정 규칙은 W011d와 같다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W011e_out_ladder_opp55.md
git merge-base --is-ancestor b5cc529693c674a218a959f7864e304975f839b2 HEAD && echo COMMIT_OK
git diff --quiet e3c372d HEAD -- final_k9map/tools/ladder.py final_k9map/tools/w011_ladder.sh && echo TOOLS_SAME
sha256sum final_k9map/tools/ladder_level_e.sh final_k9map/tools/ladder_level.sh
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W011d.md final_k9map/lab/reports/W014b.md
for J in W011 W011b W011c W011d; do kill -0 "$(cat ~/projects/final_k9map_runs/$J/logs/ladder.pid 2>/dev/null)" 2>/dev/null && echo "$J RUNNING" || echo "$J NOT_RUNNING"; done
ls ~/projects/final_k9map_runs/W011d/out/ladder/state.json ~/projects/final_k9map_runs/W011d/out/teach/lad/ladder.json ~/projects/final_k9map_runs/W011d/out/ref.json
ls ~/projects/final_k9map_runs/W011d/out/dagger/dL65/students/S_r3.pt ~/projects/final_k9map_runs/W011d/out/dagger/dL65/ts/S_r3.ts
sha256sum ~/projects/final_k9map_runs/W011d/out/dagger/dL65/ts/S_r3.ts
ls ~/projects/final_k9map_runs/W011/out/dagger/dL65/data/r{1,2,3,4,5,6}/episodes.json ~/projects/final_k9map_runs/W011c/out/dagger/dL65/data/r{1,2,3,4,5,6}/episodes.json ~/projects/final_k9map_runs/W011d/out/dagger/dL65/data/r{1,2,3,4,5,6}/episodes.json
ls ~/projects/final_k9map_runs/W011/out/teach/lad/T_Ku12v65.json ~/projects/final_k9map_runs/W011/out/teach/lad/T_Ku12v70.json ~/projects/final_k9map_runs/W011/out/teach/lad/T_Ku12v75.json ~/projects/final_k9map_runs/W011/out/teach/lad/T_Ku12v80.json
date +%H:%M
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다.
- `COMMIT_OK`, `TOOLS_SAME`, 호스트 `[OK]`
- SHA256: `ladder_level_e.sh` `5e387f703db26b2184846e7d0105bc1eeb65e1af7c602a247fcd7674daa28d65`, `ladder_level.sh` `8373b0ec98c1a26d2def5306ad77516a3150017e37178fd5c2409a7a710722a8`, W011d `S_r3.ts` `51700f7959887959499389b62c3251165bc29e727f18d8386d934a1d3fffd8e2`
- **`W011d.md`와 `W014b.md`가 모두 있고, W011·W011b·W011c·W011d가 `NOT_RUNNING`이다.** W014b 시뮬 워커가 돌고 있으면 기다린다.
- 입력 파일 `ls`가 모두 있어야 한다. 없으면 멈추고 보고한다.
- **`date`가 10:00을 지났으면 시작하지 않는다.** 짧은 보고 `W011e.md`(상태 `해당 없음(10:00 이후)`)를 쓰고 push하고 끝낸다(W013은 이 보고를 보고 시작한다).
- GPU 사용 중인 프로세스가 없다. 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W011e 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다(커밋 3339450 기준, W011d와 같다).

### 2. 환경, W011d에서 이어받기, 사다리 설정

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W011e
export W11=~/projects/final_k9map_runs/W011
export W11C=~/projects/final_k9map_runs/W011c
export W11D=~/projects/final_k9map_runs/W011d
export W5C=~/projects/final_k9map_runs/W005c
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011e_files
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
mkdir -p "$RUN/out/teach/lad" "$RUN/out/ladder" "$MZK_W" "$OUTF"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_opp as O, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], O.FOLLOW, Z.WIN[Z.MAP], [n for n, _ in O.SETS['dev2']])" 2>&1 | tee "$RUN/logs/env_check.txt"
cp "$W11D/out/teach/lad/ladder.json" "$RUN/out/teach/lad/ladder.json"
"$PY" -c "import json; L=json.load(open('$RUN/out/teach/lad/ladder.json'))['levels']; print('W011E_LADDER', ' '.join('%s:%s' % (l['vmax'], ','.join(l['teachers'])) for l in L))" | tee "$RUN/logs/w011e_ladder.txt"
cp "$W11D/out/ref.json" "$RUN/out/ref.json"
cp "$W11D/out/ladder/state.json" "$RUN/out/ladder/state.json"
export RNAME=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['name'])")
export RTS=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['ts'])")
export LADDER_JSON=$RUN/out/teach/lad/ladder.json
export TEACH_DIR=$W11/out/teach/lad
export SEED0=301800000 TM_SHARE=0.7 TM_W=1.0 STOP_AFTER=1000
export OPP_SPEC='{"p_wait": 0.3, "v": [2.5, 5.5]}'
export INIT0_PT=$W11D/out/dagger/dL65/students/S_r3.pt
export INIT0_TS=$W11D/out/dagger/dL65/ts/S_r3.ts
export INIT0_LABEL=W011d_S_r3
export EXTRA0=$("$PY" -c "import json; print(json.dumps(['$W11/out/dagger/dL65/data/r%d' % r for r in range(1, 7)] + ['$W11C/out/dagger/dL65/data/r%d' % r for r in range(1, 7)] + ['$W11D/out/dagger/dL65/data/r%d' % r for r in range(1, 7)]))")
"$PY" -c "import json; s=json.load(open('$RUN/out/ladder/state.json')); p=s['prev']; print('REF', s['ref']['name'], 'PREV', p['label'], p['level'], p.get('d1_lap'), p['ts'], 'history', len(s.get('history', [])))" | tee "$RUN/logs/inherit.txt"
sha256sum "$RTS" "$INIT0_TS" "$INIT0_PT" | tee -a "$RUN/logs/inherit.txt"
"$PY" -c "import json, sys; n = [len(json.load(open(d + '/episodes.json'))) for d in json.loads(sys.argv[1])]; print('EXTRA0', len(n), 'dirs', n, 'episodes', sum(n))" "$EXTRA0" | tee -a "$RUN/logs/inherit.txt"
"$PY" -c "import json, os, numpy as np, mzK_opp as O; sp = json.loads(os.environ['OPP_SPEC']); r = np.random.RandomState(0); o = [O.sample_opp(r, sp) for _ in range(4000)]; pp = [x for x in o if x['kind'] == 'pp']; print('OPP_SPEC_CHECK', sp, 'pp', round(len(pp) / 4000, 3), 'pp_v>=4.5', round(sum(x['v'] >= 4.5 for x in pp) / 4000, 3), 'v', min(x['v'] for x in pp), max(x['v'] for x in pp), 'wait', round(sum(x['kind'] == 'wait' for x in o) / 4000, 3))" | tee -a "$RUN/logs/inherit.txt"
env | grep -E '^(LADDER_JSON|TEACH_DIR|SEED0|TM_SHARE|TM_W|STOP_AFTER|OPP_SPEC|INIT0_LABEL|OUTF)=' | sort | tee "$RUN/logs/overrides.txt"
```

- `env_check.txt`는 W011d의 `env_check.txt`와 같아야 한다. `A.W` 경로만 `W011e`로 다르다.
- `w011e_ladder.txt` 기대 출력:

```text
W011E_LADDER 6.5:Ku12v65 7.0:Ku12v70 7.5:Ku12v75 8.0:Ku12v80
```

- `inherit.txt`:
  - `REF B PREV B None 10.35 … history 3`(W011d `deploy.txt`가 `DEPLOY B keep`이다. `history`는 W011·W011c·W011d의 6.5 실패 3개)
  - B의 SHA256은 `bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b`, `S_r3.ts`는 `51700f79…8e2`
  - `EXTRA0 18 dirs [60, …] episodes 1080` 정도
  - `OPP_SPEC_CHECK {'p_wait': 0.3, 'v': [2.5, 5.5]} pp 0.42 … pp_v>=4.5 0.14 … v 2.5… 5.49… wait 0.3` 정도(±0.02)
- `overrides.txt`의 `OUTF`가 `W011e_files`여야 한다. `OPP_SPEC`가 위 값이어야 한다.
- 하나라도 다르면 멈추고 보고한다.

### 3. 사다리(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/ladder_start.txt"
nohup bash "$TOOLS/ladder_level_e.sh" > "$RUN/logs/ladder_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/ladder.pid"
```

- 스크립트는 위에서 export한 값을 쓴다. 같은 셸에서 실행한다.
- 첫 줄 확인(1분 안):

```bash
head -2 "$RUN/logs/ladder.log"
```

  - `LADDER start levels [6.5 7.0 7.5 8.0] rounds 6 stop_after 1000 gpu_frac … seed0 301800000 tm_share 0.7 tm_w 1.0 opp_spec {"p_wait": 0.3, "v": [2.5, 5.5]} init0 …/W011d/out/dagger/dL65/ts/S_r3.ts extra0 [...18개...]`
- 6.5 단계 `cfg.json`의 `opp_spec`이 `{"p_wait": 0.3, "v": [2.5, 5.5]}`인지 본다(`"$PY" -c "import json; print(json.load(open('$RUN/out/ladder/L65/cfg.json'))['opp_spec'])"`). 다르면 사다리 STOP을 만들고 보고한다.
- 감시, push, STOP 규칙은 W011d와 같다. 경로만 `W011d` → `W011e`로 바꾼다.
  - `ladder_progress.txt`에 새 `STAGE_PASS`나 `STAGE_FAIL` 줄이 생기면 바로 `W011e_files`를 커밋하고 push한다. 노트북이 15분마다 받아서 통과 모델을 등록한다.
  - 한 단계의 DAgger가 45분을 넘으면 `touch ~/projects/final_k9map_runs/W011e/out/dagger/dL<v>/STOP`
  - 사다리 전체를 멈추려면 `touch ~/projects/final_k9map_runs/W011e/out/ladder/STOP`
  - 첫 단계 첫 회차에서 에피소드의 절반 이상이 `error`이면 사다리 STOP과 DAgger STOP을 만들고 보고한다.
- 6.5 단계 첫 회차 `[r1] collected` 줄의 `outcomes`에서 TM 에피소드 합이 약 42/60인지 본다(30 미만이면 보고에 적는다. 멈추지는 않는다).
- 끝은 `W011e_files/ladder_progress.txt`의 `LADDER_END` 줄이다.

### 4. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W"
cp "$RUN/logs/"*.txt "$RUN/out/teach/lad/ladder.json" "$RUN/job_manifest.json" "$MZK_W/progress.log" "$OUTF/"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$OUTF/summary_' + f.split('/')[-2] + '_' + f.split('/')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/ladder/L*/*.json') if f.split('/')[-1] in ('dev2.json', 'j2.json')]"
for L in "$RUN"/out/ladder/L*; do N=$(basename "$L"); [ -d "$OUTF/stage_D${N#L}" ] && continue; mkdir -p "$OUTF/$N"; cp "$L"/cfg.json "$L"/cands.txt "$L"/rank_d1.txt "$L"/rank_used.txt "$L"/dev2_gate.txt "$L"/pick.txt "$L"/t_gate_*.txt "$MZK_W/d$N/rounds.json" "$OUTF/$N/" 2>/dev/null; done
du -sh "$OUTF"
```

- 마지막 `for`는 판정 전에 실패한 단계의 근거 파일을 `W011e_files/L<v>/`에 남긴다(W011d 4단계와 같다).

## 통과 기준

- 0–2단계 조건이 기대와 같다.
- `W011e_files/ladder_progress.txt`가 `LADDER_END`로 끝나고 `deploy.txt`가 있다(`keep`이어도 끝까지 보고한다).
- `MANIFEST_OK`
- 단계 통과 규칙은 W011·W011c·W011d와 같다(`ladder.py stage`). 단독 판정 통과, 2대 판정 완주 ≥ REF 18/40, 벽 0, 오정지 0, 판정 D1 < PREV.

## 중단 기준

- W011d와 같다. 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- 120분을 넘으면 자기 프로세스를 PID 파일로 멈추고, 그때까지의 단계 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `w011e_ladder.txt`, `inherit.txt`(`OPP_SPEC_CHECK` 포함), `overrides.txt`, `env_check.txt` 전문
- 단계별 표: W011d와 같은 항목. 쓴 교사, 시작 학생, 회차별 빠른 점검(PF / TM / PC), 회차별 수집 `outcomes`, 후보, dev D1, dev2, 고른 학생, 판정, 2대 판정, 통과 여부와 이유
- 6.5 단계 2대 판정 시나리오 표(W011d 보고와 같은 형식, 끝난 곳 s·(x, y)·v). **TM·PF `opp5` 결과와 s 16.75 (−2.5, 5.24) 벽이 남았는지**를 따로 적는다
- 6.5 단계 회차별 수집 에피소드 중 달리는 앞차 속도 4.5m/s 이상 에피소드 수(`rounds.json`이나 수집 로그에 앞차 설정이 있으면. 없으면 "기록 없음")
- `ladder_progress.txt`, `deploy.txt`, `ladder.log` 끝 40줄 전문
- 최대 GPU 메모리·RAM, 단계별 벽시계
- 안 된 것과 미검증 항목
- `W011e_files/`를 커밋한다.

## 하지 않는 것

- W011·W011b·W011c·W011d·W014·W014b 실행 폴더와 그 `*_files/` 수정(읽기만 한다)
- 결과를 보고 교사 목록, 단계, 통과 규칙, 시드, `tm_share`, `OPP_SPEC`를 바꾸는 것
- `tools/ladder.py`, `tools/w011_ladder.sh`, `tools/ladder_level.sh`, `tools/ladder_level_e.sh` 수정
- 판정 시드를 단계 모델 이외에 쓰는 것, `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료

## 노트북 가짜 시험(08:57 KST, 시뮬 없음)

- 하네스: W011d 가짜 시험(`fake.py`)과 같다. 가짜 W011d 실행 폴더(B 유지, `dL65` S_r3과 데이터 r1–r6를 빈 파일로 만듦)에서 위 2–3단계를 `ladder_level_e.sh`로 그대로 실행했다(경로만 임시 폴더).

| 가짜 시나리오 | 6.5 단계 시작 | 결과 |
|---|---|---|
| 전부 통과 | `init W011d_S_r3`, `seed_base 301810000`, `tm_share 0.7`, `extra 18 dirs`, `cfg.json` `opp_spec` `{'p_wait': 0.3, 'v': [2.5, 5.5]}` | 7.0 이상은 `init D65`, `extra 0 dirs`. `LADDER_END DEPLOY D80 faster` |
| 7.0 판정 실패 | 같다 | `STAGE_PASS 6.5 D65` → `STAGE_FAIL 7.0` → `DEPLOY D65 faster` |
| `STOP_AFTER` 지남 | 시작 안 함 | `LADDER_STOP before level 6.5` → `DEPLOY B keep` |

- 세 경우 모두 가짜 W011·W011c·W011d 실행 폴더 파일의 md5가 실행 전과 같았다.
- `ladder_level_e.sh`와 `ladder_level.sh`의 차이는 머리 주석, `OPP_SPEC` 기본값 줄, 시작 로그 줄, DAgger 설정 생성(인자 하나, `opp_spec` 한 줄)뿐이다(`diff`).
- W013 기반 선택(W011e 먼저 찾게 고침, 커밋 a939ad6)도 가짜 결과로 확인했다: W011e 결과 없음 → W011d(B 유지), W011e D65 통과 → `teacher Ku12v65`.
