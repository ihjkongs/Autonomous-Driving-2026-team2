"""Vectorized predictor ablation: separate artifact, reference never modified.

The fitted linear steering/speed lags are solved with precomputed triangular
weights. A total-change slew envelope approximates within-horizon saturation;
this predictor must be evaluated independently of the stepwise version.
"""
import argparse
import hashlib
import json
from pathlib import Path
import torch

from model26_predictive_clearance import PredictiveClearance, REFERENCE, REFERENCE_SHA,validate_options


class VectorizedClearance(PredictiveClearance):
    def __init__(self, original, margin: float = .18, horizon: float = .35,
                 steering_cost: float = .015, extra_delay: float = 0.):
        super().__init__(original, margin, horizon, 1., steering_cost, 0., extra_delay)
        times=torch.arange(1,10,dtype=torch.float32)*horizon/9.
        steps=torch.arange(9,dtype=torch.float32)
        power=(steps[:,None]-steps[None,:]).clamp_min(0.)
        decay=1.-horizon/(9.*.06128)
        kernel=torch.where(steps[:,None]>=steps[None,:],(1.-decay)*decay**power,torch.zeros_like(power))
        self.register_buffer('times',times)
        self.register_buffer('steering_initial',decay**(steps+1.))
        self.register_buffer('steering_kernel',kernel)

    @torch.jit.export
    def prediction(self, scan: torch.Tensor, state: torch.Tensor,
                   steering: torch.Tensor, speed: torch.Tensor):
        ranges,ray=torch.where((scan>.05)&(scan<29.9),scan,torch.full_like(scan,1000.)).reshape(-1,180,6).min(2)
        angle=self.angles.reshape(180,6).expand(scan.shape[0],-1,-1).gather(2,ray[:,:,None]).squeeze(2)
        px=ranges*angle.cos()+.13;py=ranges*angle.sin();valid=ranges<29.9
        delay=.08655+self.extra_delay
        weights=torch.softmax(-abs(state[:,None,32:48]-(delay-self.times).clamp_min(0.)[None,:,None])*120.,2)
        past=(weights*state[:,None,:16]).sum(2)
        goal=torch.where((self.times<delay)[None,None,:],past[:,None,:],steering[:,:,None])
        goal=.90354*goal-.02070
        initial=state[:,48,None,None]
        delta=initial*self.steering_initial[None,None,:]+torch.matmul(goal,self.steering_kernel.t())
        delta=initial+(delta-initial).clamp(-5.77*self.times[None,None,:],5.77*self.times[None,None,:])
        old_delta=torch.cat([initial.expand(-1,steering.shape[1],1),delta[:,:,:-1]],2)
        middle_delta=(old_delta+delta)*.5
        initial_v=state[:,49,None,None]
        velocity_goal=(.97623*speed-.09591)[:,:,None].clamp_min(0.)
        decay_v=(1.-self.horizon/(9.*.26199))**(self.times/(self.horizon/9.))
        velocity=velocity_goal+(initial_v-velocity_goal)*decay_v[None,None,:]
        velocity=(initial_v+(velocity-initial_v).clamp(-5.*self.times[None,None,:],3.4468*self.times[None,None,:])).clamp(0.,8.)
        old_v=torch.cat([initial_v.expand(-1,steering.shape[1],1),velocity[:,:,:-1]],2)
        middle_v=(old_v+velocity)*.5
        step=self.horizon/9.
        omega=middle_v*torch.tan(middle_delta)/.35
        yaw=(omega*step).cumsum(2)
        direction=yaw-omega*step*.5+.2508*middle_delta
        x=(middle_v*direction.cos()*step).cumsum(2)
        y=(middle_v*direction.sin()*step).cumsum(2)
        ox=px[:,None,None,:]-x[:,:,:,None];oy=py[:,None,None,:]-y[:,:,:,None]
        bx=ox*yaw.cos()[:,:,:,None]+oy*yaw.sin()[:,:,:,None]
        by=-ox*yaw.sin()[:,:,:,None]+oy*yaw.cos()[:,:,:,None]
        dx=abs(bx)-.285;dy=abs(by)-.145
        distance=(dx.clamp_min(0.).square()+dy.clamp_min(0.).square()).sqrt()
        distance=distance+torch.minimum(torch.maximum(dx,dy),torch.zeros_like(dx))
        distance=torch.where(valid[:,None,None,:],distance,torch.full_like(distance,30.))
        gaps=distance.amin(3)
        penalty=((self.margin-gaps).clamp_min(0.)/self.margin).square().mean(2)
        return gaps.amin(2),penalty,valid.sum(1)


def export(output,margin=.18,horizon=.35,steering_cost=.015,extra_delay=0.):
    validate_options(margin,horizon,1.,steering_cost,0.,extra_delay)
    assert hashlib.sha256(REFERENCE.read_bytes()).hexdigest()==REFERENCE_SHA
    extra={'metadata.json':''}
    original=torch.jit.load(str(REFERENCE),map_location='cpu',_extra_files=extra).eval()
    info=json.loads(extra['metadata.json']);info.pop('model_number',None)
    info.update(hidden_size=65,experiment='model26_predictive_clearance_candidate',
        parent_policy_sha256=REFERENCE_SHA,physical_vehicle_validated=False,
        simulation_candidate_only=True,retrained=False,neural_weights_unchanged=True,
        prediction=dict(margin_m=margin,horizon_s=horizon,strength=1.,steering_cost=steering_cost,
            speed_reduction=0.,extra_delay_s=extra_delay,vectorized=True,
            saturation='Total-change envelope, approximate within-horizon rate saturation'),
        prediction_not_a_safety_certificate=True)
    model=torch.jit.script(VectorizedClearance(original,margin,horizon,steering_cost,extra_delay).eval())
    output.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(model,str(output),_extra_files={'metadata.json':json.dumps(info)})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--margin',type=float,default=.18)
    p.add_argument('--horizon',type=float,default=.35)
    p.add_argument('--steering-cost',type=float,default=.015)
    p.add_argument('--extra-delay',type=float,default=0.)
    a=p.parse_args();torch.set_num_threads(1)
    export(a.output,a.margin,a.horizon,a.steering_cost,a.extra_delay)
    print(a.output)
