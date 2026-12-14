# 막다른 길 오진입 후 후진 복구 실험

기존 전진 전용 실험과 별도로, **감속·정지 → 저속 후진 → 재정지 → 열린 정상 경로로
재진입**하는 데이터를 학습한다. 예선 원본 K9를 교체하는 모델이 아니다.

**실행 위치: 연구실 WSL `DESKTOP-G6LDQDH` 전용.** 사용자는 연구실 PC에서 학습하도록
지정했지만, 초기 준비 과정에서 노트북 CPU로 시범 학습·평가를 실행한 실수가 있었다.
2026-12-14 사용자 지적 직후 로컬 작업을 중지했다. 결과는 진단 기록으로만 보존한다.
현재 코드는 컴퓨터 이름과 WSL 커널을 확인해 다른 컴퓨터의 학습·시뮬레이션을 거부한다.
학습은 `cuda:0` 등 연구실 GPU만 허용하며 CPU로 자동 대체하지 않는다.

## 구현 범위

- 원래 퀄리파잉 지도와 같은 캔버스에 진입 가능한 막다른 분기 2~5개가 있는 지도 30개:
  학습 20 / 개발 5 / 최종 시험 5. 반전만으로 다른 지도를 만들지 않는다.
- 지도·정상 루프·분기 메타데이터·분할의 해시를 `ASSET_HASHES.json`으로 고정한다.
  기존 `final_training/maps/`, `runs/` 및 원본 전달 자료는 수정하지 않는다.
- 전문가는 지도와 실제 시뮬 자세를 사용해 분기점 전까지 후진한 후 정상 루프로 복귀한다.
  잘못 진입했더라도 아직 정상 코너를 돌 수 있는 얕은 상태에 무조건 후진 라벨을 주지 않는다.
  현재 복구 시작점은 분기 끝벽 근처이며, 좁은 곳에서 임의 자세로 충돌한 뒤 탈출하는 과제와는 다르다.
- 학생은 **현재 1080개 라이다 거리 + 직전에 실제 선택된 조향·부호 있는 속도 명령 + GRU 기억**을
  입력으로 쓴다. 지도·전역 위치·분기 번호·전문가의 단계는 입력하지 않는다.
- 네트워크가 전진/정지/후진 모드, 조향과 속도를 학습한다. BC는 연속된 에피소드를
  80프레임씩 이어서 학습하고, 에피소드가 끝날 때만 기억을 초기화한다.
  좌우 반전도 한 에피소드 내내 같은 방향을 유지한다. 마지막 청크의 패딩에는 손실을 주지 않는다.
- 출력은 조향 ±0.48rad, 목표속도 **-0.55~8m/s**다. 정지는 별도 모드이며 음수 전류와 후진을 혼동하지 않는다.
- 전진 명령 가속 4, 후진 명령 가속 0.6, 명령 감속 7m/s². 전후진 전환은 실제 시뮬 속도가
  거의 0인 상태에서 0.25초 대기한 뒤 허용한다. 전진 가속 제한을 후진에도 그대로 쓰지 않는다.
- 종방향 응답은 PF 계열의 지연·시정수·가감속 파라미터를 활용한 새 signed 응답이다.
  기존 전진 전용 코드와 수치적으로 동일한 시뮬레이터라고 주장하지 않는다.
- 전체 차체 0.57×0.29m의 끝점과 중간 자세에서 충돌을 검사한다. 후진 거리는 랩 진행도에 더하지 않는다.

## 아직 충족하지 않은 조건

**후진 응답은 실차에서 측정하지 않았다.** 라이다 후방 약 90도 사각지대 때문에,
기억이 있다고 해서 현재 후방에 상대차가 없다고 보장할 수 없다.
현재 복구 시험은 **후방이 비어 있는 정적 통로**에서만 수행한다.
현재처럼 막다른 길 내부에서 기억 없이 출발하는 시험은 관측에 없는 후방 장애물의 존재까지
판단하는 능력을 검증하지 못한다. 후방에 차가 있는데도 안전하게 후진한다고 해석하면 안 된다.

실차용 후진 어댑터, 후방 통행 상황과 관측 이력을 포함한 복구, 상대차 추종·추월 통합,
전체 개발 맵의 무접촉 5랩 및 최종 시험 맵 평가는 별도 작업이다.
기존 `agent_node`는 이 모델과 호환되지 않는다. 기존 런치의 모델 파일만 바꿔 실차에서 실행하지 않는다.

## 실행 방법

먼저 프로젝트 코드와 `final_training/upstream/` 필수 자료가 연구실 WSL로 이전돼 있어야 한다.
아래는 **저장소 최상위**에서 실행한다. 연구실의 `~/venv/final`에 시뮬레이터 의존성도 설치해야 한다.
학습·시뮬레이션 실행은 연구실 WSL로 제한한다. 노트북에서 실행하지 않는다.
이전 순서와 환경 설치는 [연구실 이전 안내](../LAB_HANDOFF.md)를 따른다.

```bash
export PYTHONPATH="$PWD/final_training"
~/venv/final/bin/python -m recovery.experiment maps
```

정상 주행과 잘못 진입한 상태의 전문가 데이터를 함께 수집한다.
이 CLI의 개별 작업은 최대 30분으로 제한되며, 기존 중지된 48시간 작업을 재개하지 않는다.

```bash
~/venv/final/bin/python -m recovery.experiment collect \
  --name lab_expert_01 --maps-per-split 20 --branches-per-map 5 \
  --include-normal --max-wall-seconds 600

~/venv/final/bin/python -m recovery.experiment train \
  --name lab_expert_01 --device cuda:0 --updates 2400 \
  --max-wall-seconds 600

~/venv/final/bin/python -m recovery.experiment evaluate \
  --name lab_dev_01 --split dev --maps-per-split 5 --branches-per-map 5 \
  --include-normal --seconds 90 --max-wall-seconds 600 \
  --policy "$PWD/final_training/recovery_work/lab_expert_01/candidate/policy.ts"
```

`collect`에서 실패한 순수 전문가 기록은 BC의 정답 시연으로 쓰지 않는다.
개발·최종 시험 시연을 학습에 사용하면 오류를 낸다. 개발 결과로 모델을 선택한 후에만
`--split test` 평가를 별도 수행한다. 최종 시험 결과를 다시 학습·선택에 사용하지 않는다.

`--laps 0`인 학생 복구 검사는 실제 후진 거리 0.4m 초과, 정상 루프 재진입, 이후 정상 방향으로 추가 3m 진행까지다.
재진입은 분기 입구에서 정상 루프를 따라 1.5m 넘게 진행한 위치에서 전진 중이고,
차량 중심이 경로의 0.20m 이내이며 차량 방향이 경로 방향의 45도 이내일 때 기록한다.
학생의 복귀 판정은 궤적으로 계산한다. 전문가 단계와 명령은 궤적 진단에 남긴다.
정상 주행 검사는 이 옵션에서도 최소 1랩을 요구한다. **복구 검사 통과를 5랩 완주로 표시하지 않는다.**
후속 `--laps 5 --seconds 300` 검사는 복귀 이후부터 정상 루프 5랩을 요구한다.
학생 평가 중 전문가 개입은 없다. 위 기본 학습 절차는 전문가 시연을 사용한 BC다.

## 실패 재현과 보강 학습

`diagnose`는 dev 학생 평가에서 실패한 행의 지도, 분기, 시드, 속도상한과 시작 옵션을 그대로 사용한다.
전문가가 조작하고 학생과 같은 기하 기준으로 복귀를 판정한다. 진단은 궤적과 점수만 저장한다.
과거 결과에 시뮬레이션 시간 제한이 없으면 `--seconds`에 원래 평가 값을 지정한다.

```bash
bash final_training/lab.sh diagnose --name lab_dev_01_expert_replay --split dev --seconds 90 \
  --reference final_training/recovery_work/lab_dev_01_rescore/evaluation_dev/summary.json
```

`collect --augmented`는 train에서만 자세와 속도를 바꾼 복구와 코너 출발을 수집한다.
`--policy`를 함께 지정하면 학생의 실제 방문 상태에 전문가 라벨을 붙이는 DAgger 수집을 수행한다.
조향·속도 오차 또는 복구 모드 불일치가 기준을 넘는 스텝에서 전문가 명령을 사용한다.
학생이 선택한 스텝과 전문가 개입 스텝을 각각 기록하며, 성공한 연속 궤적만 학습에 사용한다.
선택된 직전 명령은 개입 여부와 관계없이 실제 명령을 저장한다. dev와 test에서 데이터셋을 생성할 수 없다.

```bash
bash final_training/lab.sh collect --name lab_train_aug_02 --split train --augmented \
  --maps-per-split 20 --branches-per-map 5 --include-normal --max-wall-seconds 480
bash final_training/lab.sh collect --name lab_train_guided_02 --split train --augmented \
  --maps-per-split 20 --branches-per-map 5 --include-normal --max-wall-seconds 480 \
  --policy "$PWD/final_training/recovery_work/lab_expert_01/candidate/policy.ts"
bash final_training/lab.sh train --name lab_fit_guided_02 --device cuda:0 --updates 4800 \
  --collection lab_expert_01 --collection lab_train_aug_02 --collection lab_train_guided_02 \
  --focus-transitions --initialization "$PWD/final_training/recovery_work/lab_expert_01/candidate/checkpoint.pt"
```

`--collection`을 반복해 같은 train 분할의 여러 수집을 합칠 수 있다. `--focus-transitions`는
직전 선택이 후진이었던 정지 프레임의 모드 손실과 큰 정상 전진 조향의 손실을 강조한다.
증강 수집에서도 학생 모델 입력과 평가에서의 속도·가감속 조건은 기존 규약을 따른다.

`--stabilize-feedback`는 출발 프레임에도 손실을 주고, 직전 조향 입력에 작은 잡음을 추가해
학생의 선택 명령이 전문가와 달라지는 상황을 보강한다. `pace`는 전진 목표에만 지정한 비율을
곱하는 새 정책을 내보낸다. `train --fit-reverse-steering --policy`는 train 집합에서 양쪽 벽이
보이는 후진 라벨로 조향 회귀를 학습하고, 해당 관측 조건에서만 기존 정책의 후진 조향을 보정한다.

출력은 `recovery_work/<실험명>/`에 저장한다. 같은 수집·평가 폴더나 완성된 후보를 덮어쓰지 않는다.
해당 실험 폴더에 `STOP` 파일을 만들면 다음 시뮬 단계/학습 검사 때 중단한다.
이전 48시간 실험의 STOP과는 별개다. 학습 체크포인트는 100업데이트마다 보관하며,
현재 CLI는 중간 체크포인트에서 자동 재개하는 기능을 아직 제공하지 않는다.

## 용량과 결과 확인

장시간 연구는 `recovery.supervise`가 개별 `lab.sh` 실행을 순서대로 관리한다. 연구실에서 이미 실행 중인 학습이나 평가가 없는지 확인한 뒤, 새 이름을 지정해 분리된 세션에서 시작한다.

```bash
name=lab_research_new
out="$PWD/final_training/recovery_work/$name"
mkdir -- "$out" && nohup setsid env PYTHONPATH="$PWD/final_training" \
  "$HOME/venv/final/bin/python" -m recovery.supervise "$name" --hours 6 \
  > "$out/supervisor.log" 2>&1 < /dev/null &
cat "final_training/recovery_work/$name/STATUS.md"
bash final_training/lab.sh stop "$name"
```

위 `stop`은 중지할 때만 실행한다. 작업 시작 시각의 절대 종료 선에서 30분을 빼고 시뮬레이션과 학습을 중지하며, 보고와 Git 푸시에 예약한다. 실행기는 유일한 세션 락을 잡고 GPU 학습을 하나씩 실행한다. 단계마다 새 출력 경로, `lab.sh` 사전 검사, 소프트웨어 공간 한도, 내부 중지 파일과 벽시계 제한을 사용한다. 학습이 멈추면 주기적으로 쓴 체크포인트를 보존한다. 새 학습은 기록된 가중치 초기화부터 진행한다.

`STATUS.json`, `STATUS.md`, `supervisor.log`, `stages.jsonl`, `REPORT.md`는 실험 폴더 안에 기록한다. 연구 종료 시 추적 문서만 연구 브랜치로 푸시한다. test는 전체 고정 dev 및 지정한 강건성 검사를 모두 통과한 후보가 있을 때, 선택 내역을 `SELECTION.json`에 고정한 뒤 한 번만 실행한다. 별도 구조 및 상대차 평가는 기본 고정 dev 조건을 통과한 경우에 진행한다.

새 후보는 기준 정책의 정상 조향을 사용한다. `steering`은 측벽 추정이 불확실한 후진 프레임에만 train 자료의 보조 GRU 조향을 적용한다. `clearance`는 보이는 측벽과 차체의 추정 여유로 후진 목표를 낮추며 크롤링 하한 0의 후보도 포함한다. `transition`은 보조 GRU의 정지·전진 판단을 결합하되 방향 전환은 시뮬레이터의 기존 제한기가 제어한다. 모델과 보정은 현재 LiDAR, 직전 선택 명령과 내부 상태를 사용한다. 지도·자세·미래 궤적은 추론 입력에 넣지 않는다.

독립 강건성 평가는 시작 위치·방향·속도와 추가 LiDAR 잡음, PF 지연·응답 변화, 또는 별도 경로에 저장된 5–10cm 벽 이동을 각각 사용한다. 변동의 시드, 실제 초기 자세, PF 설정 및 지도 해시는 결과에 남는다. 상대차 탐지용 LiDAR 외형은 전체 충돌 차체와 별도로 적용된다.

거리값은 float16, 시연은 압축 NPZ로 저장하며 전체 회차의 비압축 복제 캐시는 만들지 않는다.
기본 출력 예산은 5GB이고, `--budget-gb`로 변경해도 최대 40GB까지만 허용한다.
한도 접근 시 자동으로 자료를 지우지 않고 작업을 중단한다. 이 한도는 새 실험 출력에 대한 것이며,
환경·도구·다른 폴더·Windows WSL 가상 디스크를 포함한 프로젝트 50GB 전체 강제 할당은 아니다.
연구실에서 실제 Windows 여유 공간과 환경 크기를 함께 관리해야 한다.

지도 모음은 `recovery_work/maps/gallery_train.png`, `gallery_dev.png`, `gallery_test.png`다.
실제 실행 결과는 각 `collection/summary.json`, `evaluation_dev/summary.json`에 남는다.
`candidate/result.json`의 학습 손실만으로 주행 성공을 판단하지 않는다.

개별 시나리오의 후진 경로와 실제 시뮬 속도는 다음처럼 그림으로 확인한다.

```bash
~/venv/final/bin/python -m recovery.plot \
  final_training/recovery_work/lab_expert_01/collection/recovery_train_01_D1_recovery.json \
  --maps final_training/recovery_work/maps --output /tmp/recovery_example.png
```

신경망 아티팩트는 매 에피소드 또는 수동 위치 이동 후 `reset()`을 호출해야 한다.
각 추론 전에 `observe_command()`로 직전 **선택된** 명령을 전달한다.
선택 전 신경망 출력을 피드백하거나, 기억을 임의로 유지·초기화하면 학습 조건과 달라진다.
