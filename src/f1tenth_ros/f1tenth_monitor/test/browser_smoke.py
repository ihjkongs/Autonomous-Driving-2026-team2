"""Optional browser integration test; requires Playwright and installed Chrome.

Recorded SLAM frames exercise the preview. The initialization case uses an
isolated test backend and is not a real AMCL/ROS localization validation.
"""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import sys
import threading
import time

sys.path.insert(0,str(Path(__file__).parents[1]))
from f1tenth_monitor.core import MapData, MonitorState
from f1tenth_monitor.preview import Replay
from f1tenth_monitor.server import MonitorServer


def main(output):
    from playwright.sync_api import sync_playwright
    root=Path(__file__).resolve().parents[4]
    chrome=shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        raise SystemExit('Install Chrome/Chromium for this optional browser test')
    map_data=MapData(root/'maps/qualifying_20261201/map.yaml')
    with gzip.open(root/'reports/data/monitor_demo_20261204.json.gz','rt') as stream:
        session=json.load(stream)
    state=MonitorState(map_data)
    replay=Replay(state,session)
    replay.tick(12.);replay.tick(0.)
    server=MonitorServer(state,0,on_playback=replay.control)
    server.start()
    stop=threading.Event()
    def tick():
        while not stop.wait(.1):replay.tick(.1)
    thread=threading.Thread(target=tick,daemon=True);thread.start()
    calls=[]
    other=MonitorState(map_data)
    init_server=MonitorServer(other,0,on_initial=lambda x,y,yaw:calls.append((x,y,yaw)))
    init_server.start()
    output.mkdir(parents=True,exist_ok=True)
    errors=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=chrome,headless=True,args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1480,'height':1080})
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto('http://127.0.0.1:%d'%server.port,wait_until='domcontentloaded')
            page.wait_for_function('document.getElementById("source").textContent.includes("SLAM")')
            page.wait_for_timeout(500)
            page.locator('#play-pause').click();page.wait_for_timeout(400)
            assert page.locator('#play-pause').inner_text()=='재생'
            page.locator('#replay-rate').select_option('2');page.wait_for_timeout(400)
            assert replay.rate==2.
            page.locator('#show-scan').uncheck();page.locator('#show-scan').check()
            page.locator('#show-path').uncheck();page.locator('#show-path').check()
            page.locator('#zoom-in').click();page.locator('#fit').click()
            page.screenshot(path=str(output/'desktop.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(300)
            page.locator('#fit').click();page.wait_for_timeout(100)
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            page.screenshot(path=str(output/'mobile.png'),full_page=True)
            page.route('**/api/state',lambda route:route.abort());page.wait_for_timeout(700)
            assert page.locator('#status').inner_text()=='연결 끊김'
            assert page.locator('#speed').inner_text()=='—'
            page.unroute('**/api/state');page.wait_for_timeout(1800)
            assert page.locator('#connection').inner_text()=='화면 연결됨'
            page.set_viewport_size({'width':1480,'height':1080})
            page.goto('http://127.0.0.1:%d'%init_server.port,wait_until='domcontentloaded')
            page.wait_for_function('document.getElementById("initialize").disabled===false')
            page.wait_for_timeout(300)
            page.locator('#initialize').click()
            point=page.evaluate('screen(-0.13,0)');box=page.locator('#map').bounding_box()
            x,y=box['x']+point[0],box['y']+point[1]
            page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+50,y,steps=5);page.mouse.up()
            page.locator('#send-initial').click();page.wait_for_timeout(300)
            assert len(calls)==1 and abs(calls[0][0]+.13)<.01 and abs(calls[0][2])<.02
            assert not errors,errors
            result=dict(browser=browser.version, javascript_errors=errors,
                desktop_and_mobile=True, replay_controls=True, disconnect_and_reconnect=True,
                initial_pose_ui=True, initial_pose_callback=calls[0],
                real_ros_amcl_runtime_validated=False)
            browser.close()
    finally:
        stop.set();thread.join(timeout=2);server.close();init_server.close()
    (output/'browser_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('/tmp/f1tenth-monitor-browser'))
    main(parser.parse_args().output)
