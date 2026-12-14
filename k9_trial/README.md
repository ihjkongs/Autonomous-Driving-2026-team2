# K9 예선 실차 재현 — 2026-12-13

**대회 당일 간단 실행은 [RACE_DAY.md](RACE_DAY.md)를 사용한다.** `bash k9_trial/race.sh start`로 주행만 준비하고, 다른 SSH 창의 `bash k9_trial/race.sh key`에서 L/S를 누른다. 시험 녹화는 별도 창의 `bash k9_trial/race.sh record`를 선택해서 실행한다. 대회에서는 녹화를 생략한다. 기준 K9 CPU·8/4/7·3350 설정이며 기존 개별 시험 명령은 아래에 보존한다.

속도·가감속 직접 지정 예: `bash k9_trial/race.sh start --speed 8 --accel 3 --decel 8`. 생략한 항목은 기본8/4/7이며 녹화명·실제 설정 확인도 요청값에 맞춘다.

오늘 시험 대상은 **K9 A7 39분 체크포인트**다. v10b와 별개이며 모델26의 이름 변경도 아니다. 팀원이 12/8 예선 코스에서 사용한 **TorchScript 파일 그대로** 배포한다. 기존 main/v10b 폴더에는 덮어쓰지 않는다.

| 구분 | 값 |
|---|---|
| Git 브랜치 | `trial/k9-20261213` |
| 노트북·Jetson 시험 폴더 | `~/projects/Autonomous-Driving-k9-trial` / `~/Autonomous-Driving-k9-trial` |
| 모델 | `k9_trial/models/driving_policy_99d_K9_A7_0039m_off.ts` |
| SHA256 | `37fd9e5e820cc35ea534fd0c2b0f8a7aea14a62210f78b2fd6624d1c7872398b` |
| 입력 / 출력 | 1080점 × 과거4프레임, 총4320거리값 / 조향rad·목표속도m/s |
| 학습 조건 | 속도상한8 / 명령가속4 / 명령감속4 |
| **팀원 실차 기록 재현 조건** | **상한8 / 명령가속4 / 명령감속7, 제한기 on** |
| 보정 | 외부 응답보정 off, 좌회전 assist off, 모델26 직선/출구 보정 미사용 |
| 차량 보정값 | ERPM gain3350.0, offset0.0, servo gain1.0, offset0.512 |
| VESC ROS 명령 범위 | ±30000 ERPM 유지. 상한8명령은26800ERPM. 펌웨어 내부 설정은 이 묶음으로 확인·변경하지 않음 |
| 센서 | `/scan`, 1081개 실측 빔을1080점으로 보간, yaw offset0, 기존 센서 YAML 사본 |
| 시작·정지 | 별도 SSH 키보드 `l` / `s`, heartbeat0.5초·scan timeout0.2초 유지 |

**K9는 기존 예선 코스에 특화됐다.** 학습 때 지도·위치를 아는 교사를 이용했지만, 실차 실행에는 지도 위치 추정기를 붙이지 않는다. v10b의 위치 점프와 같은 실행 구조가 아니다. 다른 맵에서의 일반 주행 성능은 확보되지 않았다.

## 1. 무엇을 확인했나

압축파일을 별도 `~/projects/k9_received_20261213/`에 풀고, knowhow 패키지 manifest **1910개 모두 일치**, clean bag2개 SHA256 일치를 확인했다. `AGENT_README`, 프롬프트·방법10단계, 모델 계약·SAC설정·판정표, 배포 명령서, 12/8 전체 요약·랩CSV·공식8구간·LiDAR pitch분석·조교차 scan README를 검토했다. 전체 학습 코드는 받은 패키지에 보존했으며 오늘은 재학습하지 않는다. 조교차 scan은 상대차 시뮬용이며 K9 주행 입력에 섞지 않는다.

Claude 공유 페이지2개는 자동 접근에서 본문을 읽지 못했다. 링크를 다 읽었다고 간주하지 않고, 함께 제공된 로컬 문서·CSV·코드·원본bag을 근거로 준비했다. 웹 링크와 원본 압축 SHA는 `reports/source_review.json`에 있다.

현재 프로젝트의 입력 변환·실행기로 **팀원bag을 같은 입력으로 재실행**했다:

| 기록 | 예측 메시지 | 입력 이력이 복원돼 비교한 수 | 조향 최대 차이 | 속도 최대 차이 |
|---|---:|---:|---:|---:|
| 19:39 bag | 6563 | 6554 | 0.00000091rad | 0.0000055m/s |
| 19:43 clean bag | 1229 | 1150 | 0.00000046rad | 0.0000031m/s |

나머지는 녹화 누락/시작 시점 때문에4프레임 이력을 확실히 복원할 수 없어 제외했다. 이는 **모델·전처리의 출력 재현**을 확인한 것이며, 오늘 실차의 궤적·접촉·속도까지 같다는 뜻은 아니다. Jetson의 실제 계산시간과 ROS 실행은 아래 현장 명령으로 확인한다. 노트북에서 ROS가 없어 현장 빌드는 실행하지 못했다.

팀원 랩 표에도 주의할 점이 있다. clean 파일로 온전히 측정 가능한 무접촉 완주 랩은 **1–10,12의11개**, **15.411–15.623초·중앙15.502초**다. 11랩은10.7초 녹화 공백을 포함하고, 13랩15.710초에는 일부러 둔 장애물 접촉이 있어clean bag에서 제외됐다. 문서의 ‘12랩15.41–15.71초’를 오늘의 무접촉 기준으로 그대로 사용하지 않는다. 원본CSV는 그대로 두고 clean subset을 별도로 만들었다.

## 2. SSH에서 받기·빌드 — 터미널1

기존 주행 launch·bag·키보드는 각 창에서 종료한 뒤 시작한다. 이미 있는 main/v10b 체크아웃의 브랜치를 바꾸지 않는다. 아래 worktree 생성은 처음 한 번만 실행한다. 기존 Git 객체를 공유하므로 저장소 전체를 다시 내려받지 않는다.

```bash
cd ~/Autonomous-Driving-2026-team2
git fetch origin trial/k9-20261213
git worktree add --track -b trial/k9-20261213 \
  ~/Autonomous-Driving-k9-trial origin/trial/k9-20261213
cd ~/Autonomous-Driving-k9-trial
git branch --show-current
bash k9_trial/run.sh build
bash k9_trial/run.sh check 3
```

이미 시험 폴더를 받았다면:

```bash
cd ~/Autonomous-Driving-k9-trial
git pull --ff-only origin trial/k9-20261213
bash k9_trial/run.sh build
bash k9_trial/run.sh check 3
```

`check`는 팀원 실제 입력256개와 출력 일치, 현재 호스트의40Hz paced 계산시간(p95≤25ms), 파일·빌드 경로·차량 보정값·장치 경로를 확인한다. CPU 출력 허용차는 양쪽0.0001, GPU는 기종별 연산 차이를 고려해 조향0.0005rad·속도0.002m/s이며 실제 차이를 보고서에 남긴다. 노트북 RTX3050은 기본TF32연산에서 최대0.000169rad·0.000622m/s 차이가 있었고, FP32로 진단했을 때는0.000001m/s 미만이었다. 배포 모델이나 실제 노드의 연산 설정은 바꾸지 않았다.

모터 명령은 보내지 않는다. 보고서의 `passed:true`와 장치 검사 완료를 확인한다. 검사 실패 시 출력을 보내면 원인을 확인한다. 기준을 지워서 통과시키지 않는다.

전원모드, CPU/GPU클록, VESC펌웨어 설정은 스크립트가 바꾸지 않는다. `torch210`환경은 기존 `~/venv/torch210/bin/python`을 그대로 사용하며 새 venv/pip 설치가 필요 없다. 각 명령은 main/v10b의 `PYTHONPATH`와 ROS overlay를 제거한 별도 셸에서 실행한다.

장치 확인이 필요하면:

```bash
ls -l /dev/sensors/vesc /dev/ttyACM*
ping -c 3 -W 1 192.168.0.10
```

## 3. 첫 확인 주행 — 상한3, 가속4·감속7 고정

오늘의 목적은 **최종8/4/7 기록 재현**이다. 처음에는 같은 모델의 상한만3으로 짧게 확인하고, 동작과 조향이 맞으면 상한을 올린다. 가속4·감속7은 모델26의3·6과 다르다. 상한을 낮췄다고 학습 조건까지 바뀌는 것은 아니다.

**터미널1 — launch**

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/run.sh drive 3
```

`Policy ready` 및 `speed_limit=3.00 ... acceleration=4.00, deceleration=7.00 ... enable_speed_limiter=True`를 확인한다. 아직 출발하지 않는다.

**터미널2 — 먼저 녹화**

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/run.sh record 3
```

실행 중인 노드의 실제 설정·모델 경로·publisher수·보정값이 맞을 때만 녹화를 시작한다. bag이 열렸다는 메시지를 확인한다.

**터미널3 — 키보드**

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/run.sh keyboard
```

영문 소문자 **`l` 출발 / `s` 정지**. 키보드 창을 유지한다. 정지 후 녹화 창 `Ctrl+C`, launch 창 `Ctrl+C` 순으로 마친다. 차를 들거나 옮겼다면 시간과 사실을 메모한다.

모터를 구동하지 않고 먼저 예측만 보려면 launch를 `bash k9_trial/run.sh dry-run 3`으로 실행할 수 있다. dry-run은 `/drive` publisher를 만들지 않는다.

## 4. 팀원 기록 재현 — 상한8, 가속4·감속7

앞 launch와 녹화를 종료하고, **터미널1**:

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/run.sh check 8
bash k9_trial/run.sh drive 8
```

**터미널2**:

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/run.sh record 8
```

**터미널3**은 기존 키보드 창에서 `l`. 종료할 때 `s`. 비교를 위해 같은 방향·예선 코스에서 **연속10랩**을 기록하고 접촉 여부를 별도로 알려준다. 중간에S/L을 했다면 연속10랩으로 합산하지 않는다. 8은 명령 상한이며 실차가 항상8m/s로 달린다는 뜻은 아니다. 팀원clean bag의 ERPM/3350 최고 관측치는 약7.06m/s였다.

중간 상한6을 확인하려면 위 세 명령의8을 모두6으로 바꾼다. 다른 보정·ERPM게인·가감속 값을 동시에 바꾸지 않아야 비교할 수 있다.

## 5. 주행 후 가져오기 — 분석은 노트북에서

**Jetson**:

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/run.sh list
```

bag 이름은 예를 들어 `drive_k9_limit8_a4_d7_auto_20261213_190000`, 설정은 그 옆의 `_settings`다. **실제 출력된 이름으로** 아래 두 경로를 바꾼다.

**노트북 일반 터미널**:

```bash
scp -r \
  team2@10.106.0.206:/home/team2/drive_k9_limit8_a4_d7_auto_실제시각 \
  team2@10.106.0.206:/home/team2/drive_k9_limit8_a4_d7_auto_실제시각_settings \
  /home/jiwon/projects/
```

SSH 터미널에서 실행하면 목적지가Jetson이 된다. 위 전송 명령은 노트북에서 실행한다. rawbag은 Git에 올리지 않는다.

## 6. ‘팀원과 일치’의 판정

| 단계 | 검사 | 오늘 판단할 수 있는 범위 |
|---|---|---|
| 1 파일·조건 | SHA, 8/4/7, limiter on,3350/0/1/.512, 보정off | 같은 모델·노드 조건인지 |
| 2 같은입력 출력 | 오늘bag의실제scan4개 → K9 → 기록prediction | 모델/전처리/실행 재현 여부 |
| 3 차량 응답 | prediction→drive→ERPM, 조향, 지연·scan주기·VESCfault | 명령 변환·차량 응답이 비슷한지 |
| 4 실차 성능 | 같은랩선·공식8구간, 연속10랩, 접촉·속도·벽 간격 | 팀원 수준의 주행을 재현했는지 |

노트북에서1차 비교:

```bash
cd /home/jiwon/projects/Autonomous-Driving-k9-trial
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/jiwon/venv/torch210/bin/python k9_trial/tools/compare.py \
  --bag /home/jiwon/projects/drive_k9_limit8_a4_d7_auto_실제시각 \
  --output /home/jiwon/projects/k9_comparison_실제시각
```

`comparison.md/json`에 설정·출력 재현·속도·전류·지연 대조가 나온다. **경로가 완전히 같다고 자동 합격시키지 않는다.** 위치·구간은 같은8구간 게이트와 랩선으로 후속 분석하며, 휠 속도 적분이나 bag전체길이로 랩을 지어내지 않는다. ERPM/3350은보정된휠속도추정치로, 미끄러짐을 포함하며 독립된지상속도실측은아니다. 회전 보정은 아직 별도 실측하지 않았으므로, 같은 코드라도 오늘 벽 배치·차량 상태에 따라 달라질 수 있다.

## 7. 구조·학습 방법과 보존 범위

```mermaid
flowchart LR
  A[실차 LaserScan1081점] --> B[기존 전처리1080점·4프레임]
  B --> C[K9 TS: 10m clamp·CNN기반학생 + SAC잔차]
  C --> D[원출력 prediction]
  D --> E[상한3/6/8 + 명령가감속4/7]
  E --> F[drive → mux → ERPM3350·servo0.512]
```

학습은 실차bag기반응답모델PF → 최소시간레이스라인과지도교사 → DAgger학생 → 학생고정+SAC잔차(RLPD시연혼합) → K3에서이어학습한K9 → TS병합 순서다. 실차에서는학생+잔차가한TS안에있으며 별도지도/상대차감지기는없다.4프레임시간차와공간avgpool4는서로다르다(원입력4×1080,내부공간4개평균→270점).

`src/f1tenth_ros/...` 기존 코드·기본YAML은 바꾸지 않았다. `k9_trial/configs/`는 별도 사본이며 VESC·sensor·mux는기준커밋과동일하다. 새프로필agent.yaml과도구만추가했다. `runtime_base.json`이원래코드해시를고정하고 `release.json`이K9배포파일을검사한다. torchscript모델은재내보내기·추론최적화·학습·보정을하지않았다.

K9의12.20초는팀원시뮬판정값,15.51초는실차기록의중앙값이다. 시뮬차량조건8종24/24통과와모든실환경강건성은다르다. 선택된K9의교란G3는미실행으로표시되어있고처음보는지도성공률도낮다. 오늘은같은예선코스재현만검증한다.

문제가생기면이폴더의실행만종료하고기존 `~/Autonomous-Driving-2026-team2`로돌아가면된다. 기존폴더의branch전환·reset·설정복원명령은필요없다.
