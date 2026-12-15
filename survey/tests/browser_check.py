"""Optional local Chrome protocol check; no ROS, motors or vehicle simulation."""
import base64, json, os, socket, struct, subprocess, sys, tempfile, threading, time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlsplit
ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT/'survey/tools'))
from keyboard_control import Controller
from control_web import make_server
core, lock = Controller(), threading.RLock()
server = make_server(core, lock, lambda: ('', 0.), port=0)
quit_tick = threading.Event()
def tick():
    while not quit_tick.wait(.02):
        with lock:
            core.tick(time.monotonic(), '', 0.)
threading.Thread(target=server.serve_forever, daemon=True).start()
threading.Thread(target=tick, daemon=True).start()
class CDP:
    def __init__(self, url):
        parsed=urlsplit(url)
        self.sock=socket.create_connection((parsed.hostname,parsed.port),timeout=5)
        key=base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(('GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n' % (parsed.path,parsed.hostname,parsed.port,key)).encode())
        header=b''
        while b'\r\n\r\n' not in header: header+=self.sock.recv(1)
        assert b'101' in header.split(b'\r\n')[0],header
        self.ident=0
    def exact(self,n):
        result=b''
        while len(result)<n:
            value=self.sock.recv(n-len(result))
            if not value: raise RuntimeError('WebSocket closed')
            result+=value
        return result
    def call(self,method,params=None):
        self.ident+=1
        msg=json.dumps(dict(id=self.ident,method=method,params=params or {})).encode()
        mask=os.urandom(4)
        head=bytes([0x81,0x80|len(msg)]) if len(msg)<126 else bytes([0x81,0xfe])+struct.pack('!H',len(msg))
        self.sock.sendall(head+mask+bytes(x^mask[i%4] for i,x in enumerate(msg)))
        while True:
            a,b=self.exact(2)
            length=b&127
            if length==126:length=struct.unpack('!H',self.exact(2))[0]
            if length==127:length=struct.unpack('!Q',self.exact(8))[0]
            payload=self.exact(length)
            if a&15==8:raise RuntimeError('WebSocket closed')
            result=json.loads(payload)
            if result.get('id')==self.ident:
                if 'error' in result: raise RuntimeError(result)
                return result.get('result',{})
    def js(self,source):
        result=self.call('Runtime.evaluate',dict(expression=source,returnByValue=True))
        if 'exceptionDetails' in result:raise RuntimeError(result)
        return result.get('result',{}).get('value')
    def key(self,code,down=True):
        keys={'ArrowUp':('ArrowUp',38),'ArrowDown':('ArrowDown',40),'ArrowLeft':('ArrowLeft',37),'ArrowRight':('ArrowRight',39),'KeyL':('l',76),'KeyS':('s',83)}
        key,value=keys[code]
        return self.call('Input.dispatchKeyEvent',dict(type='keyDown' if down else 'keyUp',key=key,code=code,windowsVirtualKeyCode=value))
def snapshot():
    with lock:return dict(mode=core.mode,speed=core.speed,steer=core.steer,reason=core.reason)
results={}
chrome=None
try:
    with tempfile.TemporaryDirectory(prefix='survey-chrome-') as profile:
        with open(Path(profile)/'chrome.log','w') as log:
            chrome=subprocess.Popen(['/usr/bin/google-chrome','--headless=new','--no-sandbox','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],stdout=log,stderr=log)
            active=Path(profile)/'DevToolsActivePort'
            deadline=time.monotonic()+10
            while not active.exists():
                if chrome.poll() is not None:raise RuntimeError('Chrome exited: '+(Path(profile)/'chrome.log').read_text())
                if time.monotonic()>deadline:raise RuntimeError('Chrome timeout')
                time.sleep(.05)
            port=int(active.read_text().splitlines()[0])
            req=Request('http://127.0.0.1:%d/json/new?about:blank'%port,method='PUT')
            tab=json.load(urlopen(req))
            cdp=CDP(tab['webSocketDebuggerUrl'])
            cdp.call('Page.enable')
            cdp.call('Emulation.setFocusEmulationEnabled', {'enabled': True})
            cdp.call('Runtime.enable')
            cdp.call('Page.navigate',{'url':'http://127.0.0.1:%d'%server.server_port})
            cdp.call('Page.bringToFront')
            time.sleep(.6)
            cdp.js("document.getElementById('panel').focus()")
            time.sleep(.3)
            results['initial_focus']=cdp.js('document.hasFocus() && document.activeElement.id === "panel"')
            assert results['initial_focus']
            cdp.key('ArrowUp'); cdp.key('ArrowLeft')
            time.sleep(1.5)
            results['up_left']=snapshot()
            assert core.mode=='manual' and core.speed>.4 and core.steer>.4,results
            cdp.key('ArrowLeft',False)
            time.sleep(.5)
            results['left_release']=snapshot()
            assert core.speed>.4 and abs(core.steer)<.01,results
            cdp.key('ArrowUp',False)
            time.sleep(.15)
            results['up_release']=snapshot()
            assert core.speed==0.,results
            cdp.key('KeyL'); cdp.key('KeyL',False)
            time.sleep(.9)
            results['auto']=snapshot()
            assert core.mode=='auto',results
            cdp.key('ArrowDown'); cdp.key('ArrowRight')
            time.sleep(1.4)
            results['reverse_right']=snapshot()
            assert core.mode=='manual' and core.speed<-.25 and core.steer<-.4,results
            cdp.js("document.getElementById('panel').blur()")
            time.sleep(.2)
            results['focus_loss']=snapshot()
            assert core.mode=='stop' and core.speed==0.,results
            cdp.key('ArrowDown',False);cdp.key('ArrowRight',False)
            cdp.js("document.getElementById('panel').focus()")
            time.sleep(.3)
            cdp.key('ArrowUp');time.sleep(1.4)
            assert core.speed>.4, snapshot()
            cdp.key('KeyS');cdp.key('KeyS',False)
            time.sleep(.15)
            results['stop_while_held']=snapshot()
            assert core.mode=='stop' and core.speed==0.,results
            cdp.key('ArrowUp',False)
            cdp.js("document.getElementById('auto').click()")
            time.sleep(.9)
            results['auto_button']=snapshot()
            assert core.mode=='auto',results
            cdp.js("document.getElementById('stop').click()")
            time.sleep(.2)
            assert core.mode=='stop'
            with lock:
                core.autonomy_enabled=False
            time.sleep(.2)
            results['manual_only_button_disabled']=cdp.js('document.getElementById("auto").disabled')
            assert results['manual_only_button_disabled']
            cdp.key('KeyL');cdp.key('KeyL',False)
            time.sleep(.8)
            results['manual_only_l_rejected']=snapshot()
            assert core.mode=='stop'
            cdp.key('ArrowUp');time.sleep(1.4)
            results['manual_only_forward']=snapshot()
            assert core.mode=='manual' and core.speed>.4
            cdp.key('ArrowUp',False);time.sleep(.2)
            image=cdp.call('Page.captureScreenshot',{'format':'png'})
            report=Path('survey/reports');report.mkdir(exist_ok=True)
            (report/'island_keyboard_ui_20261215.png').write_bytes(base64.b64decode(image['data']))
            cdp.sock.close()
            chrome.terminate();chrome.wait(timeout=10);chrome=None
    report=Path('survey/reports/island_keyboard_browser_20261215.json')
    report.write_text(json.dumps(dict(passed=True,scope='Real headless Chrome keydown/keyup + HTTP + command-state tests only; no ROS, motor commands or vehicle dynamics',physical_vehicle_validated=False,simulation_rollout_performed=False,checks=results),ensure_ascii=False,indent=2)+'\n')
    print(report.read_text())
finally:
    if chrome is not None:
        chrome.terminate()
        try:chrome.wait(timeout=5)
        except subprocess.TimeoutExpired:chrome.kill();chrome.wait()
    quit_tick.set();server.shutdown();server.server_close()

