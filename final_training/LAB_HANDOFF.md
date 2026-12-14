# 연구실 WSL 이전 및 실행 안내 — 2026-12-14

코드는 GitHub의 `research/final-recovery-lab-20261214` 브랜치로 전달한다.
지도·지원 소스는 `final_training_assets_20261214.tar.gz` 한 파일로 전달한다.
학습과 주행 시뮬레이션은 **연구실 WSL `DESKTOP-G6LDQDH`**에서만 실행한다.
노트북에서는 자료 포장·코드 수정·파일 검증만 수행한다.

## 현재 준비 상태

- 연구실: i5-10400 / RAM64GB / RTX2070 8GB / Windows11Pro / Ubuntu26.04 WSL2.
- `~/venv/final`: Python3.10, PyTorch2.1.0+cu118, CUDA=True를 사용자 출력으로 확인했다.
- VS Code Remote Tunnels의 `team2-lab-wsl` 연결은 완료했다.
- **코드·자료 전송 후 연구실 소프트웨어 검사는 아직 실행 전**이다.
- 새 지도는 같은 캔버스의 30개이며 train20/dev5/test5로 분리했다. 각 지도에 막다른 분기2~5개가 있다.
  지도들은 현재 한 가지 안쪽 헤어핀 구조 계열의 기하 변형이다. 완전히 다른 모든 본선 형태를
  포괄하는 분포라고 주장하지 않는다. 학습 전에 갤러리를 보고 의도한 난도를 확인한다.
- 현재 제공하는 새 학습기는 **후진 복구를 포함하는 BC 초기 실험**이다.
  DAgger·상대차 추월까지 통합된 최종 본선 학습 파이프라인으로 표시하지 않는다.
  추후 앞차·추월 학습 요구는 유지하되 이 단계의 완료와 구분한다.

## 전달 파일

압축 파일은 다음 상대 경로만 포함한다.

```text
final_training/upstream/                    필요한 원본 Python/설정/라이선스/예선 지도
final_training/recovery_work/maps/          새 지도30개, 경로와 분기정보, 갤러리, 고정 해시
final_training/lab_assets_installed.json    개별 파일 크기·해시 목록
```

과거37GiB 학습 데이터, rosbag, Python 가상환경, 과거 .pt/.ts 모델, 노트북 시범 학습의
데이터·체크포인트는 이 압축 파일에 포함하지 않는다. 상대차의 실측 외형은 `hj_tacar.py`에
들어 있는 가시 외형 모델로 전달하며, 원래 측정 rosbag10개를 재전송하지 않는다.
현재 복구 BC는 초기 신경망부터 새로 학습한다. 보존된 원본 K9는 저장소의 별도 기준 모델이다.

압축 파일의 SHA256과 크기는 Git에 포함한 `lab_assets_expected.json`으로 고정한다.
가져오기는 전체 해시와891개 파일의 해시를 검증하고, 경로 이탈·링크·중복 멤버를 거부한다.
연구실에 서로 다른 파일이 이미 있으면 덮어쓰지 않고 중단한다. 동일 자료의 재실행은 허용한다.

## 1. 연구실 원격 터미널에서 코드 받기

**로컬 노트북에서 연구실에 연결한 VS Code 창 → 터미널 → 새 터미널**을 사용한다.
프롬프트가 `jiwonmoon@DESKTOP-G6LDQDH`인지 확인한다.

```bash
mkdir -p ~/projects
cd ~/projects
git clone --depth 1 --single-branch \
  --branch research/final-recovery-lab-20261214 \
  https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git \
  Autonomous-Driving-final-training
cd ~/projects/Autonomous-Driving-final-training
git branch --show-current
```

같은 이름의 폴더가 이미 있으면 clone을 반복하거나 삭제하지 말고 그 상태를 먼저 확인한다.
GitHub 로그인 요청이 있으면 본인 계정으로 인증한다. 터널 로그인과 Git 명령 인증은 별개일 수 있다.

## 2. 압축 파일을 연구실로 전송

연구실에 연결된 VS Code 창에서 **파일 → 폴더 열기**로
`/home/jiwonmoon/projects/Autonomous-Driving-final-training`을 연다.
노트북 파일 관리자에서 압축 파일을 이 원격 창 **왼쪽 탐색기의 열린 폴더**로 끌어 넣는다.
편집 영역이 아니라 탐색기에 놓는다. 연구실 프로젝트 최상위에 압축 파일이 생기면 된다.
이름과 확장자를 바꾸지 않는다. 원격 연결만으로 파일이 자동 복사되는 것은 아니다.

노트북에 있는 원본 압축 파일:

```text
/home/jiwon/projects/Autonomous-Driving-final-training/final_training/lab_transfer/final_training_assets_20261214.tar.gz
```

원격 탐색기 복사가 불가능한 환경에서는 승인된 USB를 통해 같은 파일을 복사해도 내용은 동일하다.
어느 방법이든 최종 파일은 연구실 프로젝트 최상위에 둔다.

## 3. 연구실에서 검증 후 압축 풀기

```bash
cd ~/projects/Autonomous-Driving-final-training
bash final_training/lab.sh import-assets "$PWD/final_training_assets_20261214.tar.gz"
```

성공 시 `installed_files:891`과 archive SHA256이 출력된다.
일반 `tar` 대신 이 명령을 사용해야 해시·파일 충돌 검사를 함께 수행한다.

## 4. 연구실 가상환경의 추가 의존성 설치

```bash
bash final_training/lab.sh setup
bash final_training/lab.sh check
```

기존 `~/venv/final`을 사용하므로 활성화 여부와 관계없이 같은 Python을 선택한다.
가상환경에 pip가 없으면 해당 환경의 `ensurepip`로 먼저 준비한다.
PyTorch와 GPU 드라이버를 다시 설치하지 않는다. 나머지 패키지는 버전을 고정하고,
설치 다운로드 캐시를 남기지 않는다. 설정 완료 후에도 기존 torch2.1.0+cu118인지 재검사한다.

`check`는 자료 해시, 모듈 로딩, CUDA tensor 계산, 저장공간을 확인한다.
**환경 검사 통과는 주행 성공 판정이 아니다.** 이 명령은 학습이나 차량 궤적을 생성하지 않는다.
`software_data_gpu_ready:true` 결과를 확인한 후 다음 단계로 진행한다.
연구실 전용 hostname/WSL 조건을 다른 컴퓨터인 것처럼 우회하지 않는다.

## 5. 맵 확인과 짧은 전문가 실행 — 연구실에서만

VS Code에서 아래 이미지를 열어 막다른 길과 정상 경로를 확인한다.

```text
final_training/recovery_work/maps/gallery_train.png
final_training/recovery_work/maps/gallery_dev.png
```

우선 지도1개, 분기2개, 정상1랩을 수행한다. 파일명은 재사용하지 않는다.

```bash
bash final_training/lab.sh collect \
  --name lab_smoke_01 --maps-per-split 1 --branches-per-map 2 \
  --include-normal --max-wall-seconds 180
```

복구2개 `recovered`, 정상 주행1개 `complete`인지 확인한다.
전문가의 성공을 신경망이 성공한 것으로 해석하지 않는다.

## 6. 전문가 데이터 생성·GPU 학습·개발 평가 — 연구실에서만

이 단계는 앞 단계 결과를 확인한 후 진행한다. 아래 명령을 설치 명령과 한 번에 연결하지 않는다.

```bash
bash final_training/lab.sh collect \
  --name lab_expert_01 --maps-per-split 20 --branches-per-map 5 \
  --include-normal --max-wall-seconds 600

bash final_training/lab.sh train \
  --name lab_expert_01 --device cuda:0 --updates 2400 \
  --max-wall-seconds 600

bash final_training/lab.sh evaluate \
  --name lab_dev_01 --split dev --maps-per-split 5 --branches-per-map 5 \
  --include-normal --seconds 90 --max-wall-seconds 600 \
  --policy "$PWD/final_training/recovery_work/lab_expert_01/candidate/policy.ts"
```

2400업데이트는 초기 후보를 만들기 위한 설정이며 완성을 보장하는 횟수가 아니다.
초기 후보의 무접촉 복귀와 정상 주행을 확인하고, 다음으로 `--laps 5 --seconds 300`을
사용해 연속5랩을 검증한다. 최종 시험5맵은 개발 결과로 후보를 선택한 후에만 평가한다.

현재 후진 검증은 후방이 비어 있는 정적 통로를 대상으로 한다. 후방의 보이지 않는 상대차까지
안전하다고 주장하지 않는다. 후진 실차 응답과 Jetson 실행, 실차 복구는 아직 미검증이다.
새 파일은 기존 실차 런치와 호환되지 않으므로 모델 파일만 교체해 출발시키지 않는다.

## 7. 공간 관리와 중지

프로젝트 전체 예산은50GB, 새 작업 중지 기준은40GB다. 저장소·가상환경·기본 Python·터널 CLI의
파일 크기를 합산한다. WSL의 가상 디스크 내부 여유와 별도로, Windows 레지스트리에서
Ubuntu-26.04 VHDX가 있는 실제 드라이브를 찾아 여유20GB 이상인지 확인한다.
논리 파일 합계는 VHDX 오버헤드까지 포함한 물리 디스크 쿼터는 아니다.
자동 삭제나 WSL 디스크 압축은 수행하지 않는다.

```bash
bash final_training/lab.sh space
bash final_training/lab.sh status
bash final_training/lab.sh stop lab_expert_01
```

학습은50업데이트마다 중지·공간을 확인하고, 저장공간 전체 점검은 최소60초 간격이다.
체크포인트는100업데이트마다 보존한다. 현재 CLI는 중간 체크포인트 자동 재개를 제공하지 않는다.
장시간 실행하려면 후속 단계에서 명시적으로 실행시간과 감시·재개 방식을 정한다.
이 명령들은 이전 노트북48시간 실험의 STOP을 해제하거나 재개하지 않는다.

연구실 Windows는 켜 두고 절전을 해제하며, 터널 실행 중인 WSL 터미널을 유지한다.
VS Code 연결 자체가 학습 프로세스의 재부팅 후 자동 복구를 제공하지는 않는다.
