"""Office regression using touch navigation, without fixing positions in the test.

Start a static server, then run:
uv run --python 3.12 --with playwright python tests/office_mobile.py http://127.0.0.1:8800/
"""
import asyncio
import json
import math
import os
from pathlib import Path
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8800/'
OUT = Path(os.environ.get('QA_OUT', '/tmp/qc-office-mobile'))
OUT.mkdir(parents=True, exist_ok=True)


async def main():
    checks, errors = [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel='chrome', headless=True,
            args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--headless=new'])
        context = await browser.new_context(viewport={'width': 844, 'height': 390},
            device_scale_factor=3, is_mobile=True, has_touch=True)
        page = await context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        await page.goto(URL)
        await page.wait_for_function('window.__ready === true', timeout=120000)
        await page.locator('#hubBtn').tap()
        await page.wait_for_function('!!__dbg.hub')
        await page.wait_for_timeout(500)

        async def finite():
            return await page.evaluate('''() => {
                const h = __dbg.hub, c = __dbg.camera;
                return (!h || [h.p.x,h.p.z,h.p.yaw].every(Number.isFinite)) &&
                    [...c.position.toArray(), ...c.quaternion.toArray()].every(Number.isFinite);
            }''')

        assert await finite(), 'Office player or camera has invalid coordinates'
        checks.append('Office opens with finite player and camera coordinates')
        cdp = await context.new_cdp_session(page)

        async def walk_to(x, z):
            # Send real touch gestures to the joystick. Game state is read only.
            for _ in range(75):
                px, pz = await page.evaluate('[__dbg.hub.p.x, __dbg.hub.p.z]')
                dx, dz = x - px, z - pz
                distance = math.hypot(dx, dz)
                if distance < 0.42:
                    return
                await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart',
                    'touchPoints': [{'id': 0, 'x': 140, 'y': 270}]})
                await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove',
                    'touchPoints': [{'id': 0, 'x': 140 + 46 * dx / distance,
                        'y': 270 + 46 * dz / distance}]})
                await page.wait_for_timeout(min(180, max(50, distance / 3.3 * 1000)))
                await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            raise AssertionError(f'Joystick could not reach {(x, z)} from {(px, pz)}')

        await walk_to(0, -4.4)
        await page.wait_for_function('__dbg.hub.near?.id === "vend"')
        await page.locator('#tP').tap()
        await page.wait_for_function('JSON.parse(localStorage.getItem("qcs_stats") || "{} ").buff === 1')
        stats = await page.evaluate('JSON.parse(localStorage.getItem("qcs_stats"))')
        assert stats['coins'] == 420 and stats['buff'] == 1, stats
        checks.append('Walk to the chai machine and buy a buff by touch')
        await page.screenshot(path=str(OUT / 'office-chai.png'))
        await walk_to(0, 3.2)
        await walk_to(-6.1, 3.2)
        await page.wait_for_function('__dbg.hub.near?.id === "dummy"')
        await page.locator('#tP').tap()
        await page.wait_for_function('__dbg.game?.practice && __dbg.game.phase === "fight"', timeout=45000)
        assert await finite()
        assert await page.evaluate('__dbg.game.p1.meter >= 99')
        checks.append('Walk to the dummy, start practice and receive the purchased buff')
        await page.screenshot(path=str(OUT / 'practice.png'))
        await page.locator('#menuTop').tap()
        await page.wait_for_function('!!__dbg.hub')
        assert await finite()
        checks.append('Practice exits to a working office')
        await walk_to(0, -1.7)
        await walk_to(-4.6, -1.7)
        await page.wait_for_function('__dbg.hub.near?.id === "npc0"')
        opponent = await page.evaluate('__dbg.hub.near.key')
        await page.locator('#tP').tap()
        await page.wait_for_function('__dbg.game?.phase === "fight"', timeout=45000)
        assert await page.evaluate('__dbg.game.p2.key') == opponent
        assert await finite()
        checks.append('Walk to a teammate and start the correct challenge by touch')
        await page.locator('#menuTop').tap()
        await page.wait_for_function('!!__dbg.hub')
        await page.locator('#hubExit').tap()
        await page.locator('#fightBtn').tap()
        await page.wait_for_function('__dbg.game?.phase === "fight"', timeout=45000)
        assert await finite()
        checks.append('Return to character select and start a normal fight without corrupting the camera')
        assert not errors, errors
        result = {'checks': checks, 'errors': errors}
        (OUT / 'result.json').write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2), flush=True)
        await browser.close()


asyncio.run(main())
