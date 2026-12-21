"""Optional Chrome/Playwright check; start the replay server on port8788 first."""
import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
out=ROOT/'reports/model24_replay_20261207_artifacts';out.mkdir(exist_ok=True)
errors=[]
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1500,'height':1140},device_scale_factor=1)
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:8788',wait_until='load',timeout=60000)
 page.wait_for_function('document.getElementById("speed").textContent!=="—"',timeout=60000)
 page.locator('#play').click();page.wait_for_timeout(700);page.locator('#play').click()
 assert page.evaluate('now')>78
 page.get_by_role('button',name='직선 초입 1',exact=True).click()
 page.locator('#rate').select_option('0.25')
 page.evaluate('seek(80.25)')
 page.screenshot(path=str(out/'desktop.png'),full_page=True)
 page.locator('#lidar').uncheck();page.locator('#lidar').check()
 page.locator('#trail').uncheck();page.locator('#trail').check()
 page.locator('#follow').check();page.locator('#follow').uncheck();page.locator('#fit').click()
 page.locator('#run').select_option('1');page.wait_for_timeout(200)
 assert page.evaluate('run.cap')==6
 page.locator('#run').select_option('0')
 page.get_by_role('button',name='J턴 근접 후보 1',exact=True).click()
 assert 115<page.evaluate('now')<117
 page.evaluate('seek(116.4)')
 page.screenshot(path=str(out/'jturn.png'),full_page=True)
 # Physical raw-distance hover should report a selected real beam.
 result=page.evaluate('''()=>{const f=frames[index],r=Number(document.getElementById('range').value),c=document.getElementById('ego').getBoundingClientRect(),q=Math.min((c.width-32)/(r*2),(c.height-26)/(r*1.35));const k=540,dist=ranges[index*run.ray_count+k]/1000,a=run.scan_metadata.angle_min+k*run.scan_metadata.angle_increment;return {x:c.x+c.width/2-dist*Math.sin(a)*q,y:c.y+c.height*.76-dist*Math.cos(a)*q};}''')
 page.mouse.move(result['x'],result['y']);page.wait_for_timeout(100)
 assert '원본' in page.locator('#ray').inner_text()
 page.set_viewport_size({'width':420,'height':1000});page.wait_for_timeout(150)
 assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
 page.screenshot(path=str(out/'mobile.png'),full_page=True)
 # Check a standalone file:// copy, without the local HTTP service.
 page.goto((ROOT/'docs/model24_drive_replay_20261207/index.html').as_uri(),wait_until='load',timeout=60000)
 page.wait_for_function('document.getElementById("speed").textContent!=="—"')
 assert not errors,errors
 (out/'browser_result.json').write_text(json.dumps(dict(javascript_errors=errors,play_pause=True,both_runs=True,bookmarks=True,layers=True,raw_beam_hover=True,mobile_no_overflow=True,standalone_file=True),indent=2)+'\n')
 browser.close()
print('Browser checks passed')
