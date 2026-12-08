"""Resolve the opt-in J-turn trial with hashes, independent of local ROS YAML."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/'configs/model26_jturn_trial.json'
POLICY_SHA = '342562646b5ee98c646f2289fe4bc8d84882d0b90805bfcbc9a6af043b14ad54'
PARENT_SHA = '32338edbd3aed99fd8fcad27b133ad6cba30a110e94000c0d3e369fa7a99c074'


def resolve():
    manifest = json.loads(MANIFEST.read_text())
    if (manifest.get('profile') != 'model26_jturn' or not manifest.get('frozen') or
            manifest.get('policy_sha256') != POLICY_SHA or
            manifest.get('parent_policy_sha256') != PARENT_SHA):
        raise ValueError('Unexpected J-turn trial identity')
    for key in ('policy', 'agent_config', 'vehicle_config', 'preflight_fixture', 'parent_policy'):
        relative = Path(manifest[key+'_relative'])
        file = (ROOT/relative).resolve()
        if relative.is_absolute() or ROOT not in file.parents:
            raise ValueError('Artifact path escapes repository: '+key)
        if hashlib.sha256(file.read_bytes()).hexdigest() != manifest[key+'_sha256']:
            raise ValueError('Frozen J-turn trial file changed: '+key)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shell', action='store_true')
    args = parser.parse_args()
    try:
        result = resolve()
    except (OSError, KeyError, ValueError) as exc:
        raise SystemExit('J-turn trial verification failed: '+str(exc))
    if args.shell:
        for field in ('policy_relative', 'agent_config_relative'):
            print(result[field])
        print(MANIFEST.relative_to(ROOT))
        print(result['policy_sha256'])
        print(result['vehicle_config_relative'])
        print(result['profile'])
        print(result['status'])
    else:
        print(json.dumps(result, indent=2))
