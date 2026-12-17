"""Walls around both hairpins and the exit: R19s 11:52 against R24a 10:00 + R19s 11:08 segment 1 (read only)."""
import sys,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
from scipy.spatial import cKDTree
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S='/tmp/claude-1000/s/723778740543/scratchpad/'; P='/home/jiwon/projects/drive_final_'
def pts(b,n,a,e):
    d=F.load(P+b); A=np.load(S+n+'.npz')['A']; st=d['scan_t']-d['scan_t'][0]; m=d['scan'].shape[1]; ang=np.linspace(-2.35,2.35,m); o=[]; tr=[]
    for r in A[(A[:,0]>a)&(A[:,0]<e)&(A[:,6]<.03)&(A[:,1]>30)&(A[:,1]<45)]:
        q=d['scan'][np.argmin(abs(st-r[0]))]; k=(q>.05)&(q<2.); c=ang[k]+r[5]; o.append(np.c_[r[3]+q[k]*np.cos(c),r[4]+q[k]*np.sin(c)]); tr.append([*r[3:5],r[0]])
    return np.concatenate(o),np.array(tr)
a,ta=pts('R24a_cson_limit5_a4_d7_cpu_20261217_100044','r24a_L5',36,90); c,tc=pts('R19s_cson_limit6_a4_d7_cpu_20261217_110809','r19s_L6',10,41); n,tn=pts('R19s_cson_limit6_a4_d7_cpu_20261217_115218','r19s_1152',3,88.4)
for nm,q in (('R24a 10:00',a),('R19s 11:08 seg1',c)):
    e=cKDTree(q).query(n)[0]; new=n[e>.08]; g,k=np.unique(np.floor(new/.5).astype(int),axis=0,return_counts=True); print('11:52 vs %s: %.1f%% of points > 8 cm away |'%(nm,100*len(new)/len(n)),' '.join('x%.1f y%.1f n%d'%(*(v*.5+.25),x) for v,x in sorted(zip(g,k),key=lambda z:-z[1])[:8] if x>=25))
fig,ax=plt.subplots(1,2,figsize=(22,11))
for x,(nm,q,t) in zip(ax,(('R19s 11:08 first run',c,tc),('R24a 10:00',a,ta))):
    x.plot(*q[::3].T,'.',c='#2a78d6',ms=1.5); x.plot(*n[::3].T,'.',c='#d03b3b',ms=1.5); x.plot(t[:,0],t[:,1],'.',c='#1c5cab',ms=6,label=nm); x.plot(tn[:,0],tn[:,1],'.',c='#8a1f1f',ms=6,label='R19s 11:52'); x.set_aspect('equal'); x.grid(alpha=.3); x.legend(); x.set_xlim(-19,-12); x.set_ylim(-2,5)
plt.tight_layout(); plt.savefig(S+'decel/hp_walls.png',dpi=55)
