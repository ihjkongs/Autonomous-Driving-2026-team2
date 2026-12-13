import argparse
import json
from pathlib import Path
from common import atomic_json
from learning import train

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('spec');a=p.parse_args()
    c=json.loads(Path(a.spec).read_text());result=train(**c)
    print(json.dumps(result),flush=True)
