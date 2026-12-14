"""Standard-library-only builder/verifier for the lab asset transfer.

No simulator imports, neural inference, training, ROS or motor commands.
Code is delivered by Git; this archive contains only pinned supporting assets.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
FILENAME = 'final_training_assets_20261214.tar.gz'
EXPECTED = ROOT/'lab_assets_expected.json'
MANIFEST = 'final_training/lab_assets_installed.json'
SCHEMA = 1
ALLOWED = ('final_training/upstream/', 'final_training/recovery_work/maps/')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(2**20), b''):
            h.update(b)
    return h.hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode()


def selected_assets():
    entries = {}
    upstream = ROOT/'upstream'
    for path in sorted(upstream.rglob('*')):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(upstream)
        if any(p in ('__pycache__', '.git', '.venv', 'node_modules') for p in rel.parts):
            continue
        include = path.suffix in ('.py', '.yaml', '.yml')
        include |= path.name in ('LICENSE', 'README.md', 'pyproject.toml', 'requirements.txt')
        if rel.parts[:4] == ('src', 'f1tenth', 'installation', 'maps'):
            include = len(rel.parts) > 4 and rel.parts[4] == 'Qualifying_20261201' and path.suffix in ('.png', '.pgm', '.csv', '.yaml', '.json')
        elif rel.parts[:4] == ('src', 'f1tenth', 'installation', 'f1tenth_gym'):
            include |= path.suffix in ('.json', '.png', '.ttf')
        if include:
            entries[path.relative_to(PROJECT).as_posix()] = path
    maps = ROOT/'recovery_work/maps'
    hashes = json.loads((maps/'ASSET_HASHES.json').read_text())
    for name, expected in hashes.items():
        if digest(maps/name) != expected:
            raise RuntimeError('Frozen map asset changed: '+name)
    for path in sorted(maps.rglob('*')):
        if path.is_file() and path.suffix in ('.png', '.yaml', '.csv', '.json'):
            entries[path.relative_to(PROJECT).as_posix()] = path
    return entries


def safe_name(name):
    p = PurePosixPath(name)
    return (not p.is_absolute() and '..' not in p.parts and '\\' not in name and p.as_posix() == name
            and (name == MANIFEST or any(name.startswith(prefix) for prefix in ALLOWED)))


def build(entries, output):
    if not entries or not all(safe_name(n) and n != MANIFEST for n in entries):
        raise ValueError('Unexpected asset path')
    output = Path(output)
    if output.exists():
        raise FileExistsError('Transfer archive already exists; do not silently replace it')
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = dict(schema=SCHEMA, archive=output.name,
        files={name: dict(sha256=digest(p), bytes=p.stat().st_size) for name, p in sorted(entries.items())},
        excludes=['historical training datasets', 'rosbags', 'venvs', 'local pilot checkpoints', 'optimizer states'],
        learning_executed_by_builder=False)
    data = encode(manifest)
    with output.open('xb') as f:
        with gzip.GzipFile(fileobj=f, filename='', mode='wb', mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode='w', format=tarfile.PAX_FORMAT) as tar:
                for name, path in sorted(entries.items()):
                    info = tarfile.TarInfo(name)
                    info.size, info.mtime, info.mode = path.stat().st_size, 0, 0o644
                    with path.open('rb') as src:
                        tar.addfile(info, src)
                info = tarfile.TarInfo(MANIFEST); info.size = len(data); info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))
    expected = dict(schema=SCHEMA, archive=output.name, sha256=digest(output), bytes=output.stat().st_size,
        asset_files=len(entries), unpacked_asset_bytes=sum(x['bytes'] for x in manifest['files'].values()),
        manifest_sha256=hashlib.sha256(data).hexdigest(),
        maps=dict(train=20, dev=5, test=5),
        scope='Supporting sources/config/qualifying reference/30 maps; no training rollouts or model checkpoints')
    return expected


def verified_manifest(archive, expected):
    archive = Path(archive)
    if expected['schema'] != SCHEMA or archive.stat().st_size != expected['bytes'] or digest(archive) != expected['sha256']:
        raise ValueError('Archive size/SHA256 does not match the Git-pinned expected asset file')
    with tarfile.open(archive, 'r:gz') as tar:
        members = tar.getmembers()
        names = [m.name for m in members]
        if len(set(names)) != len(names) or any(not m.isfile() or not safe_name(m.name) for m in members):
            raise ValueError('Unexpected/duplicate/link/path-traversal member')
        md = tar.getmember(MANIFEST)
        if md.size > 2_000_000:
            raise ValueError('Manifest unexpectedly large')
        data = tar.extractfile(md).read()
        if hashlib.sha256(data).hexdigest() != expected['manifest_sha256']:
            raise ValueError('Manifest hash mismatch')
        manifest = json.loads(data)
        if set(names) != set(manifest['files']) | {MANIFEST}:
            raise ValueError('Archive and manifest file sets differ')
        for member in members:
            if member.name == MANIFEST:
                continue
            info = manifest['files'][member.name]
            if member.size != info['bytes']:
                raise ValueError('Asset size mismatch: '+member.name)
            h = hashlib.sha256()
            with tar.extractfile(member) as src:
                for chunk in iter(lambda: src.read(2**20), b''):
                    h.update(chunk)
            if h.hexdigest() != info['sha256']:
                raise ValueError('Asset hash mismatch: '+member.name)
    return manifest


def install(archive, project, expected):
    manifest = verified_manifest(archive, expected)
    project = Path(project).resolve()
    # Validate all destinations before writing; different existing files are never overwritten.
    with tarfile.open(archive, 'r:gz') as tar:
        members = tar.getmembers()
        for member in members:
            path = project/member.name
            resolved = path.resolve()
            if project not in resolved.parents:
                raise ValueError('Destination escapes project: '+member.name)
            if path.exists():
                want = expected['manifest_sha256'] if member.name == MANIFEST else manifest['files'][member.name]['sha256']
                if not path.is_file() or digest(path) != want:
                    raise FileExistsError('Different destination exists: '+str(path))
        for member in members:
            path = project/member.name
            if path.exists():
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_name(path.name+'.lab-import.tmp')
            with tar.extractfile(member) as src, temp.open('xb') as dest:
                for chunk in iter(lambda: src.read(2**20), b''):
                    dest.write(chunk)
            os.replace(str(temp), str(path))
    return dict(installed_files=len(manifest['files']), archive_sha256=expected['sha256'])


def check_installation(project, expected):
    project = Path(project)
    path = project/MANIFEST
    if not path.exists() or digest(path) != expected['manifest_sha256']:
        raise ValueError('Pinned assets have not been imported; run lab.sh import-assets first')
    manifest = json.loads(path.read_text())
    bad = [name for name, meta in manifest['files'].items()
           if not (project/name).is_file() or digest(project/name) != meta['sha256']]
    if bad:
        raise ValueError('Missing/changed assets: '+', '.join(bad[:5]))
    return dict(verified_files=len(manifest['files']), archive_sha256=expected['sha256'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['pack', 'verify', 'install', 'check'])
    p.add_argument('--archive', type=Path, default=ROOT/'lab_transfer'/FILENAME)
    a = p.parse_args()
    if a.action == 'pack':
        expected = build(selected_assets(), a.archive)
        EXPECTED.write_bytes(encode(expected))
        a.archive.with_suffix(a.archive.suffix+'.sha256').write_text(expected['sha256']+'  '+a.archive.name+'\n')
        result = expected
    else:
        expected = json.loads(EXPECTED.read_text())
        if a.action == 'install':
            from recovery.location import require_lab
            require_lab()
            result = install(a.archive, PROJECT, expected)
        elif a.action == 'check':
            result = check_installation(PROJECT, expected)
        else:
            result = dict(verified_files=len(verified_manifest(a.archive, expected)['files']), **expected)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
