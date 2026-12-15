# 전송 목록

## 1. GitHub (브랜치 `research/final-k9map-20261215`)

- `final_k9map/` 전체: 규칙, 계획, 지시서, 도구, 지도 매개변수 사본(overlay), SHA256 목록, 연구실 기록.
- 저장소 최상위 `CLAUDE.md`: 안내 한 줄. 기존 `k9_trial/`, `src/`는 기준 브랜치 `trial/k9-20261213`(7c19f23)과 같고 수정하지 않는다.
- 연구실 조정용 clone은 기존 연구 저장소와 **분리된 새 폴더**에 만든다. 기존 연구실 저장소는 `--depth 1 --single-branch` clone이므로 그 안에 새 브랜치를 섞지 않는다.

```bash
cd ~/projects
test ! -e Autonomous-Driving-final-k9map
git clone --single-branch --branch research/final-k9map-20261215 \
  https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git Autonomous-Driving-final-k9map
```

## 2. 별도 전송 (필요한 파일만, 상대 경로 + SHA256)

전송 위치는 연구실 `~/projects/final_k9map_inputs/`이다. 이름을 바꾸지 않는다. 같은 이름의 다른 파일이 이미 있으면 덮어쓰지 말고 멈춘다.

| 묶음 | 노트북 원본 | 크기 | 검증 | 시점 |
|---|---|---:|---|---|
| A. K 패키지 원본 | `/home/jiwon/Downloads/k9_knowhow_pkg_261210.tar.gz` | 200,016,044 B | `transfer/k9_knowhow_pkg_261210.tar.gz.sha256`, 풀고 나서 내부 `MANIFEST.sha256` 1,910개 | W001 전 (W000에서 연구실에 이미 있다고 확인되면 재전송 안 함) |
| B. 새 지도 원본 ZIP(선택) | `/home/jiwon/projects/exports/final_island_20261215_203419.zip` | 872,785 B | `transfer/final_island_20261215_203419.zip.sha256` | 기록 보관용. W001에는 필요 없음 |
| C. 결과 TorchScript(실차용) | 연구실 W006 등록본 | 약 3MB/개 | 연구실 보고서의 SHA256 | W006 후, 연구실 → 노트북 |

### A를 원본 그대로 보내는 이유

- 연구실에는 12/14에 `final_training_assets_20261214.tar.gz`(891개)를 보냈다. 이 묶음에는 hj 스크립트 115개와 예선 지도·중심선은 있지만 **K9 학습 출발 자료가 없다.** 빠진 것: A7 체크포인트, X9 `.pt`·`.ts`, K9 기반 학생 `dK3B_S_r6.ts`, 교사 `T_K9da.json`·`T_K3.json`, 속도 프로파일 `vprof_dK3B_r6.npz`, K9 배포 TS.
- 패키지 용량은 체크포인트·기준 모델·평가 기록에 고르게 퍼져 있다. 일부만 고르면 스크립트 import 관계와 상대 경로가 깨질 위험이 크다.
- 원본 tar 하나와 원저자가 만든 `MANIFEST.sha256`(1,910개)으로 검증하는 편이 재현성과 감사에 유리하다.
- 핵심 파일의 SHA256은 `transfer/k9_knowhow_pkg_261210.key_files.sha256`에 따로 적었다. 경로는 tar 내부 상대 경로(`k9_knowhow_pkg/...`)다.
- 노트북 해제본은 2026-12-15에 `MANIFEST.sha256` 1,910개 검사를 통과했다.

### B: 본선 지도는 Git overlay로 보낸다 (2026-12-15 22:30 KST 변경)

- 학습에 쓰는 경로별 지도는 커밋 `f56687e`의 `overlay/files/src/f1tenth/installation/maps/FinalIsland_20261215_{out,sc}/`에 있다. 크기는 합계 약 80KB다(디스크 기준).
  - 각 폴더에는 `_map.png`, `_map.yaml`, `_centerline.csv`, `_route.png`, `provenance.json`이 있다.
  - `_map.png`는 원본 ZIP 안의 `map_sim.png`와 바이트 단위로 같다(SHA256 `9bf74304…`).
- `stage_job.sh`가 실행 폴더의 패키지 사본에 새 파일로만 더한다.
- 원본 ZIP은 별도 전송이 필요 없다. 연구실에 기록으로 보관하려면 위 `.sha256`으로 확인한다.
- 원본 bag 전체는 보내지 않는다.

## 3. 보내지 않는 것

- 가상환경(`~/venv/*`), `sim_site_packages`, pip 캐시
- 인증·토큰·SSH 키, VS Code·Claude·Codex 설정
- `.git` 폴더, 기존 worktree
- 원본 rosbag 전체, 과거 학습 데이터(37GiB), 연구 브랜치 결과물
- 노트북 분석 산출물 중 지시서에 없는 것

## 4. 연구실 → 노트북

- 상태·결과 기록: GitHub의 `final_k9map/lab/`.
- 큰 산출물(체크포인트, 궤적): 연구실에 보존한다. 노트북에는 보고서에 적힌 것 중 지시서가 요청한 파일만, SHA256과 함께 가져온다.
