"""Identify response from LiDAR motion; fit bounded optional feed-forward correction."""
import sys,json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from numba import njit
repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo/'src/f1tenth'))
from train_small_map_policy import configuration
from utils.env import F1Wrapper

@njit(cache=True)
def simulate(p,t,commands):
    # Effective steering and translational speed, not measured road-wheel angle.
    gain,bias,tau,delay,rate,vg,vb,vt,vd,acc,dec=p[:11]
    n=len(t);out=np.zeros((n,5));delta=0.;v=0.;yaw=0.;x=0.;y=0.
    for i in range(1,n):
        dt=t[i]-t[i-1]
        u=np.interp(t[i]-delay,t,commands[:,0])
        target=gain*u+bias
        delta+=min(rate,max(-rate,(target-delta)/tau))*dt
        speed=max(0.,vg*np.interp(t[i]-vd,t,commands[:,1])+vb)
        v+=min(acc,max(-dec,(speed-v)/vt))*dt
        w=v*np.tan(delta)/.35
        beta=p[11]*delta+p[12] if len(p)>11 else 0.
        x+=v*np.cos(yaw+beta+w*dt*.5)*dt;y+=v*np.sin(yaw+beta+w*dt*.5)*dt;yaw+=w*dt
        out[i]=np.array([v,w,x,y,yaw])
    return out

def fit_base(d):
    def fun(p):
        out=simulate(p,d['t'],d['command'])
        return np.r_[(np.interp(d['mt'],d['t'],out[:,0])-d['v'])/.25,
                     (np.interp(d['mt'],d['t'],out[:,1])-d['w'])/.4]
    x0=[.87,-.01,.08,.07,5.,1.05,0.,.2,.1,3.,3.]
    low=[.5,-.06,.015,0.,1.5,.75,-.2,.04,0.,.5,.5]
    high=[1.3,.06,.35,.25,12.,1.5,.2,.8,.35,8.,8.]
    result=least_squares(fun,x0,bounds=(low,high),loss='soft_l1',f_scale=1.,max_nfev=160,diff_step=1e-3)
    return result.x,dict(cost=result.cost,nfev=result.nfev,success=bool(result.success))

def nominal(d):
    args=configuration(repo/'src/f1tenth/configs/experiment_qualifying_6mps.yaml')
    args.longitudinal_response.pop('ranges',None)
    args.longitudinal_response['command_acceleration']=1e9;args.longitudinal_response['command_deceleration']=1e9
    env=F1Wrapper(args,['Qualifying_20261201']);env.reset(options={'map':'Qualifying_20261201'})
    car=env.unwrapped.sim.agents[0];car.state[:]=0.
    # Exactly the simulator's dynamics and control law, without collision termination/ray casting.
    rows=[];buff=[0.,0.]
    for t in np.arange(0,d['t'][-1]+.025,.025):
        k=min(len(d['command'])-1,int(round(t/.01)));st,sp=d['command'][k]
        delayed=buff.pop(0);buff.append(st)
        ac,sv=car.action_type.act(action=(sp,delayed),state=car.state,params=car.params)
        ac=car.longitudinal_response.update(float(sp),float(car.state[3]))
        car.state=car.integrator.integrate(f=car.model.f_dynamics,x=car.state,u=np.array([sv,ac]),dt=.025,params=car.params)
        rows.append([t+.025,car.state[3],car.state[5],car.state[0],car.state[1],car.state[4]])
    env.close();return np.array(rows)

def metrics(d,tt,y):
    v=np.interp(d['mt'],tt,y[:,0]);w=np.interp(d['mt'],tt,y[:,1])
    return dict(speed_rmse_mps=float(np.sqrt(np.mean((v-d['v'])**2))),yaw_rate_rmse_radps=float(np.sqrt(np.mean((w-d['w'])**2))))


import argparse,hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0,str(repo/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.response_compensation import ResponseCompensator

def profile(x):
    return dict(schema='f1tenth-response-compensation-v1',max_input_speed_mps=3.,steering=dict(gain=float(x[0]),offset_rad=float(x[1]),lead_s=float(x[2]),derivative_filter_s=float(x[3]),max_correction_rad=.12,max_output_rad=.48),speed=dict(gain=float(x[4]),offset_mps=float(x[5])))
def commands(d,x):
    runtime=ResponseCompensator(profile(x),3.,2.,3.)
    t=np.arange(0,d['t'][-1]+.025,.025)
    ids=np.clip(np.searchsorted(d['t'],t,side='right')-1,0,len(d['t'])-1)
    cc=np.array([runtime.update(*d['command'][i],float(now)) for i,now in zip(ids,t)])
    return cc[np.clip(np.searchsorted(t,d['t'],side='right')-1,0,len(t)-1)]
def target(d):
    n=d['nominal'];return np.column_stack([np.interp(d['t'],n[:,0],n[:,j]) for j in range(1,6)])


PARAMETER_NAMES = ['steering_effective_gain','steering_bias_rad','steering_tau_s',
                   'steering_dead_time_s','steering_rate_limit_radps','speed_gain',
                   'speed_bias_mps','speed_tau_s','speed_dead_time_s',
                   'acceleration_limit_mps2','deceleration_limit_mps2',
                   'translation_slip_angle_gain','translation_slip_angle_bias_rad']


def path_label(path):
    try:
        return str(Path(path).resolve().relative_to(repo))
    except ValueError:
        return str(Path(path).resolve())


def fit(d):
    p, info = fit_base(d)
    m = d['motion']
    dx = m[:,2]+.13*(1-np.cos(m[:,4]))
    dy = m[:,3]-.13*np.sin(m[:,4])
    beta = np.arctan2(dy,dx)-m[:,4]/2
    valid = (abs(beta)<.5) & (abs(m[:,10])<.6) & (m[:,8]>1.)
    slope, bias = np.polyfit(m[valid,10], beta[valid], 1)
    info['assumptions'] = (
        'Effective curvature model, not measured wheel angles. Accel/decel may be '
        'unidentified without sufficient excitation. Speed bias and some controller '
        'parameters reach optimization bounds; coefficients remain provisional.')
    return np.r_[p,slope,bias], info


def local_metric(y, ref):
    errors=[]
    for i in range(0,len(y)-100,25):
        j=i+100
        def relative(a):
            delta=a[j,2:4]-a[i,2:4]
            c,s=np.cos(a[i,4]),np.sin(a[i,4])
            return np.array([c*delta[0]+s*delta[1],-s*delta[0]+c*delta[1]])
        errors.append(np.sum((relative(y)-relative(ref))**2))
    return float(np.sqrt(np.mean(errors))) if errors else None


def comparison(y, ref):
    return dict(speed_rmse_mps=float(np.sqrt(np.mean((y[:,0]-ref[:,0])**2))),
                yaw_rate_rmse_radps=float(np.sqrt(np.mean((y[:,1]-ref[:,1])**2))),
                trajectory_rmse_m=float(np.sqrt(np.mean(np.sum((y[:,2:4]-ref[:,2:4])**2,axis=1)))),
                endpoint_distance_m=float(np.linalg.norm(y[-1,2:4]-ref[-1,2:4])),
                one_second_local_endpoint_rmse_m=local_metric(y,ref))


def measured_path(d):
    m=d['full_motion']
    m=m[m[:,0]<float(d['prox'])-.25]
    times=[m[0,0]-m[0,1]/2-float(d['lo'])]
    pose=np.zeros(3);poses=[np.zeros(3)]
    for row in m:
        c,s=np.cos(pose[2]),np.sin(pose[2])
        pose[:2]+=np.array([c*row[2]-s*row[3],s*row[2]+c*row[3]])
        pose[2]+=row[4]
        base=pose.copy()
        base[:2]+=.13*np.array([1-np.cos(pose[2]),-np.sin(pose[2])])
        times.append(row[0]+row[1]/2-float(d['lo']))
        poses.append(base)
    # A missing registration pair would invalidate integrating a continuous path.
    gaps=np.diff(m[:,0])-(m[:-1,1]+m[1:,1])/2
    if np.max(abs(gaps),initial=0.)>1e-5:
        raise ValueError('Registration gaps: cannot present a continuous measured path')
    return np.array(times),np.array(poses)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--train-record',type=Path,required=True)
    parser.add_argument('--validation-record',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--profile-output',type=Path,required=True)
    parser.add_argument('--overwrite',action='store_true')
    cli=parser.parse_args()
    cli.output=cli.output.resolve()
    cli.profile_output=cli.profile_output.resolve()
    for p in (cli.output,cli.profile_output):
        if p.exists() and not cli.overwrite:
            raise FileExistsError(p)
    ds=[]
    for p in (cli.train_record,cli.validation_record):
        d=dict(np.load(p))
        d['name']=str(d['name']);d['lo']=float(d['lo']);d['prox']=float(d['prox'])
        d['nominal']=nominal(d)
        ds.append(d)
    pa,ifa=fit(ds[0]);pb,ifb=fit(ds[1])
    # No validation record or its fitted plant is visible to this objective.
    def objective(x):
        d=ds[0]
        out=simulate(pa,d['t'],commands(d,x));ref=target(d)
        return np.r_[((out[:,0]-ref[:,0])/.2)[::3],
                     ((out[:,1]-ref[:,1])/.25)[::3]]
    result=least_squares(
        objective,[1.1,.01,.05,.05,.95,0.],
        bounds=([.9,-.04,0.,.02,.85,-.1],[1.3,.04,.15,.12,1.1,.1]),
        max_nfev=65,diff_step=1e-3)
    correction=profile(result.x)
    correction.update(
        physical_vehicle_validated=False,
        train_bag=ds[0]['name'],validation_bag=ds[1]['name'],
        calibration_reference=dict(speed_to_erpm_gain=3350.,speed_to_erpm_offset=0.,
                                   steering_angle_to_servo_gain=1.,
                                   steering_angle_to_servo_offset=.512),
        fit_note='Train run only; validation run held out. Same-command surrogate prediction, not actual corrected vehicle data.')
    artifact_dir=cli.output.parent/(cli.output.stem+'_artifacts')
    artifact_dir.mkdir(parents=True,exist_ok=True)
    fig,axes=plt.subplots(4,2,figsize=(15,16))
    summary=[]
    for k,d in enumerate(ds):
        t=d['t'];ref=target(d);cc=commands(d,result.x)
        baseline=simulate(pa,t,d['command']);corrected=simulate(pa,t,cc)
        bbase=simulate(pb,t,d['command']);bcorrected=simulate(pb,t,cc)
        rt,real=measured_path(d)
        trace=np.c_[t,d['command'],cc,ref,baseline,corrected]
        np.savetxt(artifact_dir/(f'run{k+1}_same_commands.csv'),trace,delimiter=',',
                   header='t,nominal_steer,nominal_speed,corrected_steer,corrected_speed,sim_v,sim_w,sim_x,sim_y,sim_yaw,identified_v,identified_w,identified_x,identified_y,identified_yaw,predicted_corrected_v,predicted_corrected_w,predicted_corrected_x,predicted_corrected_y,predicted_corrected_yaw',comments='')
        np.savetxt(artifact_dir/(f'run{k+1}_measured_local_path.csv'),
                   np.c_[rt,real],delimiter=',',header='time_s,x_m,y_m,yaw_rad',comments='')
        row=dict(bag=d['name'],role='train' if k==0 else 'held_out',
                 window_bag_s=[d['lo'],d['prox']-.2],
                 measured_motion_samples=len(d['mt']),
                 nominal_vs_measured=metrics(d,d['nominal'][:,0],d['nominal'][:,1:]),
                 identified_train_plant_vs_measured=metrics(d,t,baseline),
                 predicted_compensation=dict(
                     train_plant=dict(before=comparison(baseline,ref),after=comparison(corrected,ref)),
                     independently_fitted_validation_plant=dict(before=comparison(bbase,ref),after=comparison(bcorrected,ref))))
        # Integrating locally accurate yaw rates can still accumulate substantial
        # global path error. Report that error explicitly, not just response RMSE.
        path_errors={}
        for label,trajectory in [('nominal_simulator',ref),('identified_train_plant',baseline)]:
            xy=np.c_[np.interp(rt,t,trajectory[:,2]),np.interp(rt,t,trajectory[:,3])]
            heading=np.interp(rt,t,trajectory[:,4])
            angle=(heading-real[:,2]+np.pi)%(2*np.pi)-np.pi
            path_errors[label]=dict(
                position_rmse_m=float(np.sqrt(np.mean(np.sum((xy-real[:,:2])**2,axis=1)))),
                heading_rmse_rad=float(np.sqrt(np.mean(angle**2))))
        row['same_commands_local_path_vs_lidar_registration']=path_errors
        summary.append(row)
        ax=axes[0,k]
        ax.plot(real[:,0],real[:,1],color='k',label='Measured: local LiDAR registration')
        ax.plot(ref[:,2],ref[:,3],label='Nominal ST simulator, recorded commands')
        ax.plot(baseline[:,2],baseline[:,3],label='Identified plant, recorded commands',alpha=.8)
        ax.plot(corrected[:,2],corrected[:,3],'--',label='PREDICTED corrected plant')
        ax.set_aspect('equal',adjustable='datalim');ax.set_xlabel('Local x [m]');ax.set_ylabel('Local y [m]')
        ax.set_title(f'Run {k+1}: {row["role"]} (initial pose aligned, no scale/time warp)');ax.legend(fontsize=8)
        axes[1,k].plot(t,d['command'][:,0],label='Recorded nominal steering')
        axes[1,k].plot(t,cc[:,0],label='Proposed corrected steering')
        axes[1,k].set_ylabel('Steering command [rad]');axes[1,k].legend(fontsize=8)
        for axis,column,label,measured in [(axes[2,k],0,'Speed [m/s]',d['v']),
                                          (axes[3,k],1,'Yaw rate [rad/s]',d['w'])]:
            axis.scatter(d['mt'],measured,c='k',s=6,label='LiDAR-derived measurement')
            axis.plot(t,ref[:,column],label='Nominal simulator')
            axis.plot(t,baseline[:,column],label='Identified plant')
            axis.plot(t,corrected[:,column],'--',label='PREDICTED corrected plant')
            axis.set_ylabel(label);axis.set_xlabel('Seconds since first prediction');axis.legend(fontsize=8)
        for axis in axes[:,k]:axis.grid(alpha=.2)
    hold=summary[1]['predicted_compensation']
    keys=['speed_rmse_mps','yaw_rate_rmse_radps','one_second_local_endpoint_rmse_m']
    passed=bool(result.success) and all(
        m['after'][key]<m['before'][key] for m in hold.values() for key in keys)
    correction['offline_gate_passed']=passed
    correction['scope']='Only observed <=3m/s commands, current calibration. No physical corrected run or closed-loop lap validation.'
    cli.profile_output.parent.mkdir(parents=True,exist_ok=True)
    cli.profile_output.write_text(json.dumps(correction,indent=2)+'\n')
    figure=artifact_dir/'comparison.png'
    fig.suptitle('Same-command comparison. Dashed correction curves are model predictions, NOT corrected real runs.',fontsize=12)
    fig.tight_layout();fig.savefig(figure,dpi=150);plt.close(fig)
    report=dict(
        date='2026-12-03',protocol='Same recorded actuator commands; nominal ST model vs local LiDAR motion. Compensation optimized on first run only.',
        plant_parameter_names=PARAMETER_NAMES,train_plant=pa.tolist(),validation_diagnostic_plant=pb.tolist(),
        identification_train=ifa,identification_validation=ifb,
        compensation_profile=correction,compensation_optimizer=dict(
            nfev=int(result.nfev),cost=float(result.cost),success=bool(result.success)),
        runs=summary,figure=path_label(figure),offline_gate_passed=passed,
        input_sha256={path_label(p):hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in (cli.train_record.resolve(),cli.validation_record.resolve())},
        limitations=[
            'Measured path is short-time LiDAR registration in an initial local frame, not surveyed SLAM/global ground truth.',
            'No measured road-wheel angle. Effective steering/translation slip parameters depend on assumed0.35m wheelbase and0.13m LiDAR offset.',
            'Same-command playback isolates response; it is not autonomous-policy rollout with changed LiDAR and does not establish collision avoidance.',
            'Dashed after-correction trajectories are counterfactual surrogate predictions; no actual corrected drive has been recorded.',
            'Dead time cannot be cancelled causally. Bounded derivative lead only reduces some transient mismatch.',
            'The second run is held out from compensation optimization, but covers the same track/corner; generalization is limited.',
            'Map/LiDAR perception mismatch, battery/current faults and independent frontal stopping are not solved by this response correction.',
            'Several parameters reach search bounds or are weakly identifiable; do not treat this as completed physical calibration.',
            'Production defaults remain uncorrected; explicit profile argument enables the experimental correction.'])
    cli.output.parent.mkdir(parents=True,exist_ok=True)
    cli.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if not passed:
        raise RuntimeError('Held-out gate failed; profile is not eligible for runtime use')


if __name__=='__main__':
    main()
