# clearance by place in the simulator with the steering response fitted to the evening drives (12/16 R19s + R17s: k 1.26-1.275, Ku 0.128-0.135), next to C3 and M1; check: the real cars pass the hairpin exit with 15-24 cm
import os, sys, numpy as np, mzK_w021 as X, mzK_calib as C
from multiprocessing import get_context
PL={'C3':(1.18,-.011,.12,1.,1.),'M1':(1.18,-.011,.135,1.,1.),'E1':(1.26,-.0125,.128,1.,1.),'E2':(1.26,-.0125,.128,1.05,.955),'E3':(1.275,-.0068,.135,1.,1.)}
Z={'bend':(8.5,12),'c15':(13,17.5),'S':(19,28),'h1-h2':(31,41),'hairpin exit':(41,45)}
def job(a):
    n,ts,pn,w=a; import mzK_opp as O; k,b,Ku,sv,loss=PL[pn]; p=dict(C.pol_field(ts,8.),map=X.WALLS[w]); p['lon']=dict(p['lon'],**X.LON); P=O.P98F(dict(p,seed=301951)); q=dict(O.H.GATE['PF'],k=k,b=b,Ku=Ku,s=sv); u=C.LossWrap(P,loss) if loss<1 else P; kw=dict(O.H.S.REAL); kw.update(q); kw['cap']=8.
    r,_=O.drive_opp(301951,u,opp=None,stop=dict(X.STOP2),laps=3,max_steps=9300,**kw); L=np.array(P.log); s=O.H.S.sof(L[:,1:3]); return a,r['outcome'],r.get('lap_times_s'),100*r['min_clearance_m'],r['min_clearance_at'][2],round(r['progress_m']%50.9,1),s,L
if __name__=='__main__':
    X.patch(); M=dict(x.split('=',1) for x in sys.argv[2:]); J=[(n,t,p,w) for n,t in M.items() for p in PL for w in sys.argv[1].split(',')]
    with get_context('fork').Pool(int(os.environ.get('WK','3')),maxtasksperchild=8) as pool: D=pool.map(job,J,chunksize=1)
    if '0.npz' in os.environ.get('DBG',''): print(D[0][7][:2])
    for (n,t,p,w),oc,lt,c,cs,pr,s,L in D: print('%-5s %-3s %s %-9s laps %-14s min clr %5.1f cm at s %4.1f%s'%(n,p,w,oc,' '.join('%.2f'%x for x in (lt or [])[1:]),c,cs,'' if oc=='complete' else '  END at s %.1f'%pr))
