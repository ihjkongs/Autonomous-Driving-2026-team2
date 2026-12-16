# body clearance by place (car box corners + sides against the wall map) and speed, for several students on the measured car; report only
import sys, json, numpy as np, mzK_w021 as X, mzK_calib as C
from multiprocessing import get_context
from PIL import Image
from scipy.ndimage import distance_transform_edt as edt, map_coordinates as mc
RES,OX,OY=.05,-19.275,-2.025; Z={'left s1-5':(1,5),'bend s8.5-12':(8.5,12),'s12-19':(12,19),'S s19-28':(19,28),'hp1 s28-35':(28,35),'hp2 s35-41':(35,41),'exit s41-45':(41,45),'str s45-51':(45,51)}
def field(w):
    m=np.asarray(Image.open('installation/maps/%s/%s_map.png'%(X.WALLS[w],X.WALLS[w])).convert('L'))[::-1]>128; return edt(np.kron(m,np.ones((4,4),bool)))*RES/4
def job(a):
    n,ts,pn,w,seed=a; import mzK_opp as O; q,loss=C.plant(pn[:2]); p=dict(C.pol_field(ts,8.),map=X.WALLS[w]); p['lon']=dict(p['lon'],**X.LON); P=O.P98F(dict(p,seed=seed)); k=C.LossWrap(P,loss) if loss else P; kw=dict(O.H.S.REAL); kw.update(q); kw['cap']=8.
    r,_=O.drive_opp(seed,k,opp=None,stop=dict(X.STOP2),laps=4,max_steps=12400,**kw); L=np.array(P.log); s=O.H.S.sof(L[:,1:3]); D=field(w); c,sn=np.cos(L[:,3]),np.sin(L[:,3]); g=[]
    for bx in np.linspace(-.29,.29,9):      # 0.58 x 0.31 m body about the pose centre
        for by in (-.155,0,.155): x=L[:,1]+bx*c-by*sn; y=L[:,2]+bx*sn+by*c; g.append(mc(D,[(y-OY)/RES*4-.5,(x-OX)/RES*4-.5],order=1))
    g=np.min(g,0); ok=L[:,0]>3; return n,pn,w,{z:(100*float(g[(s>=a)&(s<b)&ok].min()),float(L[(s>=a)&(s<b)&ok,5].max()),float(L[(s>=a)&(s<b)&ok,5].min())) for z,(a,b) in Z.items() if ((s>=a)&(s<b)&ok).any()}
if __name__=='__main__':
    X.patch()
    M=dict(x.split('=',1) for x in sys.argv[1:]); J=[(n,t,p,w,301951) for n,t in M.items() for p in ('C3r','C4r','M1r','M2r') for w in 'nde']
    with get_context('fork').Pool(8) as pool: Rr=pool.map(job,J)
    for z in Z:
        print('%-13s'%z,' | '.join('%s clr %4.1f vmax %.2f vmin %.2f'%(n,min(r[3][z][0] for r in Rr if r[0]==n and z in r[3]),np.mean([r[3][z][1] for r in Rr if r[0]==n and z in r[3]]),np.mean([r[3][z][2] for r in Rr if r[0]==n and z in r[3]])) for n in M))
