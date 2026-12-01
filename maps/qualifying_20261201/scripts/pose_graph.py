import os
from pathlib import Path
import json,time,argparse
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import lil_matrix, coo_matrix
from scipy.optimize import least_squares
root=Path(os.environ['F1_MAPPING_WORKDIR'])

def wrap(x):return (x+np.pi)%(2*np.pi)-np.pi

def cloud(rr,angles,v=0,omega=0):
 # Convert the rolling scan to a mid-scan lidar frame, using odometry only as
 # an approximate short-time motion prior (not a fixed global trajectory).
 dt=np.arange(len(rr))*1.736111516947858e-5-.009375
 xy=np.c_[rr*np.cos(angles)+.13,rr*np.sin(angles)];a=omega*dt;co=np.cos(a);si=np.sin(a)
 xx=co*xy[:,0]-si*xy[:,1]+v*dt-.13;yy=si*xy[:,0]+co*xy[:,1];xy=np.c_[xx,yy]
 tangent=np.roll(xy,-2,axis=0)-np.roll(xy,2,axis=0);length=np.linalg.norm(tangent,axis=1);norm=np.c_[-tangent[:,1],tangent[:,0]]/np.maximum(length[:,None],1e-6)
 valid=np.isfinite(xy).all(axis=1)&(rr>.15)&(rr<8)&(length>.012)&(length<.5)&(np.abs(angles)<2.2);valid[:2]=False;valid[-2:]=False
 return xy[valid][::2],norm[valid][::2]

def icp(ref,norm,cur,prior,maxdist=.4,iterations=18):
 tree=cKDTree(ref);pose=np.array(prior,dtype=float);last_rmse=1
 for _ in range(iterations):
  co,si=np.cos(pose[2]),np.sin(pose[2]);rot=np.array([[co,-si],[si,co]]);q=cur@rot.T;p=q+pose[:2];dd,idx=tree.query(p);n=norm[idx];error=np.sum(n*(p-ref[idx]),axis=1);keep=(dd<maxdist)&(np.abs(error)<.2)
  if keep.sum()<50:return None
  J=np.c_[n[:,0],n[:,1],-n[:,0]*q[:,1]+n[:,1]*q[:,0]];w=np.minimum(1,.025/np.maximum(np.abs(error),1e-6));A=J[keep]*np.sqrt(w[keep,None]);b=-error[keep]*np.sqrt(w[keep]);prior_w=np.diag([.03,.03,.01]);H=A.T@A+prior_w;g=A.T@b-prior_w@(pose-prior);delta=np.linalg.solve(H,g);delta[:2]=np.clip(delta[:2],-.15,.15);delta[2]=np.clip(delta[2],-.12,.12);pose+=delta
  if np.linalg.norm(delta)<1e-5:break
 return pose,float(np.sqrt(np.mean(error[keep]**2))),float(keep.sum()/len(cur)),float(np.linalg.cond(H))

def compose(a,b):
 c,s=np.cos(a[2]),np.sin(a[2]);return np.array([a[0]+c*b[0]-s*b[1],a[1]+s*b[0]+c*b[1],a[2]+b[2]])
def relative(a,b):
 c,s=np.cos(a[2]),np.sin(a[2]);d=b[:2]-a[:2];return np.array([c*d[0]+s*d[1],-s*d[0]+c*d[1],wrap(b[2]-a[2])])

def build():
 z=np.load(root/'extracted.npz');rr=z['ranges'];tt=z['t'];o=z['odom'];v=np.maximum(0,np.interp(tt,z['core'][:,0],z['core'][:,1]/3350));yaw=np.interp(tt,o[:,0],np.unwrap(2*np.arctan2(o[:,6],o[:,7])));omega=np.interp(tt,o[:,0],o[:,-1]);drive=z['drive'];di=np.clip(np.searchsorted(drive[:,0],tt,side='right')-1,0,len(drive)-1);active=(drive[di,2]>.05)&(tt-drive[di,0]<.3);sel=np.flatnonzero(active)[::4];angles=np.linspace(-np.pi*.75,np.pi*.75,rr.shape[1]);clouds=[cloud(rr[i],angles,v[i],omega[i]) for i in sel];travel=np.r_[0,np.cumsum((v[1:]+v[:-1])*.5*np.diff(tt))];poses=[np.zeros(3)];edges=[];quality=[];tic=time.monotonic()
 for k in range(1,len(sel)):
  i,j=sel[k-1],sel[k];dx=travel[j]-travel[i];dyaw=wrap(yaw[j]-yaw[i]);prior=np.array([dx*np.cos(dyaw/2)+.13*(np.cos(dyaw)-1),dx*np.sin(dyaw/2)+.13*np.sin(dyaw),dyaw]);ref,n=clouds[k-1];cur,_=clouds[k];res=icp(ref,n,cur,prior)
  if res is None or res[1]>.09 or res[2]<.5:rel=prior;rmse=.1;overlap=0
  else:rel,rmse,overlap,cond=res
  poses.append(compose(poses[-1],rel));edges.append([k-1,k,*rel]);quality.append([rmse,overlap])
  if k%1000==0:print('odom',k,'pose',np.round(poses[-1],2),'sec',round(time.monotonic()-tic,1),flush=True)
 np.savez_compressed(root/'icp_odometry.npz',sel=sel,t=tt[sel],poses=np.array(poses),edges=np.array(edges),quality=np.array(quality));print('DONE odom',len(poses),'sec',time.monotonic()-tic,flush=True)
 return z,clouds

def optimize(poses,edges,loops,name):
 n=len(poses);ee=np.array(edges+loops);ii=ee[:,0].astype(int);jj=ee[:,1].astype(int);measurement=ee[:,2:5];weights=np.tile([1/.025,1/.025,1/.012],(len(ee),1));weights[len(edges):]=[1/.04,1/.04,1/.02];fixed=poses[0].copy()
 def residual(x):
  pp=np.vstack([fixed,x.reshape(-1,3)]);a=pp[ii];b=pp[jj];d=b[:,:2]-a[:,:2];co=np.cos(a[:,2]);si=np.sin(a[:,2]);pred=np.c_[co*d[:,0]+si*d[:,1],-si*d[:,0]+co*d[:,1],wrap(b[:,2]-a[:,2])];err=pred-measurement;err[:,2]=wrap(err[:,2]);return (err*weights).reshape(-1)
 def jacobian(x):
  pp=np.vstack([fixed,x.reshape(-1,3)]);a=pp[ii];b=pp[jj];d=b[:,:2]-a[:,:2];co=np.cos(a[:,2]);si=np.sin(a[:,2]);px=co*d[:,0]+si*d[:,1];py=-si*d[:,0]+co*d[:,1];row=[];col=[];val=[]
  for node,derivatives in [(ii,[(0,0,-co),(0,1,-si),(0,2,py),(1,0,si),(1,1,-co),(1,2,-px),(2,2,-np.ones(len(ii)))]),(jj,[(0,0,co),(0,1,si),(1,0,-si),(1,1,co),(2,2,np.ones(len(ii)))])]:
   keep=node>0;ek=np.flatnonzero(keep)
   for rr,cc,v in derivatives:
    row.extend((ek*3+rr).tolist());col.extend(((node[keep]-1)*3+cc).tolist());val.extend((v[keep]*weights[keep,rr]).tolist())
  return coo_matrix((val,(row,col)),shape=(len(ee)*3,(n-1)*3)).tocsr()
 tic=time.monotonic();fit=least_squares(residual,poses[1:].reshape(-1),jac=jacobian,loss='linear' if name=='anchor_graph' else 'huber',f_scale=2,max_nfev=100,ftol=1e-7,xtol=1e-8,x_scale='jac',tr_options={'atol':1e-10,'btol':1e-10,'maxiter':1000},verbose=0)
 pp=np.vstack([fixed,fit.x.reshape(-1,3)]);np.save(root/(name+'_poses.npy'),pp);print('optimized',name,'nfev',fit.nfev,'cost',fit.cost,'optimality',fit.optimality,'sec',time.monotonic()-tic,flush=True);return pp,{'cost':float(fit.cost),'nfev':fit.nfev,'success':bool(fit.success),'message':fit.message,'max_loop_translation_residual_m':float(np.max(np.linalg.norm(residual(fit.x).reshape(-1,3)[len(edges):,:2]*.04,axis=1)))}

def main():
 if not (root/'icp_odometry.npz').exists():z,clouds=build()
 else:z=np.load(root/'extracted.npz');clouds=None
 d=np.load(root/'icp_odometry.npz');sel=d['sel'];tt=d['t'];poses=d['poses'];edges=d['edges'].tolist();s=json.loads((root/'extraction_summary.json').read_text());anchors=[int(np.argmin(abs(tt-(x[0]+.4)))) for x in s['status_events'] if x[1]=='turning'];r=z['ranges'];angles=np.linspace(-np.pi*.75,np.pi*.75,r.shape[1]);od=z['odom'];v=np.maximum(0,np.interp(tt,z['core'][:,0],z['core'][:,1]/3350));w=np.interp(tt,od[:,0],od[:,-1])
 if clouds is None:clouds=[cloud(r[i],angles,v[k],w[k]) for k,i in enumerate(sel)]
 loops=[];matches=[]
 a=anchors[0];ref,n=clouds[a]
 for b in anchors[1:]:
  res=icp(ref,n,clouds[b][0],np.zeros(3),maxdist=.7,iterations=45)
  if res is None:continue
  rel,rmse,overlap,cond=res;accepted=rmse<.055 and overlap>.65 and np.linalg.norm(rel[:2])<1 and abs(rel[2])<.5;matches.append({'a':a,'b':b,'time_a':float(tt[a]),'time_b':float(tt[b]),'relative':rel.tolist(),'rmse':rmse,'overlap':overlap,'accepted':bool(accepted)})
  if accepted:loops.append([a,b,*rel])
 print('anchor matches',json.dumps(matches),flush=True)
 pp,info=optimize(poses,edges,loops,'anchor_graph');(root/'anchor_graph.json').write_text(json.dumps({'anchors':anchors,'matches':matches,'optimization':info,'loops':loops},indent=2))
 # Match additional cross-lap poses nominated by optimized proximity and heading.
 tree=cKDTree(pp[:,:2]);additional=[];attempted=0
 for b in range(0,len(pp),8):
  neighbors=tree.query_ball_point(pp[b,:2],.6);candidates=[a for a in neighbors if tt[b]-tt[a]>25 and abs(wrap(pp[b,2]-pp[a,2]))<.35]
  if not candidates:continue
  a=min(candidates,key=lambda a:np.linalg.norm(pp[a,:2]-pp[b,:2]));attempted+=1;res=icp(*clouds[a],clouds[b][0],relative(pp[a],pp[b]),maxdist=.35,iterations=25)
  if res is None:continue
  rel,rmse,overlap,cond=res
  if rmse<.04 and overlap>.70 and cond<500:additional.append([a,b,*rel])
 print('additional loops',len(additional),'attempts',attempted,flush=True)
 final,info2=optimize(pp,edges,loops+additional,'final_graph');(root/'final_graph.json').write_text(json.dumps({'anchor_matches':matches,'additional_loops':len(additional),'attempted_loops':attempted,'optimization':info2,'loops':loops+additional},indent=2))
if __name__=='__main__':main()
