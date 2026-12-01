"""Repeatable real-engine spacing/pressure probes, not human balance or bot win rates.
Uses real Fighter instances, step(), hitstop, collision and character passives.
Random procs are held neutral (.5); both sides receive identical scripted inputs.
uv run --python 3.12 --with playwright python tools/check_lyra_balance.py URL --out /tmp/balance.json
Use --source /tmp/baseline.html to compare a frozen version against current assets.
Add --check-tuned to require the intended close/range tradeoff and connected combos.
"""
import argparse,asyncio,hashlib,json
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument('url');a.add_argument('--check-tuned',action='store_true');a.add_argument('--source',type=Path,default=ROOT/'index.html');a.add_argument('--out',type=Path,default=Path('/tmp/lyra-balance.json'));args=a.parse_args();URL=args.url.rstrip('/')+'/'
async def main():
 source=args.source.read_text();checksum=hashlib.sha256(source.encode()).hexdigest()
 hook='''const balanceHit=hit;window.__balanceHits=[];hit=(att,def,dmg,kb,opts)=>{const hp=def.hp,beforeState=def.state,beforeStun=def.stun;balanceHit(att,def,dmg,kb,opts);if(def.hp<hp)window.__balanceHits.push({att:att.key,move:att.moveName,damage:hp-def.hp,beforeState,beforeStun,at:game.t,attackTime:att.t,blocked:def.state==='block',gap:Math.abs(att.x-def.x)});};
 window.__balance={Fighter,step,clearFX,keys,pressed,moveFor,host(){net={role:'host',ev:[],remote:{}}}};window.__dbg ='''
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist'])
  page=await browser.new_page(viewport={'width':844,'height':390},is_mobile=True,has_touch=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.route(URL,lambda r:r.fulfill(body=source.replace('window.__dbg =',hook),content_type='text/html'))
  await page.goto(URL);await page.wait_for_function('window.__ready',timeout=120000)
  for s in ['#tabP1','#cards [data-k="lyra"]','#tabCPU','#cards [data-k="aman"]','#fightBtn']:await page.locator(s).tap()
  await page.wait_for_function('__dbg.game?.phase==="fight"',timeout=45000)
  await page.evaluate('requestAnimationFrame=()=>0;window.__cpuOff=true');await page.wait_for_timeout(100)
  result=await page.evaluate('''()=>{
   const q=__balance,d=__dbg,g=d.game;Math.random=()=>.5;
   function reset(a,b,gap){q.clearFX();q.host();for(const k of Object.keys(q.keys))q.keys[k]=false;q.pressed.clear();
    for(const [side,key,i] of [['p1',a,0],['p2',b,1]]){if(g[side].key!==key){g[side].dispose();g[side]=new q.Fighter(key,0,i?-1:1,false)}const f=g[side];Object.assign(f,{x:(i?1:-1)*gap/2,y:0,vx:0,vy:0,facing:i?-1:1,hp:150,hpShow:150,meter:0,state:'idle',t:0,stun:0,invT:0,chain:'',moveName:'',move:null,buf:null,air:0,bounced:0,critNext:false,parryNext:false,blockAge:9,parryCd:0,stam:100,domUsed:false,inDom:0,hits:0,lastHitT:undefined,rep:null,cpu:false,ai:null,spdMul:1,tired:0,juggle:0,tauntCd:0});}
    Object.assign(g,{phase:'fight',paused:false,hitstop:0,t:0,clock:0,time:90,slowT:0,rule:null,wevT:999,ultUsed:[0,0],practice:false,boss:false,watch:false,clash:null,wins:[0,0],matchOver:false});window.__balanceHits=[];
   }
   const snapshot=()=>({hits:__balanceHits.slice(),hp:[g.p1.hp,g.p2.hp],states:[g.p1.state,g.p2.state],endGap:Math.abs(g.p1.x-g.p2.x)});
   const trades=[];for(const opponent of ['himanshu','aman','charan','big_vegas','ortiz'])for(const gap of [.8,1.2,1.4,1.6]){
    reset('lyra',opponent,gap);q.pressed.add('KeyJ');d.net.remote.punch=true;for(let i=0;i<75;i++)q.step();trades.push({opponent,gap,...snapshot()});
   }
   const reach=[];for(const key of ['lyra','aman'])for(const gap of [1.1,1.25,1.4,1.5,1.55,1.6,1.7,1.8]){
    reset(key,'charan',gap);q.pressed.add('KeyJ');for(let i=0;i<90;i++)q.step();reach.push({key,gap,...snapshot()});
   }
   const chains=[];for(const key of ['lyra','aman'])for(const gap of [.8,1.1,1.4,1.55,1.6]){
    reset(key,'charan',gap);q.pressed.add('KeyJ');const sent=new Set(),moves=[];let previous='';for(let i=0;i<180;i++){const f=g.p1;if(f.state==='atk'&&f.moveName!==previous){previous=f.moveName;moves.push({move:f.moveName,at:g.t})}if(f.state==='atk'&&!sent.has(f.moveName)&&['jab','cross'].includes(f.moveName)){sent.add(f.moveName);q.pressed.add('KeyJ')}q.step();}chains.push({key,gap,moves,...snapshot()});
   }
   const pressure=[];for(const opponent of ['aman','charan','ortiz'])for(const gap of [.8,1.4]){
    reset('lyra',opponent,gap);for(let i=0;i<150;i++){if(i%9===0){q.pressed.add('KeyJ');d.net.remote.punch=true}q.step();}pressure.push({opponent,gap,...snapshot()});
   }
   reset('lyra','aman',1);const moves=Object.fromEntries(['jab','cross','upper','lowpunch','dashpunch'].map(n=>[n,{lyra:q.moveFor(g.p1,n),aman:q.moveFor(g.p2,n)}]));q.clearFX();return{moves,trades,reach,chains,pressure};
  }''')
  result.update(source=str(args.source),sha256=checksum,errors=errors,method='Scripted spacing/trade probes, neutral random procs; not a win-rate or human skill estimate.')
  if args.check_tuned:
   close=[r for r in result['trades'] if r['gap']==.8]
   ranged=[r for r in result['trades'] if r['gap']>=1.4]
   chains=[r for r in result['chains'] if r['key']=='lyra']
   reach={key:max(r['gap'] for r in result['reach'] if r['key']==key and r['hits']) for key in ['lyra','aman']}
   result['checks']={
    'faster_jabs_win_close':len(close)==5 and all(r['hits'] and r['hits'][0]['att']==r['opponent'] and not any(h['att']=='lyra' for h in r['hits']) for r in close),
    'sword_wins_spaced_jab_trade':len(ranged)==10 and all(r['hits'] and r['hits'][0]['att']=='lyra' for r in ranged),
    'tip_range_combo_keeps_all_hits':len(chains)==5 and all([h['move'] for h in r['hits']]==['jab','cross','upper'] for r in chains),
    'cross_to_upper_retains_hitstun':all(r['hits'][-1]['beforeState']=='hit' and r['hits'][-1]['beforeStun']>0 for r in chains),
    'sword_has_real_spacing_advantage':reach['lyra']>=reach['aman']+.3,
    'sword_still_whiffs_beyond_reach':all(not r['hits'] for r in result['reach'] if r['key']=='lyra' and r['gap']==1.8),
    'aman_and_charan_cannot_jab_out_of_connected_combo':all([h['att'] for h in r['hits']]==['lyra']*3 for r in result['pressure'] if r['gap']==1.4 and r['opponent'] in ['aman','charan']),
   }
  args.out.write_text(json.dumps(result,indent=2));assert not errors,errors
  if args.check_tuned:assert all(result['checks'].values()),result['checks']
  assert len(result['trades'])==20 and len(result['reach'])==16 and len(result['chains'])==10
  print(json.dumps({'out':str(args.out),'sha256':checksum,'trades':len(result['trades']),'errors':errors}))
  await browser.close()
asyncio.run(main())
