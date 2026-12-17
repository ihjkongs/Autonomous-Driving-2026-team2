"""Turning at (nearly) full left steer, speed-matched: curvature = ICP yaw rate / ICP forward speed, by wheel speed bin (read only)."""
import sys, os, numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
for a in sys.argv[1:]:
    n,b,t0,t1=a.split('='); d=F.load(os.path.expanduser('~/projects/drive_final_')+b); z=d['scan_t'][0]; G=d['scan_t']-z; k=(G>float(t0))&(G<float(t1)); e={x:(v[k] if x in('scan','scan_t') else v) for x,v in d.items()}
    t,w,vx=F.icp_rates(e)[:3]; t=t-z if t[0]>1e6 else t; f=lambda dt:np.interp(t-dt,d['drive_t']-z,d['drive'][:,0]); u=np.minimum(np.minimum(f(.1),f(.15)),f(.2)); c=w/vx; o=[]
    for lo,hi in ((2.5,3.2),(3.2,3.8),(3.8,4.4),(4.4,5.2)):
        m=np.isfinite(c)&(u>.40)&(vx>=lo)&(vx<hi); o.append('%.1f-%.1f: %s (n %d)'%(lo,hi,'%.2f [%.2f %.2f] lat acc %.1f'%(np.median(c[m]),*np.percentile(c[m],[25,75]),np.median((w*vx)[m])) if m.sum()>4 else ' - ',m.sum()))
    print('%-16s curvature at steer>0.40, by forward speed | %s'%(n,' | '.join(o)))
