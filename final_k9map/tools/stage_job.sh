#!/usr/bin/env bash
# 작업 하나의 실행 폴더를 만든다. 학습·시뮬레이션은 하지 않는다.
#
#   bash final_k9map/tools/stage_job.sh JOB_ID COMMIT ARCHIVE [RUNS_ROOT]
#
#   JOB_ID     W001 같은 작업 ID. 같은 폴더가 있으면 거부한다(재사용·덮어쓰기 금지).
#   COMMIT     지시서에 적힌 이 브랜치의 커밋. git archive로 풀어 읽기 전용 src/로 고정한다.
#   ARCHIVE    k9_knowhow_pkg_261210.tar.gz. 커밋 안의 SHA256과 다르면 거부한다.
#   RUNS_ROOT  기본 $HOME/projects/final_k9map_runs
#
# 결과: RUNS_ROOT/JOB_ID/{src,pkg,out,logs,job_manifest.json}
#   pkg/k9_knowhow_pkg  원본 패키지를 새로 푼 사본(MANIFEST 1,910개 검사 통과).
#   src/final_k9map/overlay/files/ 가 있으면 pkg/k9_knowhow_pkg/files/ 에 새 파일로만 더한다.
#   원본 패키지 파일과 경로가 겹치면 중단한다.
set -euo pipefail
JOB=${1:?JOB_ID}; COMMIT=${2:?COMMIT}; ARCHIVE=${3:?ARCHIVE}
RUNS=${4:-$HOME/projects/final_k9map_runs}
[[ $JOB =~ ^W[0-9]{3}[A-Za-z0-9_-]*$ ]] || { echo '[STOP] JOB_ID는 W001 같은 형식이어야 한다' >&2; exit 2; }
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(git -C "$HERE" rev-parse --show-toplevel)
FULL=$(git -C "$REPO" rev-parse --verify --quiet "$COMMIT^{commit}") || { echo "[STOP] 이 저장소에 없는 커밋: $COMMIT" >&2; exit 2; }
EXPECT=$(git -C "$REPO" show "$FULL:final_k9map/transfer/k9_knowhow_pkg_261210.tar.gz.sha256" | awk 'NR==1{print $1}')
GOT=$(sha256sum -- "$ARCHIVE" | awk '{print $1}')
[[ -n $EXPECT && $GOT == "$EXPECT" ]] || { echo "[STOP] 패키지 SHA256 불일치: $GOT (기대 $EXPECT)" >&2; exit 3; }
DEST=$RUNS/$JOB
[[ ! -e $DEST ]] || { echo "[STOP] 이미 있는 실행 폴더: $DEST (재사용 금지, 새 JOB_ID 사용)" >&2; exit 4; }
mkdir -p "$DEST/src" "$DEST/pkg" "$DEST/out" "$DEST/logs"
# 중간 실패 시 폴더를 지우지 않고 표시만 남긴다. 재시도는 새 JOB_ID로 한다.
trap 'echo "staging failed at line $LINENO" > "$DEST/STAGING_FAILED"' ERR
git -C "$REPO" archive "$FULL" | tar -x -C "$DEST/src"
tar --no-same-owner -xzf "$ARCHIVE" -C "$DEST/pkg"
(cd "$DEST/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256) || { echo 'manifest check failed' > "$DEST/STAGING_FAILED"; echo '[STOP] 패키지 MANIFEST 검사 실패' >&2; exit 5; }
python3 - "$DEST" "$FULL" "$GOT" "$JOB" <<'PY'
import datetime, hashlib, json, platform, shutil, socket, sys
from pathlib import Path
dest, commit, archive_sha, job = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
target_root = dest / 'pkg/k9_knowhow_pkg/files'
overlay = dest / 'src/final_k9map/overlay/files'
added = []
if overlay.is_dir():
    items = sorted(p for p in overlay.rglob('*') if not p.is_dir())
    links = [str(p) for p in items if p.is_symlink()]
    if links:
        sys.exit('[STOP] overlay에 링크가 있다: %s' % links[:5])
    clash = [str(p.relative_to(overlay)) for p in items if (target_root / p.relative_to(overlay)).exists()]
    if clash:
        sys.exit('[STOP] overlay가 원본 패키지 파일과 겹친다: %s' % clash[:5])
    for p in items:
        t = target_root / p.relative_to(overlay)
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, t)
        added.append(dict(path=str(t.relative_to(dest / 'pkg')), sha256=hashlib.sha256(t.read_bytes()).hexdigest()))
kst = datetime.timezone(datetime.timedelta(hours=9))
info = dict(job=job, commit=commit, package_archive_sha256=archive_sha, package_manifest_checked=True,
            overlay_added=added, host=socket.gethostname(), kernel=platform.release(),
            created_kst=datetime.datetime.now(kst).isoformat(timespec='seconds'), src_readonly=True,
            note='staging only; no training or simulation was run by this script')
(dest / 'job_manifest.json').write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(dict(job=job, commit=commit[:12], overlay_added=len(added), dest=str(dest)), ensure_ascii=False))
PY
chmod -R a-w "$DEST/src"
trap - ERR
echo "[OK] $DEST 준비 완료. 실행은 지시서 명령대로, src/는 수정하지 않는다."
