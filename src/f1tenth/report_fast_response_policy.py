"""Figures and paired old/new-policy comparisons after Model11 is frozen."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from ruamel.yaml import YAML

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[1]


def main():
    file=REPO/'reports/model11_fast_response_training_20261204.json'
    report=json.loads(file.read_text());run=REPO/report['artifact'];run=run.parents[1]
    scores=[v for k,v in report['results'].items() if k.endswith('/model11')]
    total=sum(v['episodes'] for v in scores);completed=sum(v['completed'] for v in scores)
    report['training_completed']=True
    report['deployment_ready']=bool(scores) and completed==total
    report['validation_status']=('passed_simulation_only' if report['deployment_ready']
                                 else 'failed_closed_loop_validation')
    report['model11_total_trials']=total
    report['model11_completed_trials']=completed
    report['dataset_audits']={}
    from train_fast_response_policy import verified_data
    for directory in sorted((run/'data').iterdir()):
        if directory.is_dir():
            report['dataset_audits'][directory.name]=verified_data(directory)
    diagnostic=run/'offline_autoregressive_diagnostic.json'
    if diagnostic.exists():
        report['fixed_observation_diagnostic']={
            'rmse':json.loads(diagnostic.read_text()),
            'units':['steering_rad','speed_mps'],
            'episode_seed':30000,
            'forced_true':'Recorded executed command replaces policy memory after each inference.',
            'forced_false':'Policy feeds its own previous output back; observations remain recorded expert scans.',
            'limitation':'One training episode; neither held-out accuracy nor closed-loop driving. Observations are fixed in both cases.'}
    stages=json.loads((run/'stages.json').read_text())
    report['development_by_stage']=[dict(stage=s['stage'],**s['development']) for s in stages]
    report['interpretation']={
        'expert_success_is_not_network_success':True,
        'selected_stage_note':'All stages completed zero development trials; the declared tie rule retains stage0. Stages1 and2 are preserved, not substituted after final scores.',
        'observed':'The frozen fast teacher completes the trials but the distilled standalone policy collides. Two assisted data-collection rounds did not produce a development completion.',
        'hypothesis':'Small cloning errors and different learner histories can accumulate on a route with only centimetres of wall margin. The current tests do not isolate a single sufficient cause.',
        'clearance_guard':'Not implemented or applied in this training run; a later guard cannot be counted as current standalone-network performance.'}
    worlds=['training_response_stress','raw8_erpm','raw8_lidar']
    cases=['expert','model10','model11'];colors=['#388f7b','#8a929d','#d47b28']
    paired={}
    for world in worlds:
        a=json.loads((run/f'evaluation/{world}/model10.json').read_text())
        b=json.loads((run/f'evaluation/{world}/model11.json').read_text())
        if any(x['seed']!=y['seed'] or x['parameters']!=y['parameters'] or x['initial_pose']!=y['initial_pose'] for x,y in zip(a,b)):
            raise RuntimeError('Old/new comparison must share starts and response parameters')
        common=[(x,y) for x,y in zip(a,b) if x['outcome']==y['outcome']=='complete']
        old=float(np.mean([x['elapsed_s']/5 for x,y in common])) if common else None
        new=float(np.mean([y['elapsed_s']/5 for x,y in common])) if common else None
        paired[world]=dict(common_completed=len(common),model10_lap_s=old,model11_lap_s=new,
            lap_reduction_percent=100*(1-new/old) if common else None)
    report['paired_with_model10']=paired
    fig,axes=plt.subplots(2,2,figsize=(14,10),layout='constrained')
    labels=['Training response\nstress','Raw8 ERPM\nresponse','Raw8 LiDAR\nresponse']
    ax=axes[0,0]
    for j,(case,color) in enumerate(zip(cases,colors)):
        values=[report['results'][f'{w}/{case}']['completed'] for w in worlds]
        ax.bar(np.arange(3)+(j-1)*.25,values,.24,label=case,color=color)
        for x,n,w in zip(np.arange(3)+(j-1)*.25,values,worlds):
            total=report['results'][f'{w}/{case}']['episodes']
            ax.text(x,n+.3,f'{n}/{total}',ha='center',fontsize=8)
    ax.set_xticks(range(3));ax.set_xticklabels(labels);ax.set_ylim(0,29)
    ax.set_ylabel('Completed five-lap episodes');ax.legend(ncol=3,loc='upper center',fontsize=9)
    ax.set_title('Final completion: frozen weights, fresh starts')
    ax=axes[0,1]
    for j,(case,color) in enumerate(zip(cases,colors)):
        for i,world in enumerate(worlds):
            value=report['results'][f'{world}/{case}']['mean_lap_s']
            x=i+(j-1)*.25
            if value is not None:
                ax.bar(x,value,.24,color=color)
                ax.text(x,value+.25,f'{value:.2f}',ha='center',fontsize=8)
            else:ax.text(x,.6,'No\nfinish',ha='center',fontsize=8,color=color)
    ax.set_xticks(range(3));ax.set_xticklabels(labels);ax.set_xlim(-.55,2.55)
    ax.set_ylabel('Seconds/lap, completed episodes only')
    ax.set_ylim(0,29);ax.set_title('Survivor means; matched comparisons also saved in JSON')
    ax=axes[1,0]
    map_dir=ROOT/'installation/maps/Qualifying_20261201'
    spec=YAML(typ='safe').load((map_dir/'Qualifying_20261201_map.yaml').read_text())
    image=np.asarray(Image.open(map_dir/spec['image']).convert('L'))[::-1]
    ox,oy=spec['origin'][:2];res=spec['resolution']
    ax.imshow(image,origin='lower',cmap='gray',vmin=0,vmax=255,
        extent=[ox,ox+image.shape[1]*res,oy,oy+image.shape[0]*res])
    for case,color in zip(cases,colors):
        row=json.loads((run/f'evaluation/raw8_erpm/{case}.json').read_text())[0]
        trace=np.asarray(row['trace']);ax.plot(trace[:,1],trace[:,2],lw=1.1,color=color,
            label=f'{case}: {row["outcome"]}')
    ax.set_aspect('equal');ax.legend(fontsize=8);ax.set_title('One matched start in the ERPM-response simulator')
    ax=axes[1,1]
    for j,(case,color) in enumerate(zip(cases,colors)):
        values=[report['clearance'][f'{w}/{case}']['minimum_observed_m']*100 for w in worlds]
        ax.bar(np.arange(3)+(j-1)*.25,values,.24,color=color)
        for x,value in zip(np.arange(3)+(j-1)*.25,values):ax.text(x,value+.3,f'{value:.1f}',ha='center',fontsize=8)
    ax.axhline(15,color='#af413d',ls='--',label='15cm future target')
    ax.set_xticks(range(3));ax.set_xticklabels(labels);ax.set_ylabel('Minimum sampled body clearance (cm)')
    ax.set_ylim(0,max(18,ax.get_ylim()[1]));ax.legend(fontsize=9);ax.set_title('10Hz raster geometry, including failed trials; guard OFF')
    fig.suptitle('Model11: learn the frozen fast expert using LiDAR only\nQualifying map / no external clearance guard / no physical-car validation',fontsize=15)
    destination=REPO/'reports/figures/model11_fast_response_training_20261204.png'
    destination.parent.mkdir(exist_ok=True);fig.savefig(destination,dpi=170);plt.close(fig)
    report['comparison_figure']=str(destination.relative_to(REPO))
    file.write_text(json.dumps(report,indent=2)+'\n')
    (run/'sim2real/deployment.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(selected_stage=report['protocol']['selected_stage'],results=report['results'],paired=paired),indent=2))


if __name__=='__main__':main()
