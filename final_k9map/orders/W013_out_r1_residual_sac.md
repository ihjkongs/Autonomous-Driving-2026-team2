# W013 — R1: 사다리 마지막 통과 모델 위에 1대 잔차 SAC(K9 예선 방식) 60분 → 사다리 한 단계와 같은 선택·판정

| 항목 | 값 |
|---|---|
| 작업 ID | W013 |
| 상태 | 승인(사용자, 2026-12-16 05:53–05:56 KST "BC 말고 강화학습(예: B나 사다리 결과 위에 잔차 SAC …)도 검토해. 새 방식은 별도 지시서·별도 폴더로 해서 기존 모델을 덮어쓰지 마. 연구실 자원이 겹치면 사다리를 먼저 끝내. 사다리와 자원이 겹치지 않으면 지시서로 내도 된다"). **W011·W011b·W012·W011c·W014·W011d·W014b·W011e가 모두 끝난 뒤에만 시작한다**(06:45 수정: W011c 추가. 07:37 수정: W014 추가, 사용자 07:3x "서 있는 차 접촉을 근본적으로 고치는 작업을 W013보다 먼저 해". 07:54 수정: W011d 추가, 사용자 "자원이 겹치면 사다리를 먼저 끝내". 08:32 수정: W014b(사전 감속 개선 시뮬, W011d 뒤) 추가. 08:53 수정(W011d 보고 08:44 뒤, 이 지시서 시작 전): W011e(6.5 단계 네 번째, 앞차 5m/s까지 수집, W014b 뒤) 추가, 사용자 "자원이 겹치면 사다리를 먼저 끝내") |
| 작성 | 노트북 Claude, 2026-12-16 06:20 KST(W011 실행 중, 결과를 보기 전). 06:45 KST 수정(W011 보고 06:32 뒤, 이 지시서 시작 전): W011c(6.5 단계 재시도 사다리)를 기다리고, 기반 모델을 W011c → W011b → W011 순서로 찾는다. 다른 것은 바꾸지 않았다. 07:54 KST 수정(W011c 보고 07:50 뒤, 이 지시서 시작 전): W011d(6.5 단계 세 번째, W014 뒤)를 기다리고, 기반 모델을 W011d → W011c → W011b → W011 순서로 찾는다. 다른 것은 바꾸지 않았다 |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 사다리 마지막 통과 모델(없으면 B)을 고정 기반으로 두고, 그 위에 잔차 SAC(조향 ±0.12rad, 속도 −1.5…+2.0m/s)를 학습한다. 사다리 한 단계와 같은 규칙으로 판정해서 더 빠르고 판정을 통과하면 새 후보 R1이 된다. |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `3339450526842a6f884988427d99f4755e511958`(시뮬·SAC 코드 `hj_sac99da.py`는 패키지 원본 그대로) |
| | 도구: 이 지시서가 들어 있는 커밋의 `final_k9map/tools/w013_sac.sh`(새, 노트북 작성), `tools/ladder.py`(W011과 같다), 시작 속도 분포 `final_k9map/rl/vprof/vprof_<교사>.npz`(새, 노트북 계산) |
| 입력(읽기만) | 사다리 결과: `W011d_files/deploy.txt`가 있으면 W011d, 그다음 W011c, W011b, 없으면 W011의 `deploy.txt`·`ladder_progress.txt`와 실행 폴더 `out/ladder/state.json` |
| | 기반 모델 = 그 `state.json`의 `prev`(사다리 마지막 통과 모델, 없으면 B). 교사 시연 = 그 모델을 만든 교사 `W011/out/teach/lad/T_<교사>.json`(B면 W005c `out/teach/T_out.json`) |
| | SAC 설정 틀: 패키지 `.local/hj/disposable/261207/99d/sac/A7/cfg.json`(K9 예선 A7) |
| 학습 조합 / 노드 값 | 학습 8/4/4(K9), 속도 상한 8, 기반 출력 상한 8. 판정의 2대 시뮬 근접 정지는 `lidar`(지금 노드 값) |
| 시드 | SAC 환경 301600–301899(`seed_lo` 301600, `seed_n` 300, `seed` 301680). 이후 dev·판정 시드는 W011과 같다(dev D1 301901–03, 2대 dev 301941–42, 판정 3099xx, 모델 하나만) |
| 시간 상한 | 120분(벽시계). 학습 60분 + 내보내기·dev·판정 약 25분 |
| 자원 상한 | SAC 환경 워커 2 + GPU 학습 1(GPU 메모리 비율 0.25, 2GB 이하), 이후 시뮬 워커 4. 새 폴더 합계 ≤ 10GB |
| 결과 경로 | `~/projects/final_k9map_runs/W013/out/`, 보고 `final_k9map/lab/reports/W013.md`, 결과 사본 `final_k9map/lab/reports/W013_files/`(`stage_R1/`, 통과 시 모델) |

## 배경(노트북, 2026-12-16 06:20 KST)

- 사용자 방침(05:53–05:56): K9 방식(BC·DAgger)만 고집하지 않는다. 강화학습도 검토하되 별도 지시서·별도 폴더로 하고, 사다리가 먼저다.
- **예선 K9이 이 방식으로 만들어졌다.** DAgger 학생을 고정 기반으로 두고 잔차 SAC(RLPD, 교사 시연 50/50)를 얹었다.
  - 경과: A1 40분 → A4 40분 → A7 39분. 예선 트랙에서 12.55 → 12.27 → 12.20초. 8 plant 8/8, 느린 응답 6/6
  - 근거: `k9_knowhow_pkg/AGENT_README.md` 7단계, `results/hj/261206/99d_build/README.md`
  - **주의:** 처음 잔차 SAC(97s, X9 위)는 랩을 줄이지 못하고(13.73–13.78초) 벽 여유만 늘렸다(4.0 → 5.1–7.5cm). K9의 랩 단축은 이어 학습 3번(약 2시간) 뒤에 나왔다.
  - 그래서 이번 60분 한 번으로 랩이 줄어들지는 장담할 수 없다. 판정 규칙(직전 모델보다 짧은 랩)을 못 넘으면 사다리 모델이 그대로 남는다.
- 노트북 확인(시뮬 없음):
  - `MZK_MAP=FinalIsland_20261215_out`에서 SAC 환경(`hj_env99da`)이 본선 외곽 중심선(340점, 50.9m)을 읽는다(import만 확인).
  - 시작 속도 분포 `rl/vprof/`는 W004 교사선의 속도 계획을 중심선으로 옮긴 것이다. 계획 랩이 W011 배경 표와 같다(Ku11 6.5: 10.10초, Ku12 7.0: 10.18초).
  - `tools/w013_sac.sh`는 가짜 학습·시뮬 결과로 4가지 경우를 확인했다(06:18 KST): 사다리 모델 위 통과, 느려서 dev 탈락, 판정 탈락, B 위 통과.
- **K9 A7 설정에서 바꾼 것(그 밖의 보상·잔차 범위·RLPD 설정은 같다):**
  - `init_actor`/`init_critic` 없음(새로 시작)
  - 학습 시간 3시간 → 1시간, 체크포인트 20분마다
  - 환경 워커 1 → 2
  - GPU 메모리 비율 0.1 → 0.25
  - 시드 993xxx → 3016xx
  - 기반 TS, 교사, 시작 속도 분포를 본선 것으로 바꿈
  - 보상: 진행량 − 조향 변화·2차 차분 벌점 − 벽 근접 벌점, 벽 접촉 시 종료 벌점 10. **앞차 항이 없는 1대 학습이다.** 2대 행동은 판정(2대 40회, 완주 ≥ B)으로만 거른다.

## 결과를 보기 전에 정한 것

- 후보: 체크포인트 20분·40분·끝(약 60분)을 각각 내보낸다. 라벨은 `S_r20`, `S_r40`, `S_r60`이다(사다리 코드가 그대로 받도록 `S_r<분>`으로 붙인다. DAgger 회차가 아니다).
- 선택과 판정은 사다리 한 단계와 같다(`tools/ladder.py`).
  - dev D1(PF 10랩 × 301901–03): 후보 + REF(B) + PREV(기반 모델, B가 아닐 때)
  - `choose` → `rank_used`(진동 대체 2.5배)
  - dev2(상위 2개 + REF + PREV)
  - `devpick`: 벽 0, 정체 ≤ REF, 완주 ≥ REF, dev D1 랩 < PREV
  - 판정: 단독 D1·D2·TM6, 2대 40회
  - `stage` 통과 조건: 단독 판정 통과, 2대 완주 ≥ REF(18), 벽 0, 거짓 정지 0, 판정 D1 랩 < 기반 모델의 판정 D1 랩
- 통과하면 R1이 실차 후보가 된다(노트북이 등록한다). 실패하면 사다리 모델이 그대로다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W013_out_r1_residual_sac.md
git merge-base --is-ancestor 3339450526842a6f884988427d99f4755e511958 HEAD && echo COMMIT_OK
git diff --quiet e3c372d HEAD -- final_k9map/tools/ladder.py && echo LADDER_PY_SAME
bash final_k9map/tools/host_guard.sh
ls final_k9map/lab/reports/W011.md final_k9map/lab/reports/W011b.md final_k9map/lab/reports/W012.md final_k9map/lab/reports/W011c.md final_k9map/lab/reports/W014.md final_k9map/lab/reports/W011d.md final_k9map/lab/reports/W014b.md final_k9map/lab/reports/W011e.md
for J in W011 W011b W011c W011d W011e; do kill -0 "$(cat ~/projects/final_k9map_runs/$J/logs/ladder.pid 2>/dev/null)" 2>/dev/null && echo "$J RUNNING" || echo "$J NOT_RUNNING"; done
ls final_k9map/rl/vprof/
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작해야 한다.
- `COMMIT_OK`, `LADDER_PY_SAME`, 호스트 `[OK]`
- **`W011.md`, `W011b.md`, `W012.md`, `W011c.md`, `W014.md`, `W011d.md`, `W014b.md`, `W011e.md`가 모두 있고 W011·W011b·W011c·W011d·W011e가 `NOT_RUNNING`이다.** W011e(`orders/W011e_out_ladder_opp55.md`, 노트북 08:53 이후 push)는 W014b 다음에 돈다. `W011e.md`가 없으면 기다린다(지시서가 아직 없어도 기다린다). W014b(`orders/W014b_out_approach_slow_v3.md`, 노트북 08:32 push)는 W011d 다음에 돈다. `W014b.md`가 없으면 기다린다. W014 지시서가 아직 없거나 W014가 돌고 있으면 기다린다(W014 지시서는 노트북이 07:47에 push했다). W011d(`orders/W011d_out_ladder_r6.md`, 노트북 07:54 push)는 W014 다음에 돈다. W011d가 09:30 이후라 건너뛰어도 짧은 `W011d.md`(해당 없음)가 생긴다. 하나라도 아니면 시작하지 않는다. 보고도 쓰지 않고 다음 `git pull`(약 10분 뒤)에 다시 확인한다.
- `rl/vprof/`에 `vprof_Ku11v60.npz` … `vprof_Ku12v80.npz` 10개가 있다.
- GPU 사용 중인 프로세스가 없다. 다른 작업이 CPU 2코어 이상을 계속 쓰지 않는다. `ps`는 `comm`만 쓴다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W013 3339450526842a6f884988427d99f4755e511958 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 21이어야 한다.

### 2. 환경, 기반 모델, SAC 설정

이후 모든 블록은 아래 설정을 먼저 실행한 셸에서 실행한다.

```bash
export RUN=~/projects/final_k9map_runs/W013
export W11=~/projects/final_k9map_runs/W011
export W11B=~/projects/final_k9map_runs/W011b
export W11C=~/projects/final_k9map_runs/W011c
export W11D=~/projects/final_k9map_runs/W011d
export W11E=~/projects/final_k9map_runs/W011e
export W5C=~/projects/final_k9map_runs/W005c
export K=~/projects/Autonomous-Driving-final-k9map/final_k9map
export TOOLS=$K/tools
export OUTF=$K/lab/reports/W013_files
export PY=$HOME/venv/final/bin/python
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261215_out
mkdir -p "$RUN/out/sac" "$OUTF"
"$PY" -c "import hj_eval_qual86 as E86, hj_env99da as V, hj_sac99da as H; print(E86.MAP, V.MAP, round(V.TL, 2), V.CL.shape, H.S98C.COMBOS['K9'])" 2>&1 | tee "$RUN/logs/env_check.txt"
"$PY" - "$K/lab/reports/W011_files" "$K/lab/reports/W011b_files" "$W11" "$W11B" "$W5C" "$K/rl/vprof" "$RUN/out/base.json" "$RUN/out/state.json" "$K/lab/reports/W011c_files" "$W11C" "$K/lab/reports/W011d_files" "$W11D" "$K/lab/reports/W011e_files" "$W11E" <<'EOF' 2>&1 | tee "$RUN/logs/base.txt"
import json, sys
from pathlib import Path
F11, F11b, W11, W11b, W5C, VP, outb, outs, F11c, W11c, F11d, W11d, F11e, W11e = sys.argv[1:15]
src = None
for F, W in ((F11e, W11e), (F11d, W11d), (F11c, W11c), (F11b, W11b), (F11, W11)):
    if (Path(F) / 'deploy.txt').is_file() and (Path(W) / 'out/ladder/state.json').is_file(): src = (F, W); break
if src is None: raise SystemExit('[STOP] no ladder deploy.txt + state.json (W011e, W011d, W011c, W011b, W011)')
st = json.load(open(Path(src[1]) / 'out/ladder/state.json')); p = st['prev']; tch = None
if p['level'] is None:
    tch = 'W005c'; tj = str(Path(W5C) / 'out/teach/T_out.json'); vp = str(Path(VP) / 'vprof_Ku12v60.npz')
else:
    for F in (src[0],):
        f = Path(F) / 'ladder_progress.txt'
        if not f.is_file(): continue
        for l in f.read_text().splitlines():
            w = l.split()
            if len(w) > 5 and w[2] == 'STAGE_PASS' and w[4] == p['label'] and 'teacher' in w: tch = w[w.index('teacher') + 1]
        if tch: break
    if tch is None: raise SystemExit('[STOP] no STAGE_PASS line for %s' % p['label'])
    tj = str(Path(W11) / 'out/teach/lad' / ('T_%s.json' % tch)); vp = str(Path(VP) / ('vprof_%s.npz' % tch))
b = dict(label=p['label'], level=p['level'], d1_lap=p['d1_lap'], ts=p['ts'], pt=p['pt'], teacher=tch, teacher_json=tj, vprof=vp, ref=st['ref']['name'], state_src=src[1])
miss = [k for k in ('ts', 'teacher_json', 'vprof') if not Path(b[k]).is_file()]
if miss: raise SystemExit('[STOP] missing %s' % ', '.join('%s %s' % (k, b[k]) for k in miss))
json.dump(b, open(outb, 'w'), indent=1); json.dump(st, open(outs, 'w'), indent=1, ensure_ascii=False)
print('BASE', b['label'], 'level', b['level'], 'd1_lap', b['d1_lap'], 'teacher', tch, 'ref', b['ref'], 'from', Path(src[0]).name)
EOF
"$PY" - "$REPO/.local/hj/disposable/261207/99d/sac/A7/cfg.json" "$RUN/out/base.json" "$RUN/out/sac/R1.json" <<'EOF' 2>&1 | tee "$RUN/logs/cfg.txt"
import json, sys
tpl, basef, out = sys.argv[1:4]
c = json.load(open(tpl)); b = json.load(open(basef)); t = dict(c)
for k in ('init_actor', 'init_critic'): c.pop(k, None)
c.update(seed=301680, seed_lo=301600, seed_n=300, workers=2, hours=1.0, ck_s=1200, gpu_frac=0.25, cap=8.0, base_vmax=8.0, combo='K9',
         base_ts=b['ts'], teacher_json=b['teacher_json'], vprof=b['vprof'])
json.dump(c, open(out, 'w'), indent=1)
print('CFG_DIFF', json.dumps({k: [t.get(k), c.get(k)] for k in sorted(set(t) | set(c)) if t.get(k) != c.get(k) and k not in ('base_ts', 'teacher_json', 'vprof')}))
print('CFG_SAME_REWARD', c['rw'] == t['rw'], 'rlpd', c['rlpd'], 'demo_src', c['demo_src'], 'r_vp', c['r_vp'], 'r_vn', c['r_vn'])
EOF
export RTS=$("$PY" -c "import json; print(json.load(open('$RUN/out/state.json'))['ref']['ts'])")
sha256sum "$RTS" "$("$PY" -c "import json; print(json.load(open('$RUN/out/base.json'))['ts'])")" | tee "$RUN/logs/base_sha.txt"
```

- `env_check.txt` 기대 출력(노트북에서 같은 import로 확인, 06:16 KST):

```text
FinalIsland_20261215_out FinalIsland_20261215_out 50.9 (340, 2) (8.0, 4.0, 4.0)
```

- `base.txt`는 `BASE <모델> level <단계> d1_lap <랩> teacher <교사> ref B from <W011e_files, W011d_files, W011c_files, W011b_files 또는 W011_files>` 한 줄이어야 한다. W011d가 사다리를 돌렸으면 `from W011d_files`, 09:30 이후라 건너뛰었으면 `from W011c_files`다. `[STOP]`이면 멈추고 보고한다.
- `cfg.txt` 기대 출력(노트북에서 같은 코드로 확인, 06:22 KST):

```text
CFG_DIFF {"gpu_frac": [0.1, 0.25], "hours": [3, 1.0], "init_actor": ["../../.local/hj/disposable/261207/99d/sac/A4/ck_last.pt", null], "init_critic": ["../../.local/hj/disposable/261207/99d/sac/A4/ck_last.pt", null], "seed": [993580, 301680], "seed_lo": [993500, 301600], "workers": [1, 2]}
CFG_SAME_REWARD True rlpd True demo_src teacher r_vp 2.0 r_vn 1.5
```

### 3. 학습·선택·판정(백그라운드)

```bash
cd "$SRC"
date '+%F %T' > "$RUN/logs/r1_start.txt"
nohup bash "$TOOLS/w013_sac.sh" > "$RUN/logs/r1_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/r1.pid"
```

- 스크립트는 위에서 export한 `RUN PY SRC MZK_MAP W5C RTS OUTF`를 쓴다. 같은 셸에서 실행한다.
- **10분마다** 확인한다:

```bash
tail -3 ~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W013_files/r1_progress.txt
tail -2 ~/projects/final_k9map_runs/W013/logs/sac_train.log
free -h | head -2
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
```

- `sac_train.log`에는 `log_s`(300초)마다 한 줄이 나온다(`t`, `n_tr`, `n_up`, `R`, `v`, `lap`, `crash`, `gpu_mb`). 첫 15분 안에 줄이 없거나 `Traceback`이 있으면 `touch ~/projects/final_k9map_runs/W013/out/sac/R1/STOP`을 만든다. 끝 40줄을 보고한다(스크립트는 저장된 체크포인트로 계속한다).
- **`r1_progress.txt`에 `STAGE_PASS`나 `STAGE_FAIL` 줄이 생기면 바로 `W013_files`를 커밋하고 push한다.** 끝은 `R1_END` 줄이다.
- 학습을 바로 멈춰야 하면(자원 문제) `touch ~/projects/final_k9map_runs/W013/out/sac/R1/STOP`. 스크립트 전체를 멈추려면 `kill "$(cat "$RUN/logs/r1.pid")"`(자기 프로세스만)를 쓴다.

### 4. 결과 사본과 보고

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
du -sh "$RUN"
cp "$RUN/logs/"*.txt "$RUN/out/base.json" "$RUN/out/sac/R1.json" "$RUN/job_manifest.json" "$OUTF/"
grep '"stat"' "$RUN/out/sac/R1/"*.jsonl 2>/dev/null | tail -20 > "$OUTF/sac_stat_tail.txt"
tail -40 "$RUN/logs/sac_train.log" > "$OUTF/sac_train_tail.txt"
"$PY" -c "import json, glob; [json.dump(json.load(open(f))['summary'], open('$OUTF/summary_r1_' + f.split('/')[-1], 'w'), indent=1) for f in glob.glob('$RUN/out/r1/*.json') if f.split('/')[-1] in ('dev2.json', 'j2.json')]"
du -sh "$OUTF"
```

- 체크포인트(`ck_*.pt`)와 후보 TS는 실행 폴더에 둔다. 통과한 모델만 `stage_R1/models/`에 있다.

## 통과 기준

- 0–2단계 조건과 기대 출력이 같다.
- `r1_progress.txt`가 `R1_END`로 끝나고 `deploy.txt`가 있다(`DEPLOY <사다리 모델> faster/keep`이어도 끝까지 보고한다).
- `MANIFEST_OK`

## 중단 기준

- 0–2단계 조건이 하나라도 다르면 시작하지 않거나 그 자리에서 멈추고 보고한다.
- GPU 메모리 부족, OOM, 디스크 여유 부족: 자기 프로세스만 멈추고 보고한다. 다시 시작하지 않는다.
- 120분을 넘으면 자기 프로세스를 PID 파일로 멈추고, 그때까지의 결과를 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목(`ps`는 `comm`만)
- `env_check.txt`, `base.txt`, `base_sha.txt`, `cfg.txt` 전문
- 학습 곡선: `sac_train.log`의 5분마다 줄(`t`, `n_tr`, `n_up`, `R`, `v`, `lap`, `crash`, `alpha`, `gpu_mb`) 표
- 후보별 dev D1(랩·여유·진동), dev2(완주/접촉/벽), 고른 후보, 판정(D1 랩·여유, D2, TM6), 2대 판정(완주/접촉/벽/거짓 정지), 통과 여부와 이유
- `r1_progress.txt`, `deploy.txt`, `r1.log` 끝 40줄 전문
- 최대 GPU 메모리·RAM, 벽시계
- 안 된 것과 미검증 항목
- `W013_files/`를 커밋한다.

## 하지 않는 것

- 사다리(W011·W011b·W011c·W011d) 실행 폴더와 사본 수정(읽기만 한다), 기존 모델 파일 덮어쓰기
- 결과를 보고 SAC 설정, 학습 시간, 후보, 시드, 판정 규칙을 바꾸는 것
- `hj_sac99da.py`·`hj_env99da.py`·`tools/ladder.py` 수정, `deploy/` 수정, 실차 설정 변경, 패키지 설치, 다른 프로세스 종료
