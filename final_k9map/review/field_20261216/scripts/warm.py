"""Does the wheel follow the same command closer as the car warms up? (read only) Per 15 s of driving: controller and motor temperature, wheel/command on the straight where the command has been flat at its limit, coast-down rate (current near 0), current needed to hold speed."""
import sys,struct,numpy as np
R='/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0]=[R+'/tools']; import field_contact_check as F
def temps(b):
    o=12; n=struct.unpack_from('<I',b,o)[0]; o+=4+n; o=4+((o-4+7)&~7); return struct.unpack_from('<2d',b,o)
for b in sys.argv[1:]:
    d=F.load('/home/jiwon/projects/drive_final_'+b); z=d['scan_t'][0]; C=F.GB.rows(F.GB.connect(d['db']),'/sensors/core'); ct=np.array([x[0] for x in C])*1e-9-z; K=np.array([F.parse_core(bytes(x)) for _,x in C]); H=np.array([temps(bytes(x)) for _,x in C])
    g=np.arange(ct[0]+1,ct[-1]-1,.025); v=np.interp(g,d['odom_t']-z,d['odom_v']); cm=np.interp(g,d['drive_t']-z,d['drive'][:,1]); st=np.interp(g,d['drive_t']-z,d['drive'][:,0]); I=np.interp(g,ct,K[:,0]); V=np.interp(g,ct,K[:,3]); n=16; flat=np.zeros(len(g),bool); flat[n:]=np.array([np.ptp(cm[i-n:i+1])<.03 for i in range(n,len(g))]); flat&=(cm>4.5)&(abs(st)<.25)
    print('==',b[:44]); dr=np.cumsum((v>1)*.025)
    for lo in np.arange(0,dr[-1],15):
        k=(dr>=lo)&(dr<lo+15)&(v>1); f=k&flat; j=np.searchsorted(ct,g[k][-1])-1
        print('  driven %3.0f-%3.0f s (t %5.1f) | controller %.1f C motor %.1f C | V %.1f | wheel/cmd flat %s'%(lo,lo+15,g[k][0],H[j,0],H[j,1],np.median(V[k]),'%.3f (n %d, %.0f A)'%(np.median(v[f]/cm[f]),f.sum(),np.median(I[f])) if f.sum()>8 else '-'))
