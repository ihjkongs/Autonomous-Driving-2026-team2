"""Lab-only environment/storage checks. Checking does not generate trajectories."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import time

from lab_assets import ROOT, PROJECT, EXPECTED, check_installation
from recovery.location import require_lab

SOFT_LIMIT_BYTES = 40_000_000_000
PROJECT_BUDGET_BYTES = 50_000_000_000
MIN_WINDOWS_FREE_BYTES = 20_000_000_000
_last_storage_check = 0.


def directory_bytes(paths):
    """Count allocated project files once; do not follow directory symlinks."""
    seen = set()
    total = 0
    for root in paths:
        root = Path(root)
        if not root.exists():
            continue
        for parent, dirs, files in os.walk(str(root), followlinks=False):
            dirs[:] = [d for d in dirs if not (Path(parent)/d).is_symlink()]
            for name in files:
                path = Path(parent)/name
                if path.is_symlink():
                    continue
                st = path.stat()
                key = (st.st_dev, st.st_ino)
                if key not in seen:
                    seen.add(key); total += st.st_size
    return total


def windows_storage():
    """Query the Windows volume actually holding this WSL distribution's VHDX."""
    exe = shutil.which('powershell.exe')
    if exe is None:
        matches = list(Path('/mnt').glob('*/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'))
        exe = str(matches[0]) if matches else None
    if exe is None:
        raise RuntimeError('Cannot query actual Windows free space: powershell.exe unavailable in WSL')
    script = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new()
$d=Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' |
 ForEach-Object { Get-ItemProperty $_.PSPath } |
 Where-Object { $_.DistributionName -eq 'Ubuntu-26.04' } | Select-Object -First 1
if (!$d) { throw 'Ubuntu-26.04 distribution storage not found' }
$p=$d.BasePath
if ($p.StartsWith('\\?\')) { $p=$p.Substring(4) }
$drive=[System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($p))
[pscustomobject]@{distro=$d.DistributionName;volume=$drive.Name;free_bytes=$drive.AvailableFreeSpace} |
 ConvertTo-Json -Compress
"""
    result = subprocess.run([exe, '-NoProfile', '-NonInteractive', '-Command', script],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    if result.returncode:
        raise RuntimeError('Windows storage query failed: '+result.stderr.decode('utf-8', errors='replace')[:600])
    value = json.loads(result.stdout.decode('utf-8-sig').strip())
    if not isinstance(value.get('free_bytes'), (float, int)):
        raise RuntimeError('Invalid Windows free-space response')
    return value


def storage_snapshot():
    require_lab()
    paths = [PROJECT, Path(sys.prefix), Path(sys.base_prefix), Path.home()/'vscode-cli']
    used = directory_bytes(paths)
    windows = windows_storage()
    result = dict(project_budget_bytes=PROJECT_BUDGET_BYTES, stop_new_work_at_bytes=SOFT_LIMIT_BYTES,
        counted_bytes=used, counted_paths=sorted({str(p) for p in paths}),
        count_scope='Logical files: checkout, venv, base Python, tunnel CLI; inode duplicates skipped',
        windows=windows, minimum_windows_free_bytes=MIN_WINDOWS_FREE_BYTES,
        filesystem_virtual_free_bytes=shutil.disk_usage(PROJECT).free,
        physical_vhdx_overhead_included=False)
    if used >= SOFT_LIMIT_BYTES:
        raise RuntimeError('Project/environment storage reached40GB; preserve10GB within the50GB budget')
    if windows['free_bytes'] < MIN_WINDOWS_FREE_BYTES:
        raise RuntimeError('Actual Windows volume has less than20GB free; no new work started')
    return result


def guard_storage():
    global _last_storage_check
    if time.monotonic()-_last_storage_check >= 60.:
        result = storage_snapshot()
        (ROOT/'lab_storage.json').write_text(json.dumps(result, indent=2)+'\n')
        _last_storage_check = time.monotonic()


def check_torch():
    require_lab()
    import torch
    if sys.prefix == sys.base_prefix:
        raise RuntimeError('Use the prepared virtual environment at ~/venv/final')
    if sys.version_info[:2] != (3, 10):
        raise RuntimeError('Use the prepared Python3.10 venv at ~/venv/final')
    if torch.__version__ != '2.1.0+cu118' or not torch.cuda.is_available():
        raise RuntimeError('Expected existing torch2.1.0+cu118 and CUDA=True; do not silently replace it')
    name = torch.cuda.get_device_name(0)
    if '2070' not in name:
        raise RuntimeError('Expected lab RTX2070; detected '+name)
    value = float((torch.ones(1, device='cuda:0')+1).item())
    if value != 2.:
        raise RuntimeError('CUDA tensor check failed')
    return dict(python=sys.version.split()[0], torch=torch.__version__, gpu=name, device='cuda:0')


def preflight():
    require_lab()
    storage = storage_snapshot()
    assets = check_installation(PROJECT, json.loads(EXPECTED.read_text()))
    gpu = check_torch()
    import importlib
    for name in ('numpy', 'scipy', 'numba', 'gymnasium', 'cv2', 'matplotlib', 'pygame',
                 'shapely', 'yaml', 'ruamel.yaml', 'easydict', 'pandas', 'requests'):
        importlib.import_module(name)
    # Import definitions only; no environment construction, reset, step or training.
    import simulation
    from recovery.maps import freeze_assets
    from recovery.policy import RecoveryNetwork
    if Path(simulation.__file__).resolve() != ROOT/'simulation.py':
        raise RuntimeError('Unexpected simulator module')
    maps_digest = freeze_assets(ROOT/'recovery_work/maps')
    result = dict(software_data_gpu_ready=True, host=socket.gethostname(), kernel=platform.release(),
        assets=assets, storage=storage, gpu=gpu, map_assets_sha256=maps_digest,
        training_started=False, simulation_rollout_performed=False, physical_vehicle_validated=False,
        note='Loading/data/GPU checks only; no trajectory or learned driving validation')
    (ROOT/'lab_preflight.json').write_text(json.dumps(result, indent=2)+'\n')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['torch', 'space', 'check']); a = p.parse_args()
    require_lab()
    result = check_torch() if a.action == 'torch' else storage_snapshot() if a.action == 'space' else preflight()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
