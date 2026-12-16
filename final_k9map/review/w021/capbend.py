# speed limit against lap time and clearance at the first bend (s 8.5-12) and the hairpin exit (s 41-45), solo, node limits 4 / 7; plants C3, M1 and the evening steering fit E1, E2, measured speed response
import os, sys, numpy as np, mzK_w021 as X, mzK_calib as C
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import eveplant as V, zoneclr as ZC
from scipy.ndimage import map_coordinates as mc
def job(a):
    n,ts,pn,w,cap=a; import mzK_opp as O; k,b,Ku,sv,loss=V.PL[pn]; p=dict(C.pol_field(ts,float(cap)),map=X.WALLS[w]); p['lon']=dict(p['lon'],**X.LON); P=O.P98F(dict(p,seed=301951)); q=dict(O.H.GATE['PF'],k=k,b=b,Ku=Ku,s=sv); u=C.LossWrap(P,loss) if loss<1 else P; kw=dict(O.H.S.REAL); kw.update(q); kw['cap']=float(cap)
    r,_=O.drive_opp(301951,u,opp=None,stop=dict(X.STOP2),laps=3,max_steps=9300,**kw); L=np.array(P.log); s=O.H.S.sof(L[:,1:3]); D=ZC.field(w); c,sn=np.cos(L[:,3]),np.sin(L[:,3]); g=[]
    for bx in np.linspace(-.29,.29,9):
        for by in (-.155,0,.155): x=L[:,1]+bx*c-by*sn; y=L[:,2]+bx*sn+by*c; g.append(mc(D,[(y-ZC.OY)/ZC.RES*4-.5,(x-ZC.OX)/ZC.RES*4-.5],order=1))
    g=np.min(g,0); z=lambda a,b:(100*g[(s>=a)&(s<b)&(L[:,0]>3)]).min() if ((s>=a)&(s<b)&(L[:,0]>3)).any() else np.nan; return a,r['outcome'],np.median((r.get('lap_times_s') or [np.nan])[1:] or [np.nan]),z(8.5,12),z(41,45),L[(s>=5)&(s<9),5].max()
if __name__=='__main__':
    X.patch(); M=dict(x.split('=',1) for x in sys.argv[2:]); J=[(n,t,p,w,c) for n,t in M.items() for c in sys.argv[1].split(',') for p in ('C3','M1','E1','E2') for w in 'nde']
    with get_context('fork').Pool(10) as pool: R=pool.map(job,J,chunksize=1)
    for n in M:
        for c in sys.argv[1].split(','):
            Q=[r for r in R if r[0][0]==n and r[0][4]==c]; e=[r for r in Q if r[0][3]=='e']; print('%-5s cap %s complete %d/%d | lap all walls %.2f, evening %.2f | bend min clr %.1f (evening %.1f) | hairpin exit %.1f | top speed before the bend %.2f'%(n,c,sum(r[1]=='complete' for r in Q),len(Q),np.nanmean([r[2] for r in Q]),np.nanmean([r[2] for r in e]),min(r[3] for r in Q),min(r[3] for r in e),min(r[4] for r in Q),np.mean([r[5] for r in Q])))
