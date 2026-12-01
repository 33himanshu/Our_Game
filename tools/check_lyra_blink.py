"""Verify the actual rig's blink targets, instance isolation and active pose clock.
Run a local static server, then:
uv run --python 3.12 --with playwright python tools/check_lyra_blink.py http://127.0.0.1:8000/
Requires installed Chrome. Test-only accessors are injected into the served module.
"""
import asyncio,json,sys,struct
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
URL=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8000/').rstrip('/')+'/'
async def main():
 raw=(ROOT/'models/lyra.glb').read_bytes();size=struct.unpack_from('<I',raw,12)[0];gltf=json.loads(raw[20:20+size])
 defaults=[m.get('weights',[]) for m in gltf['meshes'] if any(p.get('targets') for p in m['primitives'])]
 assert len(defaults)==3 and all(w==[0,0] for w in defaults),f'Exported blink defaults must be open: {defaults}'
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
  page=await browser.new_page(viewport={'width':844,'height':390},is_mobile=True,has_touch=True)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  source=(ROOT/'index.html').read_text().replace('window.__dbg =','window.__blinkQA={updateFace,syncFighter,setDT(v){poseDT=v}};window.__dbg =')
  await page.route(URL,lambda route:route.fulfill(body=source,content_type='text/html'))
  await page.goto(URL);await page.wait_for_function('window.__ready',timeout=120000)
  for selector in ['#tabP1','#cards [data-k="lyra"]','#tabCPU','#cards [data-k="lyra"]','#fightBtn']:await page.locator(selector).tap()
  await page.wait_for_function('__dbg.game?.phase==="fight"',timeout=45000)
  await page.evaluate('requestAnimationFrame=()=>0;window.__cpuOff=true');await page.wait_for_timeout(150)
  result=await page.evaluate('''()=>{
    const q=__blinkQA,g=__dbg.game,f=g.p1,other=g.p2;
    const reset=(fighter,clock=3)=>{const b=fighter.nativeBlink;if(!b)throw Error('Missing native blink cache');b.clock=clock;b.cycle=0;b.weight=0;for(const {o,half,full} of b.targets){o.morphTargetInfluences[half]=0;o.morphTargetInfluences[full]=0;}return b};
    const targets=f.nativeBlink.targets,otherTargets=other.nativeBlink.targets;
    if(targets.length!==3||otherTargets.length!==3)throw Error('Expected three independently skinned lid/lash/crease targets');
    // Even a legacy asset with nonzero defaults must initialize open, including at dt=0.
    for(const {o,half,full} of targets){o.morphTargetInfluences[half]=1;o.morphTargetInfluences[full]=1}
    delete f.nativeBlink;q.setDT(0);q.updateFace(f);
    const initializedOpen=f.nativeBlink.targets.every(({o,half,full})=>o.morphTargetInfluences[half]===0&&o.morphTargetInfluences[full]===0);
    const independent=targets.every(({o})=>otherTargets.every(t=>o.morphTargetInfluences!==t.o.morphTargetInfluences));
    const eyes=[];f.model.traverse(o=>{if(o.isMesh&&/eye white|iris|catchlight|pupils/i.test(o.material?.name||''))eyes.push(o)});
    const eyesFixed=eyes.length>=4&&eyes.every(o=>!o.geometry.morphAttributes.position?.length);
    const rates=[30,60,120].map(hz=>{const b=reset(f);q.setDT(1/hz);let max=0;for(let i=0;i<hz;i++){q.updateFace(f);max=Math.max(max,b.weight)}return{hz,clock:b.clock,weight:b.weight,max,values:targets[0].o.morphTargetInfluences.slice()}});
    reset(other,0);reset(f,3.86);q.setDT(1/60);q.updateFace(f);
    const cloneUnchanged=otherTargets.every(({o,half,full})=>o.morphTargetInfluences[half]===0&&o.morphTargetInfluences[full]===0);
    const snapshot=()=>JSON.stringify({clock:f.nativeBlink.clock,cycle:f.nativeBlink.cycle,weight:f.nativeBlink.weight,values:targets.map(t=>t.o.morphTargetInfluences.slice())});
    g.paused=true;const before=snapshot();for(let i=0;i<20;i++)q.syncFighter(f);const paused=before===snapshot();
    g.paused=false;g.hitstop=.1;f.poseState=f.state;f.poseT=f.t;f.poseAnim=f.anim;for(let i=0;i<20;i++)q.syncFighter(f);const hitstop=before===snapshot();
    g.hitstop=0;q.syncFighter(f);const resumed=before!==snapshot();
    reset(f,3.75);q.setDT(1/60);for(let i=0;i<30;i++)q.updateFace(f);
    const reopened=f.nativeBlink.weight===0&&targets.every(({o,half,full})=>o.morphTargetInfluences[half]===0&&o.morphTargetInfluences[full]===0);
    return{targetMeshes:targets.map(t=>t.o.name),eyeMeshes:eyes.map(o=>o.name),initializedOpen,independent,eyesFixed,cloneUnchanged,rates,paused,hitstop,resumed,reopened};
  }''')
  result['errors']=errors;print(json.dumps(result,indent=2))
  assert not errors and all(result[k] for k in ['initializedOpen','independent','eyesFixed','cloneUnchanged','paused','hitstop','resumed','reopened'])
  assert all(r['max']>.9 for r in result['rates'])
  assert max(r['weight'] for r in result['rates'])-min(r['weight'] for r in result['rates'])<1e-8
  await browser.close()
asyncio.run(main())
