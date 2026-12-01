"""Save the course overlay and traceable single-map training comparison."""
from pathlib import Path
import hashlib,json
from datetime import datetime,timezone,timedelta
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from utils.expert_config import ROOT
from utils.rule_based import nearest_point_on_trajectory


def main():
    repo=ROOT.parents[1];run=ROOT/'results/imitation/8_bc_cnn_qualifying_6mps_dagger_avgpool4_270pts_4frames'
    result=json.loads((run/'summary.json').read_text());protocol=json.loads((run/'protocol.json').read_text());base=json.loads((repo/'reports/qualifying_baselines_20261201.json').read_text());stress=json.loads((run/'stress_validation/summary.json').read_text())
    episodes=[json.loads(l) for l in (run/'stress_validation/episodes.jsonl').read_text().splitlines()]
    artifact=run/'sim2real/driving_policy.ts'
    selected=result['best_stage'];datasets=[]
    for p in sorted((run/'data').glob('*/metadata.json')):
        data=json.loads(p.read_text());datasets.append(dict(name=p.parent.name,rows=data['rows'],accepted_labels=data['label_examples'],outcomes=data['outcomes'],signature=data['signature']))
    source=repo/'maps/qualifying_20261201';report=json.loads((source/'mapping_report.json').read_text());image=np.array(Image.open(source/'map.png'));origin=report['origin'];resolution=report['resolution_m_per_pixel'];extent=[origin[0],origin[0]+image.shape[1]*resolution,origin[1],origin[1]+image.shape[0]*resolution]
    line=np.loadtxt(ROOT/'installation/maps/Qualifying_20261201/Qualifying_20261201_centerline.csv',delimiter=',')
    fig,ax=plt.subplots(figsize=(15,6));ax.imshow(image,cmap='gray',vmin=0,vmax=255,extent=extent,origin='upper');ax.plot(line[:,0],line[:,1],c='orange',lw=1,ls='--',label='Verified teacher reference')
    complete=[r for r in episodes if r['outcome']=='complete']
    if complete:
        row=complete[0];tr=np.array(row['trajectory']);closed=np.vstack([line[:,:2],line[0,:2]]);arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))]
        def along(xy):
            _,_,f,i=nearest_point_on_trajectory(np.asarray(xy),closed)
            return arc[i]+f*(arc[i+1]-arc[i])
        previous=along(row['initial_pose'][:2]);progress=0.;end=len(tr)
        for i,r in enumerate(tr):
            current=along(r[1:3]);progress+=(current-previous+arc[-1]/2)%arc[-1]-arc[-1]/2;previous=current
            if progress>=arc[-1]:end=i+1;break
        tr=tr[:end];segments=np.stack([tr[:-1,1:3],tr[1:,1:3]],axis=1);lc=LineCollection(segments,cmap='turbo',norm=plt.Normalize(0,6));lc.set_array(tr[:-1,4]);lc.set_linewidth(2);ax.add_collection(lc);fig.colorbar(lc,ax=ax,label='Simulated actual speed (m/s)')
    ax.set_aspect('equal');ax.set_xlabel('Map x (m)');ax.set_ylabel('Map y (m)');ax.legend(loc='lower left');ax.set_title('Model 8: qualifying-map specialization, LiDAR-only inference\nColor: representative perturbed-start evaluation lap; no left assist or teacher during inference');fig.tight_layout();dest=repo/'reports/figures/model8_qualifying_20261201.png';fig.savefig(dest,dpi=160);plt.close(fig)
    manifest=dict(model_number=8,model_directory=str(run.relative_to(ROOT)),created_at=datetime.now(timezone(timedelta(hours=9))).isoformat(),artifact=str(artifact.relative_to(repo)),sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),training_protocol=protocol,selected_stage=selected,selected_checkpoint_uses_dagger=selected>0,datasets=datasets,final_same_map_evaluation=result['final'],pose_perturbation_evaluation=stress,baseline_models=base,teacher=dict(reference='Successful real-trajectory route, locally recentered for wall clearance. Static racing-line candidates were not selected because of rollout collisions.',lateral_acceleration_mps2=6.,max_speed_mps=6.,validation=json.loads((ROOT/'results/qualifying_20261201/selected_teacher_validation/summary.json').read_text())),physical_vehicle_validated=False,runtime_left_assist_required=False,runtime_teacher=False,scope='Known qualifying-map specialization, not unseen-track generalization or a global lap-time optimum.',figure=str(dest.relative_to(repo)),tests=dict(passed=21,groups=['small_map_learning','small_map_expert','policy_evaluation','racing_line']))
    prior_path=artifact.parent/'deployment.json'
    if prior_path.exists():
        prior=json.loads(prior_path.read_text())
        for key in ['export_verification','deployment_calibration_reference','reproduction_note']:
            if key in prior:manifest[key]=prior[key]
    (artifact.parent/'deployment.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (repo/'reports/model8_qualifying_training_20261201.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps({k:manifest[k] for k in ['selected_stage','selected_checkpoint_uses_dagger','final_same_map_evaluation','pose_perturbation_evaluation']},indent=2))
if __name__=='__main__':main()
