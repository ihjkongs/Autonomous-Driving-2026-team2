"""R19s limit 6 (12/17 11:08) re-timed with other accel/decel/limit (read only, open loop). Peak wheel speed in: bend after the first 0.6 s (s 8.5-12), corner s 14-16.5, second hairpin s 35.8-38.2; lap time."""
import sys,numpy as np
sys.argv=['x']; exec(open('/tmp/claude-1000/s/723778740543/scratchpad/decel/grid_r19s.py').read().split("for a in sys.argv[1:]:")[0])
d,z,pt,p=load('drive_final_R19s_cson_limit6_a4_d7_cpu_20261217_110809'); A=np.load(S+'r19s_L6.npz')['A']; T,s=A[:,0],A[:,1]
laps=[(135.17,146.92),(146.92,158.70),(158.70,170.56),(170.56,182.57),(182.57,194.43),(194.43,199.3)]
def sim(a,b,cap,ac,de):
    g=np.arange(a,b,dt); w=np.interp(g,d['odom_t']-z,d['odom_v']); cm=np.interp(g,d['drive_t']-z,d['drive'][:,1]); st=abs(np.interp(g,d['drive_t']-z,d['drive'][:,0])); tg=np.interp(g,pt,p[:,1]); D=np.r_[0,np.cumsum(w[:-1]*dt)]
    X=np.arange(0,D[-1],.05); v,k,x,t=w[0],cm[0],0.,0.; V=[];Xs=[]
    while x<D[-1]:
        q_=np.interp(x,D,st); Tg=min(np.interp(x,D,tg),cap); k=min(max(Tg,k-de*dt),k+ac*dt); v=max(step(v,k,q_),.3); x+=v*dt; t+=dt; V.append(v); Xs.append(x)
    V,Xs=np.array(V),np.array(Xs); Z=[]
    for lo,hi in ((8.5,12),(14,16.5),(35.8,38.2)):
        f=(T>a)&(T<b)&(s>=lo)&(s<=hi)&(A[:,6]<.05); 
        if not f.any(): Z+=[np.nan,np.nan]; continue
        c=(T>=T[f].min())&(T<=T[f].max()); x0,x1=np.interp([T[f].min(),T[f].max()],g,D); m=(Xs>=x0)&(Xs<=x1); mw=(g>=T[f].min())&(g<=T[f].max()); Z+=[V[m].max() if m.any() else np.nan,w[mw].max()]
    return t,Z
print('recorded peak wheel (bend, s 14-16.5, hairpin 2) per lap:'); 
for a,b in laps: print('  %.1f: %s'%(a,' '.join('%.2f'%x for x in sim(a,b,6,4,7)[1][1::2])))
B=None
for c in ((6,4,7),(6,3,7),(6,3,8),(6,2.5,7),(6,2,8),(6,4,9),(5.5,4,7),(5.5,3,7),(5,4,7)):
    r=[sim(a,b,*c) for a,b in laps]; L=np.array([x[0] for x in r[:5]]); Z=np.array([x[1][::2] for x in r]); B=(L,Z) if B is None else B
    print('%.1f/%.1f/%d lap %.2f (%+.2f) | bend %+.2f | s14-16.5 %+.2f | hairpin 2 mean %+.2f, last two laps %.2f %.2f (now %.2f %.2f)'%(*c,L.mean(),(L-B[0]).mean(),np.nanmean((Z-B[1])[:,0]),np.nanmean((Z-B[1])[:,1]),np.nanmean((Z-B[1])[:,2]),*Z[4:,2],*B[1][4:,2]))
for f in ('limit6_a4_d7_cpu_20261217_110809','limit7_a4_d7_cpu_20261217_111228'):
    e=F.load('/home/jiwon/projects/drive_final_R19s_cson_'+f); o=e['odom_t']-e['scan_t'][0]; h=np.histogram(o,np.arange(0,o.max()+10,10))[0]/10; print(f,'odom msgs/s per 10 s:',' '.join('%.0f'%x for x in h),'| longest gap %.2f s at %.1f'%(np.diff(o).max(),o[np.diff(o).argmax()]))
