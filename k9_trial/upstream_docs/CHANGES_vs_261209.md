# 12/9 묶음(`teammate_pkg_261209.tar.gz`)과 달라진 점

범위는 12/9와 같다: **K9가 나오기까지의 K 방식**(기반 학생 → 레이스라인 교사 → DAgger → 한계 조합별 잔차 SAC → 판정 → 계약 → 실차 8/4/7).

## 고친 오류
- **K9 실차 랩**: "15.12–15.72 (… 무접촉)"은 틀렸다. 맞는 값은 **완주 12랩 15.41–15.71 s, 중앙값 15.51 s**이고, 랩 13–14에서 사용자가 놓은 장애물에 닿았다. `README_K_method.md` 7절 표를 고쳤다. 근거 `refs/k9_real_1208/k9_847_laps.csv`.

## 추가
- `AGENT_README.md`(K9 레시피 10단계 + 단계별 "결선에서는"), `PROMPTS.md`(12/2–12/8 프롬프트와 지시서 구조).
- `refs/qsections/` — 예선 지도 공식 8구간 정의.
- `tacar_scans/` — 조교차 LiDAR bag 10개 + 검증 README(12/9의 `extras/opp_scan/`을 대신함, 잘못 잰 1개 제외).
- `refs/lidar_pitch/` — 가감속 때 LiDAR가 바닥을 보는 현상(12/8 실차, 부분 확인).
- `models/` — K9 TS, 계약, 교사 파라미터, 재현에 쓰는 파일 위치.

## 뺀 것
- 12/9 결선 루프(F) 자료: `PROMPT_final.md`, `BRIEF_F_final.md`, `files/.local/hj/261209/F/`, `hj_fdF.py`, `hj_gateF.py`, 조교차 모양 기준 2대 시험 결과(`tacar/base_jobs.json`, `progress.log`), README의 결선 방식 표(5.2절)와 F 관련 줄.
- K12 SAC 체크포인트(27 MB), `deploy_1208K`의 실차에서 안 달린 TS 7개, `MANIFEST.md`(→ `MANIFEST.sha256`).
- 남아 있던 만든 PC의 절대 경로(다른 갈래 env.sh, 결과 jsonl, 로그).

## 그대로 둔 것
- `files/`의 스크립트·지도·지시서·결과 README(94c·96c 갈래 파일 포함 — K 스크립트가 import하므로 두었다. 이 묶음의 레시피는 아니다).
- `PROMPT_qual_K.md`, `README_K_method.md` 12절의 12/9 스모크 테스트 기록(12/10 묶음에서는 다시 돌리지 않았다).
