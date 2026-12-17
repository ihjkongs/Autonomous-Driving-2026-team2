"""S-section passes: state at fixed track positions s = 13..23 for each pass (read only). wheel speed, command, steer, lateral, yaw, clearance and side."""
import sys, numpy as np
for a in sys.argv[1:]:
    n,f,t0,t1=a.split('='); z=np.load(f,allow_pickle=True); A=z['A']; A=A[(A[:,0]>float(t0))&(A[:,0]<float(t1))]
    t,s=A[:,0],A[:,1]; print('==',n)
    c=[i for i in range(1,len(s)) if s[i-1]<13<=s[i] and s[i]-s[i-1]<1.5]
    last=-9
    for i in c:
        if t[i]-last<4: continue
        last=t[i]; j=(t>=t[i]-.1)&(t<t[i]+4.5); B=A[j]; o=[]
        for q in (13,14.5,16,17,18,19,20,21,22,23):
            k=np.argmin(abs(B[:,1]-q)); r=B[k]
            o.append('  -  ' if abs(r[1]-q)>.35 else 's%-4g v%.1f cmd%.1f st%+.2f lat%+.2f yaw%4.0f c%3.0f%s'%(q,r[10],r[11],r[12],r[2],np.degrees(r[5])%360,r[7]*100,'L' if r[8]>0 else 'R'))
        print(' t %.1f'%t[i]); print('   '+'\n   '.join(o))
