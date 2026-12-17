"""Second hairpin: model target speed (before the limiter), command and wheel at fixed places, per lap, for four drives; and the position of the wall the car faces there (x of points with y 2.4-3.8)."""
import sys,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
S='/tmp/claude-1000/s/723778740543/scratchpad/'; P='/home/jiwon/projects/drive_final_'
for n,b,a,e in (('r24a_L5','R24a_cson_limit5_a4_d7_cpu_20261217_100044',36,90),('r21_L6b','R21_cson_limit6_a4_d7_cpu_20261217_105203',39,77),('r19s_L6','R19s_cson_limit6_a4_d7_cpu_20261217_110809',10,204),('r19s_L7','R19s_cson_limit7_a4_d7_cpu_20261217_111228',64,98),('r19s_1152','R19s_cson_limit6_a4_d7_cpu_20261217_115218',3,88.4)):
    d=F.load(P+b); z=d['scan_t'][0]; A=np.load(S+n+'.npz')['A']; T,s=A[:,0],A[:,1]; c=F.GB.connect(d['db']); Q=F.GB.rows(c,'/agent/prediction'); pt=np.array([x[0] for x in Q])*1e-9-z; pv=np.array([F.FB.parse_drive(bytes(x)) for _,x in Q]).reshape(-1,2)[:,1]
    st=d['scan_t']-z; m=d['scan'].shape[1]; ang=np.linspace(-2.35,2.35,m); print('==',n); last=-9
    for i in range(1,len(T)):
        if a<T[i]<e and s[i-1]<31<=s[i]<34 and T[i]-last>6:
            last=T[i]; B=A[(T>=T[i])&(T<T[i]+4.2)]; o=[]
            for q in (34,34.7,35.3,36.3,37.1):
                r=B[np.argmin(abs(B[:,1]-q))]; o.append('s%.1f model %.1f cmd %.1f wheel %.1f'%(q,np.interp(r[0],pt,pv),r[11],r[10]) if abs(r[1]-q)<.4 else '-')
            X=[]
            for r in B[(B[:,6]<.03)&(B[:,1]>31)&(B[:,1]<37)]:
                k=d['scan'][np.argmin(abs(st-r[0]))]; g=(k>.05)&(k<3.); w=ang[g]+r[5]; x=r[3]+k[g]*np.cos(w); y=r[4]+k[g]*np.sin(w); X.append(x[(y>2.4)&(y<3.8)&(x>-14.6)&(x<-13.4)])
            X=np.concatenate(X) if X else np.zeros(0); t1=B[np.argmin(abs(B[:,1]-40)),0]; L=B[(B[:,1]>35)&(B[:,1]<40)]; print(' t %5.1f | %s | min clearance s 35-40 %.0f cm | facing wall x %.2f'%(T[i],' | '.join(o),L[:,7].min()*100 if len(L) else -1,np.median(X) if len(X)>20 else np.nan))
