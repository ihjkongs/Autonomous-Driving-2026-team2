"""Where on the straight was start 2? (read only) Front range at rest against the map, and integrated scan-matched distance from the start to the bend."""
import sys,numpy as np
H='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/review/field_20261216/scripts'; sys.path.insert(0,H); import localize as Z, field_contact_check as F
b='drive_final_R19s_cson_limit6_a4_d7_cpu_20261217_124122'; d=F.load('/home/jiwon/projects/'+b); z=d['scan_t'][0]; st=d['scan_t']-z; th=d['amin']+d['inc']*np.arange(d['scan'].shape[1]); ot,ov=d['odom_t']-z,d['odom_v']
def cast(x,y,a,m=25):
    r=np.arange(.1,m,.02); X=((x+r*np.cos(a)-Z.OX)/Z.RES).astype(int); Y=((y+r*np.sin(a)-Z.OY)/Z.RES).astype(int); ok=(X>=0)&(X<Z.W)&(Y>=0)&(Y<Z.H); h=np.where(ok,Z.occ[np.clip(Y,0,Z.H-1),np.clip(X,0,Z.W-1)],True); return r[h.argmax()] if h.any() else np.nan
def front(t): 
    i=np.argmin(abs(st-t)); s=d['scan'][i].astype(float); return {g:np.median(s[abs(np.degrees(th)-g)<.8]) for g in (-6,-4,-2,0,2,4,6)}
for l in (90.4,95.+0,):
    print('t %.1f front range by angle'%l,{k:round(float(v),2) for k,v in front(l).items()})
A=np.load('new_1241.npz')['A']; i=np.argmin(abs(st-90.4)); sc=d['scan'][i].astype(float)
# full-scan score incl. long ranges, along the straight
ok=(sc>.06)&(sc<28)&np.isfinite(sc); best=[]
for s0 in np.r_[np.arange(41,50.9,.1),np.arange(0,6,.1)]:
    k=np.argmin(abs(Z.S-s0)); P=[(Z.cl[k,0]-o*np.sin(Z.TH[k]),Z.cl[k,1]+o*np.cos(Z.TH[k]),Z.TH[k]+a) for o in np.arange(-.3,.31,.05) for a in np.radians(np.arange(-6,6.1,1))]
    q=np.c_[sc*np.cos(th),sc*np.sin(th)][ok]; e=Z.score(np.array(P),q[::4]); fr=ok&(abs(th)<np.radians(25)); qf=np.c_[sc*np.cos(th),sc*np.sin(th)][fr]; j=e.argmin(); ef=Z.score(np.array([P[j]]),qf)[0]; best.append((e.min(),ef,s0,P[j]))
best.sort(key=lambda x:x[0]); print('best full-scan places:',[(round(float(b_[2]),1),round(float(b_[0]),3),round(float(b_[1]),3)) for b_ in best[:8]])
bf=sorted(best,key=lambda x:x[0]+x[1]); print('best full + front:',[(round(float(b_[2]),1),round(float(b_[0]),3),round(float(b_[1]),3)) for b_ in bf[:8]])
for s0 in (45.3,49.,50.,.1,1.): 
    c=min(best,key=lambda x:abs(x[2]-s0)); print('  s %.1f score %.3f front %.3f map front range %s'%(c[2],c[0],c[1],[round(float(cast(c[3][0],c[3][1],c[3][2]+np.radians(g))),1) for g in (-6,-4,-2,0,2,4,6)]))
t,w,vx=F.icp_rates({k_:(v[(st>90)&(st<95)] if k_ in('scan','scan_t') else v) for k_,v in d.items()})[:3]; t=t-z if t[0]>1e6 else t; g=np.arange(90.56,94.2,.01); W=np.cumsum(np.interp(g,ot,ov))*.01; X=np.cumsum(np.interp(g,t[np.isfinite(vx)],vx[np.isfinite(vx)]))*.01
for r in A[(A[:,0]>91.3)&(A[:,0]<94.2)&(A[:,6]<.05)][::3]: print('   t %.2f matched s %.1f (fit %.3f) | wheel distance %.1f m, scan-matched distance %.1f m -> start s %.1f (scan)'%(r[0],r[1],r[6],np.interp(r[0],g,W),np.interp(r[0],g,X),(r[1]-np.interp(r[0],g,X))%Z.L))
