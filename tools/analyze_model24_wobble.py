"""Diagnose recorded Model24-decel6 wobble using cached read-only bag extraction."""
from pathlib import Path
import argparse
import sys,json,hashlib
from collections import Counter
import numpy as np
from scipy.signal import find_peaks
import torch
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--analysis',type=Path,required=True);args=parser.parse_args();OUT=args.analysis.resolve()
z=dict(np.load(OUT/'extracted.npz'));o=dict(np.load(OUT/'observations.npz'));info=json.loads((OUT/'extraction.json').read_text());summary=json.loads((OUT/'summary.json').read_text());motion=np.load(OUT/'lidar_motion.npy')
pr=z['_agent_prediction'];drive=z['_drive'];core=z['core'];t=z['t'];obs=o['obs'];front=o['front'];torch.set_num_threads(1)
policy=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_decel6.ts'
# Use each published inference callback's scan, not every recorded scan.
lookup={int(h):i for i,h in enumerate(z['stamp'])};ids=np.array([lookup[int(h)] for h in z['_agent_prediction_headers']]);history=np.array([[ids[max(0,i-j)] for j in [3,2,1,0]] for i in range(len(ids))]);clock=pr[:,0];dt=np.r_[.025,np.clip(np.diff(z['_agent_prediction_headers'])/1e9,.001,.1)]
rawfile=OUT/'raw_targets.npy'
if not rawfile.exists():
 mod=torch.jit.load(str(policy),map_location='cpu').eval();targets=[]
 with torch.inference_mode(),torch.jit.optimized_execution(False):
  for j in range(0,len(ids),128):
   xx=torch.tensor(obs[history[j:j+128]].reshape(-1,4320),dtype=torch.float32);raw,_=mod.base.targets(xx);targets.append(raw.numpy())
 np.save(rawfile,np.concatenate(targets))
raw=np.load(rawfile);desired=np.c_[np.clip(raw[:,0]*1.12,-.48,.48),np.clip(raw[:,1]*.97,0,8)]
current=obs[ids];fmin=current[:,500:580].min(1);side=np.minimum(current[:,160:300].min(1),current[:,780:920].min(1))
specs={'baseline':(0.,0.),'gain20':(.2,0.),'gain35':(.35,0.),'ema40':(0.,.04),'ema60':(0.,.06),'gain20_ema40':(.2,.04)}
replays={};gates={}
for name,(strength,tau) in specs.items():
 previous=np.zeros(2);result=[];gatevals=[]
 for k,(seconds,target) in enumerate(zip(dt,desired)):
  gate=np.clip((.22-max(abs(target[0]),abs(previous[0])))/.1,0,1)*np.clip((fmin[k]-2)/1.5,0,1)*np.clip((side[k]-.25)/.25,0,1)*np.clip((previous[1]-1.5),0,1)
  damping=target[0]*(1-strength*gate);filtered=previous[0]+seconds/(seconds+tau*gate)*(damping-previous[0])
  s=np.clip(filtered,previous[0]-3.5*seconds,previous[0]+3.5*seconds)
  v=min(6.,max(previous[1]-6*seconds,min(previous[1]+3*seconds,target[1])))
  previous=np.array([s,v]);result.append(previous);gatevals.append(gate)
 replays[name]=np.array(result);gates[name]=np.array(gatevals)

def metric(times,speed,steer):
 sign=np.sign(steer[abs(steer)>.02]);return dict(samples=len(steer),steering_min_rad=float(min(steer)),steering_max_rad=float(max(steer)),reversals_over_0p02rad=int(np.sum(sign[1:]*sign[:-1]<0)),steering_variation_radps=float(abs(np.diff(steer)).sum()/(times[-1]-times[0])),speed_min_mps=float(min(speed)),speed_max_mps=float(max(speed)))
centers=[65.91,84.94,103.90,123.58,143.11,162.24,182.32,201.5,220.49,239.17,258.5,278.66]
windows=[]
for center in centers:
 lo,hi=center-.8,center+1.4;k=(clock>=lo)&(clock<=hi);m=motion[(motion[:,0]>=lo)&(motion[:,0]<=hi)&(motion[:,5]<.04)&(motion[:,7]<40)];windows.append(dict(window_bag_s=[lo,hi],recorded=metric(clock[k],pr[k,2],pr[k,1]),lidar_motion_yaw_minmax_radps=[float(min(m[:,9])),float(max(m[:,9]))] if len(m) else None,fixed_scan_replays={name:dict(**metric(clock[k],a[k,1],a[k,0]),gate_fraction=float(np.mean(gates[name][k]>0))) for name,a in replays.items()}))
counts=Counter(map(tuple,core[:,1:]));repeated,count=counts.most_common(1)[0];duplicate=np.all(core[:,1:]==np.array(repeated),axis=1);bad=core[duplicate];flag=bad[:,0].min();clean=(core[:,0]>=clock[0])&(core[:,0]<flag)
error=abs(replays['baseline']-np.c_[pr[:,1],np.minimum(pr[:,2],6.)]);snap=Path(str(OUT).replace('_analysis','_settings'));settings={n: (snap/n).read_text() for n in ['agent_node.actual.yaml','vesc.yaml','policy_sha256.txt']}
report=dict(date='2026-12-07',bag=info['bag'],database_sha256=info['database_sha256'],policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),user_observation=dict(approximate_laps=6,minor_contacts=True,contact_location='unknown',ended_by_s=True,longest_straight_entry_wobble=True),active_duration_s=summary['active_prediction_duration_s'],actual_settings_snapshots=settings,command_chain=summary['exact_header_matches'],faults_received=summary['faults_all'],clean_telemetry_window_s=[float(clock[0]),float(flag)],clean_peak_erpm3350_mps=float(max(core[clean,8]/3350.)),repeated_telemetry=dict(identical_full_state_count=count,first_bag_s=float(flag),last_bag_s=float(max(bad[:,0])),repeated_erpm=float(repeated[7]),repeated_motor_current_a=float(repeated[2]),cause_unidentified=True,note='Nonzero full-state tuple repeatedly interleaves with changing telemetry. Do not interpret unfiltered late ERPM/current averages as vehicle truth.'),recurring_open_front_windows=windows,baseline_fixed_scan_replay=dict(mean_abs_error=error.mean(0).tolist(),p95_abs_error=np.quantile(error,.95,axis=0).tolist(),timing='scan header dt is a proxy for unrecorded inference monotonic dt'),limitations=['Open-front windows are selected diagnostic examples, not accepted global localization of the longest straight.','User lap count is approximate; no lap timing is inferred by dividing duration by six.','No independent wheel-angle/ground-speed measurement; local ICP is undeskewed and has registration errors.','Fixed recorded scans can compare arithmetic, not changed trajectories, contact risk or lap time.','A later no-contact physical comparison is required; observed minor contacts are not a collision-free pass.'])
fig,ax=plt.subplots(4,1,figsize=(14,11),sharex=True);lo,hi=64.7,68.3;k=(clock>=lo)&(clock<=hi);m=motion[(motion[:,0]>=lo)&(motion[:,0]<=hi)&(motion[:,5]<.04)&(motion[:,7]<40)];l=(t>=lo)&(t<=hi);c=(core[:,0]>=lo)&(core[:,0]<=hi)
ax[0].plot(clock[k],desired[k,0],label='CNN desired before rate bound',alpha=.6);ax[0].plot(clock[k],pr[k,1],label='Recorded steering');ax[0].set_ylabel('Steering (rad)');ax[0].legend()
ax[1].plot(m[:,0],m[:,9],label='Local LiDAR yaw estimate');ax[1].set_ylabel('Yaw rate (rad/s)');ax[1].legend()
ax[2].plot(clock[k],pr[k,2],label='Recorded prediction');ax[2].plot(core[c,0],core[c,8]/3350,label='ERPM/3350 (rotation proxy)');ax[2].set_ylabel('Speed (m/s)');ax[2].legend()
ax[3].plot(t[l],front[l],label='Front sector p10');ax[3].set_ylabel('Front distance (m)');ax[3].set_xlabel('Bag seconds');ax[3].legend()
for a in ax:a.grid(alpha=.2)
fig.suptitle('Model24-decel6: recurring open-front steering reversals before any new correction');fig.tight_layout();figure=ROOT/'reports/figures/model24_decel6_wobble_20261207.png';fig.savefig(figure,dpi=145);plt.close(fig)
report['figure']=str(figure.relative_to(ROOT));(ROOT/'reports/model24_decel6_wobble_20261207.json').write_text(json.dumps(report,indent=2)+'\n');np.savez_compressed(OUT/'fixed_scan_replays.npz',t=clock,raw=raw,desired=desired,**replays)
print(json.dumps(dict(telemetry=report['repeated_telemetry'],window=windows[0],replay=report['baseline_fixed_scan_replay']),indent=2))
