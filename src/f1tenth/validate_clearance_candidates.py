"""Broaden development selection to successful candidates, including odd generations.

Read-only with respect to the running search and its frozen selection. Never
uses a final evaluation score to select an artifact.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path

from search_clearance_policy import ROOT,NAME,grouped_evaluation,write,checkpoint_key
from train_clearance_rl import load_plants
from utils.response_learning import randomized_parameters


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,default=ROOT/'results/imitation'/NAME)
    parser.add_argument('--limit',type=int,default=12);parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args();run=args.run.resolve();candidates=[]
    for file in (run/'search').glob('generation*/*.json'):
        row=json.loads(file.read_text())['summary']
        if row['completed']!=3:continue
        generation=file.parent.name;name=f'{generation}_candidate{file.stem}'
        policy=run/'population'/generation/f'candidate{file.stem}.ts'
        candidates.append((row['mean_lap_s'],name,policy))
    candidates=sorted(candidates)[:args.limit]
    if not candidates:raise RuntimeError('No all-family-complete candidates yet')
    protocol=json.loads((run/'protocol.json').read_text());seeds=protocol['selection_seeds']
    families,_=load_plants();parameters=[randomized_parameters(families[i%3],s,.6) for i,s in enumerate(seeds)]
    with ProcessPoolExecutor(args.workers,mp_context=get_context('spawn')) as pool:
        results=grouped_evaluation(pool,[(n,p) for _,n,p in candidates],seeds,parameters,3,run/'expanded_development')
    scores=[dict(candidate=n,policy=str(p.relative_to(run)),training_lap_s=t,development=results[n][0]) for t,n,p in candidates]
    scores.sort(key=lambda r:checkpoint_key(r['development']),reverse=True)
    write(run/'expanded_development_summary.json',dict(final_scores_used=False,candidates=scores))
    print(json.dumps(scores,indent=2),flush=True)


if __name__=='__main__':main()
