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

## 2026-12-15 22:44 — W000 커밋, push 실패

- 로컬 커밋: `d16abbf`(W000 기록, STATE, LOG)
- `git pull --rebase`는 성공했다.
- `git push`는 실패했다: `fatal: could not read Username for 'https://github.com': No such device or address`. 이 셸에는 HTTPS push 인증이 없다.

## 2026-12-15 22:44–22:56 — W001 실행(커밋 `f56687e`, 실행 폴더 `~/projects/final_k9map_runs/W001`)

- **0단계(22:44:08):** `COMMIT_OK`, `[OK] 연구실 WSL`, load 0.22. clone은 이미 했으므로 건너뛰었다.
- **1단계:**
  - 패키지 `sha256sum -c`의 결과는 `OK`다.
  - `stage_job.sh W001 f56687ed9ef8caa3b7ba5c6dc129c0a1a5dd172a <inputs>/k9_knowhow_pkg_261210.tar.gz`의 결과는 `[OK]`, overlay 14다.
- **2단계:**
  - import 성공. `redirect.txt`는 기대 출력과 diff 결과가 같다.
- **3단계:**
  - K9 재내보내기의 max_abs_diff는 0.0이다.
  - 재내보낸 파일의 SHA256은 `6bf4e201…`로 기준과 다르다. 메타데이터 경로 차이로 추정한다.
- **4단계(22:45:04–22:53:05):**
  - Q 하한 원본·mzK: 8/3/4 B1 12.59초
  - 외곽 하한: 8/4/4 8.89, 8/3/4 9.095, 6/2/3 10.181초
- **5단계(22:53:13–22:54:45):**
  - Q D1 원본: 3/3, 12.18초, 5.79cm
  - 지름길 하한: 3조합 모두 ERROR(`best is None`, 통로 최소 0.09m)
- **6단계(22:54:51–22:56:09):**
  - Q D1 mzK: 원본과 같다.
  - K9를 새 지도에 그대로 넣으면 외곽 0/3(23.9초), 지름길 0/3(4.9초)이다.
- **7단계:**
  - `same_qbound` IDENTICAL, `same_q_d1` IDENTICAL, `MANIFEST_OK`
  - 실행 폴더는 521MB다.
  - 사본 복사에서 `bound_sc/path_*.npz`는 없어서 복사하지 못했다.
- **판정:** 지름길 랩 하한을 뺀 모든 통과 기준을 충족했다. 중단 기준에는 해당하지 않았다.
- 보고: `reports/W001.md`
