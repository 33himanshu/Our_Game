"""Exercise Lyra attack timing, early combo buffering, interruption and authority.
Run against a local static server with installed Chrome:
uv run --python 3.12 --with playwright python tools/check_lyra_attacks.py http://127.0.0.1:8000/
"""
import asyncio,json,sys
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];URL=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8000/').rstrip('/')+'/'
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist']);pg=await b.new_page(viewport={'width':844,'height':390},is_mobile=True,has_touch=True)
  errors=[];pg.on('pageerror',lambda e:errors.append(str(e)))
  src=(ROOT/'index.html').read_text().replace('window.__dbg =','window.__audit={contactPoint,update,superStep,lyraAnimation,syncFighter,ultStep,ultEnd,setDT(v){poseDT=v},setNet(v){net=v}}; window.__dbg =')
  await pg.route(URL,lambda r:r.fulfill(body=src,content_type='text/html'));await pg.goto(URL);await pg.wait_for_function('window.__ready',timeout=120000)
  for s in ['#tabP1','#cards [data-k="lyra"]','#tabCPU','#cards [data-k="aman"]','#fightBtn']:await pg.locator(s).tap()
  await pg.wait_for_function('__dbg.game?.phase==="fight"',timeout=45000)
  await pg.evaluate('requestAnimationFrame=()=>0;window.__cpuOff=true');await pg.wait_for_timeout(150)
  result=await pg.evaluate('''()=>{const d=__dbg,q=__audit,g=d.game,f=g.p1,o=g.p2,C=ANIM.clips; q.setDT(1/60);Math.random=()=>.5;
  const reset=(gap=1)=>{if(g.ult)q.ultEnd(g);g.phase='fight';g.hitstop=0;g.paused=false;g.ultUsed=[0,0];g.dom=null;for(const [i,v] of [f,o].entries())Object.assign(v,{state:'idle',x:i?gap:0,y:0,vx:0,vy:0,t:0,anim:0,hp:150,hpShow:150,meter:100,stam:100,invT:0,chain:'',buf:null,air:0,cpu:false,facing:i?-1:1});};
  const normalContacts=['jab','cross','upper','lowpunch','dashpunch'].map(name=>{reset(4);d.startMove(f,name);f.t=f.move.a;const a=q.lyraAnimation(f,C);return{name,u:a.base.u,strike:a.base.c.strike,source:a.base.c.source,fullBody:!a.over};});
  reset(2);d.startUlt(f,o);const ultimateContacts=[.4,.85,1.15,1.45,1.9].map(time=>{g.ult.t=time;const a=q.lyraAnimation(f,C);return{time,u:a.base.u,strike:a.base.c.strike};});q.ultEnd(g);
  reset(1);q.syncFighter(f);d.startMove(f,'lowpunch');f.t=f.move.a;const lowContact=q.contactPoint(f,o,{y:1.4},-1,{});
  const gale=[];for(const gap of [.8,1.5,3,4.5]){reset(gap);d.startSuper(f);let at=null;for(let i=0;i<60;i++){q.update(f,o,{});q.syncFighter(f);q.syncFighter(o);if(o.hp<150&&!at){const a=q.lyraAnimation(f,C);at={t:f.t,clipTime:a.base.u,clipStrike:a.base.c.strike,damage:150-o.hp,x:f.x,reach:o.x-f.x};}g.hitstop=0;}gale.push({gap,at,end:f.state});}
  const combos=[];for(const tired of [false,true])for(const press of [.02,.10,.20,.32]){reset(4);f.stam=tired?0:100;f.chain='P';d.startMove(f,'jab');let crossAt=null;for(let i=1;i<90;i++){const real=i/60;q.update(f,o,{punch:Math.abs(real-press)<=1/120});if(f.moveName==='cross'&&crossAt===null)crossAt=real;}combos.push({tired,press,crossAt});}
  reset(.8);d.startSuper(f);f.t=.15;d.startMove(o,'grab');o.t=o.move.a;q.update(o,f,{});const interrupted={state:f.state};for(let i=0;i<80;i++)q.update(f,o,{});interrupted.after=f.state;interrupted.contact=!!f.fired.contact;
  reset(2);d.startUlt(f,o);for(let i=0;i<65;i++)q.ultStep(g);const air={y:f.y,otherY:o.y};q.ultEnd(g);const teardown={air,after:[f,o].map(v=>({state:v.state,y:v.y,vx:v.vx,vy:v.vy}))};
  reset(2);d.startUlt(f,o);for(let i=0;i<150&&g.ult;i++)q.ultStep(g);const ultimate={hp:o.hp,state:f.state,victim:o.state,live:!!g.ult};
  reset(1);d.startSuper(f);f.t=.34;const before={hp:o.hp,x:f.x};q.setNet({role:'guest',replay:false});q.superStep(f,o);const guestSuper=o.hp===before.hp&&f.x===before.x;q.setNet(null);
  reset(2);d.startUlt(f,o);const victim={hp:o.hp,x:o.x,y:o.y};q.setNet({role:'guest',replay:false});for(let i=0;i<150&&g.ult;i++)q.ultStep(g);const guestUlt=o.hp===victim.hp&&o.x===victim.x&&o.y===victim.y;q.setNet(null);
  return{normalContacts,ultimateContacts,lowContact,gale,combos,interrupted,teardown,ultimate,guestSuper,guestUlt};}''')
  result['errors']=errors;print(json.dumps(result,indent=2))
  assert not errors
  assert .25<=result['lowContact']['y']<=.65, 'Low-cut spark used a stale high blade pose'
  assert all(abs(r['u']-r['strike'])<1e-8 and r['fullBody'] for r in result['normalContacts']), 'Sword contact/crouch pose does not match gameplay contact'
  assert all(abs(r['u']-r['strike'])<1e-8 for r in result['ultimateContacts']), 'An ultimate cut misses its animation contact beat'
  assert all(r['at'] and .33<=r['at']['t']<=.46 and r['at']['damage']==24 and r['end']=='idle' for r in result['gale'][:3])
  assert abs(result['gale'][0]['at']['clipTime']-result['gale'][0]['at']['clipStrike'])<.015
  assert result['gale'][3]['at'] is None and result['gale'][3]['end']=='idle'
  assert all(r['crossAt'] is not None for r in result['combos']), 'Early valid combo press was lost'
  assert result['interrupted']['state']=='down' and not result['interrupted']['contact'], 'Interrupted Gale still struck'
  assert result['teardown']['air']['y']>1 and all(v['state']=='idle' and v['y']==v['vx']==v['vy']==0 for v in result['teardown']['after'])
  assert result['ultimate']=={'hp':114,'state':'idle','victim':'down','live':False}
  assert result['guestSuper'] and result['guestUlt'], 'Guest mutated authoritative attack state'
  await b.close()
asyncio.run(main())
