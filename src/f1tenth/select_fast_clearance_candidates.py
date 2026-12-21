"""Model18: expanded DEVELOPMENT selection from Model16's frozen population.

Uses the known development failures, explicitly not an independent final test.
No policy is judged robust until fresh twelve-lap final trials are run.
"""
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
import shutil
import time

from train_clearance_rl import ROOT,REPO,sha,summary
from search_clearance_policy import write
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode

NAME='18_model14_cem_expanded_development_8mps_270pts_4frames'


if __name__=='__main__':
    source=next((ROOT/'results/imitation').glob('16_*'))
    while not (source/'selection.json').exists():time.sleep(2)
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    original=json.loads((source/'development/generation8/winner.json').read_text())['episodes']
    hard=[row for row in original if row['outcome']!='complete']
    files=sorted((source/'population').glob('generation*/candidate*.ts'))
    candidates={f'{file.parent.name}_{file.stem}':dict(path=file,digest=sha(file)) for file in files}
    protocol=dict(model_number=18,started_at=datetime.now().astimezone().isoformat(),
        method='Expanded development selection of frozen Model16 population; no new network-gradient update',
        candidates={name:dict(path=str(v['path'].relative_to(REPO)),sha256=v['digest']) for name,v in candidates.items()},
        development_failure_seeds=[r['seed'] for r in hard],development_laps=10,
        development_used_for_selection=True,independent_final_test=False,
        source_sha256=sha(ROOT/'select_fast_clearance_candidates.py'),
        final_seeds_reserved=list(range(164000,164024)),physical_vehicle_validated=False)
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        if old['candidates']!=protocol['candidates']:raise ValueError('Changed candidate population')
    else:write(path,protocol)
    with ProcessPoolExecutor(8,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        pending={};rows={}
        for name,item in candidates.items():
            for index,reference in enumerate(hard):
                path=run/f'screen/{name}/{index}.json'
                if path.exists():rows[(name,index)]=json.loads(path.read_text())
                else:
                    job=(str(item['path']),item['digest'],reference['seed'],reference['parameters'],8.,10)
                    pending[pool.submit(evaluate_episode,job)]=(name,index,path)
        done=len(rows)
        for future in as_completed(pending):
            name,index,path=pending[future];row=future.result();write(path,row);rows[(name,index)]=row;done+=1
            if done%32==0:print('[HardScreen]',done,'/',len(candidates)*len(hard),flush=True)
        scores={name:summary([rows[(name,i)] for i in range(len(hard))]) for name in candidates}
        order=sorted(candidates,key=lambda name:(scores[name]['completed'],scores[name]['mean_progress_laps'],
                     -(scores[name]['mean_lap_s'] or 1e6)),reverse=True)
        passing=[name for name in order if scores[name]['completed']==len(hard)]
        # Completed trials all have ~10 laps; speed decides within that group.
        passing.sort(key=lambda name:scores[name]['mean_lap_s'])
        selected=(passing or order)[:24]
        write(run/'hard_screen_summary.json',dict(candidates=len(candidates),passing=len(passing),selected=selected,
            scores={name:scores[name] for name in selected}))
        print('[HardScreenDone]',len(passing),'pass, evaluating',len(selected),'on full development',flush=True)
        results={};pending={};full={}
        for name in selected:
            item=candidates[name]
            for index,reference in enumerate(original):
                path=run/f'development/{name}/{index}.json'
                if path.exists():full[(name,index)]=json.loads(path.read_text())
                else:
                    job=(str(item['path']),item['digest'],reference['seed'],reference['parameters'],8.,10)
                    pending[pool.submit(evaluate_episode,job)]=(name,index,path)
        for future in as_completed(pending):
            name,index,path=pending[future];row=future.result();write(path,row);full[(name,index)]=row
        for name in selected:
            r=[full[(name,i)] for i in range(len(original))]
            a,b=summary(r[:6]),summary(r[6:]);results[name]=dict(primary=a,stress=b,
                key=[min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6)])
            print('[Development]',name,json.dumps(results[name]),flush=True)
        chosen=max(selected,key=lambda name:results[name]['key']);item=candidates[chosen]
        target=run/'sim2real/driving_policy.ts';target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(item['path'],target)
        if sha(target)!=item['digest']:raise RuntimeError('Copied policy mismatch')
        write(run/'development_summary.json',results)
        write(run/'selection.json',dict(model_number=18,selected=chosen,development=results[chosen],
            source_policy=str(item['path'].relative_to(REPO)),policy_sha256=sha(target),
            development_used_for_selection=True,final_validation_complete=False,deployment_ready=False,
            physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat()))
        print('[Selected]',chosen,json.dumps(results[chosen]),flush=True)
