"""Per-lap drift within one continuous run (read only). Laps are cut at the second hairpin entry (map s 31-33). For each lap: time, model target / command / wheel / motor current / voltage averages in fixed s windows, wheel minus command on the straight, acceleration at 20 A."""
import sys,os,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
S='/tmp/claude-1000/s/723778740543/scratchpad/'
for a in sys.argv[1:]:
    n,b,w=a.split('='); t0,t1=map(float,w.split(':')); d=F.load('/home/jiwon/projects/drive_final_'+b); z=d['scan_t'][0]; c=F.GB.connect(d['db']); A=np.load(S+n+'.npz')['A']; T,s=A[:,0],A[:,1]
    C=F.GB.rows(c,'/sensors/core'); ct=np.array([x[0] for x in C])*1e-9-z; K=np.array([F.parse_core(bytes(x)) for _,x in C]); P=F.GB.rows(c,'/agent/prediction'); pt=np.array([x[0] for x in P])*1e-9-z; pv=np.array([F.FB.parse_drive(bytes(x)) for _,x in P]).reshape(-1,2)[:,1]
    E=[]; 
    for i in range(1,len(T)):
        if t0<T[i]<t1 and s[i-1]<31<=s[i]<33 and (not E or T[i]-E[-1]>6): E.append(T[i])
    dt_,dv,ds=d['drive_t']-z,d['drive'][:,1],d['drive'][:,0]; ot,ov=d['odom_t']-z,d['odom_v']; print('==',n,'core columns',K.shape[1],'| K at 1st lap median',np.round(np.median(K,0),2))
    for i in range(len(E)-1):
        g=np.arange(E[i],E[i+1],.02); sg=np.interp(g,T,s); v=np.interp(g,ot,ov); cm=np.interp(g,dt_,dv); tg=np.interp(g,pt,pv); I=np.interp(g,ct,K[:,0]); V=np.interp(g,ct,K[:,1]) if K.shape[1]>1 else I*0; st=np.interp(g,dt_,ds); acc=np.gradient(np.interp(g,ot,ov),.02)
        x=np.r_[0,np.cumsum(v[:-1]*.02)]; tot=x[-1]; f=x/tot; o=[]
        top=v>np.percentile(v,97); m=(abs(st)<.15)&(v>2.5)&(v<5.8)&(I>8); q=np.linalg.lstsq(np.c_[I[m],np.ones(m.sum())],acc[m],rcond=None)[0]@[20,1] if m.sum()>25 else np.nan
        for lo,hi in ((0,.2),(.2,.45),(.45,.6),(.6,.8),(.8,1.)): k=(f>=lo)&(f<hi); o.append('%.2f/%.2f/%.2f'%(tg[k].mean(),cm[k].mean(),v[k].mean()))
        print(' lap %d %.2f s dist %.1f m | top wheel %.2f at cmd %.2f, current there %.0f A | max I %.0f A | V min %.1f mean %.1f | a(20A) %.2f | target/cmd/wheel by fifth of the lap: %s'%(i+1,E[i+1]-E[i],tot,v[top].mean(),cm[top].mean(),I[top].mean(),np.percentile(I,99),np.percentile(V,2),V.mean(),q,' '.join(o)))
