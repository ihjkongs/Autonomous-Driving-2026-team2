# W001 — 새 clone, K 패키지 검증, K9 재현 (지도 불필요)

| 항목 | 값 |
|---|---|
| 작업 ID | W001 |
| 상태 | **초안** — W000 결과를 노트북이 검토한 뒤 커밋·전송 여부를 확정하고 `승인`으로 바꾼다 |
| 작성 | 노트북 Claude, 2026-12-15 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 연구실 환경(torch 2.1.0)에서 K 패키지가 원래 결과를 재현하는지 먼저 확인한다. 학습은 하지 않는다 |
| 코드 버전 | `research/final-k9map-20261215` 커밋 `<승인 시 40자 SHA 기입>` |
| 입력 | 묶음 A `k9_knowhow_pkg_261210.tar.gz` (SHA256 `a5d2c093…16c5`, `transfer/` 참조) |
| 학습 조합 / 노드 값 | 재현 대상 K9: 학습 8/4/4 · 노드 해당 없음(시뮬) |
| 시드 | 원 99d dev 시드 993901–993903 (재현 목적, 새 학습·선택에 쓰지 않음) |
| 시간 상한 | 60분 |
| 자원 상한 | 시뮬 워커 3, 학습 없음, GPU 사용 없음 |
| 결과 경로 | `~/projects/final_k9map_runs/W001/out/`, 보고 `final_k9map/lab/reports/W001.md` |

## 실행 명령

```bash
cd ~/projects
test ! -e Autonomous-Driving-final-k9map
git clone --single-branch --branch research/final-k9map-20261215 https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git Autonomous-Driving-final-k9map
cd ~/projects/Autonomous-Driving-final-k9map
git log -1 --format='%H %s'
bash final_k9map/tools/host_guard.sh
```

출력된 커밋이 이 지시서의 코드 버전과 같은지 확인한다. 다르면 멈춘다.

```bash
cd ~/projects/final_k9map_inputs
sha256sum -c ~/projects/Autonomous-Driving-final-k9map/final_k9map/transfer/k9_knowhow_pkg_261210.tar.gz.sha256
```

```bash
COMMIT=<이 지시서의 코드 버전>
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W001 "$COMMIT" ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

환경 확인(설치하지 않음):

```bash
export RUN=~/projects/final_k9map_runs/W001
export PY=$HOME/venv/final/bin/python
cd "$RUN/pkg/k9_knowhow_pkg/files"
source env_pkg.sh
"$PY" -c "import torch,numpy,scipy,numba,gymnasium,shapely,yaml,ruamel.yaml,easydict,cv2,PIL,matplotlib;print(torch.__version__,torch.cuda.is_available(),numpy.__version__,numba.__version__,gymnasium.__version__)" 2>&1 | tee "$RUN/logs/env.txt"
```

import가 실패하면 여기서 멈추고 실패한 모듈을 보고한다. 설치는 다음 지시서에서 버전을 정해 한다.

K9 재내보내기 동일성(CPU, 학습 아님):

```bash
cd "$SRC"
"$PY" - <<'EOF' 2>&1 | tee "$RUN/logs/reexport.txt"
import os, hashlib, torch
import hj_sac99da as H
repo = os.environ['REPO']; run = os.environ['RUN']
ck = repo + '/.local/hj/disposable/261207/99d/sac/A7/ck_0039m.pt'
ref = repo + '/.local/hj/261208/deploy_1208K/driving_policy_99d_K9_A7_0039m_off.ts'
out = run + '/out/K9_A7_reexport_torch' + torch.__version__.split('+')[0] + '.ts'
H.export(ck, out)
a = torch.jit.load(out, map_location='cpu').eval()
b = torch.jit.load(ref, map_location='cpu').eval()
g = torch.Generator().manual_seed(20261215)
x = torch.rand(512, 4320, generator=g) * 10.0
with torch.inference_mode():
    ya, yb = a(x), b(x)
print('out_sha256', hashlib.sha256(open(out, 'rb').read()).hexdigest())
print('ref_sha256', hashlib.sha256(open(ref, 'rb').read()).hexdigest())
print('max_abs_diff', float((ya - yb).abs().max()))
EOF
```

예선 지도 Q의 dev D1 재현(주행 시뮬레이션, PF 10랩 × 3시드):

```bash
bash "$RUN/src/final_k9map/tools/host_guard.sh"
cd "$SRC"
START=$(date +%s)
"$PY" hj_dev99da.py run "$RUN/out/W001_q_d1_k9.jsonl" 3 K9 D1 "K9A7=$REPO/.local/hj/261208/deploy_1208K/driving_policy_99d_K9_A7_0039m_off.ts" > "$RUN/logs/q_d1.log" 2>&1
echo "wall_s $(( $(date +%s) - START ))" | tee "$RUN/logs/q_d1_wall.txt"
"$PY" hj_dev99da.py table "$RUN/out/W001_q_d1_k9.jsonl" --md "$RUN/out/W001_q_d1_k9.md"
```

원본 패키지 무변경 확인:

```bash
cd "$RUN/pkg/k9_knowhow_pkg"
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK
```

## 통과 기준

- `stage_job.sh`가 `[OK]`로 끝나고, `job_manifest.json`의 커밋이 이 지시서와 같다.
- import 성공. `torch.cuda.is_available()` 결과는 보고만 한다(이 작업은 GPU를 쓰지 않음).
- 재내보내기 `max_abs_diff` = 0. 0이 아니면 값을 보고한다. 1e-5를 넘으면 W002 이후를 보류한다.
- Q D1: 3/3 완주, D1 랩 12.20±0.05s, 여유 4cm 이상. 원 기록은 `results/hj/261206/99d_build/dev_table_K9.md`의 A7_0039m(3/3, 12.2s, 5.47cm, 감사 ok).
- 실행 후 `MANIFEST_OK`.

## 중단 기준

- 커밋·SHA256·MANIFEST가 하나라도 다르면 즉시 멈춘다.
- 60분을 넘으면 실행 중인 dev를 PID로 멈추고 그때까지의 로그를 보고한다.
- 다른 작업이 CPU를 쓰고 있어 워커 3개를 확보할 수 없으면 시작하지 않고 보고한다.

## 보고에 반드시 포함

- AGENTS.md 8절 항목.
- `env.txt`, `reexport.txt` 전문.
- D1 표, `q_d1_wall.txt`의 벽시계 시간, 실행 중 `free -h`로 본 메모리. 10랩 에피소드 하나에 걸린 시간(이후 시간 계획 보정에 쓴다).
- W000 기록 파일을 `final_k9map/lab/reports/W000.md`로 옮겨 함께 커밋한다(내용 수정 없이).

## 하지 않는 것

- 학습(DAgger·SAC), 새 지도 작업, 패키지 설치, 연구 브랜치 저장소 변경, 다른 프로세스 종료.
