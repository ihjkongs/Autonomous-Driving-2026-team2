"""Causal straight-exit candidates. Frozen CNN; all runtime inputs are LiDAR/commands.

Map coordinates and reference trajectories are deliberately absent. The response
predictor is an uncertain command-based estimate, not a measured vehicle state.
"""
import argparse
import hashlib
import json
from pathlib import Path
from typing import Tuple
import torch
from torch import nn

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_decel6.ts'
SHA='197a5bb0f080ea4675d0137d3b8d4e7a936cfaf56be92df29a6ebaf69f146b56'


class ExitPolicy(nn.Module):
    def __init__(self, source, blend: float, preview: float, boost: float, auxiliary_blend: float,
                 motion_feedback: float=0., persistence: float=.035, envelope:float=0.,straight_acceleration:float=3.,braking_preview:float=0.,release_fast:bool=False,path_consensus:bool=False,normal_acceleration:float=3.):
        super().__init__()
        self.base=source.base
        self.blend=blend;self.preview=preview;self.boost=boost
        self.auxiliary_blend=auxiliary_blend
        self.motion_feedback=motion_feedback;self.persistence=persistence
        self.envelope=envelope
        self.straight_acceleration=straight_acceleration
        self.normal_acceleration=normal_acceleration
        self.braking_preview=braking_preview
        self.release_fast=release_fast
        self.path_consensus=path_consensus
        angles=torch.linspace(-2.35,2.35,1080)
        self.register_buffer('cosines',angles.cos());self.register_buffer('sines',angles.sin())

    def line(self,x:torch.Tensor,y:torch.Tensor,w:torch.Tensor):
        original=w
        a=torch.zeros_like(x[:,0]);b=a
        for _ in range(3):
            n=w.sum(-1).clamp_min(1.)
            mx=(w*x).sum(-1)/n;my=(w*y).sum(-1)/n
            vx=(w*(x-mx[:,None])**2).sum(-1)/n
            a=((w*(x-mx[:,None])*(y-my[:,None])).sum(-1)/n)/(vx+.001)
            b=my-a*mx
            error=abs(y-a[:,None]*x-b[:,None])
            w=original*(.10/error.clamp_min(.10))
        n=w.sum(-1).clamp_min(1.)
        error=((w*(y-a[:,None]*x-b[:,None])**2).sum(-1)/n).sqrt()
        spread=((w*(x-(w*x).sum(-1)[:,None]/n[:,None])**2).sum(-1)/n).sqrt()
        quality=((.17-error)/.08).clamp(0.,1.)*((spread-.45)/.30).clamp(0.,1.)
        quality=quality*((original.sum(-1)-12.)/20.).clamp(0.,1.)
        return a,b,quality

    @torch.jit.export
    def geometry(self,scan:torch.Tensor):
        x=scan*self.cosines+.13;y=scan*self.sines
        common=(x>.4)&(x<4.5)&(scan<29.9)&(scan>.05)
        left=(common&(y>.20)&(y<2.5)).to(scan.dtype)
        right=(common&(y<-.20)&(y> -2.5)).to(scan.dtype)
        la,lb,lq=self.line(x,y,left);ra,rb,rq=self.line(x,y,right)
        a=(la+ra)*.5;b=(lb+rb)*.5;width=(lb-rb)/(1+a*a).sqrt()
        quality=lq*rq*((.15-abs(la-ra))/.10).clamp(0.,1.)
        quality*=((width-.55)/.20).clamp(0.,1.)*((2.8-width)/.5).clamp(0.,1.)
        quality*=((.7-abs(torch.atan(a)))/.2).clamp(0.,1.)
        # Both walls must leave space for a 0.29 m wide vehicle.
        quality*=((torch.minimum(lb,-rb)-.19)/.10).clamp(0.,1.)
        return a,b,quality,width

    @torch.jit.export
    def motion(self,scans:torch.Tensor,velocity:torch.Tensor,omega:torch.Tensor,span:torch.Tensor):
        """Small point-to-line alignment, with a translation prior in ambiguous corridors.

        Returns a quality-gated yaw estimate, not absolute map localization.
        Discard overrange returns and depth discontinuities in both scans.
        """
        frame=scans.reshape(-1,4,1080)
        now=frame[:,-1,::6];old=frame[:,0,::3]
        angles=torch.atan2(self.sines,self.cosines)
        sa=angles[::6];ta=angles[::3]
        src=torch.stack([now*sa.cos(),now*sa.sin()],2)
        dst=torch.stack([old*ta.cos(),old*ta.sin()],2)
        tangent=dst.roll(-1,1)-dst.roll(1,1)
        normal=torch.stack([-tangent[:,:,1],tangent[:,:,0]],2)/tangent.square().sum(2,keepdim=True).sqrt().clamp_min(.001)
        valid_old=(old>.10)&(old<20.)&(abs(old.roll(-1,1)-old.roll(1,1))<.35)
        valid_old[:,0]=False;valid_old[:,-1]=False
        valid_now=(now>.10)&(now<20.)
        prior=torch.stack([velocity*span,velocity*span*torch.sin(omega*span*.5),omega*span],1)
        pose=prior.clone();quality=torch.zeros_like(velocity)
        for _ in range(4):
            c=pose[:,2].cos();s=pose[:,2].sin()
            transformed=torch.stack([src[:,:,0]*c[:,None]-src[:,:,1]*s[:,None],
                src[:,:,0]*s[:,None]+src[:,:,1]*c[:,None]],2)
            rotated=transformed.clone();transformed=transformed+pose[:,:2,None].transpose(1,2)
            distances=transformed.square().sum(2)[:,:,None]+dst.square().sum(2)[:,None,:]-2.*torch.bmm(transformed,dst.transpose(1,2))
            distances=distances+((~valid_old).to(distances.dtype)*10000.)[:,None,:]
            nearest,ids=distances.min(2)
            paired=torch.gather(dst,1,ids[:,:,None].expand(-1,-1,2))
            normals=torch.gather(normal,1,ids[:,:,None].expand(-1,-1,2))
            residual=((transformed-paired)*normals).sum(2)
            weight=(valid_now&(nearest<.35**2)).to(residual.dtype)*(.06/abs(residual).clamp_min(.06))
            jac=torch.cat([normals,(-normals[:,:,0]*rotated[:,:,1]+normals[:,:,1]*rotated[:,:,0])[:,:,None]],2)
            count=weight.sum(1).clamp_min(1.)
            regularizer=torch.diag_embed(torch.stack([count*.05,count*.002,count*.003],1))
            hessian=torch.bmm(jac.transpose(1,2),weight[:,:,None]*jac)+regularizer
            rhs=torch.bmm(jac.transpose(1,2),(weight*residual)[:,:,None]).squeeze(2)
            rhs=rhs+torch.bmm(regularizer,(pose-prior)[:,:,None]).squeeze(2)
            update=torch.linalg.solve(hessian,rhs[:,:,None]).squeeze(2).clamp(-.12,.12)
            pose=pose-update
            rmse=((weight*residual.square()).sum(1)/count).sqrt()
            quality=((count-35.)/45.).clamp(0.,1.)*((.09-rmse)/.05).clamp(0.,1.)
            quality*=((.25-abs(pose[:,2]-prior[:,2]))/.12).clamp(0.,1.)
        return (pose[:,2]/span.clamp_min(.01)).clamp(-8.,8.),quality

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        raw,aux=self.base.targets(scans)
        seconds=dt.reshape(-1).clamp(.001,.1)
        old=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        h=hidden[0]
        # Timestamped selected-command history: handles variable callback dt.
        sh=torch.cat([old[:,None],h[:,:16]],1)[:,:16]
        vh=torch.cat([old_v[:,None],h[:,16:32]],1)[:,:16]
        ages=torch.cat([seconds[:,None],h[:,32:48]+seconds[:,None]],1)[:,:16]
        # Integrate a fitted actuator estimate. No /odom yaw is used.
        sw=torch.softmax(-abs(ages-.08655)*120.,dim=1)
        vw=torch.softmax(-abs(ages-.03740)*120.,dim=1)
        effective=h[:,48]+((.90354*(sw*sh).sum(-1)-.02070-h[:,48])/.06128).clamp(-5.77,5.77)*seconds
        velocity=(h[:,49]+((.97623*(vw*vh).sum(-1)-.09591-h[:,49])/.26199).clamp(-5.,3.4468)*seconds).clamp(0.,8.)
        scan=scans.reshape(-1,4,1080)[:,-1].clamp(0.,30.)
        slope,offset,quality,width=self.geometry(scan)
        points=aux[:,:14].reshape(-1,7,2)*5.
        pp=torch.atan(.7*points[:,:,1]/points.square().sum(-1).clamp_min(.04))
        # Learned far-path curvature keeps the corridor controller out of real turns.
        path_gate=((.24-torch.maximum(abs(pp[:,3]),abs(pp[:,4])))/.12).clamp(0.,1.)
        if self.path_consensus:
            # Pure-pursuit steering conflates road curvature with lateral/heading
            # recovery. Instead compare TWO future path tangents with the walls.
            near=points[:,4]-points[:,2];far=points[:,6]-points[:,4]
            phi=torch.atan(slope)
            na=torch.atan2(near[:,1],near[:,0])-phi
            fa=torch.atan2(far[:,1],far[:,0])-phi
            agreement=((.25-torch.maximum(abs(na),abs(fa)))/.13).clamp(0.,1.)
            agreement*=((.25-abs(na-fa))/.13).clamp(0.,1.)
            agreement*=((near[:,0]-.2)/.3).clamp(0.,1.)*((far[:,0]-.4)/.5).clamp(0.,1.)
            indices=(torch.round((phi+2.35)*(1079./4.7)).long()[:,None]+torch.arange(-5,6,device=scan.device)[None,:]).clamp(0,1079)
            ending=torch.gather(scan,1,indices)
            reliable=((ending<29.9).sum(1)>=9)&(ending.sort(1).values[:,5]>3.5)
            path_gate=torch.maximum(path_gate,agreement*reliable.to(scan.dtype))
        quality=quality*path_gate
        # Schmitt-like persistence, with a fast release when geometry vanishes.
        memory=h[:,50]+(quality-h[:,50])*seconds/(seconds+torch.where(quality>h[:,50],.06,self.persistence))
        gate=(memory*quality).clamp(0.,1.)
        if self.persistence>.04:
            # Retain corridor confidence through brief missing-return bursts.
            gate=((memory-.12)/.50).clamp(0.,1.)
            gate*=((front_guard(scan)-1.)/.7).clamp(0.,1.)
        # Predict the pose while steering already sent to the actuator takes effect.
        future_delta=.90354*old-.02070
        mean_delta=(effective+future_delta)*.5
        horizon=self.preview
        estimated_omega=velocity*torch.tan(effective)/.35
        motion_quality=torch.zeros_like(old);observed_omega=estimated_omega
        if self.motion_feedback>0.:
            observed_omega,motion_quality=self.motion(scans,velocity,estimated_omega,ages[:,2].clamp(.01,.3))
        feedback=estimated_omega+(observed_omega-estimated_omega)*motion_quality*self.motion_feedback
        yaw_change=feedback*horizon
        forward=velocity*horizon
        lateral=forward*torch.sin(.2508*mean_delta+yaw_change*.5)
        heading=torch.atan(slope)-yaw_change
        future_offset=(offset+slope*forward-lateral)*torch.cos(torch.atan(slope))
        lookahead=1.25+.12*velocity
        geometric=torch.atan(.7*(future_offset+lookahead*torch.sin(heading))/(lookahead*lookahead+future_offset*future_offset))
        geometric=((geometric+.02070)/.90354).clamp(-.48,.48)
        target=(raw[:,0]*1.12).clamp(-.48,.48)
        if self.envelope>0.:
            # An isolated action-head spike must agree with the independently
            # supervised near-path geometry. No temporal low-pass lag is added.
            near=(pp[:,2:5]*1.12).clamp(-.48,.48)
            low=near.amin(-1)-self.envelope;high=near.amax(-1)+self.envelope
            valid=(points[:,2,0]>.2)&(points[:,3,0]>.1)&(abs(near[:,0]-near[:,2])<.35)
            bounded=torch.maximum(low,torch.minimum(high,target))
            target=torch.where(valid,bounded,target)
        # Auxiliary preview is a separate ablation, not an assumed measurement.
        target=target+(pp[:,3]*1.12-target)*self.auxiliary_blend*path_gate
        target=target+(geometric-target)*(self.blend*gate)
        steering=torch.maximum(old-3.5*seconds,torch.minimum(old+3.5*seconds,target))
        speed=(raw[:,1]*.97).clamp(0.,8.)
        front=scan[:,527:553].amin(-1)
        settled=((.14-abs(heading))/.08).clamp(0.,1.)*((.20-abs(effective))/.12).clamp(0.,1.)
        if self.release_fast:
            settled=((.20-abs(heading))/.10).clamp(0.,1.)*((.20-abs(effective))/.12).clamp(0.,1.)
        speed_gate=gate*settled
        # Acceleration is released only in a geometrically confirmed, aligned corridor.
        safe_speed=(6.*(front-.9).clamp_min(0.)).sqrt().clamp(0.,8.)
        speed=speed+torch.relu(safe_speed-speed)*(self.boost*speed_gate)
        if self.braking_preview>0.:
            # A finite corridor ends at a wall/turn. Reserve distance for response
            # lag and braking before the corner, rather than boosting up to it.
            at=2.7*self.braking_preview
            bound=((at*at+2.8*2.8+5.4*(front-1.4).clamp_min(0.)).sqrt()-at).clamp(0.,8.)
            speed=speed-torch.relu(speed-bound)*gate
        acceleration=self.normal_acceleration+self.boost*gate*((self.straight_acceleration-self.normal_acceleration)*settled-2.5*(1.-settled))
        if self.release_fast:acceleration=self.normal_acceleration+self.boost*gate*(self.straight_acceleration-self.normal_acceleration)*settled
        speed=torch.maximum(old_v-6.*seconds,torch.minimum(old_v+acceleration*seconds,speed))
        new_h=torch.cat([sh,vh,ages,effective[:,None],velocity[:,None],memory[:,None],
            gate[:,None],heading[:,None],geometric[:,None],speed_gate[:,None],width[:,None],
            observed_omega[:,None],motion_quality[:,None],feedback[:,None]],1)
        return torch.stack([steering,speed],1),new_h.unsqueeze(0)


def front_guard(scan:torch.Tensor):
    return scan[:,520:560].amin(-1)


def export(output,blend=0.,preview=0.,boost=0.,auxiliary_blend=0.,motion_feedback=0.,persistence=.035,envelope=0.,cnn_file=None,straight_acceleration=3.,braking_preview=0.,release_fast=False,path_consensus=False,normal_acceleration=3.):
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==SHA
    extra={'metadata.json':''}
    source=torch.jit.load(str(SOURCE),map_location='cpu',_extra_files=extra).eval()
    metadata=json.loads(extra['metadata.json'])
    if cnn_file is not None:source.base.load_state_dict(torch.jit.load(str(cnn_file)).base.state_dict())
    metadata.update(experiment='model24_causal_corridor_exit',hidden_size=59,
        parent_policy_sha256=SHA,retrained=cnn_file is not None,physical_vehicle_validated=False,
        runtime_map=False,runtime_expert=False,
        internal_state='timestamped selected-command history and uncertain actuator estimate; corridor confidence hysteresis',
        experiment_parameters=dict(blend=blend,preview_s=preview,boost=boost,auxiliary_blend=auxiliary_blend,
            motion_feedback=motion_feedback,persistence_s=persistence,path_envelope_rad=envelope,
            neural_source_sha256=hashlib.sha256(Path(cnn_file).read_bytes()).hexdigest() if cnn_file else None,
            aligned_straight_acceleration_mps2=straight_acceleration,braking_preview_s=braking_preview,release_fast=release_fast,path_consensus=path_consensus,normal_acceleration_mps2=normal_acceleration),
        internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=normal_acceleration,deceleration_mps2=6.))
    module=torch.jit.script(ExitPolicy(source,float(blend),float(preview),float(boost),float(auxiliary_blend),float(motion_feedback),float(persistence),float(envelope),float(straight_acceleration),float(braking_preview),bool(release_fast),bool(path_consensus),float(normal_acceleration)).eval())
    output.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(module,str(output),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--blend',type=float,default=0.)
    p.add_argument('--preview',type=float,default=0.)
    p.add_argument('--boost',type=float,default=0.)
    p.add_argument('--auxiliary-blend',type=float,default=0.)
    p.add_argument('--motion-feedback',type=float,default=0.)
    p.add_argument('--persistence',type=float,default=.035)
    p.add_argument('--envelope',type=float,default=0.)
    p.add_argument('--cnn-file',type=Path)
    p.add_argument('--straight-acceleration',type=float,default=3.)
    p.add_argument('--braking-preview',type=float,default=0.)
    p.add_argument('--release-fast',action='store_true')
    p.add_argument('--path-consensus',action='store_true')
    p.add_argument('--normal-acceleration',type=float,default=3.)
    a=p.parse_args();export(a.output,a.blend,a.preview,a.boost,a.auxiliary_blend,a.motion_feedback,a.persistence,a.envelope,a.cnn_file,a.straight_acceleration,a.braking_preview,a.release_fast,a.path_consensus,a.normal_acceleration)
    print(a.output,flush=True)
