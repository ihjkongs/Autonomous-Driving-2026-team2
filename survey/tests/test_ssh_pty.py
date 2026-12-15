"""Run the real raw-TTY reader on a PTY with stub ROS publishing.

This tests terminal I/O and command state, not ROS integration or car motion.
"""
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import sys
import termios
import time


def test_raw_ssh_tty_input_disconnect_and_cleanup(tmp_path):
    root = Path(__file__).resolve().parents[2]
    log = tmp_path/'commands.jsonl'
    # The raw terminal runner is unmodified. Only ROS and the recording receipt
    # are replaced, so this test cannot publish to a motor or need ROS locally.
    script = r'''
import json,sys,time,types
from pathlib import Path
sys.path.insert(0,sys.argv[1]+'/survey/tools')
log=Path(sys.argv[2])
original_read=Path.read_text
def read(path,*args,**kwargs):
 if str(path).endswith('survey/local/latest_record.json'):return '{"manual_only":false}'
 return original_read(path,*args,**kwargs)
Path.read_text=read
running=True
def shutdown():
 global running
 running=False
def make_node(controller,lock,manual_only,source,transport_health,before_step):
 class Node:
  def health(self):return transport_health(),0.
  def step(self):
   now=time.monotonic();problem=transport_health()
   before_step(now,problem,0.)
   row=controller.tick(now,problem,0.)
   with log.open('a') as f:f.write(json.dumps(row)+'\n')
  def halt(self):
   controller.stop('exit')
   with log.open('a') as f:f.write(json.dumps({'halt':True,'speed':0.})+'\n')
  def destroy_node(self):pass
 return Node()
sys.modules['control_ros']=types.SimpleNamespace(make_node=make_node)
sys.modules['rclpy']=types.SimpleNamespace(init=lambda:None,ok=lambda:running,
 spin_once=lambda node,timeout_sec:(node.step(),time.sleep(.01)),shutdown=shutdown)
import control_ssh
sys.argv=['control_ssh.py']
control_ssh.main()
'''
    master, slave = pty.openpty()
    original = termios.tcgetattr(slave)
    proc = subprocess.Popen([sys.executable, '-c', script, str(root), str(log)],
                            stdin=slave, stdout=slave, stderr=slave, close_fds=True)
    def run(seconds, key=None, replies=True):
        end, next_key = time.monotonic()+seconds, 0.
        incoming = b''
        while time.monotonic() < end:
            if key and time.monotonic() >= next_key:
                os.write(master, key)
                next_key = time.monotonic()+.1
            ready, _, _ = select.select([master], [], [], .02)
            if ready:
                incoming += os.read(master, 16384)
                while b'\x1b[5n' in incoming:
                    _, incoming = incoming.split(b'\x1b[5n', 1)
                    if replies:
                        os.write(master, b'\x1b[0n')
                incoming = incoming[-32:]
            assert proc.poll() is None, 'TTY controller exited unexpectedly'
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        return rows[-1]
    try:
        run(.5)
        forward = run(1.4, b'\x1b[A')
        assert forward['mode'] == 'manual' and forward['speed'] > .4
        os.write(master, b'\x1b[D')
        turned = run(.3, b'\x1b[A')
        assert turned['speed'] > .4 and .03 < turned['steer'] < .05
        os.write(master, b'c')
        centered = run(.3, b'\x1b[A')
        assert centered['speed'] > .4 and abs(centered['steer']) < .001
        os.write(master, b's')
        assert run(.3)['speed'] == 0.
        os.write(master, b'l')
        assert run(.9)['mode'] == 'auto'
        assert run(1.3, replies=False)['mode'] == 'stop'
        assert run(.4)['mode'] == 'stop'
        os.write(master, b'\x1b[200~l\x1b[A\x1b[201~')
        assert run(.3)['mode'] == 'stop'
        os.write(master, b'\x03')
        proc.wait(timeout=5.)
        assert proc.returncode == 0
        assert termios.tcgetattr(slave) == original
        assert json.loads(log.read_text().splitlines()[-1])['halt']
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5.)
        os.close(master)
        os.close(slave)
