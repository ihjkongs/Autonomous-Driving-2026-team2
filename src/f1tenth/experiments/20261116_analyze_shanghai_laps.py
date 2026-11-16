"""Compare saved pre-action telemetry by centerline progress across three laps."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from installation.f1tenth_gym.envs.track.track import Track
from plot_expert_trajectories import draw_map, add_speed_line, SPEED_CMAP, SPEED_NORM
root=Path('results/imitation/6_20261116_bc_cnn_v8_speed/sim2real/20261116_shanghai_all_lap_diagnostic')
r=json.loads((root/'20261116_episodes.jsonl').read_text().splitlines()[0])
d=np.load(r['diagnostic'])['states']; length=r['track_length_m'];target=d[-1,5]%length
summary=[]
fig,axes=plt.subplots(2,3,figsize=(15,9),layout='constrained')
for lap in range(3):
 offset=d[:,5]-(lap*length+target);mask=(offset>=-15)&(offset<=2);part=d[mask]
 ax=axes[0,lap];draw_map(ax,Track.from_track_name('Shanghai'))
 add_speed_line(ax,part[:,1:3],part[:,4],linewidth=2)
 ax.set_xlim(37,49);ax.set_ylim(-24,-5);ax.set_aspect('equal',adjustable='box')
 ax.set_title(f'Lap {lap+1}: '+('collision' if lap==2 else 'passed'))
 for col,index,label in [(0,4,'Actual speed (m/s)'),(1,6,'Steering command (rad)'),(2,7,'Target speed (m/s)')]:
  axes[1,col].plot(offset[mask],part[:,index],label=f'Lap {lap+1}')
  axes[1,col].set_xlabel('Progress relative to final pre-collision position (m)')
  axes[1,col].set_ylabel(label);axes[1,col].legend()
 for delta in [-15,-10,-5,-2,0]:
  idx=np.argmin(abs(offset-delta))
  summary.append(dict(lap=lap+1,offset_m=delta,time_s=d[idx,0],x=d[idx,1],y=d[idx,2],yaw_rad=d[idx,3],speed_mps=d[idx,4],steering_rad=d[idx,6],target_speed_mps=d[idx,7]))
fig.colorbar(plt.cm.ScalarMappable(norm=SPEED_NORM,cmap=SPEED_CMAP),ax=list(axes[0]),ticks=np.arange(0,8.5,.5),label='Actual speed (m/s)')
fig.savefig(root/'20261116_lap_comparison.png',dpi=160)
(root/'20261116_lap_comparison.json').write_text(json.dumps(summary,indent=2))
