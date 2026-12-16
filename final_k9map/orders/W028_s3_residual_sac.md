# W028 — S3 위에 잔차 SAC 얹기("S3와 K0019 섞기")

| 항목 | 값 |
|---|---|
| 작업 ID | W028 |
| 상태 | 폐기(노트북 Claude 2026-12-17 04:41 KST: 시작 전에 **W028b로 대체**했다. W024L 결과(04:22)로 기반 모델과 평가 벽을 바꿨기 때문이다. 연구실은 이 지시서를 실행하지 않는다. 04:24에 띄운 대기 스크립트의 정리는 `orders/W028b_student_residual_sac.md`의 `0-a`에 있다. 아래는 원래 승인 문구다) 승인(사용자 12/17 03:5x: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데 그게 27dlsrk?" "섞은 것"을 **S3 위에 K0019m을 만든 잔차 SAC를 얹는 것**으로 읽은 것과, 속도 더하기를 줄인 두 번째 학습(Q)을 넣은 것은 노트북 Claude의 판단이다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 04:08 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W024는 잔차 SAC를 "고른 학생 위에" 얹을 계획이었으나 통과한 학생이 없어 R21 위에 얹었다(`K0019m`). 빠른 학생 S3(10.16초, 여유 4.5cm) 위에 같은 SAC를 얹으면 더 빠르고 벽 여유도 넓은 모델이 나오는지 본다. 실차 후보를 정하는 작업이 아니다. 등록과 실차 시험은 사용자가 따로 승인한다 |
| 코드 버전 | 커밋 **`2b28fb93879e02a4b35da5f7c23acd0db246509c`**(`overlay_added` 78). `tools/w028.sh` SHA256 `0980c9cf600ad23d9b25decd0918eb30588b8cefb6202f897e756b17f3dc4fca`, `overlay/files/src/f1tenth/mzK_w028.py` SHA256 `fa1fc3e80a872fc7b9a4fff5ca63386fdea228213eb03e1d25ef6f591db25270`(새 파일), `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | W024 실행 폴더의 S3 `out/dagger/dW/ts/S_r3.ts`(SHA256 `676b0a307fbadfec13c28cc7b58d7690b838327d99bb1893188482b30b3f4ce9`). 저장소 `lab/reports/W024_files/models/w024_out_sac_K0019m.ts`(`d5fa9bce0593e56a0a9fde3eb5401daf0a237f2c8f726946111fd345022a84a8`), `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`). 패키지의 SAC 설정 틀 `.local/hj/disposable/261207/99d/sac/A7/cfg.json`(W024와 같다) |
| 조합 | 모터는 지금 차(`car`, 30A)만. 학습은 노드 상한 10, 램프 12/9(W024와 같다). 학습 P: W024의 SAC 그대로. 학습 Q: 속도 더하기 범위만 +2 → +0.5m/s. 평가는 상한 10(램프 12/9)과 상한 8(램프 12/9, 4/7), 2대 주행은 상한 8 |
| 시드 | SAC 학습 301700–301939(W024와 같다). 혼자 주행: 학습 조건 301975, 301976, 상한 8은 301977, 301978. 2대 301943, 301944(W024·W025·W027과 같다). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 110분(스크립트 자체 예산 100분). 예상 65–75분(SAC 20분 × 2, 평가 20–30분). 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 프로세스 1개(SAC 워커 3, GPU는 프로세스당 2GB 이하로 제한됨: `gpu_frac` 0.25). 평가는 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 3GB |
| 결과 경로 | `~/projects/final_k9map_runs/W028/out/w028/`, 보고 `final_k9map/lab/reports/W028.md`, 사본 `final_k9map/lab/reports/W028_files/` |

## 배경

- W024 결과(30A 모터, 상한 10, 램프 12/9, 혼자 주행):

| 모델 | 만든 방법 | 랩 | 최소 벽 여유 | 완주 | 판정 |
|---|---|---|---|---|---|
| `S3` | DAgger 학생(교사 `Tb02`) | 10.16초 | 4.5cm | 12/12 | 여유 0.5cm 부족으로 탈락 |
| `K0019m` | R21 + 잔차 SAC 19분 | 10.29초 | 9.5cm | 12/12 | 통과 |
| R21 | 기준 | 11.43초 | 10.3cm | 12/12 | 통과 |

- 잔차 SAC는 R21을 1.14초 줄이면서 벽 여유를 9cm대로 지켰다(보상이 여유 10cm 아래부터 깎는다). S3는 이미 빠르지만 여유가 모자라다. 그래서 S3 위에 얹으면 두 쪽의 장점이 합쳐질 수 있다. 재 본 적은 없다.
- `K0019m`은 다른 차와 달리면 60번 중 41번 닿았다(R21 12번). 41번 모두 앞차 접촉이고 닿을 때 우리 차 속도는 중앙값 2.0m/s(0.99–5.63)였다. R21의 12번은 0.21–0.55m/s였다(`W024_files/res_2.json.gz`의 `outcome`, `cloc.v`). SAC 환경에는 다른 차가 없고, 잔차는 기반 모델의 속도에 최대 +2m/s를 더한다. 앞차 때문에 기반 모델이 줄인 속도에도 더한 것으로 본다(추정).
- S3는 이미 빨라서 속도를 더할 곳이 적다. 그래서 속도 더하기를 +0.5m/s로 줄인 학습(Q)을 같이 돌려, 다른 차와의 접촉이 줄어드는지 본다.
- 30A 조건만 쓴다(사용자 12/17 02:47 "전류 상한은 풀지마."). W024의 SAC는 에피소드 절반을 전류를 올린 모터로 돌렸다. 여기서는 모두 30A다.
- 참고: W024L 가지 A에서 `A8`이 10.20초, 여유 7.4cm로 통과했다(03:57). 이 지시서는 사용자가 말한 S3를 기반으로 쓴다.

## 규칙(결과 전 고정)

- 기반 모델: S3. 교사(시작 속도와 시범 주행용): `Ta02`(계획 가속 3.3 = 30A 모터, 실행 폴더에서 다시 만든다).
- 학습: P와 Q 각각 20분(`SACH` 0.34시간), 체크포인트 400초마다. 이름은 `P06`·`P13`·`P20`·`Plast`, `Q06`·…처럼 학습 이름 + 분.
- **혼자 통과(`pass`):** 차량 3종(FN·FE·FC) × 벽 2종(밤 `x`, 저녁 `e`) × 시드 2 = 12회 모두 완주하고 최소 벽 여유 5cm 이상(W024와 같다).
- **혼자 선택(`SCHOICE`):** 통과한 것 중 랩이 가장 빠른 것. 없으면 모두 완주한 것 중 여유가 가장 큰 것(`RELAXED`), 그것도 없으면 `none`. 이름이 `ref`로 시작하는 것(`refS3`, `refK19`, `refR21`)은 기준이며 고르지 않는다. 조건마다 따로 고른다: 상한 10 램프 12/9(`pick_M.txt`), 상한 8 램프 12/9(`pick_A8.txt`), 상한 8 램프 4/7(`pick_B8.txt`).
- **2대 주행:** 상한 8, 벽 `e`, W024와 같은 세트(모델마다 60회). 대상은 상한 8에서 혼자 통과한 것 중 학습마다 빠른 순서로 2개(램프 4/7은 1개)와 기준 셋.
- **다른 차와 깨끗함(`OK`):** 완주하지 못한 횟수가 같은 조건의 R21 이하다. **선택(`TWOCHOICE`):** `OK`인 것 중 혼자 달린 랩이 가장 빠른 것. 없으면 `none`.
- 연구실은 `deploy/`를 바꾸지 않는다. 나온 모델은 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 시뮬 차량 모델의 지면 속도는 8.0m/s에서 잘린다(W024와 같다. W026이 이 제한을 푼 시뮬을 따로 본다).
- 실차에 필요한 것: 모델 등록. 상한 8 이하에서는 배포 코드 변경이 없다(모델 최대 속도 10, 노드가 상한으로 자른다). 램프 12/9 조건은 `--accel 12 --decel 9`가 필요하고 실차에서 달려 본 적이 없다.
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다.
- SAC 학습 환경에는 다른 차가 없다. 2대 주행 결과가 `NO`인 모델은 다른 차가 있는 경기에 쓸 수 없다.

## 실행 순서

- 앞의 작업(W024L → W025 → W026 → W027)이 모두 끝난 뒤에 돈다. 스크립트가 네 작업의 `END` 줄을 스스로 기다리므로 지금 띄워도 된다(기다리는 동안 CPU를 쓰지 않는다).
- 앞의 작업 중 하나가 `END` 줄 없이 죽었으면 그 작업을 빼고 기다리게 할 수 있다: 띄울 때 `export SKIP="W026"`처럼 주거나, 이미 떠 있으면 `touch "$RUN/logs/GO"`로 대기를 끝낸다. 다른 학습·시뮬이 돌고 있지 않을 때만 쓴다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W028_s3_residual_sac.md | cut -c1-60
git merge-base --is-ancestor 2b28fb93879e02a4b35da5f7c23acd0db246509c HEAD && echo COMMIT_OK
git diff --quiet 2b28fb93879e02a4b35da5f7c23acd0db246509c HEAD -- final_k9map/tools/w028.sh final_k9map/overlay/files/src/f1tenth/mzK_w028.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w028.sh final_k9map/overlay/files/src/f1tenth/mzK_w028.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/lab/reports/W024_files/models/w024_out_sac_K0019m.ts
sha256sum "$(find ~/projects/final_k9map_runs/W024/out -path '*/dW/ts/S_r3.ts' | sort | head -1)"
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 여섯 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W028 2b28fb93879e02a4b35da5f7c23acd0db246509c ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **78**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W028
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W028_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W24_CAP=10 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w028.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w028.sh" > "$RUN/logs/w028_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w028.pid"
```

- 환경 확인 두 줄이 아래와 같아야 한다. 다르면 시작하지 않고 보고한다. 둘째 줄의 `3.00-3.60`은 난수 구현에 따라 끝자리가 0.01 다를 수 있다. `all below 3.61 = True`, `plants FC,FE,FN`, `cap 10 ramp 12/9`는 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 10 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-3.60 dec 7.50-9.50
W028_CHECK SAC episodes: motor acceleration 3.00-3.60 m/s2 in 400 draws (car only: all below 3.61 = True) | plants FC,FE,FN | cap 10 ramp 12/9
```

- 첫 줄의 `draw acc 3.01-3.60`은 W024(3.01-6.99)와 다른 것이 맞다. 이 작업은 전류를 올린 모터를 뽑지 않는다.
- `lab/reports` 경로나 W024 실행 폴더가 다르면 `export LR=…`, `export P4=…`를 준다.
- 진행은 `W028_files/w028_progress.txt`에서 본다. 줄 순서: `waiting` → `W028 start` → `SAC P start` → `SAC P end` → `SAC P exported` → `SAC Q start` → `SAC Q end` → `SAC Q exported` → `ALONE cap 10` → `ALONE cap 8 ramp 12/9` → `ALONE cap 8 ramp 4/7` → `TWO cap 8 ramp 12/9` → `TWO cap 8 ramp 4/7` → `W028_END`.
- 학습 설정은 `sac_setup.txt`의 `W028_CFG` 줄에 남는다. P는 `speed +2/-1.5`, Q는 `speed +0.5/-1.5`여야 한다.
- **중간 push(경기가 12/17 오전이다):** `SAC P exported`, `ALONE cap 10`, `TWO cap 8 ramp 12/9`, `W028_END` 줄이 나올 때마다 `W028_files/`를 바로 커밋·push한다.
- `W028_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w028_progress.txt`가 `W028_END`로 끝난다(`STOP`이 아닌 줄).
- `SAC P exported`의 모델 수가 1 이상이다(Q는 예산이 모자라면 `skipped`가 될 수 있다).
- `pick_M.txt`에 `refS3`, `refK19`, `refR21` 줄이 있다. `pick2_A8.txt`가 있으면 `refR21` 줄이 들어 있다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, GPU 메모리가 이 작업 프로세스에서 2.5GB 초과, 시작 뒤 110분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w028.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W028_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W028.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w028_progress.txt`, `sac_setup.txt` 전문
- `sac_curve_P.txt`, `sac_curve_Q.txt`(학습 중 통계), 학습이 실패했으면 `sac_tail_P.txt`·`sac_tail_Q.txt`
- `pick_M.txt`, `pick_A8.txt`, `pick_B8.txt`, `pick2_A8.txt`, `pick2_B8.txt` 전문(없는 것은 없다고 적는다), `run_*.txt`의 오류 수
- `drivers.txt`(모델 이름, SHA256, 경로)와 저장소에 복사한 모델(`W028_files/models/SHA256SUMS`)
- 학습 중 GPU 메모리(`sac_curve_*.txt`의 `gpu_mb` 최댓값)
