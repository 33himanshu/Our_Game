"""Browser QA: uv run --with playwright python server/cloudflare/test/browser.py.

Set GAME_BASE for a published build, RELAY_URL to override its relay, and
QA_PREVIEW=1 to serve this checkout at the GitHub URL inside the test browser.
"""
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[3]
BASE = os.environ.get('GAME_BASE', 'http://127.0.0.1:8000/')
RELAY = os.environ.get('RELAY_URL', 'http://127.0.0.1:8787')
OUT = Path(os.environ.get('QA_OUT', '/tmp/qc-cloudflare-qa'))
OUT.mkdir(parents=True, exist_ok=True)

async def main():
    errors, checks = [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--headless=new'])
        async def page(mobile=False):
            ctx = await browser.new_context(viewport={'width': 844 if mobile else 1100, 'height': 390 if mobile else 640}, is_mobile=mobile, has_touch=mobile)
            if os.environ.get('QA_PREVIEW') == '1':
                async def preview(route):
                    relative = urlparse(route.request.url).path.removeprefix('/Our_Game/') or 'index.html'
                    path = (ROOT / relative).resolve()
                    if not path.is_relative_to(ROOT) or not path.is_file():
                        return await route.fulfill(status=404, body='Not found')
                    await route.fulfill(path=str(path))
                await ctx.route('https://33himanshu.github.io/Our_Game/**', preview)
            # A real published URL plus preview assets exercises the production
            # GitHub Pages origin, relay.json loading and invite path handling.
            await ctx.route('**/relay.json*', lambda r: r.fulfill(json={'url': RELAY}))
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errors.append(str(e)))
            return pg
        host = await page()
        suffix = urlencode({'relay': RELAY, 'nodirect': '1', 'q': 'low'})
        await host.goto(BASE + '?' + suffix)
        await host.wait_for_function('window.__ready === true', timeout=120000)
        await host.click('#friendBtn'); await host.click('#hostBtn')
        await host.wait_for_function("document.getElementById('netMsg').innerText.includes('ROOM CODE')", timeout=30000)
        invite = await host.inner_text('#roomLink')
        parsed = urlparse(invite)
        assert parsed.netloc == '33himanshu.github.io' and parsed.path == '/Our_Game/', invite
        code = parse_qs(parsed.query)['room'][0]
        checks.append('Invite points to the GitHub game exactly once')
        guest = await page(True)
        await guest.goto(BASE + '?' + suffix + '&room=' + code)
        for pg in (host, guest):
            await pg.wait_for_function('window.__ready && __dbg.net?.conn?.open', timeout=120000)
            assert await pg.evaluate('__dbg.net.conn.relay && !__dbg.net.conn.direct')
        checks.append('Desktop and phone-sized player connected through Cloudflare relay, without direct fallback')
        await host.keyboard.press('ArrowRight'); await host.keyboard.press('ArrowRight')
        await host.wait_for_timeout(500)
        await host.click('#fightBtn')
        for pg in (host, guest):
            await pg.wait_for_function('__dbg.game?.phase === "fight"', timeout=60000)
        await host.evaluate('const g=__dbg.game; g.p1.x=-0.5; g.p2.x=0.5;')
        await host.wait_for_timeout(500)
        before = await host.evaluate('__dbg.game.p2.hp')
        await host.keyboard.press('KeyJ')
        await host.wait_for_function('(hp) => __dbg.game.p2.hp < hp', arg=before, timeout=10000)
        await guest.wait_for_function('(hp) => __dbg.game.p2.hp < hp', arg=before, timeout=10000)
        checks.append('Host keyboard punch causes damage on both screens')
        await host.wait_for_timeout(1000)
        await host.evaluate('const g=__dbg.game; g.p1.x=-0.5; g.p2.x=0.5; g.p1.state=g.p2.state="idle"; g.p1.inv=g.p2.inv=0;')
        await guest.wait_for_timeout(600)
        before = await host.evaluate('__dbg.game.p1.hp')
        await guest.locator('#tP').tap()
        await host.wait_for_function('(hp) => __dbg.game.p1.hp < hp', arg=before, timeout=10000)
        checks.append('Guest touch punch reaches the host')
        await host.wait_for_timeout(1000)
        await host.evaluate('__dbg.game.p2.meter=100')
        await guest.wait_for_timeout(600)
        await guest.keyboard.press('KeyO')
        for pg in (host, guest):
            await pg.wait_for_function('!!__dbg.game.dom', timeout=15000)
        checks.append('Guest domain appears on both screens')
        await host.screenshot(path=str(OUT / 'desktop.png'))
        await guest.screenshot(path=str(OUT / 'phone.png'))
        await host.wait_for_function('!__dbg.game.dom', timeout=45000)
        await host.evaluate('__dbg.game.time=1')
        for pg in (host, guest):
            await pg.wait_for_function('__dbg.game.round >= 2', timeout=45000)
        hscore = await host.evaluate('__dbg.game.wins')
        await guest.wait_for_function('(score) => JSON.stringify(__dbg.game.wins)===JSON.stringify(score)', arg=hscore)
        checks.append('Round ends and the next round and score synchronize')
        await guest.close()
        await host.wait_for_function('!__dbg.net', timeout=15000)
        checks.append('Closing the guest returns the host to the menu')
        assert not errors, errors
        result = {'checks': checks, 'browserErrors': errors, 'relay': RELAY, 'invite': invite}
        (OUT / 'result.json').write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2), flush=True)
        await browser.close()

asyncio.run(main())
