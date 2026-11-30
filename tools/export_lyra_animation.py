"""Export authored CC0 Quaternius sword clips to the game's world-axis delta schema.
Usage: uv run --with numpy python tools/export_lyra_animation.py --ual1 PACK1.glb --ual2 PACK2.glb
Sources: https://quaternius.itch.io/universal-animation-library
         https://quaternius.itch.io/universal-animation-library-2
Only the freely offered Standard packs are used. License: CC0 1.0 Universal.
Animation artists: Quaternius; UAL2 also credits Gonzalo Furnier.
No generated/procedural swing poses are added. Root translation is removed because
movement and hit resolution belong to the game's authoritative simulation.
"""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
import gl
ROOT=Path(__file__).resolve().parents[1]
OUT=['Hips','Spine','Spine1','Spine2','Neck','Head','LeftShoulder','LeftArm','LeftForeArm','LeftHand','RightShoulder','RightArm','RightForeArm','RightHand','LeftUpLeg','LeftLeg','LeftFoot','LeftToeBase','RightUpLeg','RightLeg','RightFoot','RightToeBase']
M1=['DEF-hips','DEF-spine.001','DEF-spine.002','DEF-spine.003','DEF-neck','DEF-head','DEF-shoulder.L','DEF-upper_arm.L','DEF-forearm.L','DEF-hand.L','DEF-shoulder.R','DEF-upper_arm.R','DEF-forearm.R','DEF-hand.R','DEF-thigh.L','DEF-shin.L','DEF-foot.L','DEF-toe.L','DEF-thigh.R','DEF-shin.R','DEF-foot.R','DEF-toe.R']
M2=['pelvis','spine_01','spine_02','spine_03','neck_01','Head','clavicle_l','upperarm_l','lowerarm_l','hand_l','clavicle_r','upperarm_r','lowerarm_r','hand_r','thigh_l','calf_l','foot_l','ball_l','thigh_r','calf_r','foot_r','ball_r']
LEG=(1.04-.084)/(.917-.104) # existing conv.py convention; runtime applies f.aSc
PARENTS=[-1,0,1,2,3,4,3,6,7,8,3,10,11,12,0,14,15,16,0,18,19,20]
def bake(u,m,name,fps=30):
 idx=[u.name[n] for n in m];root=u.name['root'];w0=u.world(u.sample('A_TPose',0));rest=[gl.rot(w0[i]) for i in idx];h0=w0[idx[0]][:3,3]-w0[root][:3,3];dur=float(u.dur(name));count=round(dur*fps)+1;Q=[];H=[]
 for t in np.linspace(0,dur,count):
  w=u.world(u.sample(name,t));rw=w[root];rr=gl.rot(w0[root])@gl.rot(rw).T
  Q.append([gl.matq(rr@gl.rot(w[i])@rest[j].T) for j,i in enumerate(idx)])
  H.append((rr@(w[idx[0]][:3,3]-rw[:3,3])-h0)*LEG)
 q=np.array(Q)
 for b in range(len(OUT)):
  for i in range(1,len(q)):
   if np.dot(q[i,b],q[i-1,b])<0:q[i,b]*=-1
 return {'fps':fps,'n':count,'q':q,'h':np.array(H),'source':[name],'hand':'RightHand'}
def concat(a,b):
 q=b['q'].copy()
 for i in range(len(OUT)):
  if np.dot(a['q'][-1,i],q[0,i])<0:q[:,i]*=-1
 return {**a,'n':a['n']+b['n']-1,'q':np.concatenate([a['q'],q[1:]]),'h':np.concatenate([a['h'],b['h'][1:]]),'source':a['source']+b['source'],'recoveryStart':(a['n']-1)/a['fps']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--ual1',required=True,type=Path);ap.add_argument('--ual2',required=True,type=Path);ap.add_argument('--report',type=Path,default=Path('/tmp/lyra-authored-animation-report.json'));args=ap.parse_args()
 packs={1:gl.G(args.ual1),2:gl.G(args.ual2)};B=lambda p,n:bake(packs[p],M1 if p==1 else M2,n)
 C={};C['lyra_idle']=B(1,'Sword_Idle');C['lyra_idle']['loop']=True
 for tag,n in [('a','A'),('b','B')]:
  a=B(2,'Sword_Regular_'+n);rec=B(2,'Sword_Regular_'+n+'_Rec');C['lyra_combo_'+tag]=a;C['lyra_recovery_'+tag]=rec;C['lyra_slash_'+tag]=concat(a,rec)
 C['lyra_slash_c']=B(2,'Sword_Regular_C');C['lyra_slash_c']['recoveryStart']=1.2
 C['lyra_combo']=B(2,'Sword_Regular_Combo');C['lyra_dash']=B(2,'Sword_Dash_RM');C['lyra_block']=B(2,'Sword_Block');C['lyra_finisher']=B(1,'Sword_Attack')
 # Ready pose exactly matches the UAL2 combo's entry. This is an authored hold,
 # offered separately so the game can choose a matching guard between attacks.
 ready=B(2,'Sword_Regular_A');ready.update(n=2,q=np.repeat(ready['q'][:1],2,axis=0),h=np.repeat(ready['h'][:1],2,axis=0),loop=True);C['lyra_ready']=ready
 # Retargeted joint/tip trajectories provide objective strike timing evidence.
 rig=gl.G(ROOT/'models/lyra.glb');w=rig.world(rig.rest());rest=np.array([w[rig.name['mixamorig:'+n]][:3,3] for n in OUT]);tipRest=w[rig.name['LyraSwordTip']][:3,3];sc=rest[0,1]/1.04
 report={};positions={}
 for name,c in C.items():
  rows=[];tips=[]
  for q,h in zip(c['q'],c['h']):
   d=np.array([gl.qmat(x) for x in q]);p=np.zeros((22,3));p[0]=rest[0]+h*sc
   for i in range(1,22):p[i]=p[PARENTS[i]]+d[PARENTS[i]]@(rest[i]-rest[PARENTS[i]])
   rows.append(p);tips.append(p[13]+d[13]@(tipRest-rest[13]))
  rows=np.array(rows);tips=np.array(tips);positions[name]={'joints':rows.tolist(),'tip':tips.tolist()};speed=np.linalg.norm(np.gradient(tips,axis=0)*c['fps'],axis=1)
  # Choose the maximal forward sword extension inside the authored attack, never recovery.
  end=round(c.get('recoveryStart',(c['n']-1)/c['fps'])*c['fps']);start=1
  if name in ['lyra_slash_c','lyra_combo']:start=round(.45*c['fps'])
  peak=start+np.argmax(tips[start:max(start+1,end+1),2]);c['strike']=float(peak)/c['fps']
  if name in ['lyra_idle','lyra_ready','lyra_block'] or name.startswith('lyra_recovery'):c.pop('strike',None)
  assert np.isfinite(c['q']).all() and np.isfinite(c['h']).all();assert np.max(np.abs(np.linalg.norm(c['q'],axis=2)-1))<1e-6
  report[name]={'duration':(c['n']-1)/c['fps'],'source':c['source'],'strike':c.get('strike'),'recoveryStart':c.get('recoveryStart'),'tipBounds':[tips.min(0).round(3).tolist(),tips.max(0).round(3).tolist()],'maxTipSpeed':round(float(speed.max()),3),'ankleMinY':round(float(rows[:,[16,20],1].min()),3),'hipYRange':rows[:,0,1].min().round(3).item()}
  c['q']=np.round(c['q'],4).reshape(-1).tolist();c['h']=np.round(c['h'],3).reshape(-1).tolist()
 C['lyra_combo']['strikes']=[.2333333333,.7333333333,1.5666666667]
 provenance={'license':'CC0-1.0','licenseURL':'https://creativecommons.org/publicdomain/zero/1.0/','authors':['Quaternius','Gonzalo Furnier (UAL2 contributing animator)'],'sourceURLs':['https://quaternius.itch.io/universal-animation-library','https://quaternius.itch.io/universal-animation-library-2'],'packs':[{'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [args.ual1,args.ual2]],'retarget':'22 world-space rest-delta quaternion tracks; source root displacement/rotation removed; existing conv.py hip scale; RightHand sword axis +gameZ in bind pose'}
 (ROOT/'anim_lyra.js').write_text('// Authored Quaternius Standard sword animation packs. CC0-1.0. See LYRA_ANIM_META.\nObject.assign(window.ANIM.clips,'+json.dumps(C,separators=(',',':'))+');\nwindow.LYRA_ANIM_META='+json.dumps(provenance,separators=(',',':'))+';\n')
 args.report.write_text(json.dumps({'provenance':provenance,'clips':report},indent=2));args.report.with_name('lyra-authored-trajectories.json').write_text(json.dumps(positions,separators=(',',':')));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
