"""Two-client version compatibility over the normal local relay.

uv run --python 3.12 --with playwright python tests/net_version.py http://127.0.0.1:8821/
Legacy wire peers intentionally send no hello, as the previous released game did.
"""
import asyncio
import json
import os
import random
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8821/').rstrip('/') + '/'
OUT = Path(os.environ.get('QA_OUT', '/tmp/qc-net-version'))
OUT.mkdir(parents=True, exist_ok=True)
checks, errors = [], []


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel='chrome', headless=True,
            args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'])

        async def game_page():
            ctx = await browser.new_context(viewport={'width':844, 'height':390}, is_mobile=True, has_touch=True)
            page = await ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            await page.add_init_script('''window.sent=[];const send=WebSocket.prototype.send;
                WebSocket.prototype.send=function(data){try{window.sent.push(JSON.parse(data))}catch{}return send.call(this,data)};''')
            await page.goto(URL + '?q=low&nodirect=1&relay=' + URL.rstrip('/'))
            await page.wait_for_function('window.__ready', timeout=120000)
            await page.evaluate("window.__statusClosed=true;document.getElementById('status').classList.add('hidden')")
            await page.locator('#tabP1').tap()
            await page.locator('#cards [data-k=lyra]').tap()
            return ctx, page

        async def host(page):
            await page.locator('#friendBtn').tap(); await page.locator('#hostBtn').tap()
            await page.locator('#roomLink').wait_for()
            assert 'v=2026.12.01.1' in await page.locator('#roomLink').inner_text()
            return await page.evaluate('__dbg.net.code')

        async def join(page, code):
            await page.locator('#friendBtn').tap()
            await page.locator('#codeIn').fill(code); await page.locator('#joinBtn').tap()

        hc, h = await game_page(); gc, g = await game_page()
        await join(g, await host(h))
        for page in [h, g]: await page.wait_for_function('__dbg.net?.compatible === true')
        await g.locator('#cards [data-k=lyra]').tap()
        await h.wait_for_function('document.querySelector("#cards [data-k=lyra]").classList.contains("p2")')
        await h.locator('#fightBtn').tap()
        for page in [h, g]:
            await page.wait_for_function('__dbg.game?.phase === "fight"', timeout=45000)
            assert await page.evaluate('[__dbg.game.p1.key,__dbg.game.p2.key]') == ['lyra', 'lyra']
            assert await page.evaluate('window.sent[0].t') == 'hello'
        checks.append('Matching versions exchange Lyra selections and start the same match')
        print(checks[-1], flush=True)
        await gc.close(); await h.wait_for_function('!__dbg.net && !__dbg.game'); await hc.close()

        # Test both roles against a mismatched modern build and a pre-handshake build.
        for role, version in [('host','older'),('guest','older'),('host',None),('guest',None)]:
            print('Checking', role, version, flush=True)
            ctx, page = await game_page()
            rawctx = await browser.new_context()
            raw = await rawctx.new_page()
            # Use a real local response so Chrome classifies the socket's
            # address space correctly; no routed document or LNA bypass.
            await raw.goto(URL + 'relay.json')
            code = await host(page) if role == 'host' else ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ',k=4))
            endpoint = urlsplit(URL)
            wsurl = ('wss' if endpoint.scheme == 'https' else 'ws') + '://' + endpoint.netloc + '/ws?room=' + code + '&role=' + ('guest' if role == 'host' else 'host')
            await raw.evaluate('''({url,version})=>{
                window.received=[];window.rawReady=false;window.socket=new WebSocket(url);
                socket.onmessage=e=>{const m=JSON.parse(e.data);received.push(m);
                    if(m.t==='_ready')rawReady=true;
                    if(m.t==='_open'){
                        if(version!==null)socket.send(JSON.stringify({t:'hello',version}));
                        else {socket.send(JSON.stringify({t:'pick',side:'p1',k:'aman'}));
                            socket.send(JSON.stringify({t:'start',p1:'aman',p2:'charan'}));}
                    }
                };
            }''', {'url':wsurl, 'version':version})
            if role == 'guest':
                await raw.wait_for_function('window.rawReady'); await join(page, code)
            if version is None:
                await page.wait_for_function('__dbg.net?.conn?.open')
                await page.locator('#netClose').tap()
                await page.locator('#fightBtn').dispatch_event('click')
                assert await page.evaluate('!__dbg.game'), 'Pending handshake must block local starts'
                assert await page.locator('#netPanel').is_visible()
            try:
                await page.wait_for_function('!__dbg.net && document.getElementById("netMsg").textContent.includes("Both players: refresh")',timeout=12000)
            except Exception:
                print(await page.evaluate('({net:!!__dbg.net,msg:document.getElementById("netMsg").textContent,sent:window.sent})'))
                print('raw received',await raw.evaluate('window.received'))
                raise
            await page.wait_for_timeout(150)
            assert await page.evaluate('!__dbg.game')
            assert await page.locator('#netPanel').is_visible()
            assert await page.locator('#hostBtn').is_enabled()
            sent = await page.evaluate('window.sent')
            assert sent and all(m['t']=='hello' for m in sent), sent
            # Late close must preserve the explanation rather than replacing it with "friend left".
            assert 'Both players: refresh' in await page.locator('#netMsg').inner_text()
            checks.append(f'{role}: {"missing hello times out" if version is None else "different version rejected"}; no selection/start leaked')
            await ctx.close(); await rawctx.close()
        assert not errors, errors
        result = {'checks':checks,'browserErrors':errors}
        (OUT/'results.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
        await browser.close()


if __name__ == '__main__': asyncio.run(main())
