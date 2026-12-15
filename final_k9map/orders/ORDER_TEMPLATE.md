# Wnnn — <짧은 제목>

| 항목 | 값 |
|---|---|
| 작업 ID | Wnnn (재시도는 Wnnnb …) |
| 상태 | 초안 / 승인(사용자, 시각 KST) / 취소 |
| 작성 | 노트북 Claude, 시각 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 한두 문장 |
| 코드 버전 | 브랜치 `research/final-k9map-20261215` 커밋 `<40자 SHA>` (stage_job에 그대로 넣음) |
| 입력 자료·해시 | 상대 경로 + SHA256 (전송 묶음 이름 포함) |
| 학습 조합 / 노드 값 | 예: 학습 8/4/4 · 노드 미정 |
| 시드 | dev 3011xx–3019xx / 판정 3099xx 중 이 작업이 쓰는 범위 |
| 시간 상한 | 벽시계 분. 넘으면 최신 체크포인트를 보존하고 멈춘 뒤 보고 |
| 자원 상한 | 워커 ≤ 4, 학습 1개, GPU ≤ 2.5GB, 새 폴더 합계 ≤ 15GB, Windows 여유 ≥ 20GB |
| 결과 경로 | `~/projects/final_k9map_runs/Wnnn/out/`, 보고 `final_k9map/lab/reports/Wnnn.md` |

## 실행 명령

```bash
# 복사 가능한 명령만. 프롬프트·출력 섞지 않음.
```

## 통과 기준

## 중단 기준

## 보고에 반드시 포함

AGENTS.md 8절 + 이 작업 고유 항목.

## 하지 않는 것

- 자원 확인에 명령줄 전체를 출력하지 않는다. `ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8`처럼 `comm`만 쓴다(`cmd`·`args`·`/proc/*/cmdline`·환경변수 금지). 토큰이 보고서에 섞인다.
