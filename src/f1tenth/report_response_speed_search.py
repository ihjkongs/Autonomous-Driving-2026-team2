"""Summarize all teacher speed attempts, including every collision."""
import json
from datetime import datetime

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from ruamel.yaml import YAML

from train_response_policy import ROOT,REPO
from search_response_speed import write


def measurements(rows):
    result=[]
    for row in rows:
        trace=np.asarray(row['trace'])
        if len(trace)<2:
            continue
        result.append(dict(seed=row['seed'],outcome=row['outcome'],
            approximate_path_length_m=float(np.linalg.norm(np.diff(trace[:,1:3],axis=0),axis=1).sum()),
            fraction_time_below3=float(np.mean(trace[:,4]<3.)),
            fraction_time_above5=float(np.mean(trace[:,4]>5.))))
    return result


def main():
    first=json.loads((REPO/'reports/response_speed_search_20261204.json').read_text())
    second=json.loads((REPO/'reports/response_speed_routes_20261204.json').read_text())
    run=ROOT/'results/response_speed_routes_20261204'
    chosen=second['frozen']['selected']
    pairs={}
    for world in ['training','raw8_erpm','raw8_lidar']:
        a=json.loads((run/f'final/{world}/center_lat4.json').read_text())
        b=json.loads((run/f'final/{world}/{chosen}.json').read_text())
        if any(x['seed']!=y['seed'] or x['parameters']!=y['parameters'] or x['initial_pose']!=y['initial_pose'] for x,y in zip(a,b)):
            raise RuntimeError('Teacher comparison did not preserve the plant and initial pose')
        common=[(x,y) for x,y in zip(a,b) if x['outcome']==y['outcome']=='complete']
        old=float(np.mean([x['elapsed_s']/5 for x,y in common])) if common else None
        new=float(np.mean([y['elapsed_s']/5 for x,y in common])) if common else None
        pairs[world]=dict(common_completed=len(common),baseline_lap_s=old,candidate_lap_s=new,
            reduction_percent=100*(1-new/old) if common else None,
            matching_response_and_start=True,baseline_motion=measurements(a),candidate_motion=measurements(b))
    report=dict(generated_at=datetime.now().astimezone().isoformat(),
        phase1=first,phase2=second,paired_completed_final=pairs,
        software_checks=json.loads((run/'software_checks.json').read_text()) if (run/'software_checks.json').exists() else None,
        interpretation=[
            'These are map/state/response-aware expert controllers, not LiDAR-only learned policy results.',
            'The same per-seed response coefficients and starts were used in each comparison; no motor power, grip or plant acceleration was increased.',
            'Phase1 racing-line files retained a baked lat4/plan2 profile. Phase2 regenerated speeds on the identical geometry.',
            'Candidate selection used only the six search starts. Final five-lap starts26000..26011 were frozen before reading scores.',
            'High-speed tyre saturation, motor current faults, temperature and battery limits are absent. This is not a measurement of the physical car maximum speed.',
            'No learned model11 or vehicle deployment is produced by this search.'],
        physical_vehicle_validated=False,learned_model_trained=False)
    clearance_file=REPO/'reports/fast_expert_clearance_audit_20261204.json'
    if clearance_file.exists():
        clearance=json.loads(clearance_file.read_text())
        report['posthoc_clearance_audit']=dict(report=str(clearance_file.relative_to(REPO)),
            video_minimum_m=clearance['video_40hz']['minimum_m'],
            final_10hz_observed_minimum_m=min(world['minimum_m'] for world in clearance['final_trials_10hz'].values()),
            minimum_clearance_was_not_a_selection_gate=True,
            physical_readiness_established=False,
            finding='Every final trial came within10cm of a wall. Collision-free flags alone do not establish adequate clearance.')
    write(REPO/'reports/response_speed_improvement_20261204.json',report)
    fig,axes=plt.subplots(2,2,figsize=(15,10),layout='constrained')
    cases=[('Center lat4',first['screen']['center_lat4']),
           ('Center lat6',first['screen']['center_lat6']),
           ('Race, old profile',first['screen']['race_lat6_rates3']),
           ('Race lat6 / plan2',second['screen']['race_lat6']),
           ('Race lat6 / plan3',second['screen']['race_lat6_plan3']),
           ('Race lat6 / rates3',second['screen']['race_lat6_rates3'])]
    ax=axes[0,0]
    for i,(label,row) in enumerate(cases):
        bar=ax.barh(i,row['mean_lap_s'],color='#167d8d' if row['completed']==6 else '#bb4c3b')
        ax.text(row['mean_lap_s']+.08,i,f"{row['mean_lap_s']:.2f}s | {row['completed']}/6",va='center',fontsize=9)
    ax.set_yticks(range(len(cases)));ax.set_yticklabels([label for label,_ in cases]);ax.invert_yaxis()
    ax.set_xlim(0,26);ax.set_xlabel('Seconds/lap, completed runs only');ax.set_title('Search: six matched starts, two laps each')
    ax=axes[0,1]
    worlds=['training','raw8_erpm','raw8_lidar'];labels=['Training response stress','Raw8 ERPM fit','Raw8 LiDAR fit']
    for offset,name,color in [(-.18,'center_lat4','#7f8998'),(.18,chosen,'#167d8d')]:
        counts=[second['final'][f'{world}/{name}']['completed'] for world in worlds]
        ax.bar(np.arange(3)+offset,counts,.35,label='Baseline' if name=='center_lat4' else 'Frozen candidate',color=color)
        for x,count in zip(np.arange(3)+offset,counts):ax.text(x,count+.15,f'{count}/12',ha='center',fontsize=9)
    ax.set_xticks(range(3));ax.set_xticklabels(labels,fontsize=9);ax.set_ylim(0,14);ax.set_ylabel('Completed five-lap trials');ax.legend(loc='upper center',ncol=2,fontsize=9);ax.set_title('Fresh starts: repeatability before speed')
    a=json.loads((run/'final/raw8_erpm/center_lat4.json').read_text())
    b=json.loads((run/f'final/raw8_erpm/{chosen}.json').read_text())
    common=[(x,y) for x,y in zip(a,b) if x['outcome']==y['outcome']=='complete']
    ax=axes[1,0]
    if common:
        for row,label,color in [(common[0][0],'Baseline','#7f8998'),(common[0][1],'Candidate','#167d8d')]:
            t=np.asarray(row['trace']);ax.plot(t[:,0],t[:,4],label=label,color=color)
        ax.set_xlim(0,40);ax.legend()
    else:ax.text(.5,.5,'No paired completed trial',transform=ax.transAxes,ha='center')
    ax.set_xlabel('Simulation time (s)');ax.set_ylabel('Simulated vehicle speed (m/s)');ax.set_title('Same start and ERPM-fit response')
    ax=axes[1,1]
    directory=ROOT/'installation/maps/Qualifying_20261201'
    spec=YAML(typ='safe').load((directory/'Qualifying_20261201_map.yaml').read_text())
    image=np.asarray(Image.open(directory/spec['image']).convert('L'))[::-1]
    ox,oy=spec['origin'][:2];res=spec['resolution']
    ax.imshow(image,origin='lower',cmap='gray',extent=[ox,ox+image.shape[1]*res,oy,oy+image.shape[0]*res],vmin=0,vmax=255)
    center=np.loadtxt(directory/'Qualifying_20261201_centerline.csv',delimiter=',')[:,:2]
    route=np.load(ROOT/second['frozen']['teacher']['raceline_directory']/'Qualifying_20261201.npz')['points']
    ax.plot(center[:,0],center[:,1],'--',color='#e7a73c',label='Center reference',lw=1)
    ax.plot(route[:,0],route[:,1],color='#167d8d',label='Optimized reference',lw=1.2)
    ax.set_aspect('equal');ax.legend(fontsize=8);ax.set_title('Same occupancy map; improved route and speed plan')
    fig.suptitle('Faster expert search — simulation evidence, not real-car validation',fontsize=15)
    dest=REPO/'reports/figures/response_speed_improvement_20261204.png';dest.parent.mkdir(exist_ok=True)
    fig.savefig(dest,dpi=170);plt.close(fig)
    print(json.dumps(dict(chosen=chosen,screen=second['screen'][chosen],final=second['final'],paired=pairs),indent=2))


if __name__=='__main__':main()
