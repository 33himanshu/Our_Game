"""Build Lyra's mixed animation pack from directly downloaded Mixamo FBXs.

python tools/build_lyra_mixamo.py --source-dir /path/to/local/fbx-downloads
First use export_lyra_animation.py if recreating the retained Quaternius clips.
Only converted embedded game data is shipped; raw Adobe assets stay local.
"""
import argparse,copy,json,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--source-dir',required=True,type=Path);ap.add_argument('--blender',default='/Applications/Blender.app/Contents/MacOS/Blender');ap.add_argument('--base',type=Path,default=ROOT/'anim_lyra.js');ap.add_argument('--output',type=Path,default=ROOT/'anim_lyra.js');args=ap.parse_args()
 manifest=json.loads((ROOT/'tools/lyra_mixamo_manifest.json').read_text());raw=args.base.read_text();clips=json.loads(raw.split('Object.assign(window.ANIM.clips,',1)[1].split(');\nwindow.LYRA_ANIM_META',1)[0]);base_meta=json.loads(raw.split('window.LYRA_ANIM_META=',1)[1].strip().rstrip(';'));quaternius=base_meta.get('quaternius',base_meta);sources={}
 with tempfile.TemporaryDirectory(prefix='lyra-mixamo-') as tmp:
  for item in manifest['clips']:
   name=item['name'];source=args.source_dir/item['file'];out=Path(tmp)/(name+'.json')
   if not source.is_file():raise FileNotFoundError('Download the Mixamo clip listed in the manifest first: '+str(source))
   cmd=[args.blender,'--background','--python',str(ROOT/'tools/export_mixamo_animation.py'),'--','--input',str(source),'--name',name,'--output',str(out),'--source-title',item['title'],'--source-character',manifest['character'],'--source-url',manifest['sourceURL'],'--limb','RightHand']
   for key,flag in [('start','--start'),('end','--end'),('strike','--strike'),('recoveryStart','--recovery-start')]:
    if key in item:cmd.extend([flag,str(item[key])])
   if item.get('loop'):cmd.append('--loop')
   result=subprocess.run(cmd,capture_output=True,text=True)
   if result.returncode:raise RuntimeError(result.stdout+'\n'+result.stderr)
   data=json.loads(out.read_text());report=json.loads(out.with_suffix('.report.json').read_text());clip=data['clips'][name]
   clip['q']=[round(v,5) for v in clip['q']];clip['h']=[round(v,4) for v in clip['h']];clip['source']=[item['title']]
   if 'windupEnd' in item:clip['windupEnd']=item['windupEnd']
   if name=='lyra_walk':
    travel=report['sourceHipDisplacementBounds'][2];clip['groundSpeed']=(travel[1]-travel[0])/report['clip']['duration']
   clips[name]=clip;sources[name]=data['meta'];print('Converted',name,clip['n'],'frames',flush=True)
 ready=copy.deepcopy(clips['lyra_idle']);ready.update(n=2,q=ready['q'][:88]*2,h=ready['h'][:3]*2,loop=True);clips['lyra_ready']=ready;sources['lyra_ready']={**sources['lyra_idle'],'derivation':'Two-frame hold of the authored idle entry'}
 clips['lyra_finisher']=copy.deepcopy(clips['lyra_slash_c']);sources['lyra_finisher']={**sources['lyra_slash_c'],'derivation':'Same downward slash, retimed for the ultimate landing'}
 # These intermediate UAL fragments are not referenced by the game; retain the
 # sword guard; its raised blade suits parrying better than a shield-only block.
 for name in ['lyra_combo_a','lyra_combo_b','lyra_recovery_a','lyra_recovery_b','lyra_combo']:clips.pop(name,None)
 metadata={'providers':['Adobe Mixamo','Quaternius'],'quaternius':quaternius,'mixamo':{'termsURL':manifest['termsURL'],'downloadSettings':manifest['downloadSettings'],'clips':sources},'retainedQuaterniusClips':[n for n in clips if n not in sources]}
 args.output.write_text('// Embedded animation data: Adobe Mixamo and Quaternius. See LYRA_ANIM_META and CREDITS.md.\nObject.assign(window.ANIM.clips,'+json.dumps(clips,separators=(',',':'))+');\nwindow.LYRA_ANIM_META='+json.dumps(metadata,separators=(',',':'))+';\n')
 print('Wrote',args.output,args.output.stat().st_size,'bytes')
if __name__=='__main__':main()
