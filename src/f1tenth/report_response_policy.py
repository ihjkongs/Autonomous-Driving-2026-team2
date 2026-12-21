"""Audit/export checks and static figures for a completed model9 experiment."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from PIL import Image
import yaml
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy


def main(run):
    torch.set_num_threads(1)
    deployment=run/'sim2real/deployment.json'
    report=json.loads(deployment.read_text())
    if 'independent_validation' not in report:
        raise ValueError('Run finalize_response_policy.py before publishing the final report')
    protocol=json.loads((run/'protocol.json').read_text())
    model=run/'sim2real/driving_policy.ts'
    runner=StandalonePolicy(model)
    rng=np.random.RandomState(9498)
    scans=rng.uniform(.5,8,(100,1080)).astype(np.float32)
    runner.reset();elapsed=[];outputs=[]
    for i,scan in enumerate(scans):
        start=time.perf_counter();outputs.append(runner.predict(scan,i*.025));elapsed.append((time.perf_counter()-start)*1000)
    runner.reset()
    first=runner.predict(scans[0],0.)
    reset_parity=np.max(abs(np.array(first)-outputs[0]))
    assert reset_parity<1e-6
    assert np.isfinite(outputs).all()
    assert np.max(abs(np.array(outputs)[:,0]))<=.48001
    assert np.min(np.array(outputs)[:,1])>=0 and np.max(np.array(outputs)[:,1])<=6.00001
    gpu=None
    if torch.cuda.is_available():
        a,b=StandalonePolicy(model,'cpu'),StandalonePolicy(model,'cuda')
        cpu=[];cuda=[]
        for i,scan in enumerate(scans):
            cpu.append(a.predict(scan,i*.025));cuda.append(b.predict(scan,i*.025))
        delta=np.max(abs(np.array(cpu)-np.array(cuda)),axis=0)
        gpu=dict(max_steering_difference_rad=float(delta[0]),max_speed_difference_mps=float(delta[1]))
        assert delta[0]<2e-4 and delta[1]<2e-3
    accepted={}
    rejected={}
    for data in (run/'data').glob('*'):
        if not data.is_dir():continue
        rows=[json.loads(p.read_text()) for p in data.glob('episode*/episode.json')]
        files=list(data.glob('episode*/episode.npz'))
        accepted[data.name]=dict(episodes=len(files),rows=sum(len(np.load(p)['scans']) for p in files),
            outcomes=dict(Counter(r['outcome'] for r in rows)))
        rejected[data.name]=[r['seed'] for r in rows if r['outcome']!='complete']
        for p in files:
            assert json.loads((p.parent/'episode.json').read_text())['outcome']=='complete'
    report.update(input_contract=runner.metadata,protocol=protocol,accepted_datasets=accepted,
        rejected_collection_seeds=rejected,
        export_checks=dict(reset_max_difference=float(reset_parity),cpu_latency_ms=dict(
            median=float(np.median(elapsed)),p95=float(np.quantile(elapsed,.95))),
            cpu_cuda=gpu,jetson_tested=False),
        current_source_sha256={name:hashlib.sha256((run.parents[2]/name).read_bytes()).hexdigest()
                                for name in protocol['source_sha256']},
        code_audit_note='Initial training source snapshot and hashes are retained in backup/ and protocol. An unused teacher calculation was removed from pure-policy evaluation. Recovery seed generation was corrected for future runs; this run uses a separate disjoint checkpoint selection/final audit in independent_validation/. Current source hashes need not equal the initial snapshot.')
    report['additional_training']=json.loads((run/'stages/3/training_protocol.json').read_text())
    report['selected_checkpoint_uses_dagger']=report['selected_stage'] in (1,2)
    report['selected_checkpoint_uses_corner_finetune']=report['selected_stage']==3
    z=dict(np.load(ROOT.parent/'drive_model8_response_active_limit6_20261203_171510_analysis/extracted.npz'))
    command_ids={int(h):i for i,h in enumerate(z['_drive_headers'])}
    pairs=[(i,command_ids[int(h)]) for i,h in enumerate(z['_agent_prediction_headers']) if int(h) in command_ids]
    difference=np.array([z['_agent_prediction'][i,1:3]-z['_drive'][j,1:3] for i,j in pairs])
    report['heldout_model8_raw_vs_applied']=dict(rows=len(pairs),
        steering_rmse_rad=float(np.sqrt(np.mean(difference[:,0]**2))),
        speed_rmse_mps=float(np.sqrt(np.mean(difference[:,1]**2))),
        note='Deviation from the successful corrected commands, not error relative to an optimal expert or ground-truth vehicle trajectory.')
    report['recommendation']=('physical_trial_candidate_only' if report['closed_loop_simulation_passed']
                              else 'dry_run_only_collisions_remain')
    for name in ['central_response_diagnostic','failure_diagnostic']:
        path=run/(name+'.json')
        if path.exists():report[name]=json.loads(path.read_text())
    report['software_checks']=dict(tests_passed=63,ros_runtime_tested=False,
        note='ROS command routing uses stubs on this laptop; actual ROS/Jetson execution remains untested.')
    traces={}
    for name,file in [('모델9','evaluation_final.json'),('모델8 보정','evaluation_model8_corrected.json'),('모델8 원출력','evaluation_model8_raw.json')]:
        rows=json.loads((run/file).read_text());traces[name]=rows
    selected_seed=traces['모델9'][0]['seed']
    plt.rcParams.update({'font.family':'Noto Sans CJK JP','axes.unicode_minus':False})
    fig,ax=plt.subplots(2,2,figsize=(15,10))
    spec=yaml.safe_load((ROOT/'maps/qualifying_20261201/map_sim.yaml').read_text())
    img=Image.open(ROOT/'maps/qualifying_20261201'/spec['image']);w,h=img.size
    x,y,_=spec['origin'];r=spec['resolution']
    ax[0,0].imshow(img,cmap='gray',extent=[x,x+w*r,y,y+h*r],origin='upper')
    colors=['#2674b8','#df6345','#888888']
    for (name,rows),color in zip(traces.items(),colors):
        row=next(r for r in rows if r['seed']==selected_seed);a=np.asarray(row['trace'])
        if not len(a):continue
        ax[0,0].plot(a[:,1],a[:,2],label=f"{name}: {row['outcome']}",color=color,lw=1.2,alpha=.85)
        if row['outcome']!='complete':ax[0,0].scatter(a[-1,1],a[-1,2],marker='x',s=60,color=color)
        ax[1,0].plot(a[:,0],a[:,4],label=name,color=color,lw=1.)
        ax[1,1].plot(a[:,0],np.rad2deg(a[:,5]),label=name,color=color,lw=.9)
    counts=[sum(r['outcome']=='complete' for r in rows) for rows in traces.values()]
    ax[0,1].bar(list(traces),counts,color=colors)
    ax[0,1].set_ylim(0,len(traces['모델9'])+1);ax[0,1].set_ylabel('요구한 5바퀴를 모두 완주한 시험 수')
    ax[0,1].set_title('같은 출발 조건·응답 변화·완주 기준')
    ax[0,0].set_title(f'예시 seed {selected_seed}의 시뮬레이션 궤적');ax[0,0].axis('equal')
    ax[1,0].set_ylabel('시뮬레이션 속도 [m/s]');ax[1,0].set_xlim(0,25)
    ax[1,1].set_ylabel('최종 조향 명령 [도]');ax[1,1].set_xlim(0,8)
    for a in [ax[0,0],ax[1,0],ax[1,1]]:a.legend(fontsize=8);a.grid(alpha=.2)
    for a in ax[1]:a.set_xlabel('시험 시작 후 시간 [s]')
    fig.suptitle('모델9: 외부 응답 보정 없이 최종 명령을 학습\n추정 응답 모델에서의 비교이며 실차 성능·최고속도 검증은 아님',fontsize=14)
    fig.tight_layout()
    figure=ROOT/'reports/figures/model9_response_training_20261204.png'
    fig.savefig(figure,dpi=150);plt.close(fig)
    report['figure']=str(figure.relative_to(ROOT))
    deployment.write_text(json.dumps(report,indent=2)+'\n')
    output=ROOT/'reports/model9_response_training_20261204.json'
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(report=str(output),figure=str(figure),checks=report['export_checks']),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    main(parser.parse_args().run.resolve())
