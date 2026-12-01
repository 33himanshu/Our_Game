"""Check render-rate independence and pause/hitstop pose clocks in a running local game.
Run a local HTTP server, then:
uv run --python 3.12 --with playwright python tools/check_animation.py http://127.0.0.1:8000/
Uses installed Chrome and injects test-only accessors into the served module.
"""
import asyncio,json,sys
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
URL=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8000/').rstrip('/')+'/'
FIGHTER=sys.argv[2] if len(sys.argv)>2 else 'charan'
HOOK='''window.__qa={syncFighter,animFor,aWarp,aLen,resetFighter,MOVES,frame,refreshPreview,get previews(){return previews},toMenu,setDT(v){poseDT=v},setLast(v){last=v},getTimers(){return {slowT:game.slowT,cine:game.cine?.t,center: centerTimer}},setCenter(v){centerTimer=v}};'''
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
  page=await b.new_page(viewport={'width':844,'height':390},is_mobile=True,has_touch=True)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  source=(ROOT/'index.html').read_text().replace('window.__dbg =',HOOK+'\nwindow.__dbg =')
  await page.route(URL,lambda route:route.fulfill(body=source,content_type='text/html'))
  await page.goto(URL);await page.wait_for_function('window.__ready',timeout=120000)
  await page.locator(f'.tile[data-k="{FIGHTER}"]').tap();await page.locator('.tile[data-k="aman"]').tap();await page.locator('#fightBtn').tap();await page.wait_for_function('__dbg.game?.phase==="fight"',timeout=60000)
  await page.evaluate('requestAnimationFrame=()=>0;window.__cpuOff=true');await page.wait_for_timeout(200)
  result=await page.evaluate('''() => {
    const q=__qa,g=__dbg.game,f=g.p1;g.paused=false;g.hitstop=0;
    const rates=[30,60,120].map(hz=>{q.resetFighter(f,-1,1);f.state='walk';f.vx=2;f.walkU=0;f.locoW=0;f.anim=0;f.root.rotation.y=0;const mt=f.mixer.time;
      for(let n=0;n<hz;n++){q.setDT(1/hz);f.t=(n+1)/hz;f.anim=f.t*60;q.syncFighter(f)}
      return {hz,walkU:f.walkU,mixer:f.mixer.time-mt,loco:f.locoW,yaw:f.root.rotation.y};});
    const speeds=f.key==='lyra'?[1,2,-1].map(v=>{q.resetFighter(f,-1,1);f.state='walk';f.vx=v;f.walkU=0;for(let n=0;n<60;n++){q.setDT(1/60);q.syncFighter(f)}return f.walkU}):null;
    const snap=()=>JSON.stringify({mixer:f.mixer.time,walk:f.walkU,pos:f.root.position.toArray(),rot:f.root.quaternion.toArray(),bones:Object.values(f.bones).map(b=>[...b.quaternion.toArray(),...b.scale.toArray()])});
    const before=snap();g.paused=true;for(let n=0;n<60;n++)q.syncFighter(f);const pause=before===snap();g.paused=false;g.hitstop=.15;const hitBefore=snap();for(let n=0;n<60;n++)q.syncFighter(f);const hitstop=hitBefore===snap();
    f.state='hit';f.t=0;q.syncFighter(f);const contactApplied=hitBefore!==snap();const contact=snap();for(let n=0;n<60;n++)q.syncFighter(f);const contactFrozen=contact===snap();
    f.flash=.12;q.syncFighter(f);const flashBefore=JSON.stringify(f.mats.map(m=>[m.emissive.getHex(),m.emissiveIntensity]));f.flash=0;q.syncFighter(f);const flashDecays=flashBefore!==JSON.stringify(f.mats.map(m=>[m.emissive.getHex(),m.emissiveIntensity]));
    g.hitstop=0;const resumeStart=f.mixer.time;q.syncFighter(f);const resumed=f.mixer.time>resumeStart;
    g.paused=true;g.slowT=.8;g.cine={t:1};q.setCenter(1.5);const tBefore=q.getTimers();q.setLast(performance.now()-16);q.frame(performance.now());const timers={before:tBefore,after:q.getTimers()};
    const c={n:61,fps:60,strike:.4};const warp=Object.entries(q.MOVES).map(([name,m])=>{let prev=-1,monotonic=true;for(let i=0;i<=100;i++){let x=q.aWarp(c,m.dur*i/100,m);if(x<prev)monotonic=false;prev=x;}return{name,monotonic,strike:q.aWarp(c,m.a*.92,m),end:q.aWarp(c,m.dur,m)};});
    q.toMenu();q.refreshPreview();const preview=q.previews[0],menuBefore=preview.mixer.time;q.setLast(performance.now()-20);q.frame(performance.now());const menuResumed=preview.mixer.time>menuBefore;
    return {rates,speeds,pause,hitstop,contactApplied,contactFrozen,resumed,timers,warp,menuResumed,flashDecays};
  }''')
  result['errors']=errors
  print(json.dumps(result,indent=2))
  assert not errors and all(result[k] for k in ['pause','hitstop','contactApplied','contactFrozen','resumed','menuResumed','flashDecays'])
  for row in result['rates']:
   assert row['walkU']>0 and abs(row['walkU']-result['rates'][0]['walkU'])<1e-8 and abs(row['mixer']-1)<1e-8
   if FIGHTER!='lyra':assert abs(row['walkU']-1.3)<1e-8
  if result['speeds']:
   slow,fast,back=result['speeds'];assert abs(fast-2*slow)<1e-8 and abs(back+slow)<1e-8, 'Walk phase must track distance and reverse when backing away'
  assert all(abs(row[k]-result['rates'][0][k])<1e-8 for row in result['rates'] for k in ['loco','yaw'])
  assert result['timers']['before']==result['timers']['after']
  assert all(x['monotonic'] and abs(x['strike']-.4)<1e-9 and abs(x['end']-1)<1e-9 for x in result['warp'])
  await b.close()
asyncio.run(main())
