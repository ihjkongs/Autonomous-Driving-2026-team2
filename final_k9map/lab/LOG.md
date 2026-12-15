# 연구실 실행 기록 (시간순)

작성: 연구실 WSL Claude(DESKTOP-G6LDQDH). 시각은 KST.

## 2026-12-15 22:40 — 시작 프롬프트 수신, 폴더 확인, clone

- 사전 확인(22:40:26): `~/projects/Autonomous-Driving-final-k9map`, `~/projects/final_k9map_runs`, `~/projects/final_k9map_inputs`는 모두 없었다.
- clone: `cd ~/projects && git clone --single-branch --branch research/final-k9map-20261215 https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git Autonomous-Driving-final-k9map`
  - HEAD는 `d83aaba431a22174bfd334e4639aa9e55dfc13e7`이다.
- 기존 `~/projects/Autonomous-Driving-final-training`에는 pull·fetch·checkout을 하지 않았다.

## 2026-12-15 22:40–22:42 — W000 연구실 상태 확인(읽기 전용)

- 기록: `~/projects/final_k9map_lab_records/W000_20261215_2242.md`(sha256 `fb24096b5fe6aec4ae0acd8b5aab5143d92edd6a5769ebc67ceb83acb45dfdef`). 같은 내용을 `lab/reports/W000.md`에 복사했다.
- 결론:
  - 실행 중인 작업은 없다.
  - GPU compute 프로세스는 0개다.
  - C: 여유 공간은 119.1GB다.
  - K 패키지 tar와 핵심 파일 5종의 SHA256이 일치한다.
  - 새 작업을 시작할 수 있다.

## 2026-12-15 22:43 — K 패키지를 입력 폴더로 복사

- 명령: `mkdir -p ~/projects/final_k9map_inputs && cp --preserve=timestamps /mnt/c/Users/JiwonMoon/Downloads/k9_knowhow_pkg_261210.tar.gz ~/projects/final_k9map_inputs/`
  - 원본은 그대로 두었다. 이동이나 이름 변경을 하지 않았다.
- 검증: `sha256sum -c final_k9map/transfer/k9_knowhow_pkg_261210.tar.gz.sha256`의 결과는 `OK`다.
  - SHA256: `a5d2c093053a79d13b6f6edf36c7fb9902283c2c66b51aa402cd8f423c5716c5`
  - 크기: 200,016,044 B
