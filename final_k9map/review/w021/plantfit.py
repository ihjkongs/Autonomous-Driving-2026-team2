# which vehicle parameters make R19s in the simulator (evening walls, measured speed response) drive like R19s on the car (12/16 19:56, limit 8)? command, wheel speed, steer and lateral offset by 2 m of s
import os, sys, itertools, numpy as np, mzK_w021 as X, mzK_calib as C
from multiprocessing import get_context
E=np.arange(0,51,2.); M=os.environ['RUN']+'/out/w021/R19s.ts'
def prof(s,*v): 
    o=np.full((len(v),len(E)-1),np.nan)
    for j in range(len(E)-1):
        m=(s>=E[j])&(s<E[j+1])
        if m.sum()>=6: o[:,j]=[np.median(x[m]) for x in v]
    return o
def lat(s,x,y):
    import mzK_opp as O; cl=np.loadtxt('installation/maps/%s/%s_centerline.csv'%(X.MAP,X.MAP),delimiter=',')[:,:2]; t=np.roll(cl,-1,0)-np.roll(cl,1,0); t/=np.hypot(*t.T)[:,None]; k=np.argmin((x[:,None]-cl[:,0])**2+(y[:,None]-cl[:,1])**2,1); return -(x-cl[k,0])*t[k,1]+(y-cl[k,1])*t[k,0]
def job(a):
    k,b,Ku,sv,loss,lonf=a; import mzK_opp as O; p=dict(C.pol_field(M,8.),map=X.WALLS['e']); p['lon']=dict(p['lon'],**dict(X.LON,acceleration=2.75*lonf)); P=O.P98F(dict(p,seed=301951)); q=dict(O.H.GATE['PF'],k=k,b=b,Ku=Ku,s=sv); w=C.LossWrap(P,loss) if loss<1 else P; kw=dict(O.H.S.REAL); kw.update(q); kw['cap']=8.
    r,_=O.drive_opp(301951,w,opp=None,stop=dict(X.STOP2),laps=4,max_steps=12400,**kw); L=np.array(P.log); L=L[L[:,0]>12]
    if len(L)<300: return a,None,None,r['outcome'],None
    s=O.H.S.sof(L[:,1:3]); return a,prof(s,L[:,9],L[:,5]/sv/1.0,L[:,7],lat(s,L[:,1],L[:,2])),r.get('lap_times_s'),r['outcome'],None
if __name__=='__main__':
    X.patch(); A=np.load(os.environ['SC']+'/r19s_1956.npz')['A']; A=A[(A[:,6]<.045)&(A[:,10]>1.)]; A=A[A[:,0]>A[0,0]+6]; s=A[:,1]
    car=prof(s,A[:,11],A[:,10],A[:,12],lat(s,A[:,3],A[:,4])); print('bins with car data',int(np.isfinite(car[0]).sum()))
    G=[(k,-.011,Ku,sv,loss,1.) for k in (1.00,1.06,1.12,1.18) for Ku in (.10,.12,.135,.15,.17,.19) for sv,loss in ((1.0,1.),(1.05,.955))]
    with get_context('fork').Pool(8) as pool: R=pool.map(job,G,chunksize=1)
    o=[]
    for a,p,lt,oc,_ in R:
        if p is None: o.append((9,a,lt,oc)); continue
        m=np.isfinite(car[0])&np.isfinite(p[0]); e=[np.sqrt(np.mean((p[i][m]-car[i][m])**2)) for i in range(4)]; o.append((e[0]/1.+e[1]/1.+e[2]/.15+e[3]/.15 if 0 else e[0]+e[1],a,lt,oc,[round(x,3) for x in e],round(float(np.mean(p[0][m]-car[0][m])),2),round(float(np.mean(p[1][m]-car[1][m])),2)))
    for x in sorted(o,key=lambda x:x[0])[:14]: print('err %.2f k %.2f Ku %.3f s %.2f loss %.3f'%(x[0],x[1][0],x[1][2],x[1][3],x[1][4]),[round(v,2) for v in (x[2] or [])],x[3],'rms cmd/wheel/steer/lat',*x[4:])
    print('...'); 
    for x in o:
        if x[1][0]==1.18 and x[1][3]==1.: print('err %.2f k %.2f Ku %.3f'%(x[0],x[1][0],x[1][2]),[round(v,2) for v in (x[2] or [])],x[3],*x[4:])
