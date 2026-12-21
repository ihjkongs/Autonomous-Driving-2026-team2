"""Audit exported PPO policy and visualize matched final simulator comparisons."""
import argparse
import json
import os
from pathlib import Path
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from ruamel.yaml import YAML
import torch

from train_clearance_rl import ROOT,REPO,MAP,NAME,sha,write
from f1tenth_stack.standalone_policy import StandalonePolicy


def software_checks(path):
    torch.set_num_threads(1)
    extra={'metadata.json':''}
    cpu=torch.jit.load(str(path),map_location='cpu',_extra_files=extra).eval()
    metadata=json.loads(extra['metadata.json'])
    rng=np.random.RandomState(12099);raw=torch.from_numpy(rng.uniform(.1,12,(1,4320)).astype(np.float32))
    h=torch.zeros(1,1,int(metadata['hidden_size']));previous=torch.tensor([[0.,-1.]]);dt=torch.tensor([[.025]])
    differences=[]
    cuda_enabled=os.environ.get('F1TENTH_CPU_ONLY')!='1' and torch.cuda.is_available()
    if cuda_enabled:gpu=torch.jit.load(str(path),map_location='cuda').eval()
    with torch.inference_mode():
        for i in range(64):
            seconds=.02+.01*(i%3)/2;dt.fill_(seconds)
            action,next_h=cpu(raw+i*.002,h,previous,dt)
            if not torch.isfinite(action).all():raise RuntimeError('Nonfinite exported output')
            old=previous*torch.tensor([[.48,4.]])+torch.tensor([[0.,4.]])
            delta=(action-old).numpy()[0]
            if not (-.48001<=float(action[0,0])<=.48001 and 0<=float(action[0,1])<=8.00001):
                raise RuntimeError('Output bounds violated')
            if abs(delta[0])>3.5*seconds+1e-5 or not -4*seconds-1e-5<=delta[1]<=3*seconds+1e-5:
                raise RuntimeError('Command rates violated')
            if cuda_enabled:
                ga,_=gpu((raw+i*.002).cuda(),h.cuda(),previous.cuda(),dt.cuda())
                differences.append(abs(ga.cpu().numpy()-action.numpy()))
            h=next_h
            previous=torch.stack([action[:,0]/.48,action[:,1]/4.-1.],1)
    if differences and np.max(differences)>1e-3:raise RuntimeError('CPU/CUDA disagreement')
    runner=StandalonePolicy(path);scan=raw.numpy().reshape(4,1080)[-1]
    first=runner.predict(scan,0.);runner.predict(scan,.025);runner.reset()
    if runner.predict(scan,1.)!=first:raise RuntimeError('Policy did not reset exactly')
    samples=[]
    for i in range(120):
        start=time.perf_counter();runner.predict(scan,2.+i*.025)
        if i>=20:samples.append((time.perf_counter()-start)*1000)
    return dict(metadata=metadata,finite_bounded_output=True,command_rate_checks=True,exact_reset=True,
        cpu_cuda_max_error=np.max(differences,axis=(0,1)).tolist() if differences else None,
        cpu_latency_median_ms=float(np.median(samples)),cpu_latency_p95_ms=float(np.quantile(samples,.95)),
        latency_device='Laptop CPU, not Jetson',cuda_checked=bool(cuda_enabled),
        cuda_skip_reason='GPU driver stopped responding during PPO; CPU-only checks requested' if not cuda_enabled else None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,default=REPO/'reports/model12_clearance_rl_20261204.json')
    args=parser.parse_args();report=json.loads(args.report.read_text());run=(REPO/report['artifact']).parents[1]
    model=f'model{report["model_number"]}'
    primary=report['results'][f'primary_erpm/{model}']
    stress=report['results'][f'response_family_stress/{model}']
    report['primary_simulation_passed']=primary['completed']==primary['episodes']
    report['stress_validation_passed']=stress['completed']==stress['episodes']
    report['validation_status']=('nominal_and_stress_passed_simulation_only' if report['simulation_passed']
        else 'nominal_passed_stress_failed' if report['primary_simulation_passed'] else 'closed_loop_validation_incomplete')
    if not report.get('software_checks'):
        report['software_checks']=software_checks(REPO/report['artifact'])
    if sha(REPO/report['artifact'])!=report['selection']['policy_sha256']:raise RuntimeError('Changed frozen model')
    worlds=['primary_erpm','response_family_stress'];cases=['initial',model,'expert']
    colors=['#919ba5','#d76a28','#268677'];paired={}
    for world in worlds:
        initial=json.loads((run/f'evaluation/{world}/initial.json').read_text())['episodes']
        learned=json.loads((run/f'evaluation/{world}/{model}.json').read_text())['episodes']
        common=[(a,b) for a,b in zip(initial,learned) if a['outcome']==b['outcome']=='complete']
        old=float(np.mean([a['elapsed_s']/5 for a,b in common])) if common else None
        new=float(np.mean([b['elapsed_s']/5 for a,b in common])) if common else None
        paired[world]=dict(common_completed=len(common),initial_lap_s=old,learned_lap_s=new,
            reduction_percent=100*(1-new/old) if common else None)
    report['paired_completed_comparison']=paired
    fig,axes=plt.subplots(2,2,figsize=(14,10),layout='constrained')
    labels=['Primary ERPM response','Three response families + stress']
    for ax,key,ylabel in [(axes[0,0],'completed','Completed five-lap trials'),
                           (axes[0,1],'mean_lap_s','Seconds/lap; completed trials only')]:
        for j,(case,color) in enumerate(zip(cases,colors)):
            for i,w in enumerate(worlds):
                value=report['results'][f'{w}/{case}'][key];x=i+(j-1)*.25
                if value is not None:
                    ax.bar(x,value,.24,color=color,label=case if i==0 else None)
                    total=report['results'][f'{w}/{case}']['episodes']
                    label=f'{value}/{total}' if key=='completed' else f'{value:.2f}'
                    ax.text(x,value+.3,label,ha='center',fontsize=9)
                else:ax.text(x,1,'No finish',ha='center',fontsize=8,color=color)
        ax.set_xticks(range(2));ax.set_xticklabels(labels);ax.set_ylabel(ylabel)
        ax.set_xlim(-.55,1.55);ax.set_ylim(bottom=0,top=max(29,ax.get_ylim()[1]*1.1))
    axes[0,0].legend(ncol=3,fontsize=9,loc='upper center')
    ax=axes[1,0]
    for j,(case,color) in enumerate(zip(cases,colors)):
        for i,w in enumerate(worlds):
            value=report['results'][f'{w}/{case}']['minimum_body_clearance_40hz_m']*100
            x=i+(j-1)*.25;ax.bar(x,value,.24,color=color)
            ax.text(x,value+.2,f'{value:.1f}',ha='center',fontsize=9)
    if report['model_number']==12:ax.axhline(15,color='#a33e40',ls='--',label='Soft training preference (15cm)')
    ax.set_xticks(range(2));ax.set_xticklabels(labels)
    ax.set_ylabel('Minimum full-body wall gap (cm)\n40Hz samples; all trials')
    ax.set_ylim(0,max(18,ax.get_ylim()[1]))
    if report['model_number']==12:ax.legend(fontsize=9)
    ax=axes[1,1]
    spec=YAML(typ='safe').load(MAP.read_text());image=np.asarray(Image.open(MAP.parent/spec['image']).convert('L'))[::-1]
    ox,oy=spec['origin'][:2];r=spec['resolution']
    ax.imshow(image,origin='lower',extent=[ox,ox+image.shape[1]*r,oy,oy+image.shape[0]*r],cmap='gray')
    for case,color in zip(cases,colors):
        rows=json.loads((run/f'evaluation/primary_erpm/{case}.json').read_text())['episodes']
        trace=np.array(rows[0]['trace']);ax.plot(trace[:,1],trace[:,2],color=color,lw=1,label=f'{case}: {rows[0]["outcome"]}')
    ax.set_aspect('equal');ax.legend(fontsize=8);ax.set_title('Matched final start; policy has no runtime map')
    method='PPO' if report['model_number']==12 else 'evolutionary policy search (9 learned coefficients)'
    fig.suptitle(f'{model} / Learned LiDAR correction via {method}\nFresh starts in known response families; no physical-car validation',fontsize=14)
    output=REPO/f'reports/figures/{model}_clearance_rl_20261204.png';output.parent.mkdir(exist_ok=True)
    fig.savefig(output,dpi=170);plt.close(fig);report['comparison_figure']=str(output.relative_to(REPO))
    write(args.report,report);write(run/'sim2real/deployment.json',report)
    print(json.dumps(dict(results=report['results'],paired=paired,software=report['software_checks']),indent=2))


if __name__=='__main__':main()
