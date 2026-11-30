"""Touch UI regression. Start server/serve_share.py . 8814, then:
uv run --python 3.12 --with playwright python tests/mobile_ui.py [URL]
Tests use real touch input; artifacts go to /tmp/qc-mobile-ui by default.
"""
import asyncio, json, os, sys
from pathlib import Path
from playwright.async_api import async_playwright
BASE = sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8814/'
OUT = Path(os.environ.get('QA_OUT', '/tmp/qc-mobile-ui')); OUT.mkdir(parents=True, exist_ok=True)
results=[]
def record(name, detail=None):
    results.append({'check':name,'detail':detail}); print(name, detail or '', flush=True)
async def snapshot(page, name): await page.screenshot(path=str(OUT/(name+'.png')))
async def ready(page):
    await page.wait_for_function('window.__ready===true', timeout=120000)
    await page.evaluate("window.__statusClosed=true; document.getElementById('status').classList.add('hidden')")
async def press(locator):
    if locator.page.viewport_size["width"] < 1000: await locator.tap()
    else: await locator.click()
async def fight(page):
    await press(page.locator('#fightBtn')); await page.wait_for_function('__dbg.game?.phase==="fight"', timeout=60000)
async def visible_controls(page, selector):
    for locator in await page.locator(selector).all():
        if not await locator.is_visible(): continue
        await locator.scroll_into_view_if_needed()
        valid = await locator.evaluate('''e=>{const r=e.getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth&&(t===e||e.contains(t))}''')
        assert valid, await locator.evaluate('e=>({id:e.id,text:e.textContent,rect:e.getBoundingClientRect().toJSON()})')
async def main():
    errors=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
        for w,h in [(844,390),(667,375),(568,320),(1280,800)]:
            mobile=w<1000
            ctx=await browser.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile,device_scale_factor=2)
            page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(BASE);await ready(page)
            await visible_controls(page,'#menuBody button');record(f'{w}x{h} menu controls fit or scroll into reach')
            await page.locator('#menuBody').evaluate('e=>e.scrollTop=0');await snapshot(page,f'menu-{w}')
            await press(page.locator('#friendBtn'));await visible_controls(page,'#netPanel button,#netPanel input');record(f'{w}x{h} friend dialog controls reachable')
            await press(page.locator('#netClose'));await fight(page)
            overlap=await page.evaluate('''()=>{const a=document.getElementById('topbtns').getBoundingClientRect();return ['mt1','st1'].map(id=>{const b=document.getElementById(id).getBoundingClientRect();return Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top))})}''')
            assert max(overlap)==0,overlap
            await visible_controls(page,'#topbtns button,#acts button');record(f'{w}x{h} fight controls reachable and opponent meters clear')
            await snapshot(page,f'fight-{w}')
            if mobile:
                await press(page.locator('#fightToolsBtn')); await visible_controls(page,'#topbtns button')
                overlaps=await page.evaluate('''()=>{const a=document.getElementById('topbtns').getBoundingClientRect();return [...document.querySelectorAll('#mt0,#st0,#mt1,#st1,#stick,#acts button')].map(e=>{const b=e.getBoundingClientRect();return {id:e.id,area:Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top))}})}''')
                assert all(o['area']==0 for o in overlaps),overlaps
                await press(page.locator('#emoBtn')); assert not await page.locator('#topbtns').evaluate('e=>e.classList.contains("expanded")')
                await press(page.locator('#emoTray button').first); assert await page.locator('#emoTray').is_hidden()
                record(f'{w}x{h} compact More controls and emotes are reachable')
            await press(page.locator('#pauseBtn'));await page.wait_for_function('__dbg.game.paused')
            before=await page.evaluate('[__dbg.game.time,__dbg.game.p1.hp,__dbg.game.p2.hp,__dbg.game.p1.x]');await page.wait_for_timeout(1300)
            assert before==await page.evaluate('[__dbg.game.time,__dbg.game.p1.hp,__dbg.game.p2.hp,__dbg.game.p1.x]')
            await press(page.locator('#resumeBtn'));assert not await page.evaluate('__dbg.game.paused');record(f'{w}x{h} pause and resume freeze game state')
            if w==844:
                # Holding the joystick while rotating must release all input.
                cdp=await ctx.new_cdp_session(page)
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'id':0,'x':130,'y':280}]})
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'id':0,'x':190,'y':280}]})
                await page.wait_for_timeout(200);assert await page.evaluate('!!window.__stick')
                punch=await page.locator('#tP').bounding_box()
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'id':0,'x':190,'y':280},{'id':1,'x':punch['x']+punch['width']/2,'y':punch['y']+punch['height']/2}]})
                assert await page.locator('#tP').evaluate('e=>e.classList.contains("dn")')
                await page.set_viewport_size({'width':390,'height':844});await page.wait_for_function('__dbg.game.paused')
                assert await page.evaluate('window.__stick===null');assert not await page.locator('#tP').evaluate('e=>e.classList.contains("dn")')
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                before=await page.evaluate('[__dbg.game.time,__dbg.game.p1.hp]');await page.wait_for_timeout(1300)
                assert before==await page.evaluate('[__dbg.game.time,__dbg.game.p1.hp]');await snapshot(page,'portrait-paused')
                await page.set_viewport_size({'width':844,'height':390});await page.wait_for_function('!__dbg.game.paused')
                record('Portrait auto-pause restores play and releases held joystick and attack touches')
                await press(page.locator('#pauseBtn'));await page.set_viewport_size({'width':390,'height':844});await page.set_viewport_size({'width':844,'height':390})
                assert await page.evaluate('__dbg.game.paused && __dbg.game.manualPaused');await press(page.locator('#resumeBtn'));record('Manual pause survives portrait/landscape rotation')
                await page.keyboard.press('Escape');assert await page.evaluate('__dbg.game.paused');await page.keyboard.press('Escape');assert not await page.evaluate('__dbg.game.paused');record('Escape uses the same pause state')
                await page.evaluate("dispatchEvent(new Event('blur'))");assert await page.evaluate('__dbg.game.paused');await press(page.locator('#resumeBtn'));record('App blur pauses solo and requires resume')
            await ctx.close()
        # Two touch clients exercise the existing real relay protocol.
        contexts=[];pages=[]
        for i in range(2):
            ctx=await browser.new_context(viewport={'width':844,'height':390},is_mobile=True,has_touch=True);contexts.append(ctx)
            page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));pages.append(page)
        host,guest=pages
        await host.goto(BASE+'?nodirect=1');await ready(host);await press(host.locator('#friendBtn'));await press(host.locator('#hostBtn'))
        await host.wait_for_function('document.getElementById("netMsg").textContent.includes("ROOM CODE")',timeout=20000)
        code=await host.evaluate('__dbg.net.code');link=await host.locator('#roomLink').inner_text()
        await press(host.locator('#netClose'));await press(host.locator('#friendBtn'));assert await host.locator('#roomLink').inner_text()==link
        assert await host.locator('#hostBtn').is_disabled();record('Hosted room reopens with same code/link and prevents duplicate hosting',code)
        await guest.goto(BASE+'?room='+code+'&nodirect=1');await ready(guest)
        for page in pages:await page.wait_for_function('__dbg.net?.conn?.open',timeout=30000)
        await fight(host);await guest.wait_for_function('__dbg.game?.phase==="fight"',timeout=30000)
        for page in pages:assert await page.locator('#pauseBtn').is_hidden()
        cdp=await contexts[1].new_cdp_session(guest)
        await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'id':0,'x':130,'y':280}]})
        await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'id':0,'x':190,'y':280}]})
        await host.wait_for_function('__dbg.net.remote.right===true')
        await guest.set_viewport_size({'width':390,'height':844});await host.wait_for_function('__dbg.net.remote.right===false')
        assert not await host.evaluate('__dbg.game.paused');assert not await guest.evaluate('__dbg.game.paused')
        assert 'Online match stays live' in await guest.locator('#rotNote').inner_text();record('Online rotation sends neutral input, explains live play and does not pause either client')
        await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        await guest.close();await host.wait_for_function('!__dbg.net',timeout=15000);record('Online disconnect returns host to menu')
        # More starts closed each time the player returns to a match.
        await fight(host)
        assert not await host.locator('#topbtns').evaluate('e=>e.classList.contains("expanded")')
        await press(host.locator('#fightToolsBtn')); await press(host.locator('#menuTop'))
        assert not await host.locator('#topbtns').evaluate('e=>e.classList.contains("expanded")')
        record('More closes when leaving a fight')
        # A missing fallback library must leave hosting retryable after a connection error.
        await host.evaluate("()=>{window.Peer=undefined;window.WebSocket=function(){throw new Error('test offline')}}")
        await press(host.locator('#friendBtn')); await press(host.locator('#hostBtn'))
        await host.wait_for_function("!__dbg.net && document.getElementById('netMsg').textContent.includes('Could not open')")
        assert await host.locator('#hostBtn').is_enabled()
        record('Failed hosting without Peer fallback can be retried')
        assert not errors,errors
        (OUT/'results.json').write_text(json.dumps({'checks':results,'browserErrors':errors},indent=2));await browser.close()
asyncio.run(main())
