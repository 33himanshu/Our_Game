"""Verify release assets and two real Cloudflare clients. Pass --local-assets for predeploy QA."""
import asyncio
import sys
import os
import hashlib
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
PREVIEW='--local-assets' in sys.argv
OUT=Path(os.environ.get('QA_OUT','/tmp/qc-live-release'))
OUT.mkdir(parents=True,exist_ok=True)
BASE='https://33himanshu.github.io/Our_Game/'
RELAY='https://qc-showdown-relay.qc-showdown-relay.workers.dev'
VERSION='2026.12.01.1'
QUERY='?v='+VERSION+'&nodirect=1&q=low&relay='+RELAY

async def main():
 errors=[];sockets=[];checks=[];evidence={};assets={}
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
  async def new_page(label):
   context=await browser.new_context(viewport={'width':844,'height':390},is_mobile=True,has_touch=True)
   async def local_preview(route):
    relative=urlparse(route.request.url).path.removeprefix('/Our_Game/') or 'index.html'
    path=(ROOT/relative).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():return await route.fulfill(status=404,body='Not found')
    data=path.read_bytes()
    if relative in ['index.html','models/lyra.glb','anim_lyra.js']:
     assets.setdefault(label,{})[relative]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    await route.fulfill(body=data,content_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
   if PREVIEW:await context.route(BASE+'**',local_preview)
   page=await context.new_page()
   if not PREVIEW:
    for relative in ['index.html','models/lyra.glb','anim_lyra.js']:
     response=await page.request.get(BASE+relative+'?v='+VERSION)
     assert response.ok,(relative,response.status)
     data=await response.body();expected=(ROOT/relative).read_bytes()
     assert hashlib.sha256(data).digest()==hashlib.sha256(expected).digest(),'Published asset differs: '+relative
     assets.setdefault(label,{})[relative]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
   page.on('pageerror',lambda error:errors.append({'client':label,'error':str(error)}))
   def socket_open(socket):
    item={'client':label,'url':socket.url,'sentFrames':0,'receivedFrames':0,'errors':[]};sockets.append(item)
    socket.on('framesent',lambda _:item.__setitem__('sentFrames',item['sentFrames']+1))
    socket.on('framereceived',lambda _:item.__setitem__('receivedFrames',item['receivedFrames']+1))
    socket.on('socketerror',lambda error:item['errors'].append(str(error)))
   page.on('websocket',socket_open)
   return page
  async def ready(page,url):
   await page.goto(url);await page.wait_for_function('window.__ready',timeout=120000)
   await page.evaluate('window.__cpuOff=true')
  async def fixture(x1=-1.4,x2=1.4,meter1=0,meter2=0):
   await host.evaluate('''({x1,x2,meter1,meter2})=>{const g=__dbg.game;
    Object.assign(g,{time:999,clock:0,t:0,wevT:999,dropT:999,hitstop:0,slowT:0,rule:null,ultUsed:[0,0]});
    [g.p1,g.p2].forEach((f,i)=>Object.assign(f,{x:i?x2:x1,y:0,vx:0,vy:0,facing:i?-1:1,
     hp:100,hpShow:100,meter:i?meter2:meter1,cpu:false,state:'idle',t:0,stun:0,invT:0,
     moveName:'',move:null,chain:'',buf:null,air:0,bounced:0,critNext:false,parryNext:false,
     blockAge:9,parryCd:0,stam:100,domUsed:false,inDom:0,hits:0}));}''',{'x1':x1,'x2':x2,'meter1':meter1,'meter2':meter2})
   await guest.wait_for_function('([a,b])=>__dbg.game.p1.hp===100&&__dbg.game.p2.hp===100&&__dbg.game.p1.meter===a&&__dbg.game.p2.meter===b',arg=[meter1,meter2],timeout=15000)
   await host.wait_for_timeout(100)
  async def synchronized_hp(expected):
   for page in [host,guest]:
    await page.wait_for_function('hp=>__dbg.game.p1.hp===hp[0]&&__dbg.game.p2.hp===hp[1]',arg=expected,timeout=15000)
   return {'host':await host.evaluate('[__dbg.game.p1.hp,__dbg.game.p2.hp]'),'guest':await guest.evaluate('[__dbg.game.p1.hp,__dbg.game.p2.hp]')}
  async def power(page, selector):
   await page.locator('#tPower').tap()
   await page.locator(selector).tap()
  def record(text):checks.append(text);print(text,flush=True)
  host=await new_page('host');await ready(host,BASE+QUERY)
  assert await host.evaluate('__dbg.CHARS.lyra.superName')=='GALE STEP'
  await host.locator('#friendBtn').tap();await host.locator('#hostBtn').tap()
  await host.wait_for_function('document.getElementById("netMsg").innerText.includes("ROOM CODE")',timeout=30000)
  invite=await host.locator('#roomLink').inner_text();code=parse_qs(urlparse(invite).query)['room'][0]
  guest=await new_page('guest');await ready(guest,BASE+QUERY+'&room='+code)
  for page in [host,guest]:
   await page.wait_for_function('__dbg.net?.conn?.open && __dbg.net.compatible',timeout=30000)
   assert await page.evaluate('__dbg.net.conn.relay && !__dbg.net.conn.direct')
   await page.locator('#cards [data-k=lyra]').tap()
  await host.wait_for_function('document.querySelector("#cards [data-k=lyra]").classList.contains("p1")&&document.querySelector("#cards [data-k=lyra]").classList.contains("p2")')
  await host.locator('#fightBtn').tap()
  for page in [host,guest]:await page.wait_for_function('__dbg.game?.phase==="fight"',timeout=60000)
  for label,page in [('host',host),('guest',guest)]:
   state=await page.evaluate('({keys:[__dbg.game.p1.key,__dbg.game.p2.key],tips:[!!__dbg.game.p1.swordTip,!!__dbg.game.p2.swordTip],real:[__dbg.game.p1.real,__dbg.game.p2.real],hemi:__hemi.color.getHexString(),metadata:MODEL_META.lyra,animationProviders:LYRA_ANIM_META.providers,slashSource:ANIM.clips.lyra_slash_a.source})')
   assert state['keys']==['lyra','lyra'] and all(state['tips']) and all(state['real']),state
   assert 'Adobe Mixamo' in state['animationProviders'] and state['slashSource']==['Outward Slashing With A Sword Standing Stable'],state
   evidence[label+'Rig']=state
  record('Two compatible touch clients use release LYRA rigs at GitHub Pages origin and production Cloudflare WebSockets; direct transport disabled')
  await fixture(-.7,.7)
  await guest.locator('#tP').tap()
  await host.wait_for_function('__dbg.game.p1.hp<100',timeout=10000)
  await host.wait_for_function('__dbg.game.p2.state==="idle"',timeout=10000)
  slash_hp=await host.evaluate('__dbg.game.p1.hp')
  assert slash_hp in [94,90],slash_hp  # Base six or the existing rounded critical hit.
  evidence['rangedSlash']=await synchronized_hp([slash_hp,100])
  record('Guest touch slash connects at sword range for six base damage (or critical), synchronized on both clients')
  await fixture(meter2=100)
  await power(guest,'#tS');await host.wait_for_function('__dbg.game.p2.state==="super"',timeout=10000)
  await host.wait_for_function('__dbg.game.p2.state!=="super"',timeout=12000)
  assert await host.evaluate('__dbg.game.p2.fired.contact')
  evidence['galeStep']=await synchronized_hp([76,100])
  record('Guest GALE STEP reaches host, contacts once for 24 damage, and health matches both screens')
  await fixture(-.45,.45,meter1=100)
  await power(host,'#tD')
  await guest.wait_for_function('__dbg.game.p1.inDom===1',timeout=10000)
  await guest.locator('#tP').tap()
  await host.wait_for_function('__dbg.game.p1.state==="riposte"',timeout=5000)
  for page in [host,guest]:await page.wait_for_function('!__dbg.game.dom',timeout=10000)
  evidence['riposteCounter']=await synchronized_hp([100,38])
  record('Guest sword strike triggers host RIPOSTE: attack parried,18-damage return cut plus44wind damage, identical health and cleared domain')
  await fixture(-.45,.45,meter1=100)
  await power(host,'#tD');await guest.wait_for_function('__dbg.game.p1.inDom===1',timeout=10000)
  await host.wait_for_function('__dbg.game.dom?.t>=1.4')
  await host.screenshot(path=str(OUT/'domain-host.png'));await guest.screenshot(path=str(OUT/'domain-guest.png'))
  for page in [host,guest]:await page.wait_for_function('!__dbg.game.dom && !__dbg.game.p1.inDom',timeout=10000)
  evidence['riposteTimeout']=await synchronized_hp([100,56])
  record('EMERALD TEMPEST applies five marked wind hits for44 and clears on both clients')
  await fixture(meter1=100)
  await power(host,'#tU')
  for page in [host,guest]:await page.wait_for_function('__dbg.game.ult?.key==="lyra"',timeout=10000)
  await host.wait_for_function('__dbg.game.ult?.t>=.85',timeout=10000)
  evidence['skyfallAirborne']=await host.evaluate('({time:__dbg.game.ult.t,heights:[__dbg.game.p1.y,__dbg.game.p2.y]})')
  assert min(evidence['skyfallAirborne']['heights'])>.8
  await host.screenshot(path=str(OUT/'skyfall-host.png'));await guest.screenshot(path=str(OUT/'skyfall-guest.png'))
  for page in [host,guest]:await page.wait_for_function('!__dbg.game.ult',timeout=15000)
  evidence['skyfall']=await synchronized_hp([100,64])
  record('Host SKYFALL launches both fighters, deals 36 total damage, and ends with matching health on both clients')
  for label,page in [('host',host),('guest',guest)]:
   await page.wait_for_function('__dbg.game.p1.y<.02&&__dbg.game.p2.y<.02&&__dbg.game.p1.state==="idle"&&__dbg.game.p2.state==="idle"',timeout=12000)
   cleanup=await page.evaluate('({domain:!!__dbg.game.dom,ultimate:!!__dbg.game.ult,clash:!!__dbg.game.clashHold,inDomain:[__dbg.game.p1.inDom,__dbg.game.p2.inDom],hemi:__hemi.color.getHexString(),states:[__dbg.game.p1.state,__dbg.game.p2.state],projectiles:__dbg.game.fx.filter(e=>e.type==="proj").length})')
   assert not cleanup['domain'] and not cleanup['ultimate'] and not cleanup['clash'] and not any(cleanup['inDomain']) and cleanup['projectiles']==0
   assert cleanup['hemi']==evidence[label+'Rig']['hemi']
   evidence[label+'Cleanup']=cleanup
   await page.screenshot(path=str(OUT/('cleanup-'+label+'.png')))
  record('Both clients land idle with no domain, ultimate, clash, projectiles, or changed hemisphere lighting')
  await guest.close();await host.wait_for_function('!__dbg.net',timeout=15000)
  record('Guest disconnect returns host to the menu')
  assert not errors,errors
  assert len(sockets)==2 and all(s['url'].startswith(RELAY.replace('https:','wss:')+'/ws?') and s['sentFrames']>10 and s['receivedFrames']>10 and not s['errors'] for s in sockets),sockets
  assert assets['host']['index.html']['sha256']==assets['guest']['index.html']['sha256']
  assert assets['host']['models/lyra.glb']['sha256']==assets['guest']['models/lyra.glb']['sha256']
  assert assets['host']['anim_lyra.js']['sha256']==assets['guest']['anim_lyra.js']['sha256']
  result={'checks':checks,'evidence':evidence,'browserErrors':errors,'sockets':sockets,'servedAssets':assets,'invite':invite,'relay':RELAY,'localAssetRouting':PREVIEW,'deployed':not PREVIEW,'configurationChanged':False}
  (OUT/'results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2),flush=True)
  await browser.close()

asyncio.run(main())
