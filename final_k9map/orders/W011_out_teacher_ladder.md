# W011 — 교사 8종 비교(vmax 6.5–8.0 × Ku 0.11·0.12) + 속도 단계 사다리 DAgger(단계마다 판정) → D65·D70·D75·D80

| 항목 | 값 |
|---|---|
| 작업 ID | W011 |
| 상태 | 승인(사용자, 2026-12-16 05:21 KST "다음 작업 진행. 승인. 이후 작업도 계속 진행. 오전 11시까지 자동으로 높은 성능의 모델을 만들도록" + 05:35–05:41 KST 사이(작업 중 받음) "교사 vmax를 6.0·6.5에 묶지 마. 8 이상도 허용. W011부터 vmax 6.5·7.0·7.5·8.0과 Ku 0.11·0.12를 한 번에 비교하고, 학생이 따라갈 수 있는 가장 빠른 교사로 단계적으로 DAgger. 다음 단계는 직전 단계에서 통과한 학생에서 시작. 못 따라가면 직전 단계 모델 유지") |
| 작성 | 노트북 Claude, 2026-12-16 05:48 KST(05:50 수정: W010 중단 반영 - REF B, 교사 2대 점검 벽 2회까지 허용. 시작 전) |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 판정(단독 D1·D2·TM6 통과, 2대 완주 수가 지금 기본 모델 이상)을 통과한 모델 중 랩이 가장 짧은 모델을 만든다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `3339450526842a6f884988427d99f4755e511958`(시뮬 코드, W010과 같다) |
| | 사다리 도구: 이 지시서가 들어 있는 커밋의 `final_k9map/tools/ladder.py`, `final_k9map/tools/w011_ladder.sh`(노트북 작성, 시뮬 코드 아님) |
| 입력 | W004 교사선 `out/tline/out_vm03_v07.npz`(sha256 `cba39c1ab29bd499a5262ffd89a46b9f7cd1d95fda75c906e63dd08907ad824d`), W005c `out/dev/osc_limit.json`·`out/teach/T_out.json`(비교용) |
| | 시작 학생 REF: W010 `deploy.txt`가 `DEPLOY C …`이면 W010 C, 아니면 B(W005b2 S_r7). 2단계에서 정한다 |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9) · 노드 근접 정지 켬(시뮬 `lidar`) |
| 시드 | 교사 관문 301001–02. 작동 확인 301001·301499999 |
| | 수집: 301400000 + 10000 × 단계(1–4) + 1000 × 회차 + i(앞선 대역 3012·3013·3015·3016·3017과 겹치지 않음) |
| | 회차별 빠른 점검 301801–02, dev D1 301901–03, 2대 dev 301941–42 |
| | 판정: 단독 D1 309901–05·D2 309911–13·TM6 309921–26, 2대 309941–42(W007·W008·W010과 같음). 단계마다 그 단계 모델 하나만 잰다 |
| 시간 상한 | 240분(벽시계). 사다리는 **10:15 KST가 지나면 새 단계를 시작하지 않는다.** 단계당 예상 35–40분 |
| 자원 상한 | 수집 워커 3 + GPU 학습 1, GPU ≤ 2.4GB, 시뮬 워커 ≤ 4, 새 폴더 합계 ≤ 30GB, Windows 여유 ≥ 20GB |
| 결과 경로 | `~/projects/final_k9map_runs/W011/out/`, 보고 `final_k9map/lab/reports/W011.md`, 결과 사본 `final_k9map/lab/reports/W011_files/`(단계마다 `stage_D<v>/`를 바로 push) |

## 배경(노트북, 2026-12-16 05:48 KST)

- **지금 기본 모델들의 랩:** A2·B 모두 판정 D1 10.35초다. W005c 교사(vmax 6.0, Ku 0.12)의 PF 10랩이 10.27–10.28초라서, 학생은 교사와 0.07초 차이다. 더 빠르려면 교사가 빨라야 한다.
- **W005a2 교훈:** W004b 교사(vmax 8.0, Ku 0.11, PF 9.38–9.40초, 여유 6.39cm)를 X9(최고 5m/s)에서 시작한 학생이 따라 하지 못했다. 빠른 오른쪽 굽이(교사선 s 19–22)에서 바깥 벽에 닿았다. 같은 W004b에서 vmax 8.0·Ku 0.12 교사는 PF 9.63초, 여유 15.15cm였다.
- **노트북 계산(교사선 파일만, 시뮬 없음):** `hj_teacher97b`의 계획 함수(`vlat_from_kappa`, `fb`)로 `out_vm03_v07.npz`의 속도 계획을 다시 계산했다. 계획 랩은 실제 교사 시뮬 랩보다 0.33–0.43초 길게 나온다(실측 3개로 맞춤).

  | 교사 | 계획 랩 s | 시뮬 예상 s | 문제 굽이 최고 속도 / 계획 횡가속 m/s² |
  |---|---|---|---|
  | Ku 0.12 · 6.0(W005c) | 10.61 | 10.27(실측) | 6.0 / 10.4 |
  | Ku 0.12 · 6.5 / 7.0 / 7.5 / 8.0 | 10.34 / 10.18 / 10.10 / 10.06 | 약 9.95 / 9.8 / 9.7 / 9.63(8.0 실측) | 6.5–7.8 / 12.1–15.0 |
  | Ku 0.11 · 6.5 / 7.0 / 7.5 / 8.0 | 10.10 / 9.92 / 9.82 / 9.77 | 약 9.7 / 9.55 / 9.45 / 9.40(8.0 실측) | 6.5–7.9 / 12.1–16.0 |

  - vmax를 올릴수록 이득은 줄고(Ku 0.12에서 6.0 → 6.5 약 −0.27초, 6.5 → 7.0 −0.15초, 7.0 → 7.5 −0.09초) 굽이 횡가속은 오른다. Ku 0.11은 같은 vmax에서 굽이를 더 빨리 돈다(여유는 작다).
- **사용자 지시(05:35–05:41 KST 사이):** 교사 8종을 한 번에 비교하고, 학생이 따라갈 수 있는 가장 빠른 교사까지 **한 단계씩** 올린다. 다음 단계는 직전 단계에서 통과한 학생에서 시작한다. 못 따라가면 직전 단계 모델을 유지한다.
- **이 지시서의 구조:**
  - 3단계에서 교사 8종을 관문·PF 10랩으로 한 번에 잰다. vmax별로 통과한 교사를 PF 랩 순으로 줄 세운다(`tools/ladder.py teachers`).
  - 5단계에서 사다리를 백그라운드로 돌린다(`tools/w011_ladder.sh`). vmax 6.5 → 7.0 → 7.5 → 8.0 순서다. 단계마다 교사 2대 점검 → DAgger 6회차 → dev 선택 → 판정 → 통과 판단을 한다.
  - 단계를 통과하면 그 모델(D65 등)을 `W011_files/stage_D<v>/`에 두고 연구실이 바로 push한다. 노트북이 받아서 등록한다.
  - 단계를 통과하지 못하면 사다리를 멈춘다. 직전 단계 모델이 결과다.
- **W010 결과(05:41, 중단):** 교사 dev2 점검에서 6.0 교사가 벽에 1회 닿아 DAgger 전에 멈췄다. C는 없다. 그래서 REF는 B이고, W010의 목적(서 있는 차 학습, `p_wait` 0.5)은 이 사다리의 각 단계 DAgger에 그대로 들어 있다.
  - 교사도 서 있는 차 `w3c15`·`w2s27`·`w5c39`에 모두 0.6–1.0m/s로 닿았다. 교사의 따라가기 속도에 하한 1.1(학생 출력 하한)이 있어서, 서 있는 차 바로 뒤에서 멈추는 것은 근접 정지(범퍼 앞 0.5m)에 맡겨지는데 그 거리로는 늦다. 이 문제는 노트북이 따로 본다(이 지시서에서 바꾸지 않는다).
- **수집 데이터:** 단계마다 그 단계 교사 라벨만 쓴다(`extra_dirs` 없음). 다른 vmax 교사 라벨을 섞으면 직선 목표 속도가 서로 다르다.
- **앞차 설정:** W010과 같다(`p_opp` 0.6, `p_wait` 0.5, `opp_stop` `priv`, `FollowT` 기본값). 빠르게 배우면서 앞차 따라가기를 잊지 않게 한다.
- **`beta`:** W005c와 같다(1회차 0.5, 2회차 0.3, 이후 0). 단계마다 6회차를 돈다(빠른 점검 후보는 3–6회차).
- **노트북 확인(시뮬 없음):**
  - 교사 8종 작업 목록을 노트북에서 같은 명령으로 만들었다(관문 64개, PF 10랩 9개). 각 교사 tp는 W005c `T_out.json`과 `vmax`·`plan_plant`(Ku)만 다르다.
  - 사다리 스크립트 전체를 가짜 시뮬 결과로 5가지 경우를 돌려 봤다(모든 단계 통과, 8.0에서 빠른 점검 실패, 7.0 판정 실패, 7.5가 7.0보다 느림, 7.5 교사 관문 실패). 각 경우에 멈추는 위치, 다음 단계의 시작 학생, 사본 폴더, `DEPLOY` 줄이 규칙대로 나왔다.
  - **실제 시뮬로는 돌려 보지 않았다.** 3·4단계 작동 확인이 먼저다.

## 결과를 보기 전에 정한 규칙

- **교사 통과(변형마다):** 관문 14/16 이상, PF 10랩 2/2, 최소 여유 3cm 이상. 진동(`osc_rms`)과 `pick`의 `rule`은 기록만 한다(W005c와 같다).
- **단계(vmax) 순서:** 6.5 → 7.0 → 7.5 → 8.0. 단계마다 통과한 교사 중 PF 10랩이 빠른 것을 먼저 쓴다. 두 Ku의 차이가 0.03초 이내면 Ku 0.12(여유 큼)를 먼저 쓴다.
  - 그 교사의 `dev2` 2대 점검(PF·TM × 301941–42 × 3랩, 근접 정지 `lidar`)에서 벽이 3회 이상(36회 중)이거나 정체가 있으면 같은 단계의 다음 교사를 쓴다. 쓸 교사가 없으면 사다리를 멈춘다.
    - (05:51 수정) W010에서 6.0 교사도 서 있는 차(s 21.6) 앞에서 굽이(s 16.8, (−2.54, 5.2))를 돌며 벽에 1회 닿았다. 그래서 벽 0이 아니라 2회까지 허용한다. 학생의 2대 벽은 판정에서 0이어야 한다.
    - 앞차 접촉은 막지 않는다. W010에서 6.0 교사도 서 있는 차 3곳에 0.6–1.0m/s로 닿았다(아래 배경).
- **단계 학생 고르기(dev):**
  - 후보: 그 단계 DAgger의 3회차 이후, 빠른 점검을 모두 완주한 회차 중 마지막 4개. 없으면 "학생이 못 따라감"으로 단계 실패다.
  - D1(PF 10랩 × 301901–03): 후보 + REF + 직전 단계 모델(PREV). `choose` → `rank_used`(진동 대체 2.5배, W010과 같다). 상위 2개를 `dev2`에서 REF·PREV와 같이 잰다.
  - 자격: dev2 벽 0, 정체가 REF 이하, 완주가 REF 이상, dev D1 랩이 PREV보다 짧음. 자격 후보 중 dev D1 랩이 가장 짧은 것(같으면 완주 많은 것)을 고른다. 없으면 단계 실패다.
- **단계 판정과 통과:** 계약 검사 → 단독 판정(`mzK_select.py judge`: D1 5/5·여유 4cm·감사, D2 21/24 이상, TM6 5/6 이상) → 2대 판정(`judge2`, 근접 정지 `lidar`, 309941–42, 3랩) → `gate2`. 다음을 모두 만족하면 통과다.
  - 단독 판정 통과
  - 2대 40회, 완주가 REF 이상(B면 W008 `B@lidar` 18, C면 W010 `g2C`의 C 값)
  - 2대 벽 0, 앞차 없을 때 거짓 정지 0(노트북이 덧붙인 안전 조건)
  - 판정 D1 랩이 PREV보다 짧다(첫 단계의 PREV는 REF: B면 10.35초, C면 W010 판정 값).
- **실차 기본 모델 규칙:** 마지막으로 통과한 단계 모델을 `DEPLOY D<v> faster`로 낸다. 통과한 단계가 없으면 `DEPLOY <REF 이름> keep`이다. 통과한 단계는 모두 REF보다 2대 완주가 적지 않고 직전 단계보다 빠르므로, 마지막 통과 모델이 규칙상 가장 빠른 모델이다.

## 실행 명령

### 0. 선행 조건과 자원

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W011_out_teacher_ladder.md
git merge-base --is-ancestor 3339450526842a6f884988427d99f4755e511958 HEAD && echo COMMIT_OK
ls final_k9map/tools/ladder.py final_k9map/tools/w011_ladder.sh
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W010.md
[ -f ~/projects/final_k9map_runs/W010/logs/dagger.pid ] && kill -0 "$(cat ~/projects/final_k9map_runs/W010/logs/dagger.pid)" 2>/dev/null && echo W010_STILL_RUNNING
sha256sum ~/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz
ls ~/projects/final_k9map_runs/W005c/out/dev/osc_limit.json ~/projects/final_k9map_runs/W005c/out/teach/T_out.json
date '+%F %T %Z'
uptime
nproc
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

다음을 모두 만족해야 시작한다. 하나라도 아니면 시작하지 않고 보고한다.

- 상태 줄이 `승인`으로 시작한다. `COMMIT_OK`, 사다리 도구 두 파일이 있다, 호스트 `[OK]`
- W010 보고(`W010.md`)가 커밋돼 있고 `W010_STILL_RUNNING`이 나오지 않는다. W010과 W011을 동시에 돌리지 않는다.
  - W010은 05:41에 4단계(교사 dev2 벽 1회)에서 멈췄고 `deploy.txt`가 없다. 이 경우 2단계에서 REF는 B가 된다(노트북 05:51 확인). 그대로 진행한다.
- `out_vm03_v07.npz`의 sha256이 위 표와 같고, `osc_limit.json`·`T_out.json`이 있다.
- GPU 여유 메모리 3GB 이상, 여유 메모리 8GB 이상, 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다.
- `ps`는 `comm`만 쓴다(명령줄 전체 금지).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W011 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, 시작 학생(REF)

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W011
export W4=~/projects/final_k9map_runs/W004
export W5C=~/projects/final_k9map_runs/W005c
export W6=~/projects/final_k9map_runs/W005b2
export W10=~/projects/final_k9map_runs/W010
export F10=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W010_files
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011_files
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
export MZK_W=$RUN/out/dagger
export X9TS=$REPO/.local/hj/disposable/261205/95a/ts/X9.ts
mkdir -p "$RUN/out/teach" "$RUN/out/ladder" "$MZK_W" "$OUTF"
"$PY" -c "import os, hj_eval_qual86 as E86, mzK_dagger as A, mzK_opp as O, mzK_patch as Z; print(E86.MAP, A.W, A.S98.COMBOS['K9'], O.FOLLOW, Z.WIN[Z.MAP], [n for n, _ in O.SETS['dev2']])" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" - "$F10" "$W10" "$W6" "$RUN/out/ref.json" <<'EOF' 2>&1 | tee "$RUN/logs/ref.txt"
import hashlib, json, re, sys
from pathlib import Path
F, W10, W6, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
dep = (F / 'deploy.txt').read_text() if (F / 'deploy.txt').is_file() else ''
m = re.search(r'^DEPLOY (\S+) (\S+)', dep, re.M)
print('W010_DEPLOY', m.group(0) if m else 'missing')
if m and m.group(1) == 'C':
    pk = [l.split() for l in open(F / 'pick.txt') if l.startswith('CPICK')][0]
    lab, ts = pk[1], pk[2]; r = lab.split('_r')[-1]
    j = {x['label']: x for x in json.load(open(F / 'judgeC' / 'judge.json'))['rows']}['C']
    g = json.load(open(F / 'g2C.json'))['drivers']['C']
    sums = dict(reversed(l.split()) for l in open(F / 'models' / 'SHA256SUMS') if l.strip())
    ref = dict(name='C', src='W010 ' + lab, pt=str(W10 / 'out/dagger/dWait/students' / ('S_r%s.pt' % r)), ts=ts,
               sha_expect=sums['final_out_C_%s.ts' % lab], d1_lap=j['d1_lap'], done=g['done'], n=g['n'], contact=g['contact'], wall=g['wall'])
else:
    ref = dict(name='B', src='W005b2 S_r7', pt=str(W6 / 'out/dagger/dOpp/students/S_r7.pt'), ts=str(W6 / 'out/dagger/dOpp/ts/S_r7.ts'),
               sha_expect='bd0f841ae24efdf0d7c83f2a6f35aa6a8b310e29f627630801c9cf5de9f8065b', d1_lap=10.35, done=18, n=40, contact=22, wall=0)
sha = hashlib.sha256(Path(ref['ts']).read_bytes()).hexdigest()
ref['sha_ok'] = sha == ref['sha_expect'] and Path(ref['pt']).is_file()
json.dump(ref, open(out, 'w'), indent=1, ensure_ascii=False)
print(json.dumps(ref, ensure_ascii=False))
print('REF_OK' if ref['sha_ok'] else 'REF_BAD')
EOF
export RNAME=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['name'])")
export RPT=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['pt'])")
export RTS=$("$PY" -c "import json; print(json.load(open('$RUN/out/ref.json'))['ts'])")
echo "REF $RNAME $RPT $RTS"
sha256sum "$RPT" "$RTS" | tee "$RUN/out/ref_src.txt"
"$PY" "$TOOLS/ladder.py" init "$RUN/out/ladder/state.json" "$RUN/out/ref.json" | tee "$RUN/logs/ladder_init.txt"
```

- `env_check.txt` 기대 출력(W010과 같다):

```text
FinalIsland_20261215_out <RUN>/out/dagger (8.0, 4.0, 4.0) {'braking': 2.0, 'reaction': 0.6, 'standstill': 0.8, 'car_len': 0.57, 'horizon': 9.0, 'lat_max': 0.7, 'floor': 1.1} ((43.3, 1000000000.0), (-1000000000.0, 5.2)) ['none', 'pp2', 'pp3', 'pp45', 'sg3a', 'w3c15', 'w5c21', 'w2s27', 'w5c39']
```

- `ref.txt` 마지막 줄이 `REF_OK`여야 한다. `REF_BAD`나 예외면 멈추고 보고한다.
- `ladder_init.txt`의 `STATE` 줄에 REF 이름, ts, pt, `d1_lap`, `"level": null`이 있어야 한다.

### 3. 교사 8종 관문(워커 4, 약 10분)

변형 8개(`Ku11v65`–`Ku12v80`) × 8 plant × 시드 2 × 3랩, 그리고 PF 10랩 × 시드 2(X9 같이, 진동 기준).

```bash
cd "$SRC"
G="{\"path\":{\"vm03\":\"$W4/out/tline/out_vm03_v07.npz\"},\"fdec0\":[0.8],\"facc\":[1.5],\"var\":{\"Ku11v65\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.11\",\"vmax\":6.5},\"Ku11v70\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.11\",\"vmax\":7.0},\"Ku11v75\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.11\",\"vmax\":7.5},\"Ku11v80\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.11\",\"vmax\":8.0},\"Ku12v65\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.12\",\"vmax\":6.5},\"Ku12v70\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.12\",\"vmax\":7.0},\"Ku12v75\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.12\",\"vmax\":7.5},\"Ku12v80\":{\"gamma\":1.0,\"plan\":\"PF_Ku0.12\",\"vmax\":8.0}}}"
echo "$G" > "$RUN/out/teach/grid.json"
date '+%F %T' > "$RUN/logs/teach_start.txt"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_gate.json" K9 all "$REPO/../models/T_K9da.json" "$G"
"$PY" mzK_tsweep.py jobs "$RUN/out/teach/jobs_pf10.json" K9 PF "$REPO/../models/T_K9da.json" "$G" "X9=$X9TS"
"$PY" -c "import json; J=json.load(open('$RUN/out/teach/jobs_pf10.json')); print([(j['label'].split('|')[1].split('_var')[-1], j['pol'].get('tp', {}).get('vmax'), (j['pol'].get('tp') or {}).get('plan_plant', {}).get('Ku') if j['pol'].get('tp') else None) for j in J])" | tee "$RUN/logs/teach_jobs_check.txt"
"$PY" -c "import json; J=json.load(open('$RUN/out/teach/jobs_pf10.json')); b=json.load(open('$W5C/out/teach/T_out.json'))['tp']; print('TP_DIFF', sorted({k for j in J if j['pol'].get('tp') for k in set(j['pol']['tp']) | set(b) if j['pol']['tp'].get(k) != b.get(k)}))" | tee -a "$RUN/logs/teach_jobs_check.txt"
"$PY" hj_tsim99da.py "$RUN/out/teach/gate.json" 4 3 301001,301002 "$RUN/out/teach/jobs_gate.json" > "$RUN/logs/teach_gate.log" 2>&1
"$PY" hj_tsim99da.py "$RUN/out/teach/pf10.json" 4 10 301001,301002 "$RUN/out/teach/jobs_pf10.json" > "$RUN/logs/teach_pf10.log" 2>&1
"$PY" mzK_tsweep.py pick "$RUN/out/teach/pick.json" "$RUN/out/teach/gate.json" "$RUN/out/teach/pf10.json" "$RUN/out/teach/pf10.json" 2>&1 | tee "$RUN/logs/teach_pick.txt"
"$PY" "$TOOLS/ladder.py" teachers "$RUN/out/teach/pick.json" "$RUN/out/teach/jobs_pf10.json" "$RUN/out/teach/lad" 2>&1 | tee "$RUN/logs/teach_ladder.txt"
"$PY" -c "import json; r={x['label'] + '#' + str(x['seed']): x for x in json.load(open('$RUN/out/teach/pf10.json'))['results']}; [print(l, r[l]['outcome'], r[l].get('lap_times_s', [None])[-1], r[l].get('v_max'), r[l].get('alat_p99'), r[l].get('osc_rms'), r[l].get('min_clearance_m'), r[l].get('min_clearance_at')) for l in sorted(r)]" | tee "$RUN/logs/teach_pf10_rows.txt"
date '+%F %T' > "$RUN/logs/teach_end.txt"
```

- `jobs` 출력은 `64 jobs combo K9 plants ['PF', 'Ku.08', 's1.08', 's1.04', 'PC', 'PCtau.06', 'k1.35', 'TM']`와 `9 jobs combo K9 plants ['PF']`다.
- `teach_jobs_check.txt` 기대 출력(노트북에서 같은 명령으로 작업 목록만 만들어 확인, 시뮬 없음):

```text
[('Ku11v65', 6.5, 0.11), ('Ku11v70', 7.0, 0.11), ('Ku11v75', 7.5, 0.11), ('Ku11v80', 8.0, 0.11), ('Ku12v65', 6.5, 0.12), ('Ku12v70', 7.0, 0.12), ('Ku12v75', 7.5, 0.12), ('Ku12v80', 8.0, 0.12), ('X9', None, None)]
TP_DIFF ['plan_plant', 'vmax']
```

  - `TP_DIFF`에 다른 키가 있으면 멈추고 보고한다.
- `teach_ladder.txt`에 `TEACHER` 8줄과 `LEVEL` 4줄(6.5, 7.0, 7.5, 8.0)이 나온다. `LEVEL 6.5 -`처럼 6.5에 통과 교사가 없으면 사다리를 돌리지 않고 보고한다.

### 4. 작동 확인(시뮬 1개)

6.5 단계 첫 교사와 REF로 DAgger 에피소드 하나(앞차 `wait`)를 돈다.

```bash
cd "$SRC"
T1=$("$PY" -c "import json; L=json.load(open('$RUN/out/teach/lad/ladder.json'))['levels']; print([l['teachers'][0] for l in L if l['vmax'] == 6.5][0])")
echo "T1 $T1"
"$PY" - "$RUN/out/teach/lad/T_$T1.json" "$RTS" "$RUN/out/smoke_ep" <<'EOF' 2>&1 | tee "$RUN/logs/smoke_dagger_ep.txt"
import json, sys
from pathlib import Path
import mzK_dagger as A
tp = json.load(open(sys.argv[1]))['tp']; out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
A.CFG.update(combo='K9', tm_share=0.5, limits=[8.0], p_rand=0.0, p_opp=1.0, opp_stop='priv', follow={}, opp_spec={'p_wait': 1.0}, lon_wide_p=0.5, p_sd=0.3)
r = A._episode((0, 0, 301499999, sys.argv[2], 0.3, str(out), tp, 1))
print(json.dumps({k: r.get(k) for k in ('outcome', 'rows', 'opp', 'contact', 'n_stop', 'mingap', 'follow_lim_frac', 'progress_m', 'tb')}, default=str))
EOF
```

- `outcome`이 `error`가 아니고, `rows`가 100 이상이며, `opp.kind`가 `wait`이고, `tb`가 null이어야 한다. 아니면 멈추고 보고한다.

### 5. 사다리(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/ladder_start.txt"
nohup bash "$TOOLS/w011_ladder.sh" > "$RUN/logs/ladder_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/ladder.pid"
```

- 스크립트가 2단계에서 export한 `RUN PY SRC MZK_W MZK_MAP W5C RTS RNAME OUTF`를 쓴다. 같은 셸에서 실행한다.
- **10분마다** 확인한다:

```bash
tail -5 ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W011_files/ladder_progress.txt
tail -3 ~/projects/final_k9map_runs/W011/out/dagger/progress.log
free -h | head -2
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
```

- **`ladder_progress.txt`에 새 `STAGE_PASS`나 `STAGE_FAIL` 줄이 생기면 바로 push한다.** 노트북이 15분마다 받아서 통과 모델을 등록한다.

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git add final_k9map/lab/reports/W011_files
git commit -m "lab: W011 사다리 중간 결과($(tail -1 final_k9map/lab/reports/W011_files/ladder_progress.txt | cut -c1-80))"
git push
```

- 한 단계의 DAgger가 45분을 넘으면 `touch ~/projects/final_k9map_runs/W011/out/dagger/dL<v>/STOP`(v = 65, 70, 75, 80)을 만든다. 진행 중인 회차는 끝까지 돌고, 스크립트는 저장된 회차로 dev를 계속한다.
- 사다리 전체를 멈춰야 하면(시간 상한, 자원 문제) `touch ~/projects/final_k9map_runs/W011/out/ladder/STOP`. 다음 단계 시작 전에 멈춘다. 지금 단계를 바로 멈춰야 하면 `kill "$(cat "$RUN/logs/ladder.pid")"`와 `kill "$(cat "$MZK_W/dL<v>/dagger.pid")"`(자기 프로세스만)를 쓴다.
- 첫 단계 첫 회차에서 에피소드의 절반 이상이 `error`이면(`[r1] collected` 줄의 `outcomes`) 사다리 STOP과 DAgger STOP을 만들고 `episodes.json`의 첫 `tb`를 보고한다.
- 끝은 `ladder_progress.txt`의 `LADDER_END` 줄이다(`kill -0 $(cat "$RUN/logs/ladder.pid")` 실패와 같다).

### 6. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN" "$MZK_W"
mkdir -p "$OUTF/teach"
cp "$RUN/out/teach/grid.json" "$RUN/out/teach/pick.json" "$RUN/out/teach/lad/ladder.json" "$OUTF/teach/"
cp "$RUN/out/teach/lad/"T_*.json "$OUTF/teach/"
cp "$RUN/logs/"*.txt "$RUN/out/ref.json" "$RUN/out/ref_src.txt" "$RUN/job_manifest.json" "$MZK_W/progress.log" "$OUTF/"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$OUTF/summary_' + f.split('/')[-3] + '_' + f.split('/')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/ladder/L*/*.json') if f.split('/')[-1] in ('dev2.json', 'j2.json')]"
du -sh "$OUTF"
```

- 학생 pt와 수집 데이터는 실행 폴더에 둔다. 사본이 30MB를 넘으면 큰 json을 빼고 크기를 보고한다.

## 통과 기준

- 0–4단계 조건, `env_check.txt`, `ref.txt`(`REF_OK`), `teach_jobs_check.txt`, `teach_ladder.txt`, 작동 확인이 기대와 같다.
- `ladder_progress.txt`가 `LADDER_END`로 끝나고 `deploy.txt`가 있다(`DEPLOY … keep`이어도 끝까지 보고).
- `MANIFEST_OK`

## 중단 기준

- 0–4단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- GPU 메모리 부족, 디스크 여유 부족, OOM: 자기 프로세스만 멈추고 보고한다. 다시 시작하지 않는다.
- 240분을 넘으면 자기 프로세스를 PID 파일로 멈추고, 그때까지의 단계 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `ref.txt`, `ref_src.txt`, `env_check.txt`, `teach_jobs_check.txt`, `teach_pick.txt`, `teach_ladder.txt`, `teach_pf10_rows.txt`, `smoke_dagger_ep.txt` 전문
- 교사 표(8종 + W005c 교사): 관문 완주, PF 10랩 랩·최고 속도·횡가속 p99·진동·최소 여유와 위치, 통과 여부
- 단계별 표: 쓴 교사, 시작 학생, 회차별 빠른 점검(PF 랩·여유), `+opp` `collision_car` 수, 후보, dev D1 랩(후보·REF·PREV), dev2 완주/접촉(후보·REF·PREV), 고른 학생, 판정(D1 랩·여유, D2, TM6), 2대 판정(완주/접촉/벽/거짓 정지), 통과 여부와 이유
- 단계 실패가 "학생이 못 따라감"이면 빠른 점검 실패 위치(`devq`, `progress.log`의 실패 줄)를 적는다.
- `ladder_progress.txt`, `deploy.txt`(`ladder.py final` 출력), `ladder.log` 끝 40줄 전문
- 최대 GPU 메모리·RAM, 단계별 벽시계
- 안 된 것과 미검증 항목
- `W011_files/`를 커밋한다.

## 하지 않는 것

- 결과를 보고 규칙·시나리오·시드·CFG·교사 목록·단계 순서를 바꾸는 것, 판정 시드로 다시 학습하거나 같은 단계의 다른 회차를 판정하는 것
- SAC, 실차 설정 변경, 패키지 설치, `deploy/` 수정
- W004·W005b2·W005c·W008·W009·W010 실행 폴더 수정(읽기만 한다), 다른 프로세스 종료
