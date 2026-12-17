"""R19s laps re-timed with other limit/accel/decel (read only, open loop: target speed and steering by driven distance as recorded). Same wheel response as cap_reach.py."""
import sys, os, numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
q=np.array([.988,.26,2.6,9.6,.29,0.]); dt=.01; S='/tmp/claude-1000/s/723778740543/scratchpad/'
def load(bag):
    d=F.load(os.path.expanduser('~/projects/')+bag); c=F.GB.connect(d['db']); z=d['scan_t'][0]; P=F.GB.rows(c,'/agent/prediction'); pt=np.array([x[0] for x in P])*1e-9-z; p=np.array([F.FB.parse_drive(bytes(x)) for _,x in P]).reshape(-1,2); return d,z,pt,p
def step(v,k,s): return v+np.clip((q[0]*k-q[4]*s*v-v)/q[1],-q[3],q[2])*dt
def run(g,w,cm,tg,st,cap,a,dec,xe,xb):
    D=np.r_[0,np.cumsum(w[:-1]*dt)]; v,k,x,t=w[0],cm[0],0.,0.; ent=mb=mc=mx=0.
    while x<D[-1] and t<40:
        s=np.interp(x,D,st); T=min(np.interp(x,D,tg),cap); k=min(max(T,k-dec*dt),k+a*dt); v=max(step(v,k,s),.3)
        if x<xe<=x+v*dt: ent=v
        if xe<=x<=xb: mb=max(mb,v); mc=max(mc,k) if x>xe+.6 else mc
        x+=v*dt; t+=dt; mx=max(mx,v)
    return t,mx,ent,mb,mc
for a in sys.argv[1:]:
    name,npz,bag,t0,t1=a.split('='); t0,t1=float(t0),float(t1); d,z,pt,p=load(bag); A=np.load(S+npz+'.npz')['A']; ok=A[:,6]<.05; A=A[ok]
    e=[A[i,0] for i in range(1,len(A)) if A[i-1,1]<6.5<=A[i,1]<8 and t0<A[i,0]<t1 and A[i,10]>2.5]; E=[]
    for x in e:
        if not E or x-E[-1]>6: E.append(x)
    print('==',name,'bend entry times',np.round(E,1))
    for i in range(len(E)-1):
        a0,a1=E[i]-4.,E[i+1]-4.
        if not 9<a1-a0<15: continue
        g=np.arange(a0,a1,dt); w=np.interp(g,d['odom_t']-z,d['odom_v']); cm=np.interp(g,d['drive_t']-z,d['drive'][:,1]); st=abs(np.interp(g,d['drive_t']-z,d['drive'][:,0])); tg=np.interp(g,pt,p[:,1])
        D=np.r_[0,np.cumsum(w[:-1]*dt)]; xe=D[400]; xb=xe+5.; j=(D>=xe)&(D<=xb)
        print(' lap %.1f-%.1f recorded %.2f s | wheel max %.2f entry %.2f in-bend max wheel %.2f'%(a0,a1,a1-a0,w.max(),w[400],w[j].max()))
        for cap,ac,de in ((8,4,7),(8,4,8),(8,4,9),(8,3,9),(8,2,8),(8,2,9),(7,4,7),(7,4,9),(6,4,7),(6,4,9),(5.5,4,7)):
            r=run(g,w,cm,tg,st,cap,ac,de,xe,xb); print('   %.1f/%d/%d lap %.2f | straight max %.2f | entry %.2f | in-bend max %.2f'%(cap,ac,de,*r[:4]))
