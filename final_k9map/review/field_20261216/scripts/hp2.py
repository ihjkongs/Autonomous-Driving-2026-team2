import sys,os,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
b,n=sys.argv[1:3]; seg=[tuple(map(float,x.split('-'))) for x in sys.argv[3:]]
d=F.load('/home/jiwon/projects/'+b); z=d['scan_t'][0]; A=np.load(n+'.npz')['A']; t,s=A[:,0],A[:,1]
for a,e in seg:
    last=-9
    for i in range(1,len(t)):
        if a<t[i]<e and s[i-1]<31<=s[i]<33 and t[i]-last>5:
            last=t[i]; j=(t>=t[i])&(t<t[i]+4.2); B=A[j]; o=[]
            for q in (32,34,34.7,35.5,36.3,37.1,37.9,38.6,39.5):
                k=np.argmin(abs(B[:,1]-q)); r=B[k]; o.append('  -  ' if abs(r[1]-q)>.4 else 's%.1f w%.1f c%.1f st%+.2f lat%+.2f y%3.0f %2.0f%s'%(q,r[10],r[11],r[12],r[2],np.degrees(r[5])%360,r[7]*100,'L' if r[8]>0 else 'R'))
            print('t %.1f dur to s40 %.1f | '%(t[i],(B[np.argmin(abs(B[:,1]-40)),0]-t[i]))+' | '.join(o))
# turning at full steer per 12 s window
k=np.ones(len(d['scan_t']),bool); T,w,vx=F.icp_rates(d)[:3]; T=T-z if T[0]>1e6 else T; f=lambda x:np.interp(T-x,d['drive_t']-z,d['drive'][:,0]); u=np.minimum(np.minimum(f(.1),f(.15)),f(.2)); od=np.interp(T,d['odom_t']-z,d['odom_v'])
for a,e in seg:
    for x in np.arange(a+2,e-6,11.8):
        m=(T>=x)&(T<x+11.8)&np.isfinite(w)&(u>.40); lo=m&(vx>1.3)&(vx<2.4); hi=m&(vx>3.2)&(vx<4.6); st=(T>=x)&(T<x+11.8)&np.isfinite(vx)&(od>4.8)&(abs(f(.1))<.2)
        g=lambda q:'%.2f (n %d)'%(np.median((w/vx)[q]),q.sum()) if q.sum()>3 else '-'
        print('  %.0f-%.0f s | curvature at full left steer: 1.3-2.4 m/s %s, 3.2-4.6 m/s %s | forward/wheel on straights %s'%(x,x+11.8,g(lo),g(hi),'%.3f'%np.median(vx[st]/od[st]) if st.sum()>5 else '-'))
