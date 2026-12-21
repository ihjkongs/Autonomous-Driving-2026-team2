"""Matched hard-start development diagnosis: expert, Model21, frozen Model24."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from ruamel.yaml import YAML
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from train_clearance_rl import ROOT,REPO,MAP,sha
from search_clearance_policy import write

if __name__=='__main__':
    expert=ROOT/'results/cold_corner_teacher_20261205/margin0.03_width0.15_h40.json'
    previous=next((ROOT/'results/imitation').glob('21_*/development/stage3.json'))
    candidate=next((ROOT/'results/imitation').glob('24_*/development/candidate50.json'))
    rows=[json.loads(expert.read_text())]
    for file in [previous,candidate]:rows.append(next(r for r in json.loads(file.read_text())['episodes'] if r['seed']==181005 and r['parameters']==rows[0]['parameters']))
    if any(r['initial_pose']!=rows[0]['initial_pose'] for r in rows):raise RuntimeError('Unmatched diagnostic poses')
    spec=YAML(typ='safe').load(MAP.read_text());im=np.asarray(Image.open(MAP.parent/spec['image']).convert('L'))[::-1];ox,oy=spec['origin'][:2];res=spec['resolution'];extent=[ox,ox+im.shape[1]*res,oy,oy+im.shape[0]*res]
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained');names=['Privileged expert +3cm planning margin','Model21 neural policy','Model24 selected neural + output scales'];colors=['#3565ad','#d45b34','#16836e'];all_xy=[]
    ax=axes[0,0];ax.imshow(im,cmap='gray',origin='lower',extent=extent,vmin=0,vmax=255)
    for row,name,color in zip(rows,names,colors):
        tr=np.asarray(row['trace']);tr=tr[tr[:,0]<=3.];all_xy.append(tr[:,1:3]);ax.plot(tr[:,1],tr[:,2],color=color,lw=2,label=name)
        if row['outcome']=='collision':ax.scatter(tr[-1,1],tr[-1,2],color=color,marker='x',s=80,zorder=5)
        axes[0,1].plot(tr[:,0],tr[:,5],color=color,label=name)
        axes[1,0].plot(tr[:,0],tr[:,6],color=color)
        axes[1,1].plot(tr[:,0],tr[:,4],color=color)
    xy=np.vstack(all_xy);ax.set_xlim(xy[:,0].min()-.5,xy[:,0].max()+.5);ax.set_ylim(xy[:,1].min()-.5,xy[:,1].max()+.5);ax.set_aspect('equal');ax.set_title('First3 seconds | same pose and response');ax.set_xlabel('Map x (m)');ax.set_ylabel('Map y (m)')
    axes[0,1].axhline(.48,color='grey',ls='--',lw=.8);axes[0,1].set_ylabel('Steering command (rad)');axes[0,1].set_title('Earlier steering saturation changes the entry path')
    axes[1,0].set_ylabel('Target speed command (m/s)');axes[1,0].set_title('Expert slowdown is not an instantaneous vehicle stop')
    axes[1,1].set_ylabel('Simulated vehicle speed (m/s)');axes[1,1].set_title('Delayed and bounded longitudinal response')
    for a in [axes[0,1],axes[1,0],axes[1,1]]:a.set_xlim(0,3);a.set_xlabel('Time from standing start (s)');a.grid(alpha=.2)
    axes[0,1].legend(fontsize=8)
    fig.suptitle(f'Hard corner development diagnosis | seed181005, low steering response\nExpert1lap complete; Model21 collision at{rows[1]["elapsed_s"]:.3f}s; Model24 completes10continuous laps. Not the independent final benchmark.',fontsize=12)
    path=REPO/'reports/figures/model24_cold_corner_recovery_20261205.png';path.parent.mkdir(parents=True,exist_ok=True);fig.savefig(path,dpi=170);plt.close(fig)
    write(REPO/'reports/model24_cold_corner_recovery_20261205.json',dict(seed=181005,parameters=rows[0]['parameters'],initial_pose=rows[0]['initial_pose'],
        generator_source_sha256=sha(Path(__file__)),training_development_diagnosis=True,independent_final_benchmark=False,display_first_seconds=3.,
        sources={str(p.relative_to(REPO)):sha(p) for p in [expert,previous,candidate]},
        outcomes=[dict(controller=n,outcome=r['outcome'],continuous_laps_required=r['required_laps'],elapsed_s=r['elapsed_s']) for n,r in zip(names,rows)],figure=str(path.relative_to(REPO)),physical_vehicle_validated=False))
    print(path)
