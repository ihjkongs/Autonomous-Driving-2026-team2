import os
import sys,json,sqlite3
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reader import Reader
root=Path(os.environ['F1_MAPPING_WORKDIR']);root.mkdir(parents=True,exist_ok=True);bag=Path(os.environ['F1_MAPPING_BAG']);c=sqlite3.connect(next(bag.glob('*.db3')).as_uri()+'?mode=ro',uri=True);topics={i:(n,t) for i,n,t in c.execute('select id,name,type from topics')};start,end=c.execute('select min(timestamp),max(timestamp) from messages').fetchone();scans=[];times=[];stamp=[];odom=[];tf=[];core=[];drive=[];control=[];logs=[];status=[]
for tid,ts,b in c.execute('select topic_id,timestamp,data from messages order by timestamp,id'):
 n,typ=topics[tid];t=(ts-start)/1e9;r=Reader(b)
 if n=='/scan':
  h=r.header();p=[r.f() for _ in range(7)];count=r.u();arr=np.frombuffer(b,dtype='<f4',count=count,offset=r.pos).copy();scans.append(arr);times.append(t);stamp.append(h['sec']+h['nanosec']*1e-9);meta=dict(zip(['angle_min','angle_max','angle_increment','time_increment','scan_time','range_min','range_max'],p))
 elif n=='/odom':
  h=r.header();child=r.s();pose=[r.d() for _ in range(7)];cov=[r.d() for _ in range(36)];twist=[r.d() for _ in range(6)];odom.append([t,*pose,*twist])
 elif n=='/tf_static':
  for _ in range(r.u()):
   h=r.header();child=r.s();translation=[r.d() for _ in range(3)];quat=[r.d() for _ in range(4)];tf.append({'parent':h['frame'],'child':child,'translation':translation,'quaternion':quat})
 elif n=='/sensors/core':
  r.header();v=[r.d() for _ in range(13)];r.i();r.i();fault=r.i();core.append([t,v[7],v[2],v[3],fault])
 elif n=='/drive':
  r.header();steer=r.f();r.f();speed=r.f();drive.append([t,steer,speed])
 elif n=='/agent/control':control.append([t,r.s()])
 elif n=='/agent/assist_status':status.append([t,r.s()])
 elif n=='/rosout':
  r.i();r.u();level=r.byte();name=r.s();message=r.s();logs.append([t,level,name,message])
scans=np.array(scans);odom=np.array(odom);core=np.array(core);drive=np.array(drive)
summary={'bag':bag.name,'start_unix_ns':start,'end_unix_ns':end,'duration_s':(end-start)/1e9,'scan_count':len(scans),'scan_shape':list(scans.shape),'scan_metadata':meta,'static_tf':tf,'odom_position_bounds':[odom[:,1:4].min(axis=0).tolist(),odom[:,1:4].max(axis=0).tolist()],'odom_quat_unique':np.unique(np.round(odom[:,4:8],6),axis=0).tolist()[:20],'odom_yaw_rate_bounds':[float(odom[:,-1].min()),float(odom[:,-1].max())],'start_controls':[x for x in control if x[1]=='start'],'status_events':status,'fault_counts':{str(int(x)):int(np.sum(core[:,-1]==x)) for x in np.unique(core[:,-1])},'logs':logs,'bad_range_fraction':float(np.mean(~np.isfinite(scans)|(scans<meta['range_min'])|(scans>meta['range_max'])))}
np.savez_compressed(root/'extracted.npz',ranges=scans,t=np.array(times),stamp=np.array(stamp),odom=odom,core=core,drive=drive)
(root/'extraction_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');print(json.dumps({k:v for k,v in summary.items() if k not in ['status_events','logs']},indent=2))
