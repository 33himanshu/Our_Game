"""LYRA roster/gameplay regression against the normal static + relay server.

uv run --python 3.12 --with playwright python tests/lyra_character.py http://127.0.0.1:8821/
Uses touch on phone viewports and mouse/keyboard on desktop. Combat fixtures only
place fighters and fill meter so the actual input paths can be tested reliably.
"""
import asyncio
import json
import math
import os
from pathlib import Path
import sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8821/'
OUT = Path(os.environ.get('QA_OUT', '/tmp/qc-lyra'))
OUT.mkdir(parents=True, exist_ok=True)
ROSTER = ['himanshu', 'aman', 'charan', 'big_vegas', 'ortiz', 'ranveer', 'lyra']
checks, errors = [], []


def record(check):
    checks.append(check)
    print(check, flush=True)


async def press(page, selector):
    control = page.locator(selector)
    if await page.evaluate("matchMedia('(pointer:coarse)').matches"):
        if selector in ('#tS', '#tD', '#tU') and not await page.locator('#powerMenu').is_visible():
            await page.locator('#tPower').tap()
        await control.tap()
    else:
        await control.click()


async def ready(page, url=URL):
    page.on('pageerror', lambda error: errors.append(str(error)))
    await page.goto(url + ('&' if '?' in url else '?') + 'q=low&relay=' + URL.rstrip('/'))
    await page.wait_for_function('window.__ready === true', timeout=120000)
    await page.evaluate("window.__statusClosed=true;document.getElementById('status').classList.add('hidden');window.__cpuOff=true")
    assert await page.evaluate('Object.keys(__dbg.CHARS)') == ROSTER


async def select(page, player, opponent='himanshu'):
    await press(page, '#tabP1')
    await press(page, f'#cards [data-k="{player}"]')
    await press(page, '#tabCPU')
    await press(page, f'#cards [data-k="{opponent}"]')


async def fight(page):
    await press(page, '#fightBtn')
    await page.wait_for_function('__dbg.game?.phase === "fight"', timeout=45000)
    assert await page.evaluate('''() => {
        const g=__dbg.game;
        return [g.p1,g.p2].every(f=>[f.x,f.y,...f.root.position.toArray()].every(Number.isFinite));
    }''')


async def fixture(page):
    await page.evaluate('''() => {
        const g=__dbg.game;g.p1.x=-.4;g.p2.x=.4;g.p1.facing=1;g.p2.facing=-1;
        [g.p1,g.p2].forEach(f=>Object.assign(f,{state:'idle',t:0,vx:0,vy:0,y:0,stun:0,invT:0,buf:null,chain:'',hp:100,stam:100,cpu:false,critNext:false,parryNext:false}));
        g.p1.meter=100;g.p2.meter=0;g.hitstop=0;
    }''')


async def action(page, selector, key):
    if page.viewport_size['width'] < 1000:
        await press(page, selector)
    else:
        await page.keyboard.press(key)


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel='chrome', headless=True,
            args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'])
        for width, height in [(1280, 800), (844, 390), (568, 320)]:
            mobile = width < 1000
            context = await browser.new_context(viewport={'width':width,'height':height},
                is_mobile=mobile,has_touch=mobile,device_scale_factor=2)
            page = await context.new_page()
            await ready(page)
            tiles = page.locator('#cards .tile')
            assert await tiles.count() == 7
            for tile in await tiles.all():
                await tile.scroll_into_view_if_needed()
                assert await tile.evaluate('''e => {
                    const r=e.getBoundingClientRect(),n=e.querySelector('.tn'),img=e.querySelector('img');
                    const target=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                    return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&
                        e.contains(target)&&n.scrollWidth<=n.clientWidth&&(!img||(img.complete&&img.naturalWidth>0));
                }'''), await tile.get_attribute('data-k')
            await select(page, 'lyra')
            description=await page.locator('#infoL').text_content()
            assert all(name in description for name in ['GALE STEP','EMERALD TEMPEST','RIPOSTE','SKYFALL'])
            assert all(name not in description for name in ['WIND CUTTER','WHISPERING GROVE'])
            await page.wait_for_timeout(300)
            await page.screenshot(path=str(OUT/f'roster-{width}.png'))
            record(f'{width}x{height}: six fighters and Random fit; LYRA portrait/select work')
            await fight(page)
            assert await page.evaluate('__dbg.game.p1.key') == 'lyra'
            assert await page.locator('#tP').inner_text() == 'SLASH'
            await fixture(page)
            await action(page, '#tP', 'j')
            await page.wait_for_function('__dbg.game.p2.hp < 100')
            record(f'{width}x{height}: LYRA basic attack hits without missing move-name errors')
            await page.screenshot(path=str(OUT/f'fight-{width}.png'))
            if width == 844:
                for name, selector, key, active, done, capture_ms in [
                    ('gale-step','#tS','l','__dbg.game.p1.state === "super"','__dbg.game.p1.state !== "super"',280),
                    ('riposte','#tD','o','__dbg.game.dom?.key === "lyra"','!__dbg.game.dom',250),
                    ('skyfall','#tU','u','__dbg.game.ult?.key === "lyra"','!__dbg.game.ult',1050)]:
                    await page.wait_for_timeout(700)
                    await fixture(page)
                    await action(page, selector, key)
                    await page.wait_for_function(active, timeout=5000)
                    await page.wait_for_timeout(capture_ms)
                    await page.screenshot(path=str(OUT/f'lyra-{name}.png'))
                    await page.wait_for_function(done, timeout=10000)
                    record(f'Phone: LYRA {name} starts and completes through touch input')
            await press(page, '#menuTop')
            if width == 1280:
                for opponent in ROSTER:
                    await select(page, 'lyra', opponent)
                    await fight(page)
                    assert await page.evaluate('__dbg.game.p2.key') == opponent
                    await press(page, '#menuTop')
                record('LYRA completes intro/banter against every fighter, including mirror match')
            await select(page, 'lyra')
            await press(page, '#hubBtn')
            await page.wait_for_function('__dbg.hub?.p.key === "lyra"')
            assert await page.locator('#tP').inner_text() == 'PUNCH'
            assert await page.evaluate('[__dbg.hub.p.x,__dbg.hub.p.z,__dbg.hub.p.yaw].every(Number.isFinite)')
            await press(page, '#hubExit')
            if width == 844:
                # Save fixture leaves only LYRA unbeaten, so she must be at a rotating desk.
                await page.evaluate('''() => localStorage.setItem('qcs_stats',JSON.stringify({coins:500,beat:{aman:1,charan:1,big_vegas:1,ortiz:1}}))''')
                await select(page, 'himanshu', 'lyra')
                await press(page, '#hubBtn')
                await page.wait_for_function('__dbg.hub?.npcs.some(n=>n.key === "lyra")')
                assert 'LYRA' in await page.locator('#hubGoal').inner_text()
                cdp = await context.new_cdp_session(page)
                for target_x,target_z in [(0,-1.7),(-4.6,-1.7)]:
                    for _ in range(75):
                        px,pz = await page.evaluate('[__dbg.hub.p.x,__dbg.hub.p.z]')
                        dx,dz = target_x-px,target_z-pz
                        distance=math.hypot(dx,dz)
                        if distance < .4: break
                        await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'id':0,'x':140,'y':270}]})
                        await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'id':0,'x':140+46*dx/distance,'y':270+46*dz/distance}]})
                        await page.wait_for_timeout(min(180,max(50,distance/3.3*1000)))
                        await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                await page.wait_for_function('__dbg.hub.near?.key === "lyra"')
                await press(page, '#tP')
                await page.wait_for_function('__dbg.game?.p2.key === "lyra" && __dbg.game.phase === "fight"',timeout=45000)
                assert await page.locator('#tP').inner_text() == 'PUNCH'
                record('Phone office: LYRA is playable, required for progression, greets and accepts a challenge')
            else:
                record(f'{width}x{height}: LYRA enters and leaves office with finite coordinates')
            await context.close()
        # Existing relay messages carry the sixth character without protocol changes.
        contexts = [await browser.new_context(viewport={'width':844,'height':390},is_mobile=True,has_touch=True) for _ in range(2)]
        host,guest = [await c.new_page() for c in contexts]
        await ready(host, URL+'?nodirect=1')
        await select(host,'lyra')
        await press(host,'#friendBtn');await press(host,'#hostBtn')
        await host.wait_for_function('document.getElementById("netMsg").textContent.includes("ROOM CODE")',timeout=20000)
        code=await host.evaluate('__dbg.net.code')
        await ready(guest,URL+'?nodirect=1&room='+code)
        for page in [host,guest]:await page.wait_for_function('__dbg.net?.conn?.open',timeout=30000)
        await guest.wait_for_function('document.querySelector("#cards [data-k=lyra]").classList.contains("p1")')
        await guest.evaluate("__dbg.net.conn.send({t:'pick',side:'p2',k:'not-a-fighter'})")
        await guest.evaluate("__dbg.net.conn.send({t:'pick',side:'p1',k:'ortiz'})")
        await host.evaluate("__dbg.net.conn.send({t:'start',p1:'not-a-fighter',p2:'aman'})")
        await host.wait_for_timeout(300)
        assert await host.locator('#cards [data-k=lyra]').evaluate('e=>e.classList.contains("p1")')
        assert not await guest.evaluate('!!__dbg.game')
        await fight(host)
        await guest.wait_for_function('__dbg.game?.phase === "fight"',timeout=45000)
        for page in [host,guest]:assert await page.evaluate('__dbg.game.p1.key') == 'lyra'
        assert await host.locator('#tP').inner_text() == 'SLASH'
        assert await guest.locator('#tP').inner_text() == 'PUNCH'
        await press(host,'#menuTop')
        await guest.wait_for_function('!__dbg.game')
        await press(guest,'#cards [data-k=lyra]')
        await host.wait_for_function('document.querySelector("#cards [data-k=lyra]").classList.contains("p2")')
        await fight(host)
        await guest.wait_for_function('__dbg.game?.phase === "fight"',timeout=45000)
        assert await guest.locator('#tP').inner_text() == 'SLASH'
        record('Two phones: LYRA selects/syncs/starts online; invalid roster keys and wrong-side picks ignored')
        assert not errors,errors
        (OUT/'results.json').write_text(json.dumps({'checks':checks,'browserErrors':errors},indent=2))
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
