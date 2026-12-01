"""LYRA combat outcomes and two-phone host authority.

Run with the game's local relay server:
uv run --python 3.12 --with playwright python tests/lyra_powers.py http://127.0.0.1:8821/
Fixtures place the fighters/fill meter; power activation and multiplayer blocking
use real touch/key input. Incoming counter strikes use the game's normal move loop.
"""
import asyncio
import json
import os
from pathlib import Path
import sys
from playwright.async_api import async_playwright
import lyra_character as ui

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8821/'
ui.URL = URL
OUT = Path(os.environ.get('QA_OUT', '/tmp/qc-lyra-powers'))
OUT.mkdir(parents=True, exist_ok=True)
checks = []


def record(name, **detail):
    checks.append({'check':name, **detail})
    print(name, detail, flush=True)


async def fixture(page, x1=-1.2, x2=1.2):
    await page.evaluate('''({x1,x2}) => {
        const g=__dbg.game;
        Object.assign(g,{time:90,clock:0,t:0,hitstop:0,slowT:0,rule:null,wevT:999,ultUsed:[0,0]});
        [g.p1,g.p2].forEach((f,i)=>Object.assign(f,{x:i?x2:x1,y:0,vx:0,vy:0,facing:i?-1:1,
            hp:100,hpShow:100,meter:i?0:100,cpu:false,state:'idle',t:0,stun:0,invT:0,
            chain:'',moveName:'',move:null,buf:null,air:0,bounced:0,critNext:false,parryNext:false,
            blockAge:9,parryCd:0,stam:100,domUsed:false,inDom:0,hits:0}));
    }''', {'x1':x1,'x2':x2})
    await page.wait_for_timeout(80)


async def trace_start(page):
    await page.evaluate('''() => {
        window.__powerTrace=[];window.__recordPower=true;
        const record=()=>{const g=__dbg.game;if(!window.__recordPower||!g)return;
            window.__powerTrace.push({x:g.p1.x,y:g.p1.y,x2:g.p2.x,y2:g.p2.y,hp:g.p1.hp,hp2:g.p2.hp,
                state:g.p1.state,t:g.p1.t,dom:!!g.dom,domObjects:g.dom?.objs?.length||0,
                ult:g.ult?.t||0,meter:g.p1.meter});requestAnimationFrame(record);};record();
    }''')


async def trace_stop(page):
    return await page.evaluate('()=>{window.__recordPower=false;return window.__powerTrace}')


async def super_end(page, side='p1'):
    await page.wait_for_function(f'__dbg.game.{side}.state === "super"')
    await page.wait_for_function(f'__dbg.game.{side}.state !== "super"',timeout=10000)


async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(channel='chrome',headless=True,
            args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
        context=await browser.new_context(viewport={'width':844,'height':390},is_mobile=True,has_touch=True)
        page=await context.new_page()
        await ui.ready(page,URL);await ui.select(page,'lyra','aman');await ui.fight(page)
        assert await page.evaluate('__dbg.CHARS.lyra.superName') == 'GALE STEP'
        await fixture(page);await trace_start(page)
        await ui.press(page,'#tS');await super_end(page)
        trace=await trace_stop(page)
        assert await page.evaluate('__dbg.game.p2.hp') == 76
        assert all(t['x'] < t['x2'] for t in trace)
        assert max(t['x'] for t in trace)-trace[0]['x'] <= 2.801
        assert all(t['hp2']==100 for t in trace if t['state']=='super' and t['t']<.33)
        record('GALE STEP: readable windup, one 24-damage hit, capped travel, no crossing')
        await fixture(page,-4,4);await trace_start(page)
        await ui.press(page,'#tS');await super_end(page);trace=await trace_stop(page)
        assert await page.evaluate('__dbg.game.p2.hp') == 100
        assert max(t['x'] for t in trace)-trace[0]['x'] <= 2.801
        record('GALE STEP: out-of-range slash whiffs',travel=round(max(t['x'] for t in trace)-trace[0]['x'],3))
        await fixture(page,-.45,.45);await trace_start(page)
        await ui.press(page,'#tD');await page.wait_for_function('!!__dbg.game.dom')
        await page.wait_for_function('!__dbg.game.dom',timeout=10000);trace=await trace_stop(page)
        assert await page.evaluate('__dbg.game.p1.hp===100 && __dbg.game.p2.hp===56 && __dbg.game.p1.domUsed && !__dbg.game.p1.inDom && __dbg.game.p1.state==="idle"')
        assert max(t['domObjects'] for t in trace)>=10
        assert any(t['dom'] and t['state']=='idle' for t in trace)
        await page.evaluate('__dbg.game.p1.meter=100');await page.keyboard.press('o');await page.wait_for_timeout(200)
        assert not await page.evaluate('!!__dbg.game.dom')
        record('EMERALD TEMPEST: five marked strikes deal44, owner regains control, arena expires, once per round')
        await fixture(page,-.45,.45);await trace_start(page)
        await ui.press(page,'#tD');await page.wait_for_function('!!__dbg.game.dom')
        await page.evaluate('__dbg.startMove(__dbg.game.p2,"jab")')
        await page.wait_for_function('__dbg.game.p1.state==="riposte"')
        await page.wait_for_function('!__dbg.game.dom',timeout=10000);trace=await trace_stop(page)
        assert await page.evaluate('__dbg.game.p1.hp===100 && __dbg.game.p2.hp===38')
        assert any(t['state']=='riposte' for t in trace)
        record('EMERALD TEMPEST: opening parry returns18 plus44 wind damage, clean expiry')
        # Each marked location stays fixed: stepping away avoids every wind strike.
        await fixture(page,-2,1)
        await ui.press(page,'#tD');await page.wait_for_function('!!__dbg.game.dom')
        for i in range(5):
            await page.wait_for_function(f'__dbg.game.dom?.marks[{i}] !== undefined')
            await page.evaluate('(i)=>{const g=__dbg.game;g.p2.x=g.dom.marks[i]+(i%2?-1.3:1.3);g.p2.vx=0;}',i)
            await page.wait_for_function(f'__dbg.game.dom?.fired.wind{i}')
        await page.wait_for_function('!__dbg.game.dom',timeout=10000)
        assert await page.evaluate('__dbg.game.p2.hp')==100
        record('EMERALD TEMPEST: all five announced strikes can be dodged')
        await fixture(page,-.4,.4)
        await ui.press(page,'#tD');await page.wait_for_function('!!__dbg.game.dom')
        await page.evaluate('__dbg.startMove(__dbg.game.p2,"grab")')
        await page.wait_for_function('__dbg.game.p1.hp<100')
        await page.wait_for_function('!__dbg.game.dom')
        record('RIPOSTE: grab beats the stance')
        await fixture(page);await trace_start(page)
        await ui.press(page,'#tU');await page.wait_for_function('!!__dbg.game.ult')
        await page.wait_for_function('!__dbg.game.ult',timeout=12000);trace=await trace_stop(page)
        assert await page.evaluate('__dbg.game.p2.hp') == 64
        assert max(t['y'] for t in trace)>1.4 and max(t['y2'] for t in trace)>1.6
        assert await page.evaluate('__dbg.game.p1.y===0 && __dbg.game.p2.y===0 && __dbg.game.p1.state==="idle"')
        hp_steps=[]
        for t in trace:
            if not hp_steps or hp_steps[-1]!=t['hp2']:hp_steps.append(t['hp2'])
        assert hp_steps == [100,92,88,84,80,64],hp_steps
        await page.evaluate('__dbg.game.p1.meter=100');await page.keyboard.press('u');await page.wait_for_timeout(150)
        assert not await page.evaluate('!!__dbg.game.ult')
        record('SKYFALL: launcher, three airborne cuts, grounded finish, 36 damage, once per match',hp_steps=hp_steps)
        await context.close()
        contexts=[await browser.new_context(viewport={'width':844,'height':390},is_mobile=True,has_touch=True) for _ in range(2)]
        host,guest=[await c.new_page() for c in contexts]
        await ui.ready(host,URL+'?nodirect=1');await ui.select(host,'lyra','aman')
        await ui.press(host,'#friendBtn');await ui.press(host,'#hostBtn')
        await host.wait_for_function('document.getElementById("netMsg").textContent.includes("ROOM CODE")')
        code=await host.evaluate('__dbg.net.code');await ui.ready(guest,URL+'?room='+code+'&nodirect=1')
        for pg in [host,guest]:await pg.wait_for_function('__dbg.net?.conn?.open')
        await ui.fight(host);await guest.wait_for_function('__dbg.game?.phase==="fight"')
        await fixture(host)
        await guest.keyboard.down('ArrowRight')
        await host.wait_for_function('__dbg.net.remote.right===true')
        await ui.press(host,'#tS');await super_end(host)
        await guest.keyboard.up('ArrowRight');await host.wait_for_function('__dbg.net.remote.right===false')
        assert await host.evaluate('__dbg.game.p1.fired.contact'), 'Defender must block an actual contact, not just outrange the dash'
        assert await host.evaluate('__dbg.game.p2.hp') == 100
        await guest.wait_for_function('__dbg.game.p2.hp===100')
        record('Two phones: held-back block stops GALE STEP without damage')
        await fixture(host,-.45,.45)
        await ui.press(host,'#tD');await host.wait_for_function('!!__dbg.game.dom')
        await guest.wait_for_function('__dbg.game.p1.inDom===1')
        await ui.press(guest,'#tP');await host.wait_for_function('__dbg.game.p1.state==="riposte"')
        await host.wait_for_function('!__dbg.game.dom');await guest.wait_for_function('!__dbg.game.dom')
        await guest.wait_for_function('__dbg.game.p2.hp===38')
        assert await host.evaluate('[__dbg.game.p1.hp,__dbg.game.p2.hp]') == await guest.evaluate('[__dbg.game.p1.hp,__dbg.game.p2.hp]') == [100,38]
        record('Two phones: real guest jab triggers host RIPOSTE and identical health')
        await fixture(host)
        await host.evaluate('__dbg.game.p2.meter=100')
        await guest.wait_for_function('__dbg.game.p2.meter===100')
        await ui.press(host,'#tD');await host.wait_for_function('!!__dbg.game.dom')
        await guest.wait_for_function('__dbg.game.p1.inDom===1')
        await ui.press(guest,'#tD');await host.wait_for_function('!!__dbg.game.clash')
        await guest.locator('#clash').wait_for(state='visible')
        for beat in range(3):
            await host.wait_for_function("""i => {
                const c = __dbg.game.clash;
                return c && c.displayT >= .7 + i * 1.24 + (c.targets[i] - .07) * 1.02;
            }""", arg=beat, timeout=5000)
            await host.locator('#chTap').tap()
            await host.wait_for_function('i => __dbg.game.clash?.taps[0][i] != null', arg=beat)
        assert await host.evaluate('__dbg.game.clash.scores[0] > __dbg.game.clash.scores[1]')
        await host.wait_for_function('!__dbg.game.clash && !__dbg.game.dom',timeout=12000)
        await guest.wait_for_function('!__dbg.game.clashHold && !__dbg.game.dom',timeout=12000)
        assert await host.locator('#clash').is_hidden() and await guest.locator('#clash').is_hidden()
        assert await host.evaluate('__dbg.game.p1.domUsed && __dbg.game.p2.domUsed')
        record('Two phones: RIPOSTE participates in existing domain clash and both overlays clear')
        # Guest owns the new fighter for the ultimate: host alone applies every damage beat.
        await ui.press(host,'#menuTop');await guest.wait_for_function('!__dbg.game')
        await ui.press(host,'#cards [data-k=aman]');await ui.press(guest,'#cards [data-k=lyra]')
        await host.wait_for_function('document.querySelector("#cards [data-k=lyra]").classList.contains("p2")')
        await ui.fight(host);await guest.wait_for_function('__dbg.game?.phase==="fight"')
        await fixture(host,1.2,-1.2)
        await host.evaluate('__dbg.game.p1.facing=-1;__dbg.game.p2.facing=1;__dbg.game.p1.meter=0;__dbg.game.p2.meter=100')
        await guest.wait_for_function('__dbg.game.p2.meter===100')
        await ui.press(guest,'#tU');await host.wait_for_function('__dbg.game.ult?.key==="lyra"')
        await guest.wait_for_function('__dbg.game.ult?.key==="lyra"')
        await host.wait_for_function('!__dbg.game.ult',timeout=12000);await guest.wait_for_function('!__dbg.game.ult',timeout=12000)
        await guest.wait_for_function('__dbg.game.p1.hp===64')
        assert await host.evaluate('[__dbg.game.p1.hp,__dbg.game.p2.hp]') == await guest.evaluate('[__dbg.game.p1.hp,__dbg.game.p2.hp]') == [64,100]
        await guest.wait_for_function('__dbg.game.p2.y<0.02 && __dbg.game.p1.y<0.02')
        record('Two phones: guest SKYFALL has host-authoritative 36 damage and clean landing')
        assert not ui.errors,ui.errors
        (OUT/'results.json').write_text(json.dumps({'checks':checks,'browserErrors':ui.errors},indent=2))
        await browser.close()


if __name__=='__main__':asyncio.run(main())
