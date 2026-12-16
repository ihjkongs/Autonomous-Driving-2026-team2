# 실차 속도 상한 8 해제 안 (적용하지 않음, 사용자 승인 대기)

작성: 노트북 Claude, 2026-12-17 04:2x KST. 사용자 04:1x "푸는거까지 다 봐야지"에 따라 준비만 했다. **배포 코드는 바꾸지 않았다.**

## 무엇을 바꾸는가

- 시작 명령의 `--speed`가 받는 범위를 1.1–8에서 **1.1–8.9**로 넓힌다.
- 바뀌는 곳: `deploy/tools/final_profile.py`의 `checked_cap` 두 줄, `deploy/tools/race_final.py`의 도움말 한 줄. 패치 파일은 `review/cap_unlock/cap89.patch`다.
- 두 파일 모두 해시 등록된 배포 코드다. 적용하면 `freeze_final.py --refresh`와 사전 검사를 다시 해야 한다.

## 왜 8.9인가

- VESC 드라이버 설정 `k9_trial/configs/vesc.yaml`의 `speed_max: 30000`(ERPM)이 게인 3350에서 명령 8.955m/s다. 그 위의 명령은 드라이버가 자른다.
- 이 설정 파일은 예선 원본이라 고치지 않는다. 그래서 8.9가 코드 한 곳만 고쳐서 갈 수 있는 끝이다.
- 지면 속도는 명령의 약 0.96배다. 상한 8은 약 7.67m/s, 상한 8.9는 약 8.54m/s다.

## 어떤 모델에 해당하는가

- R21·R19s 등 지금 등록된 모델은 모델 자체의 최대 속도가 8이고 등록 상한(`cap_max`)도 8이다. 이 패치를 넣어도 달라지지 않는다.
- W024 계열 모델(최대 속도 10: `K0019m`, DAgger 학생 `S`·`A`·`B`, W026·W028 결과)만 8을 넘는 명령을 낸다. 그런 모델을 `--cap-max 이름=8.9`로 등록했을 때만 8을 넘겨 달릴 수 있다.

## 확인한 것(노트북, 주행 없음)

- 패치가 지금 파일에 그대로 들어간다(`git apply --check` 통과).
- 패치한 사본에서 8, 8.5, 8.9는 받고 8.91, 9, 10, 1.0은 거부한다.
- 속도 범위를 검사하는 곳은 `checked_cap` 하나뿐이다(`race_final.py`, `preflight_final.py`가 모두 이 함수를 쓴다). 노드(`agent_node.py`)는 양수면 받는다.

## 승인 뒤 절차

1. 노트북: `git apply final_k9map/review/cap_unlock/cap89.patch` → `python3 final_k9map/deploy/tools/freeze_final.py --refresh` → 사전 검사 → push.
2. 노트북: 달릴 모델을 `--cap-max 이름=8.9`로 등록(등록도 승인 사항).
3. Jetson: `git pull` → `bash final_k9map/deploy/final.sh check --model 이름 --speed 8.9`.
4. 실차는 상한 6 → 8 → 8.9 순서로 올린다.

## 모르는 점과 위험

- VESC 펌웨어 자체의 최대 ERPM 설정은 확인하지 못했다(VESC Tool에서만 보인다).
- 실차에서 명령 8을 넘겨 달려 본 적이 없다. 8m/s 위에서 시뮬이 실차와 맞는지 자료가 없다.
- 계획 계산으로는 지금 모터(30A)에서 상한을 풀어 얻는 것이 한 바퀴 0.1초쯤이다. 시뮬로 잰 값은 W026 결과에서 나온다.
- 긴 직선 끝의 첫 굽이에 더 빠르게 도착한다. 그 굽이는 상한 8에서도 이미 닿았다(R21 8번 중 5번).
