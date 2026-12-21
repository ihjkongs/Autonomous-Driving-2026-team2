"""Moving exit-state tests; synthetic perturbations, not reconstructed ground truth."""
from collections import deque
from pathlib import Path
import json
import numpy as np


def install_snapshot(env,runner,spec):
    """Prime a consistent constant-twist scan/command history before the exit."""
    state=env.car.state
    x,y,yaw,velocity,delta=spec
    omega=velocity*np.tan(delta)/.35
    beta=env.parameters[11]*delta+env.parameters[12]
    command=float(np.clip((delta-env.parameters[1])/env.parameters[0],-.48,.48))
    speed=float(np.clip((velocity-env.parameters[6])/env.parameters[5],0,8))
    scan=None;runner.reset()
    for t in np.arange(-.375,.001,.025):
        theta=yaw+omega*t
        if abs(omega)>1e-8:
            px=x+velocity/omega*(np.sin(theta+beta)-np.sin(yaw+beta))
            py=y-velocity/omega*(np.cos(theta+beta)-np.cos(yaw+beta))
        else:px=x+velocity*np.cos(yaw+beta)*t;py=y+velocity*np.sin(yaw+beta)*t
        state[:]=[px,py,delta,velocity,theta,omega,beta]
        if getattr(env,'sensor_active',False):scan=env.sensor_scan()
        else:
            origin=np.r_[state[:2]+.13*np.array([np.cos(theta),np.sin(theta)]),theta]
            scan=env.car.scan_simulator.scan(origin,None).astype(np.float32)
        runner.record_command(command,speed)
        runner.predict(scan,float(t))
    # At t=0 this scan is already in the runner history; evaluation receives
    # the same scan after .025 s, while plant motion begins from this state.
    runner.last_time=-.025
    runner.record_command(command,speed)
    env.response.time=0.
    times=np.linspace(-.5,0,21).tolist()
    env.response.history_t=deque(times,maxlen=100)
    env.response.history_s=deque([command]*len(times),maxlen=100)
    env.response.history_v=deque([speed]*len(times),maxlen=100)
    env.previous=np.array([command/.48,speed/4.-1.],np.float32)
    env.history=deque([scan.copy() for _ in range(4)],maxlen=4)
    env.previous_s=env.position();env.progress=0.;env.steps=0;env.trace=[]
    env.minimum=float(env.geometry.distance([state[:2]],[state[4]])[0])
    if env.minimum<.01:raise ValueError('Synthetic initial body overlaps or nearly touches wall')
    env.initial_pose=state[:5].tolist()
    return env.observation()


def evaluate(job):
    import evaluate_clearance_speed_caps as e
    file,digest,seed,params,cap,laps,spec=job
    old_reset=e.ENV.reset
    def reset(*args,**kwargs):
        old_reset(*args,**kwargs)
        return install_snapshot(e.ENV,e.RUNNERS[file],spec)
    e.ENV.reset=reset
    try:
        row=e.evaluate_episode((file,digest,seed,params,cap,laps))
        row['synthetic_moving_exit_state']=spec
        return row
    finally:e.ENV.reset=old_reset
