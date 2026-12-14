"""Read the existing live status, optionally save a reviewable recording snapshot."""
import argparse
import json
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path
from model_profile import ROOT, TRIAL, Profile


def snapshot(cap=None, solo='it0650', gate='off', output=None):
    import rclpy
    from std_msgs.msg import String
    rclpy.init(); node=rclpy.create_node('car_lidar_snapshot')
    values=[]
    sub=node.create_subscription(String,'/car_lidar/status',lambda m:values.append(json.loads(m.data)),1)
    deadline=time.monotonic()+5.
    try:
        while not values and time.monotonic()<deadline:
            rclpy.spin_once(node,timeout_sec=.1)
        if not values:
            raise RuntimeError('No car_lidar status: start dry-run or drive first')
        value=values[-1]
        if (not 0 <= node.get_clock().now().nanoseconds/1e9-value['stamp'] <= 1.
                or value['project_root'] != str(ROOT)):
            raise ValueError('Stale status or another worktree is running')
        if cap is not None and (abs(value['speed_cap_mps']-cap)>1e-6 or value['solo']!=solo or value['gate']!=gate):
            raise ValueError('Recording cap/solo/gate does not match the running trial')
        if output:
            output=Path(output);output.mkdir(parents=True,exist_ok=False)
            (output/'runtime_status.json').write_text(json.dumps(value,indent=2)+'\n')
            (output/'machine.json').write_text(json.dumps(dict(host=platform.node(),
                machine=platform.machine(),python=platform.python_version(),
                ros_domain_id=os.environ.get('ROS_DOMAIN_ID')),indent=2)+'\n')
            for path in (TRIAL/'configs').glob('*'):
                shutil.copyfile(path,output/path.name)
            shutil.copyfile(TRIAL/'provenance.json',output/'provenance.json')
            receipt=Profile(solo,gate).receipt(cap)
            if receipt.is_file():shutil.copyfile(receipt,output/'preflight.json')
            for filename,command in [('commit.txt',['git','rev-parse','HEAD']),('git_status.txt',['git','status','--short'])]:
                (output/filename).write_text(subprocess.check_output(command,cwd=str(ROOT),text=True))
            for name,command in [('power_mode.txt',['nvpmodel','-q']),('clocks.txt',['jetson_clocks','--show'])]:
                try:
                    result=subprocess.run(command,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=5)
                    text=result.stdout
                except (OSError,subprocess.TimeoutExpired) as exc:
                    text='Read-only state query unavailable: '+str(exc)
                (output/name).write_text(text)
        return value
    finally:
        node.destroy_node();rclpy.shutdown()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cap',type=float);p.add_argument('--solo',default='it0650')
    p.add_argument('--gate',default='off');p.add_argument('--output',type=Path);a=p.parse_args()
    print(json.dumps(snapshot(a.cap,a.solo,a.gate,a.output),indent=2))
