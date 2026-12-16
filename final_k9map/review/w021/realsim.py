# R19s on the car (12/16 19:56, limit 8) vs the simulator on the evening walls: command, speed and time by place
import os, sys, numpy as np, mzK_w021 as X, mzK_calib as C
X.patch(); import mzK_opp as O
A=np.load(os.environ['SC']+'/r19s_1956.npz')['A']; print('car frames',len(A),'good fit',int((A[:,6]<.045).sum()))
A=A[(A[:,6]<.045)&(A[:,10]>1.)]; t0=A[0,0]; A=A[A[:,0]>t0+6]
Rr={}
def sim(ts,pn,w):
    q,loss=C.plant(pn[:2]); p=dict(C.pol_field(ts,8.),map=X.WALLS[w])
    if pn.endswith('r'): p['lon']=dict(p['lon'],**X.LON)
    P=O.P98F(dict(p,seed=301951)); k=C.LossWrap(P,loss) if loss else P; kw=dict(O.H.S.REAL); kw.update(q); kw['cap']=8.; r,_=O.drive_opp(301951,k,opp=None,stop=dict(X.STOP2),laps=4,max_steps=12400,**kw)
    L=np.array(P.log); L=L[L[:,0]>14]; return O.H.S.sof(L[:,1:3]),L[:,5],L[:,9],L[:,8],L[:,7]
M=os.environ['RUN']+'/out/w021/R19s.ts'; S1=sim(M,'C3r','e'); S2=sim(M,'C4r','e'); e=np.r_[np.arange(0,51,2.5)]
T=np.zeros(3); print('  s     | car cmd wheel n | sim C3r: cmd ground/1.07 | sim C4r: cmd ground/1.07 | car-sim cmd | time car(wheel x1.07) simC3r')
for a,b in zip(e[:-1],e[1:]):
    m=(A[:,1]>=a)&(A[:,1]<b); f=lambda S,i:np.median(S[i][(S[0]>=a)&(S[0]<b)]); g=lambda S:2.5/np.mean(1/np.maximum(S[1][(S[0]>=a)&(S[0]<b)],.5))**-1 if 0 else 2.5*np.mean(1/np.maximum(S[1][(S[0]>=a)&(S[0]<b)],.5))
    if m.sum()<3: print('%4.1f-%4.1f | few frames %d | %.2f %.2f'%(a,b,m.sum(),f(S1,2),f(S1,1)/1.07)); continue
    tc=2.5*np.mean(1/(1.07*A[m,10])); T+= (tc,g(S1),g(S2)); print('%4.1f-%4.1f | %.2f %.2f %3d | %.2f %.2f | %.2f %.2f | %+.2f | %.2f %.2f'%(a,b,np.median(A[m,11]),np.median(A[m,10]),m.sum(),f(S1,2),f(S1,1)/1.07,f(S2,2),f(S2,1)/1.07,np.median(A[m,11])-f(S1,2),tc,g(S1)))
print('sum over shown bins: car %.2f simC3r %.2f simC4r %.2f'%tuple(T))
