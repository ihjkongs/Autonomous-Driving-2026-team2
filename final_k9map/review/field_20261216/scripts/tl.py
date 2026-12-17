import sys,os,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
b,n,t0,t1,st=sys.argv[1:6]; d=F.load('/home/jiwon/projects/'+b); z=d['scan_t'][0]; A=np.load(n+'.npz')['A']; c=F.GB.connect(d['db']); P=F.GB.rows(c,'/agent/prediction'); pt=np.array([x[0] for x in P])*1e-9-z; p=np.array([F.FB.parse_drive(bytes(x)) for _,x in P]).reshape(-1,2)
S=d['scan_t']-z; n_=d['scan'].shape[1]; ang=np.degrees(np.linspace(-1,1,n_)*F.__dict__.get('HALF',2.356))
for t in np.arange(float(t0),float(t1),float(st)):
    r=A[np.argmin(abs(A[:,0]-t))]; i=np.argmin(abs(S-t)); s=d['scan'][i]; f=lambda a,b:np.nanmin(np.where((ang>=a)&(ang<b)&(s>.02),s,np.nan))
    print('t %6.2f s %4.1f lat %+.2f yaw %4.0f | model v %.2f st %+.2f | cmd %.2f st %+.2f | wheel %.2f | clr %5.1f cm %s x %+.2f | lidar R %.2f FR %.2f F %.2f FL %.2f L %.2f'%(t,r[1],r[2],np.degrees(r[5])%360,np.interp(t,pt,p[:,1]),np.interp(t,pt,p[:,0]),np.interp(t,d['drive_t']-z,d['drive'][:,1]),np.interp(t,d['drive_t']-z,d['drive'][:,0]),np.interp(t,d['odom_t']-z,d['odom_v']),r[7]*100,'L' if r[8]>0 else 'R',r[9],f(-100,-60),f(-60,-20),f(-15,15),f(20,60),f(60,100)))
