import sys,os,numpy as np
H='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/review/field_20261216/scripts'; sys.path.insert(0,H); import localize as Z, start_laps as SL, lap_times as LT, field_contact_check as F
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
b,npz=sys.argv[1:3]; A=np.load(npz)['A']; d=F.load('/home/jiwon/projects/'+b); z=d['scan_t'][0]; ot,ov=d['odom_t']-z,d['odom_v']; th=d['amin']+d['inc']*np.arange(d['scan'].shape[1]); st=d['scan_t']-z
fig,ax=plt.subplots(figsize=(15,7)); ys,xs=np.nonzero(Z.occ); ax.plot(xs*Z.RES+Z.OX,ys*Z.RES+Z.OY,',',c='#9aa5b1'); ax.plot(*Z.cl.T,'-',c='#d7dce2')
for q in range(0,51,5): k=np.argmin(abs(Z.S-q)); ax.text(*Z.cl[k],'%d'%q,fontsize=8,color='#52606d')
for i,(l,s) in enumerate(LT.segs(b)):
    R=[Z.loc(d['scan'][np.argmin(abs(st-(l-x)))].astype(float),th) for x in (.1,.5,1.,1.5,2.)]; print('start %d l %.2f: matched s %s lat %s fit %s yaw %s'%(i+1,l,[round(float(r[0]),1) for r in R],[round(float(r[1]),2) for r in R],[round(float(r[3]),3) for r in R],[int(np.degrees(r[2][2]))%360 for r in R])); P=R[0][2]
    ax.plot(P[0],P[1],'o',ms=13,label='start %d (s %.1f)'%(i+1,R[0][0])); ax.arrow(P[0],P[1],.7*np.cos(P[2]),.7*np.sin(P[2]),width=.05)
ax.set_aspect('equal'); ax.legend(); plt.tight_layout(); plt.savefig('decel/starts.png',dpi=70)
