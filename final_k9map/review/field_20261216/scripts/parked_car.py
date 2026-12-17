"""Second hairpin exit: outline in the R19s limit 6 drive (segment 1, segment 2, last lap) against other drives of the same wall layout (read only)."""
import sys,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
from scipy.spatial import cKDTree
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S='/tmp/claude-1000/s/723778740543/scratchpad/'; P='/home/jiwon/projects/drive_final_'; C0=np.array([-15.68,1.29]); C={}
def pts(b,n,a,e):
    if b not in C: C[b]=(F.load(P+b),np.load(S+n+'.npz')['A'])
    d,A=C[b]; st=d['scan_t']-d['scan_t'][0]; m=d['scan'].shape[1]; ang=np.linspace(-2.35,2.35,m); o=[]; tr=[]
    for r in A[(A[:,0]>a)&(A[:,0]<e)&(A[:,6]<.035)&(np.hypot(A[:,3]-C0[0],A[:,4]-C0[1])<2.6)]:
        q=d['scan'][np.argmin(abs(st-r[0]))]; k=(q>.05)&(q<2.5); c=ang[k]+r[5]; o.append(np.c_[r[3]+q[k]*np.cos(c),r[4]+q[k]*np.sin(c)]); tr.append(r[3:5])
    return np.concatenate(o),np.array(tr)
L6='R19s_cson_limit6_a4_d7_cpu_20261217_110809'

B=np.concatenate([pts('R21_cson_limit6_a4_d7_cpu_20261217_105203','r21_L6b',27,76)[0],pts(L6,'r19s_L6',10,41)[0],pts('R19s_cson_limit7_a4_d7_cpu_20261217_111228','r19s_L7',64,98)[0]]); b=cKDTree(B)
box=lambda p:p[(p[:,0]>-16.1)&(p[:,0]<-15.1)&(p[:,1]>1.0)&(p[:,1]<1.7)]
print('no-car drives: points in the box above y 1.22:',(box(B)[:,1]>1.22).sum(),'of',len(box(B)))
fig,ax=plt.subplots(2,3,figsize=(20,13)); ax=ax.ravel(); N=0
for n,a,e in (('lap 1',137,141.5),('lap 2',148.9,153.3),('lap 3',160.7,165),('lap 4',172.6,177),('lap 5',184.5,189),('lap 6',196.6,199.35)):
    try: p,tr=pts(L6,'r19s_L6',a,e)
    except ValueError: print(n,'no frames'); continue
    q=box(p); d_=b.query(q)[0]; new=q[d_>.06]; top=np.percentile(q[:,1],99) if len(q) else np.nan
    d,A=C[L6]; st=d['scan_t']-d['scan_t'][0]; first=None
    print('%s frames %d | box points %d, >6 cm beyond the empty-track outline %d%s | outermost y %.2f | closest LiDAR distance to (-15.65,1.35) %.2f m'%(n,len(tr),len(q),len(new),'' if len(new)<8 else ' (x %.2f..%.2f, y %.2f..%.2f)'%(*np.percentile(new[:,0],(3,97)),*np.percentile(new[:,1],(3,97))),top,np.hypot(*(tr-[-15.65,1.35]).T).min()))
    a_=ax[N]; N+=1; a_.plot(*B[::3].T,'.',c='#9aa5b1',ms=2); a_.plot(*p.T,'.',c='#2a78d6',ms=3); a_.plot(*new.T,'.',c='#d03b3b',ms=5); a_.plot(*tr.T,'.-k',ms=5); a_.set_xlim(-17.8,-13.8); a_.set_ylim(-.9,2.6); a_.set_aspect('equal'); a_.grid(alpha=.3); a_.set_title(n)
plt.tight_layout(); plt.savefig(S+'decel/parked3.png',dpi=60)
