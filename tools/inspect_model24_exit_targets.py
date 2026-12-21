"""Inspect the already learned trajectory head on fixed recorded observations."""
from pathlib import Path
import numpy as np
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]


def main():
    d=Path('/home/jiwon/projects/drive_model24_decel6_straight35_limit8_20261207_135705_analysis')
    r=np.load(d/'policy_reconstruction.npz');z=np.load(d/'observations.npz');obs=z['obs']
    ids=r['scan_indices'];hist=np.maximum(np.arange(len(ids))[:,None]-np.arange(3,-1,-1),0)
    model=torch.jit.load(str(ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_decel6.ts')).eval()
    torch.set_num_threads(1);aa=[]
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for i in range(0,len(ids),128):
            _,aux=model.base.targets(torch.from_numpy(obs[ids[hist[i:i+128]]].reshape(-1,4320)))
            aa.append(aux.numpy())
    aux=np.concatenate(aa);points=aux[:,:14].reshape(-1,7,2)*5
    # Candidate pure-pursuit targets, for diagnosis only.
    pursuit=.35*2*points[:,:,1]/np.maximum((points**2).sum(-1),.04)
    pursuit=np.arctan(pursuit)
    np.savez_compressed(d/'auxiliary_exit_targets.npz',t=r['t'],points=points,
        speed=aux[:,14]*8,effective_steering=aux[:,15]*.5,pursuit=pursuit)
    t=r['t'];m=(t>114)&(t<122)
    fig,ax=plt.subplots(3,1,figsize=(13,9),sharex=True,layout='constrained')
    ax[0].plot(t[m],r['desired'][m,0],label='CNN target steering')
    for i in [2,3,4]:ax[0].plot(t[m],pursuit[m,i],label=f'path point {i}')
    ax[0].legend(ncol=4);ax[0].set_ylabel('rad')
    ax[1].plot(t[m],r['old'][m,0],label='selected previous command')
    ax[1].plot(t[m],aux[m,15]*.5,label='CNN auxiliary effective steering')
    motion=np.load(d/'lidar_motion.npy');n=(motion[:,0]>114)&(motion[:,0]<122)
    ax[1].plot(motion[n,0],motion[n,10],label='local LiDAR ICP estimate',alpha=.7)
    ax[1].legend();ax[1].set_ylim(-.6,.6);ax[1].set_ylabel('rad')
    ax[2].plot(t[m],r['old'][m,1],label='selected speed command')
    ax[2].plot(t[m],aux[m,14]*8,label='CNN auxiliary speed')
    ax[2].legend();ax[2].set_ylabel('m/s');ax[2].set_xlabel('seconds from bag start')
    out=ROOT/'reports/figures/model24_exit_auxiliary_20261207.png';fig.savefig(out,dpi=130)
    print(out,flush=True)


if __name__=='__main__':main()
