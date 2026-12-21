"""Additional observation stress, isolated from the historical ResponseSim.

Rolling acquisition uses the recorded 18.75 ms scan duration and constant twist
within a scan. Missing returns replay observed masks at an unrelated phase: a
stress hypothesis, not an identified sensor failure mechanism or a digital twin.
"""
from collections import deque
from pathlib import Path
import numpy as np
from numba import njit
from f1tenth_gym.envs.laser_models import trace_ray
from utils.clearance_rl import ClearanceEnvironment


@njit(cache=True)
def rolling_ranges(state,n,fov,theta_dis,sines,cosines,eps,ox,oy,oc,os,height,width,resolution,distance_map,max_range,duration):
    result=np.empty(n)
    v=state[3];omega=state[5];beta=state[6];yaw=state[4]
    for i in range(n):
        dt=duration*(i/(n-1)-1.)
        angle=yaw+omega*dt
        if abs(omega)>1e-6:
            x=state[0]+v/omega*(np.sin(angle+beta)-np.sin(yaw+beta))
            y=state[1]-v/omega*(np.cos(angle+beta)-np.cos(yaw+beta))
        else:
            x=state[0]+v*np.cos(yaw+beta)*dt;y=state[1]+v*np.sin(yaw+beta)*dt
        x+=.13*np.cos(angle);y+=.13*np.sin(angle)
        theta=theta_dis*(angle-fov/2.+fov*i/(n-1))/(2*np.pi)%theta_dis
        result[i]=trace_ray(x,y,theta,sines,cosines,eps,ox,oy,oc,os,height,width,resolution,distance_map,max_range)
    return result


class ObservationStressEnvironment(ClearanceEnvironment):
    def __init__(self,geometry,mask_file,max_steps=24000):
        super().__init__(geometry,max_steps=max_steps)
        data=np.load(mask_file)
        self.missing=np.asarray(data['missing'],dtype=bool) if 'missing' in data.files else np.asarray(data['obs']>=29.99)
        self.sensor_rng=None
        self.sensor_active=False

    def sensor_scan(self):
        c=self.car;s=c.scan_simulator
        scan=rolling_ranges(c.state,s.num_beams,s.fov,s.theta_dis,s.sines,s.cosines,s.eps,
            s.orig_x,s.orig_y,s.orig_c,s.orig_s,s.map_height,s.map_width,s.map_resolution,s.dt,s.max_range,.01875)
        scan+=self.sensor_rng.normal(0.,.008,len(scan))
        mask=self.missing[(self.mask_start+self.steps)%len(self.missing)]
        scan[mask]=30.
        return np.clip(scan,0.,30.).astype(np.float32)

    def reset(self,seed,parameters,laps=2,jitter=True,noise=0.):
        self.sensor_active=False
        super().reset(seed,parameters,laps,jitter,noise)
        self.sensor_rng=np.random.RandomState(seed+71809)
        self.mask_start=int(self.sensor_rng.randint(len(self.missing)))
        self.sensor_active=True
        scan=self.sensor_scan()
        self.history=deque([scan.copy() for _ in range(4)],maxlen=4)
        return self.observation()

    def scan(self,raw):
        # Corrupt actor observations only. Native TTC and physical body collision
        # checks must never use a rolling or missing-return observation as truth.
        if self.sensor_active:return self.sensor_scan()
        return super().scan(raw)
