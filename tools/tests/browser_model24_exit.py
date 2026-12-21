"""Offline report playback, errors and mobile layout smoke check."""
import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[2]


async def main():
    output=ROOT/'reports/model24_exit_browser_20261207';output.mkdir(exist_ok=True)
    errors=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
        page=await browser.new_page(viewport={'width':1440,'height':1100},device_scale_factor=1)
        page.on('pageerror',lambda e:errors.append(str(e)))
        await page.goto((ROOT/'docs/model24_exit_20261207/index.html').as_uri())
        await page.wait_for_function("document.querySelector('#hud').textContent.includes('새 버전')")
        await page.locator('#play').click();await page.wait_for_timeout(350)
        assert float(await page.locator('#time').input_value())>0
        await page.locator('#play').click()
        await page.locator('#time').evaluate("e => { e.value='30'; e.dispatchEvent(new Event('input')); }")
        assert '30.0s' in await page.locator('#clock').inner_text()
        await page.locator('#map').screenshot(path=str(output/'playback.png'))
        await page.evaluate('scrollTo(0,0)')
        await page.screenshot(path=str(output/'opening.png'))
        await page.screenshot(path=str(output/'desktop.png'),full_page=True)
        await page.set_viewport_size({'width':390,'height':844})
        await page.screenshot(path=str(output/'mobile.png'),full_page=True)
        overflow=await page.evaluate('document.documentElement.scrollWidth > innerWidth+1')
        assert not overflow and not errors
        await browser.close()
    (output/'result.json').write_text(json.dumps(dict(passed=True,errors=errors,mobile_overflow=overflow),indent=2)+'\n')
    print('Offline report playback, page errors and mobile width: passed')


if __name__=='__main__':asyncio.run(main())
