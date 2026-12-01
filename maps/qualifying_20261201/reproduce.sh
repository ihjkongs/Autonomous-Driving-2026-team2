#!/usr/bin/env bash
# Tested with Python3.8 and requirements-mapping.txt. Override F1_MAPPING_PYTHON
# for another environment. Requires git, gcc and Python development headers.
set -euo pipefail
mapping_output_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mapping_repo_dir="$(cd -- "$mapping_output_dir/../.." && pwd)"
export F1_MAPPING_OUTPUT="${F1_MAPPING_OUTPUT:-$mapping_output_dir}"
export F1_MAPPING_WORKDIR="${F1_MAPPING_WORKDIR:-$mapping_repo_dir/../qualifying_mapping_model5_leftassist_20261201_214851_analysis}"
export F1_MAPPING_BAG="${F1_MAPPING_BAG:-$mapping_repo_dir/../qualifying_mapping_model5_leftassist_20261201_214851}"
export F1_BREEZYSLAM_PYTHON="${F1_BREEZYSLAM_PYTHON:-$F1_MAPPING_WORKDIR/BreezySLAM/python}"
mapping_python="${F1_MAPPING_PYTHON:-/home/jiwon/venv/torch210/bin/python}"
mkdir -p "$F1_MAPPING_WORKDIR"
if [[ ! -f "$F1_BREEZYSLAM_PYTHON/setup.py" ]]; then
  git clone https://github.com/simondlevy/BreezySLAM.git "${F1_BREEZYSLAM_PYTHON%/python}"
  git -C "${F1_BREEZYSLAM_PYTHON%/python}" checkout --detach 1170285cd42a88300eddd275fc3df36e642e3a2e
fi
if [[ "$(git -C "${F1_BREEZYSLAM_PYTHON%/python}" rev-parse HEAD)" != '1170285cd42a88300eddd275fc3df36e642e3a2e' ]]; then
  echo 'BreezySLAM revision differs from the recorded build.' >&2
  exit 1
fi
(cd "$F1_BREEZYSLAM_PYTHON" && "$mapping_python" setup.py build_ext --inplace)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$mapping_python" "$mapping_output_dir/scripts/extract.py"
"$mapping_python" "$mapping_output_dir/scripts/pose_graph.py"
"$mapping_python" "$mapping_output_dir/scripts/render_map.py"
"$mapping_python" "$mapping_output_dir/scripts/export_map.py"
