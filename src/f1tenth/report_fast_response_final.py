"""Consolidate a frozen response-simulation benchmark, software checks and figures."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import numpy as np
from PIL import Image
from ruamel.yaml import YAML
from train_clearance_rl import ROOT,REPO,MAP,sha,load_plants
from search_clearance_policy import write


def figure(report,episodes,output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    fig,axes=plt.subplots(2,2,figsize=(13,9),layout='constrained')
    results=report['response_results'];keys=['primary/candidate/cap6','primary/candidate/cap8','stress/candidate/cap6','stress/candidate/cap8']
    names=['Primary /6','Primary /8','Varied /6','Varied /8','Varied +noise /8']
    counts=[results[k]['completed'] for k in keys]+[report['lidar_noise']['summary']['completed']]
    ax=axes[0,0];bars=ax.bar(names,counts,color=['#237c84','#237c84','#6d66a8','#6d66a8','#b48725']);ax.set_ylim(0,26);ax.set_yticks([0,6,12,18,24]);ax.set_ylabel('Trials completing12 continuous laps /24');ax.set_title('Frozen policy: independent starts');ax.tick_params(axis='x',rotation=15)
    for b,n in zip(bars,counts):ax.text(b.get_x()+b.get_width()/2,n+.3,f'{n}/24',ha='center')
    ax=axes[0,1];names2=['Model13 /6','Model13 /8',f'Model{report["model_number"]} /6',f'Model{report["model_number"]} /8'];metrics=[results[f'primary/{m}/cap{c}'] for m in ['model13','candidate'] for c in [6,8]]
    values=[r['mean_lap_s'] for r in metrics];bars=ax.bar(names2,values,color=['#8996a8','#8996a8','#237c84','#237c84']);ax.axhline(15.5,color='#555',ls='--',lw=1,label='15.5s target');ax.set_ylim(0,max(values)*1.18);ax.set_ylabel('Mean seconds /lap, standing start included');ax.set_title('Primary response | same24 starts and plants');ax.tick_params(axis='x',rotation=15);ax.legend(fontsize=9)
    for b,v in zip(bars,values):ax.text(b.get_x()+b.get_width()/2,v+.2,f'{v:.3f}s',ha='center')
    spec=YAML(typ='safe').load(MAP.read_text());im=np.asarray(Image.open(MAP.parent/spec['image']).convert('L'))[::-1];x,y=spec['origin'][:2];res=spec['resolution'];extent=[x,x+im.shape[1]*res,y,y+im.shape[0]*res]
    ax=axes[1,0];ax.imshow(im,origin='lower',extent=extent,cmap='gray',vmin=0,vmax=255)
    good=sorted([r for r in episodes['primary/candidate/cap8'] if r['outcome']=='complete'],key=lambda r:r['elapsed_s']);r=good[len(good)//2];trace=np.asarray(r['trace']);cross=np.cumsum(r['lap_times_s']);trace=trace[(trace[:,0]>=cross[0])&(trace[:,0]<=cross[1])]
    xy=trace[:,1:3];lines=np.stack([xy[:-1],xy[1:]],1);lc=LineCollection(lines,cmap='viridis',norm=plt.Normalize(0,8),linewidths=2.3);lc.set_array(trace[:-1,4]);ax.add_collection(lc);fig.colorbar(lc,ax=ax,label='Simulated vehicle speed (m/s)',shrink=.7);ax.set_aspect('equal');ax.set_title('One flying lap from median successful primary trial');ax.set_xlabel('Map x (m)');ax.set_ylabel('Map y (m)')
    ax=axes[1,1];groups=[episodes[k] for k in keys]+[report['lidar_noise']['episodes']]
    for i,rows in enumerate(groups):
        vals=np.array([r['minimum_body_clearance_40hz_m']*100 for r in rows]);jitter=np.linspace(-.16,.16,len(vals));ax.scatter(i+jitter,vals,s=22,alpha=.75)
    ax.axhline(0,color='#bd3b35',lw=1);ax.set_xticks(range(5),names,rotation=15);ax.set_ylabel('Minimum full-body wall distance per trial (cm)');ax.set_title('Body0.57x0.29m |5cm occupied raster |40Hz scoring');ax.grid(axis='y',alpha=.2)
    fig.suptitle(f'Model{report["model_number"]} | identified-response ResponseSim | no external assistance\nFinite fitted-response tests, not physical-car validation or universal safety',fontsize=13)
    output.parent.mkdir(parents=True,exist_ok=True);fig.savefig(output,dpi=170);plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',type=int,required=True);cli=parser.parse_args()
    if cli.model!=24:raise ValueError('This report describes the verified Model24 lineage; extend explicitly for other models')
    main_file=REPO/f'reports/model{cli.model}_response_sim_final12laps_20261205.json';noise_file=REPO/f'reports/model{cli.model}_lidar_noise12laps_20261205.json'
    response=json.loads(main_file.read_text());noise=json.loads(noise_file.read_text());run=next((ROOT/'results/imitation').glob(f'{cli.model}_*'));file=run/'sim2real/driving_policy.ts';digest=sha(file)
    software=json.loads((run/'software_checks.json').read_text());selection=json.loads((run/'selection.json').read_text())
    if any(h!=digest for h in [response['protocol']['selected_policy_sha256'],noise['protocol']['policy_sha256'],software['policy_sha256'],selection['policy_sha256']]):raise RuntimeError('Reports do not refer to the same frozen policy')
    goal=bool(response['simulation_target_passed'] and noise['all_12lap_trials_passed'] and software['passed'])
    directory=REPO/response['episode_directory'];groups={}
    for world in ['primary','stress']:
        for model in ['candidate','model13']:
            for cap in [6,8]:
                key=f'{world}/{model}/cap{cap}';groups[key]=[json.loads(p.read_text()) for p in sorted((directory/key).glob('*.json'))]
                if len(groups[key])!=24:raise RuntimeError('Incomplete final episode group')
    families,family_names=load_plants()
    report=dict(report_generator_sha256=sha(Path(__file__)),response_family_numeric_parameters=families,response_family_input_sha256={n:sha(REPO/n) for n in family_names},model_number=cli.model,created_at=datetime.now().astimezone().isoformat(),artifact=str(file.relative_to(REPO)),policy_sha256=digest,
        overall_simulation_target_passed=goal,objective=dict(continuous_laps_per_trial=12,primary_cap8_lap_target_s=15.5,command_caps_mps=[6.,8.],
            response_trials_per_condition=24,additional_noise_trials=24),simulator='ResponseSim: fixed identified real-response model',
        response_results=response['results'],paired_comparisons=response['paired_completed_comparison'],
        lidar_noise=dict(summary=noise['summary'],all_trials_passed=noise['all_12lap_trials_passed'],sigma_m=.008,episodes=noise['episodes']),
        software_checks=software,selection=selection,physical_vehicle_validated=False,physical_deployment_ready=False,
        method='Full CNN multiscale1080/270 trained through raw-target BC and DAgger (Model21), followed by structured selection of steering/speed output gains (Model24).',
        runtime_inputs='four chronological1080-ray LiDAR frames plus internal previous selected command only; no map, true pose, true response or external assist',
        actual_selected_refinement='Steering target multiplied by1.12, speed target by0.97; both keep explicit physical command/rate bounds. Other residual coefficients are zero.',
        explicit_structural_rates=dict(steering_radps=3.5,acceleration_mps2=3.,deceleration_mps2=4.),
        report_sources={str(p.relative_to(REPO)):sha(p) for p in [main_file,noise_file,run/'software_checks.json']},
        limitations=['Single qualifying track; not unseen-track generalization.',
            'Three previously known fitted response families plus specified parameter variation; not arbitrary vehicles.',
            'Static response parameters per episode and independent Gaussian range noise; not every sensor fault or time-varying disturbance.',
            'No identified tyre saturation, current protection, battery or thermal dynamics.',
            'Whole-body and native collisions scored at40Hz against5cm raster, not a continuous-time safety proof.'])
    figure_file=REPO/f'reports/figures/model{cli.model}_fast_robust_response_20261205.png';figure(report,groups,figure_file)
    report['figure']=str(figure_file.relative_to(REPO));report['figure_sha256']=sha(figure_file);report['lidar_noise'].pop('episodes');report['lidar_noise']['source_report']=str(noise_file.relative_to(REPO));write(REPO/f'reports/model{cli.model}_fast_robust_response_summary_20261205.json',report)
    deployment=dict(model_number=cli.model,artifact=str(file.relative_to(REPO)),policy_sha256=digest,method=report['method'],
        runtime_inputs=report['runtime_inputs'],selected_refinement=report['actual_selected_refinement'],
        external_response_compensation=False,left_turn_assist=False,external_speed_limiter=False,
        internal_structural_rates=report['explicit_structural_rates'],
        simulation_target_passed=goal,simulator='identified-response ResponseSim',
        final_12lap_results={k:v for k,v in response['results'].items() if '/candidate/' in k},
        additional_gaussian_lidar_noise=dict(sigma_m=.008,summary=noise['summary'],passed=noise['all_12lap_trials_passed']),
        software_checks_passed=software['passed'],deployment_ready=False,physical_vehicle_validated=False,
        primary_review_report=f'reports/model{cli.model}_fast_robust_response_summary_20261205.json',
        no_physical_deployment_performed=True,limitations=report['limitations'])
    write(run/'sim2real/deployment.json',deployment)
    print('[Summary]',goal,'artifact',file,'sha256',digest,flush=True)

if __name__=='__main__':main()
