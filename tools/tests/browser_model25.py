"""Browser smoke tests; local viewer is a labelled fixture, not live ROS."""
import json
from pathlib import Path
import sys
import threading
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_monitor'))
from f1tenth_monitor.core import MapData, MonitorState
from f1tenth_monitor.server import MonitorServer
from playwright.sync_api import sync_playwright


def main():
    output = ROOT/'reports/model25_browser_20261208'; output.mkdir(exist_ok=True)
    state = MonitorState(MapData(ROOT/'maps/qualifying_20261201/map.yaml'), source='model25_causal')
    fixture = np.load(ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames/preflight_scans.npz')
    pose = fixture['initial_pose']; raw = fixture['ranges'][0].astype(float)[::6]
    angles = float(fixture['angle_min'])+np.arange(len(fixture['ranges'][0]))[::6]*float(fixture['angle_increment'])
    good = np.isfinite(raw)&(raw>.1)&(raw<12.)
    local = np.c_[raw[good]*np.cos(angles[good])+.13, raw[good]*np.sin(angles[good])]
    c,s = np.cos(pose[2]), np.sin(pose[2]); points = local@np.array([[c,s],[-s,c]])+pose[:2]
    def update():
        state.update_scan(local); state.frame(pose, points, np.diag([.03**2,.03**2,.02**2]), 100., source_frame='base_link')
        state.update_telemetry('command', dict(speed_mps=2., steering_rad=.02))
        state.update_telemetry('prediction', dict(speed_mps=1.9, steering_rad=.03))
        state.update_telemetry('vehicle', dict(speed_mps=1.8, motor_current_a=2., voltage_v=24., fault_code=0))
    update(); server = MonitorServer(state, 0, on_initial=lambda *x:None); server.start()
    stopped = threading.Event()
    def refresh():
        while not stopped.wait(.1): update()
    thread = threading.Thread(target=refresh, daemon=True); thread.start()
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True, args=['--no-sandbox'])
            page = browser.new_page(viewport={'width':1440,'height':1050})
            page.on('pageerror', lambda error:errors.append(str(error)))
            page.goto((ROOT/'docs/model25_map_segment/index.html').as_uri())
            page.wait_for_function('document.getElementById("clock").textContent.includes("초")')
            page.locator('#play').click(); page.wait_for_timeout(700)
            assert int(page.locator('#time').input_value()) > 0
            page.locator('#play').click()
            page.locator('#scan').uncheck(); page.locator('#scan').check()
            page.locator('#view').select_option('bad')
            page.locator('#time').evaluate('(e)=>{e.value=e.max;e.dispatchEvent(new Event("input"));}')
            assert 'controller_stop' in page.locator('#frame-info').inner_text()
            page.screenshot(path=str(output/'report_desktop.png'), full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            page.screenshot(path=str(output/'report_mobile.png'), full_page=True)
            page.set_viewport_size({'width':1440,'height':1050})
            page.goto('http://127.0.0.1:%d'%server.port)
            page.wait_for_function('document.getElementById("source").textContent.includes("모델25")')
            page.wait_for_function('document.getElementById("command-speed").textContent.includes("2.00")')
            assert '정답 위치가 아닙니다' in page.locator('#source-note').inner_text()
            assert page.locator('#initialize').is_enabled()
            page.screenshot(path=str(output/'viewer_fixture.png'), full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            assert not errors, errors
            browser.close()
        result = dict(passed=True, browser='installed Chrome/Playwright', page_errors=errors,
            checks=['self-contained file opening', 'playback and slider', 'failure trial visible',
                    'source labels', 'telemetry', 'initial pose button available', 'mobile no horizontal overflow'],
            live_viewer_scope='ROS-free fixture backend only; not live Jetson or vehicle validation')
        (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result, indent=2))
    finally:
        stopped.set(); thread.join(2.); server.close()


if __name__ == '__main__':
    main()
