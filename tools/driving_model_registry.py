"""Resolve immutable canonical model identities and their pinned deployment files."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'configs/driving_models.json'


def resolve(number):
    registry=json.loads(REGISTRY.read_text())
    entry=registry['models'].get(str(number))
    if entry is None:raise ValueError('Unregistered driving model: '+str(number))
    manifest_path=ROOT/entry['manifest_relative']
    manifest=json.loads(manifest_path.read_text())
    if manifest['model_number']!=int(number) or not manifest['frozen']:
        raise ValueError('Model identity or frozen flag mismatch')
    for field in ['policy','agent_config','vehicle_config','preflight_fixture']:
        path=(ROOT/manifest[field+'_relative']).resolve()
        try:path.relative_to(ROOT)
        except ValueError:raise ValueError('Registered file must remain in this checkout')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=manifest[field+'_sha256']:
            raise ValueError('Frozen Model%d %s changed: %s'%(number,field,path))
    manifest['manifest_relative']=entry['manifest_relative']
    return manifest


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('number',type=int)
    p.add_argument('--shell',action='store_true');a=p.parse_args();m=resolve(a.number)
    if a.shell:
        for value in [m['policy_relative'],m['agent_config_relative'],m['manifest_relative'],
                      m['policy_sha256'],m['vehicle_config_relative'],
                      'model%d_%s'%(a.number,'reference' if a.number==26 else 'segment_accel'),m['status']]:
            if '\n' in value or '\r' in value:raise ValueError('Invalid deployment field')
            print(value)
    else:print(json.dumps(m,indent=2))
