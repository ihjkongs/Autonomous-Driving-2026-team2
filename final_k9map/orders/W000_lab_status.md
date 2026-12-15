# W000 — 연구실 현재 상태 확인 (읽기 전용)

| 항목 | 값 |
|---|---|
| 작업 ID | W000 |
| 상태 | 승인 대기(사용자가 연구실 Claude에 붙여 넣으면 실행) |
| 작성 | 노트북 Claude, 2026-12-15 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 본선 지도 K 방식 작업 전에 연구실의 실제 상태를 확인한다. 노트북은 연구실 상태를 추정하지 않는다 |
| 코드 버전 | 해당 없음(아무것도 실행·변경하지 않음) |
| 시간 상한 | 20분 |
| 결과 | 채팅 답변 + `~/projects/final_k9map_lab_records/W000_<YYYYmmdd_HHMM>.md` 1개 |

## 연구실 Claude에게 붙여 넣을 프롬프트

```text
[W000 · 연구실 현재 상태 확인 · 읽기 전용]

노트북 Claude가 본선 지도 하나에 K9 학습 절차를 적용하는 새 작업(브랜치 research/final-k9map-20261215)을 준비하고 있다.
학습·주행 시뮬레이션은 이 연구실 WSL만 담당한다. 그 전에 이 컴퓨터의 실제 현재 상태를 확인해 보고해줘.

규칙
- 읽기만 한다. pull/merge/checkout/reset/clean, 패키지 설치, 파일 수정·삭제, 학습·시뮬레이션 시작, 프로세스 종료·일시정지를 하지 않는다.
- 예외: 결과 기록 파일 1개를 새 폴더 ~/projects/final_k9map_lab_records/ 에 만든다.
- git fetch도 하지 않는다. 원격은 git ls-remote로만 본다.
- 명령이 부작용을 가질 수 있으면(예: 상태 파일을 쓰는 스크립트) 실행하지 말고 코드를 읽어 판단한다.
- 기존 연구의 AGENTS.md와 STOP 파일을 존중한다. 실행 중인 작업을 발견하면 건드리지 말고 그대로 보고한다.
- 파일·로그로 확인한 사실과 추정을 구분해 적는다.

확인 항목
1. 호스트: hostname, uname -r, whoami, date(KST), uptime, nproc, free -h, 가능하면 CPU 온도.
2. GPU: nvidia-smi 요약(메모리 사용, 실행 중 프로세스).
   ~/venv/final/bin/python으로 torch 버전, torch.cuda.is_available(), 장치 이름.
   numpy, scipy, numba, gymnasium, shapely, yaml, ruamel.yaml, easydict, cv2, PIL, matplotlib 버전(import 실패 포함).
3. 실행 중 작업: ps -eo pid,ppid,etimes,stat,pcpu,pmem,cmd 중 python/torch/lab.sh/train/evaluate/collect/sim 관련 줄.
   tmux·screen 세션, nohup 로그, Ctrl+Z로 멈춘(T 상태) 프로세스.
   다른 Claude/Codex 세션이 같은 저장소에서 작업 중인지.
4. 연구 저장소 ~/projects/Autonomous-Driving-final-training:
   git status --short --branch, git log -8 --format='%h %ci %s', 추적 변경 파일 목록, 미추적 파일 개수.
   git ls-remote --heads origin 결과 중 research/final-recovery-lab-20261214와 research/final-k9map-20261215.
   로컬 HEAD와 원격의 관계.
5. 연구 상태 문서: final_training/CURRENT_STATE.md 전체 요약, EXPERIMENT_LOG.md 마지막 2개 절의 제목·시각·결론.
   12/14 15:47 무렵 요청된 "최대 6시간 자동 연구 작업"이 실제로 실행됐는지, 언제 끝났는지, 결과와 남은 STOP 파일.
6. 저장공간: df -h / /mnt/c(및 VHDX가 있는 실제 드라이브),
   du -sh ~/projects/* ~/venv/final(오래 걸리면 상위 폴더만).
   기존 lab.sh space가 읽기 전용인지 코드를 보고 판단해 가능하면 그 결과도 보고한다.
7. K 패키지 자료 존재 여부(노트북 해시와 대조):
   - 아래 파일이 이 컴퓨터 어딘가에 있으면 경로와 sha256sum을 적는다
     (먼저 ~/projects/Autonomous-Driving-final-training/final_training/upstream, ~/projects, ~/Downloads, /mnt/c/Users/*/Downloads에서 찾는다).
     k9_knowhow_pkg_261210.tar.gz              a5d2c093053a79d13b6f6edf36c7fb9902283c2c66b51aa402cd8f423c5716c5
     ck_0039m.pt (99d/sac/A7)                  bff2a8406bcb20c23ca0f4f468037d60e2d9db4dc765c240880b8d6c15bcc321
     X9.pt (95a/students)                      3d9135e21a95e040ef6c1983b29c601c6ece33f248850d09ebd7bc2bd1069a1f
     dK3B_S_r6.ts (99d/base)                   e831bea3dcb98381e3d62fc629c0350b6bde49947a3d7df36beebf721946c834
     T_K9da.json (99d/teach)                   ba5e1aac19079297e9e4ed82cf4ea407b73cb5d9b36fe5bc46b094fa34ce3142
     driving_policy_99d_K9_A7_0039m_off.ts     37fd9e5e820cc35ea534fd0c2b0f8a7aea14a62210f78b2fd6624d1c7872398b
   - final_training/upstream/src/f1tenth/hj_*.py 개수, hj_sac99da.py·hj_dev99da.py·hj_bound97b.py 존재 여부.
8. 새 작업 폴더 충돌: ~/projects/Autonomous-Driving-final-k9map, ~/projects/final_k9map_runs,
   ~/projects/final_k9map_inputs가 이미 있는지(있으면 내용 목록만).
9. GitHub 인증: git ls-remote가 성공했는지(인증 정보 자체는 출력하지 않는다).
10. 지금 새 작업에 쓸 수 있는 여유: 사용 가능한 CPU 워커 수, GPU 메모리, 실행 중 작업이 끝나는 예상 시각(근거 포함).

출력 형식
- 맨 위 5줄 요약: 실행 중 작업 유무 / GPU·CUDA 상태 / 저장공간 여유 / K 패키지 자료 유무 / 새 작업을 지금 시작해도 되는지에 대한 판단과 이유.
- 이어서 1~10 항목별 결과. 실제 실행한 명령을 그대로 함께 적는다.
- 같은 내용을 ~/projects/final_k9map_lab_records/W000_<YYYYmmdd_HHMM>.md로 저장하고 경로와 sha256을 마지막 줄에 적는다.
- 확인하지 못한 항목과 이유를 따로 적는다.
```

## 노트북이 이 결과로 판단할 것

- K 패키지 원본(묶음 A)을 보내야 하는지.
- W001 시작 시각과 워커 수. 연구 작업과 CPU·GPU 경합이 있는지.
- 연구 브랜치 원격 HEAD `fbeecde`(2026-12-15 노트북 `git ls-remote` 조회)의 내용이 연구실 상태와 일치하는지. 노트북은 이 커밋 내용을 연구실 현재 상태로 간주하지 않는다.
