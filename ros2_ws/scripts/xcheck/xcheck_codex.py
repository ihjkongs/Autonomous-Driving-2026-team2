#!/usr/bin/env python
"""Codex(ChatGPT 계정 로그인)로 Claude의 답을 교차검증하는 래퍼.

Claude Code가 /xcheck 프로토콜(.claude/commands/xcheck.md)에서 Bash로 호출한다.
- `codex exec`를 읽기 전용 샌드박스(-s read-only)로 실행한다. Codex는 저장소를 읽고
  스크립트를 돌려 숫자를 다시 잴 수는 있지만 파일을 고치지는 못한다.
- 단계별 검증 기준(rubrics/*.md)을 프롬프트 앞에 붙인다.
- 판정은 JSON 스키마(verdict_schema.json)로 받아 docs/xcheck/<run>/ 에 남긴다.

사용 예 (ros2_ws 루트에서):
  python scripts/xcheck/xcheck_codex.py \
      --stage design --run 2026-12-09_example-design \
      --brief docs/xcheck/2026-12-09_example-design/brief_r1.md

stage:
  blind     설계 전에 Codex 독자안을 받는다 (Claude 안은 보여주지 않는다). 출력: blind.md
  design    설계 검증.        출력: verdict_r<N>.json
  impl      구현 검증.        출력: verdict_r<N>.json
  analysis  결과 분석 검증.   출력: verdict_r<N>.json

종료 코드: 0 성공, 2 Codex 실행 실패, 3 시간 초과, 4 입력 오류.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STAGES = ("blind", "design", "impl", "analysis")


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:
            pass


def find_codex() -> str:
    env = os.environ.get("CODEX_BIN")
    if env:
        return env
    for name in ("codex", "codex.cmd", "codex.exe"):
        path = shutil.which(name)
        if path:
            return path
    print(
        "[xcheck] codex CLI를 찾지 못했습니다.\n"
        "  npm install -g @openai/codex  →  codex login  을 먼저 실행하세요.\n"
        "  설치 위치가 PATH에 없으면 CODEX_BIN 환경변수에 전체 경로를 넣으세요.",
        file=sys.stderr,
    )
    sys.exit(2)


def resolve(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (ROOT / path)


def stage_settings(stage: str, model: str | None, effort: str | None) -> tuple[str | None, str | None]:
    """명령줄 > models.json[stage] > models.json[default] 순으로 모델·추론 강도를 정한다."""
    cfg: dict = {}
    path = HERE / "models.json"
    if path.exists():
        try:
            cfg = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"[xcheck] 경고: models.json을 읽지 못해 무시합니다 ({exc})", file=sys.stderr)
    base = cfg.get("default") or {}
    per = cfg.get(stage) or {}
    model = model or per.get("model") or base.get("model")
    effort = effort or per.get("effort") or base.get("effort")
    return model, effort


def build_prompt(stage: str, run_dir: Path, brief: str, round_no: int) -> str:
    parts = [(HERE / "rubrics" / "common.md").read_text(encoding="utf-8")]
    parts.append((HERE / "rubrics" / f"{stage}.md").read_text(encoding="utf-8"))

    rel_run = run_dir.relative_to(ROOT).as_posix()
    if stage == "design" and (run_dir / "blind.md").exists():
        parts.append(
            "## 너의 독자안\n"
            f"`{rel_run}/blind.md`는 Claude의 안을 보기 전에 네가 낸 독자안이다. "
            "먼저 그 파일을 열고, Claude 안과 갈리는 지점을 이슈 또는 independent_view에 적어라."
        )

    prev = run_dir / f"verdict_r{round_no - 1}.json"
    if round_no > 1 and prev.exists():
        parts.append(
            "## 이전 라운드\n"
            f"`{prev.relative_to(ROOT).as_posix()}`는 직전 라운드에서 네가 낸 판정이다. "
            "각 이슈가 실제로 해결됐는지 파일을 다시 열어 확인하라. "
            "Claude가 근거를 들어 반박한 이슈는 그 근거를 직접 확인한 뒤, 타당하면 철회하고 summary에 철회했다고 적어라. "
            "새로 생긴 문제가 있으면 새 id로 추가하라."
        )

    parts.append(f"## 검증 요청 (라운드 {round_no})\n\n{brief}")
    return "\n\n".join(parts) + "\n"


def main() -> int:
    _utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", required=True, choices=STAGES)
    ap.add_argument("--run", required=True, help="docs/xcheck/ 아래 폴더 이름, 예: 2026-12-09_example-design")
    ap.add_argument("--brief", required=True, help="Claude가 쓴 검증 요청서(.md) 경로")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--model", default=None, help="Codex 모델 (기본: models.json의 단계 값)")
    ap.add_argument("--effort", default=None, help="model_reasoning_effort (기본: models.json의 단계 값)")
    ap.add_argument("--timeout", type=int, default=1500, help="초 (기본 1500)")
    args = ap.parse_args()

    run_dir = ROOT / "docs" / "xcheck" / args.run
    run_dir.mkdir(parents=True, exist_ok=True)

    brief_path = resolve(args.brief)
    if not brief_path.exists():
        print(f"[xcheck] 검증 요청서가 없습니다: {brief_path}", file=sys.stderr)
        return 4
    brief = brief_path.read_text(encoding="utf-8")

    tag = "blind" if args.stage == "blind" else f"{args.stage}_r{args.round}"
    prompt = build_prompt(args.stage, run_dir, brief, args.round)
    prompt_path = run_dir / f"prompt_{tag}.md"
    prompt_path.write_text(prompt, encoding="utf-8")

    out_path = run_dir / ("blind.md" if args.stage == "blind" else f"verdict_r{args.round}.json")
    if out_path.exists():
        out_path.unlink()
    log_path = run_dir / f"codex_{tag}.log"

    model, effort = stage_settings(args.stage, args.model, args.effort)
    cmd = [
        find_codex(), "exec",
        "-s", "read-only",
        "-c", "approval_policy=never",  # exec는 비대화형: 승인 요청 없이 읽기 전용 안에서만 일한다
        "--skip-git-repo-check",
        "-o", str(out_path),
    ]
    if effort:
        cmd += ["-c", f"model_reasoning_effort={effort}"]
    if model:
        cmd += ["-m", model]
    if args.stage != "blind":
        cmd += ["--output-schema", str(HERE / "verdict_schema.json")]
    cmd.append("-")  # 프롬프트는 stdin으로 넘긴다 (Windows 인자 길이·따옴표 문제 회피)

    # PYTHONUTF8/PYTHONIOENCODING: Codex가 띄우는 Python이 UTF-8로 출력하게 한다 (Windows 기본 CP949 출력 깨짐).
    # NUMBA_DISABLE_JIT: 읽기 전용 샌드박스에서는 numba의 cache=True가 캐시를 쓸 곳이 없어 import가 실패한다.
    #   JIT를 끄면 같은 코드가 순수 Python으로 돈다 (느리지만 결과 검증에는 충분).
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", NUMBA_DISABLE_JIT="1")

    t0 = time.time()
    try:
        with open(log_path, "wb") as log:
            proc = subprocess.run(
                cmd, input=prompt.encode("utf-8"), stdout=log, stderr=subprocess.STDOUT,
                cwd=str(ROOT), timeout=args.timeout, env=env,
            )
    except subprocess.TimeoutExpired:
        print(f"[xcheck] TIMEOUT: {args.timeout}s 안에 끝나지 않았습니다. 로그: {log_path.relative_to(ROOT).as_posix()}")
        return 3
    elapsed = time.time() - t0

    if proc.returncode != 0 or not out_path.exists():
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
        print(f"[xcheck] FAILED (exit {proc.returncode}). 로그 끝부분:\n{tail}")
        return 2

    raw = out_path.read_text(encoding="utf-8", errors="replace")
    print(f"[xcheck] stage={args.stage} round={args.round} model={model or 'codex 기본값'} "
          f"effort={effort or 'codex 기본값'} elapsed={elapsed:.0f}s")
    print(f"[xcheck] saved: {out_path.relative_to(ROOT).as_posix()}")

    if args.stage == "blind":
        print(raw)
        return 0

    try:
        verdict = json.loads(raw)
    except json.JSONDecodeError:
        print("[xcheck] 경고: 판정이 JSON이 아닙니다. 원문:")
        print(raw)
        return 0
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
