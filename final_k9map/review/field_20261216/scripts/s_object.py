"""S section left wall: was there an object at the place R21 limit 6 (10:52) and R24q (10:07) touched? (read only) Outline of each drive against R24a L5 10:00 + R19s L6 11:08 (both clean here)."""
import sys,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
from scipy.spatial import cKDTree
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S='/tmp/claude-1000/s/723778740543/scratchpad/'; P='/home/jiwon/projects/drive_final_'; C={}; X0,X1,Y0,Y1=-8.5,-2.,1.,5.
def pts(b,n,a,e):
    if b not in C: C[b]=(F.load(P+b),np.load(S+n+'.npz')['A'])
    d,A=C[b]; st=d['scan_t']-d['scan_t'][0]; m=d['scan'].shape[1]; ang=np.linspace(-2.35,2.35,m); o=[]; tr=[]
    for r in A[(A[:,0]>a)&(A[:,0]<e)&(A[:,6]<.035)&(A[:,3]>X0-1)&(A[:,3]<X1+1)&(A[:,4]>Y0-.5)&(A[:,4]<Y1+1.5)]:
        q=d['scan'][np.argmin(abs(st-r[0]))]; k=(q>.05)&(q<2.5); c=ang[k]+r[5]; o.append(np.c_[r[3]+q[k]*np.cos(c),r[4]+q[k]*np.sin(c)]); tr.append(r[3:5])
    if not o: return np.zeros((0,2)),np.zeros((0,2))
    p=np.concatenate(o); return p[(p[:,0]>X0)&(p[:,0]<X1)&(p[:,1]>Y0)&(p[:,1]<Y1)],np.array(tr)
B=np.concatenate([pts('R24a_cson_limit5_a4_d7_cpu_20261217_100044','r24a_L5',36,90)[0],pts('R19s_cson_limit6_a4_d7_cpu_20261217_110809','r19s_L6',10,195)[0]]); b=cKDTree(B)
D=[('R24q 10:07',pts('R24q_cson_limit6_a4_d7_cpu_20261217_100700','r24q_L6',10,88)),('R21 10:52 laps before 60 s',pts('R21_cson_limit6_a4_d7_cpu_20261217_105203','r21_L6b',27,60)),('R21 10:52 after 60 s',pts('R21_cson_limit6_a4_d7_cpu_20261217_105203','r21_L6b',60,77)),('R19s L7 11:12',pts('R19s_cson_limit7_a4_d7_cpu_20261217_111228','r19s_L7',64,98))]
fig,ax=plt.subplots(2,2,figsize=(20,13)); ax=ax.ravel()
for a,(n,(p,tr)) in zip(ax,D):
    e=b.query(p)[0]; new=p[e>.08]; print('%-28s frames %d points %d | > 8 cm from the clean outline: %d (%.2f%%)'%(n,len(tr),len(p),len(new),100*len(new)/max(len(p),1)))
    if len(new):
        g=np.floor(new/.4).astype(int); u,c=np.unique(g,axis=0,return_counts=True); print('    clusters (0.4 m cells, n>=15):',' '.join('x%.1f y%.1f n%d'%(*(v*.4+.2),k) for v,k in zip(u,c) if k>=15))
    a.plot(*B[::4].T,'.',c='#9aa5b1',ms=2); a.plot(*p.T,'.',c='#2a78d6',ms=2); a.plot(*new.T,'.',c='#d03b3b',ms=5); a.plot(*tr.T,'.k',ms=4); a.set_xlim(X0,X1); a.set_ylim(Y0,Y1+1.4); a.set_aspect('equal'); a.grid(alpha=.3); a.set_title(n+' (grey: clean drives, red: new)')
plt.tight_layout(); plt.savefig(S+'decel/s_object.png',dpi=60)
