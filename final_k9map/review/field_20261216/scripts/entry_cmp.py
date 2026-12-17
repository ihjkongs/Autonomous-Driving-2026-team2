"""First bend, every pass anchored at s = 5.5 (read only): top wheel speed on the straight, wheel / scan-matched forward speed / lateral place at s 5.5, how hard the wheel gained speed, and the same 0.6-0.9 s later."""
import sys, os, numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
S='/tmp/claude-1000/s/723778740543/scratchpad'
for a in sys.argv[1:]:
    n,b,npz,tmax=a.split('='); d=F.load(os.path.expanduser('~/projects/drive_final_')+b); z=d['scan_t'][0]; A=np.load(S+'/'+npz)['A']; ok=(A[:,6]<.045)
    I=np.flatnonzero(ok&(A[:,1]>5.2)&(A[:,1]<6.4)&(A[:,10]>4)); T=[]
    for i in I:
        if (not T or A[i,0]-T[-1]>4) and A[i,0]<float(tmax): T.append(A[i,0])
    w=lambda x:np.interp(x,d['odom_t']-z,d['odom_v']); cm=lambda x:np.interp(x,d['drive_t']-z,d['drive'][:,1]); st=lambda x:np.interp(x,d['drive_t']-z,d['drive'][:,0]); G=d['scan_t']-z
    print('== %s'%n)
    for t in T:
        i=np.argmin(abs(A[:,0]-t)); g=np.arange(t-2.2,t+.1,.02); W=w(g); k=int(np.argmax(W)); up=[(g[j]) for j in range(len(g)) if W[j]>=4.5]; a0=next((x for x in g if w(x)>=4.5),np.nan); a1=next((x for x in g if w(x)>=6.),np.nan)
        # scan-matched speed around s 5.5 and in the bend
        m=[np.argmin(abs(G-x)) for x in (t-.05,t+.55,t+.75)]; fv=[]
        for q in m:
            lo,hi=max(q-8,0),q+10; e={k_:(v[lo:hi] if k_ in('scan','scan_t') else v) for k_,v in d.items()}
            try: o=F.icp_rates(e); fv.append(np.nanmedian(o[2]))
            except Exception as ex: fv.append(np.nan)
        j=(A[:,0]>t+.3)&(A[:,0]<t+1.3); c=A[j,7].min()*100 if j.any() else np.nan
        print('  t %6.1f s %.1f lat %+.2f | straight top wheel %.2f (cmd %.2f), 4.5->6.0 m/s in %s s | at s 5.5: wheel %.2f forward %.2f cmd %.2f | +0.6 s: wheel %.2f forward %.2f | +0.8 s: wheel %.2f forward %.2f steer %+.2f | clearance %.1f cm'%(t,A[i,1],A[i,2],W[k],cm(g).max(),'%.2f'%(a1-a0) if a1==a1 and a0==a0 and a0>g[0]+.03 else '-',w(t),fv[0],cm(t),w(t+.6),fv[1],w(t+.8),fv[2],st(t+.8),c))
