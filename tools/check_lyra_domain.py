"""Browser regression for Tempest blocking, parry, control and resource teardown.
Runs fixed simulation ticks through the real step() loop; remote input is a local
host fixture, not a relay test. Only test accessors are injected into served HTML.
uv run --python 3.12 --with playwright python tools/check_lyra_domain.py http://127.0.0.1:8000/
"""
import asyncio,json,sys
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
URL=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8000/').rstrip('/')+'/'
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
  page=await browser.new_page(viewport={'width':844,'height':390},is_mobile=True,has_touch=True)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  source=(ROOT/'index.html').read_text().replace('window.__dbg =','window.__domainQA={step,clearFX,toMenu,keys,pressed,syncFighter,stageActive:()=>STAGES.some(s=>s.visible),host(){net={role:"host",ev:[],remote:{}}},solo(){net=null}};window.__dbg =')
  await page.route(URL,lambda route:route.fulfill(body=source,content_type='text/html'))
  await page.goto(URL);await page.wait_for_function('window.__ready',timeout=120000)
  for selector in ['#tabP1','#cards [data-k="lyra"]','#tabCPU','#cards [data-k="aman"]','#fightBtn']:await page.locator(selector).tap()
  await page.wait_for_function('__dbg.game?.phase==="fight"',timeout=45000)
  await page.evaluate('requestAnimationFrame=()=>0;window.__cpuOff=true');await page.wait_for_timeout(150)
  result=await page.evaluate('''()=>{
    const q=__domainQA,dbg=__dbg,g=dbg.game,f=g.p1,o=g.p2;Math.random=()=>.5;
    const reset=()=>{q.clearFX();q.host();for(const k of Object.keys(q.keys))q.keys[k]=false;q.pressed.clear();Object.assign(g,{phase:'fight',paused:false,hitstop:0,t:0,clock:0,time:90,rule:null,wevT:999,clash:null,wins:[0,0],matchOver:false});
      [f,o].forEach((v,i)=>Object.assign(v,{state:'idle',x:i?1:-2,y:0,vx:0,vy:0,facing:i?-1:1,t:0,anim:0,hp:150,hpShow:150,meter:i?0:100,stam:100,invT:0,chain:'',buf:null,air:0,cpu:false,inDom:0,domUsed:false,blockAge:9,parryCd:0}));dbg.startDomain(f,o);};
    const until=(time)=>{for(let i=0;i<600&&g.dom&&g.dom.t<time;i++)q.step()};
    const monitor=()=>{const d=g.dom,objects=d.objs.slice(),materials=[...new Set(objects.flatMap(o=>Array.isArray(o.material)?o.material:[o.material]).filter(Boolean))],geometries=[...new Set(objects.map(o=>o.geometry).filter(v=>v&&!v.userData.keep))];const md=new Set(),gd=new Set();materials.forEach(v=>v.addEventListener('dispose',()=>md.add(v)));geometries.forEach(v=>v.addEventListener('dispose',()=>gd.add(v)));return()=>({objects:objects.length,detached:objects.every(o=>o.parent===null),materials:materials.length,materialsDisposed:md.size,geometries:geometries.length,geometriesDisposed:gd.size,stageRestored:q.stageActive(),domainGone:!g.dom,inDom:f.inDom});};
    reset();dbg.net.remote.right=true;until(6.7);const blocked={damage:150-o.hp,parries:g.dom?.parried||0,state:o.state,ended:!g.dom};
    reset();const arena=g.dom;for(const at of [1.8,2.8,3.8]){dbg.net.remote.right=false;until(at-.10);dbg.net.remote.right=true;until(at+.05);}q.step();const parried={parries:arena.parried||0,damage:150-o.hp,ended:!g.dom,stageRestored:q.stageActive()};
    reset();until(1.1);const before=f.x;q.keys.KeyD=true;for(let i=0;i<10;i++)q.step();q.keys.KeyD=false;q.pressed.add('KeyJ');q.step();const control={moved:f.x>before,attack:f.state==='atk',domainLive:!!g.dom};
    q.solo();g.paused=true;const snapshot=()=>JSON.stringify({t:g.dom.t,x:f.x,state:f.state,ft:f.t,water:g.dom.floor.material.uniforms.uT.value});const prior=snapshot();for(let i=0;i<60;i++){q.step();q.syncFighter(f)}const pause={frozen:prior===snapshot()};g.paused=false;q.step();pause.resumed=prior!==snapshot();
    reset();until(.8);const watchKO=monitor();dbg.ko(o,f);q.step();const ko=watchKO();
    reset();until(.8);const watchMenu=monitor();q.toMenu();const menu=watchMenu();menu.gameGone=!dbg.game;
    return{blocked,parried,control,pause,ko,menu};
  }''')
  result['errors']=errors;print(json.dumps(result,indent=2),flush=True)
  assert not errors
  assert 0<=result['blocked']['damage']<24 and result['blocked']['ended']
  assert result['parried']['parries']==3 and result['parried']['damage']==0 and result['parried']['ended'] and result['parried']['stageRestored']
  assert all(result['control'].values()) and all(result['pause'].values())
  for name in ['ko','menu']:
   r=result[name];assert r['detached'] and r['domainGone'] and r['stageRestored'] and r['inDom']==0
   assert r['materialsDisposed']==r['materials'] and r['geometriesDisposed']==r['geometries'],f'{name}: domain resources leaked: {r}'
  assert result['menu']['gameGone']
  await browser.close()
asyncio.run(main())
