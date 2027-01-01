#!/usr/bin/env python3
"""Six literal old-source recompilations with exact prior selected profiles.
No dynamic imports, fake providers, source-body changes beyond the preserved prior
TextInput source port. Selected old and new native/raw receipt hashes remain separate."""
import pathlib,sys,subprocess,hashlib,json,zipfile,io,tarfile,struct,re,shlex,collections,difflib,concurrent.futures
checkout,build,tools,plan,out,sdk,prior,group=map(str,sys.argv[1:])
checkout,build,tools,plan,out,sdk,prior=map(pathlib.Path,(checkout,build,tools,plan,out,sdk,prior))
ENGINE='89c39edfdfae2949f6806e4a315c0c08522238b7'
T='obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.'
S='obj/flutter/shell/platform/darwin/ios/flutter_framework_source.'
K='obj/flutter/third_party/skia/src/ports/fontmgr_mac_ct.SkScalerContext_mac_ct.o'
# Exact selected profile identities already stored in old compact final checkpoint.
spec={
T+'FlutterPlatformViews.o':('prior-darwin-tail2.zip','darwin-public-tail-native-provenance.json','22e3dec29d1df8d8c2c421e2b0cf45295ad41d6619eee749f32d4583a3f8d7c2','2cac0a34b5be4a00737edb0a7504cf7d403b6a88a61e05c26e6a2a157a25efbc',{'_CGAffineTransformMake'},set()),
T+'FlutterView.o':('prior-darwin-retry41.zip','darwin-retry-native-provenance.json','3d9d5a936b54b9802f4bdf14695aa3fa04078d68fbc422afc8c4ad1834b98ff9','79224704031b03142ed32454c46ee4f274d41403bd7eeb7b99250855419127c6',{'_CGSizeEqualToSize'},set()),
S+'ios_surface_metal_impeller.o':('prior-darwin-retry41.zip','darwin-retry-native-provenance.json','0cbcc01d10e53135578dded2531d68915911e894b23323dc11e1c19af199e85f','752d0f1ec386481ecf03d7284515bc759c50c3b39ce5747b71fefc42ff9d971c',{'_CGSizeEqualToSize'},set()),
T+'FlutterTextInputPlugin.o':('prior-darwin-ready10.zip','darwin-final-ready-native-provenance.json','445edb7d3106ef3807082eff302440502e110455a68161c0bdaa27f7dfcccebe','a7970333fcc7b6d9130976ff93f3d7abb8628274843194bb2e099bf17391bb84',set(),{'_OBJC_CLASS_$_UIEditMenuConfiguration','_OBJC_CLASS_$_UIEditMenuInteraction'}),
T+'FlutterViewController.o':('prior-geometry-last11.zip','darwin-last-native-provenance.json','2d16a2d85266f982aae9a3a52f6be3567a08fa70a9ee7d7ac5ab90667d761973','d1d61788de79b5b0bffea11ad7fd94f0ffc522ab9073ef80339d44e592e8d831',{'_CGPointEqualToPoint','__os_log_impl'},{'_OBJC_CLASS_$_UIWindowSceneGeometryPreferencesIOS'}),
K:('prior-geometry-skia.zip','skia-provenance.json','030032cc992113a59405cef315c25ae619af0d0ab406af586fb73c795f8520ae','07308d20a1eb00e037e94e2a2c5a99be52b279695cda3effe2a8af05d3028de7',{'_CGAffineTransformMake','_CGSizeApplyAffineTransform','_CGPointApplyAffineTransform'},set()),
}
artifact={
'prior-darwin-tail2.zip':(18413444790,481651,'7164c03873b5ce991f537a055b6a16550a07aeda0a44d282aca3543378a3e495'),
'prior-darwin-retry41.zip':(18412949213,9026604,'67f42b7d955098cf914e8230753c5babf478d8534c90b0ca26363e8aa924abf1'),
'prior-darwin-ready10.zip':(18414191844,676341,'12e890cb09884b5965bdd882de1942bc043ffd8caf232f98fdf7f5c16d4d9f25'),
'prior-geometry-last11.zip':(18414895982,5674052,'69e35c3afc611f31bb9704d5ecf30c9c730c138d4fa67bc81e40735a672dbacb'),
'prior-geometry-skia.zip':(18379829652,1607031,'241258da8652debc1c2f1abbe7ccda36cc0bd0bbc31d48f41505d1836394d728'),
}
sha=lambda b:hashlib.sha256(b).hexdigest()
gitblob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
wanted=[t for t in spec if (t==K)==(group=='skia')];assert len(wanted)==(1 if group=='skia' else 5)
proof=prior/'prior-geometry-public.zip';assert sha(proof.read_bytes())=='3feae8e92f11df5f46227fb1620d6fbe52f686a80c2eefa37475c17fb6c5c8d6'
with zipfile.ZipFile(proof) as z:
 assert z.testzip() is None
 public_cc=z.read('public-source/CoreGraphics.c');assert gitblob(public_cc)=='435274da41a1a4f3dd2bdd6a1ee5f7d36ddf65c2'
 public_cc=public_cc.decode()
 pubgeo=z.read('public-source/CGGeometry.h');pubaff=z.read('public-source/CGAffineTransform.h')
 assert gitblob(pubgeo)=='c2c391504c93912b4795fda86c9eb69998b2102b' and gitblob(pubaff)=='2e4c3c92a3d017f6b760cffb06535ea7e2ea8e39'
proofdir=out/'geometry-public-evidence';proofdir.mkdir(exist_ok=True)
(proofdir/'CoreGraphics.c').write_text(public_cc);(proofdir/'CGGeometry.h').write_bytes(pubgeo);(proofdir/'CGAffineTransform.h').write_bytes(pubaff)
priorrows={};oldnative={};oldraw={}
for fname in sorted({spec[t][0] for t in wanted}):
 aid,sz,digest=artifact[fname];b=(prior/fname).read_bytes();assert len(b)==sz and sha(b)==digest
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None
  name=next(spec[t][1] for t in wanted if spec[t][0]==fname)
  rows=json.loads(z.read(name))
  picked={r['target']:r for r in rows if r['target'] in wanted and spec[r['target']][0]==fname and r['status']=='verified-native-and-raw'}
  assert set(picked)=={t for t in wanted if spec[t][0]==fname}
  if 'verified-payloads.tar.zst' in z.namelist():
   pack=json.loads(z.read('packed-payload-receipt.json'));compressed=z.read('verified-payloads.tar.zst');assert sha(compressed)==pack['container_sha256']
   tar=subprocess.check_output(['zstd','-q','-d','-c'],input=compressed);assert sha(tar)==pack['tar_sha256']
   with tarfile.open(fileobj=io.BytesIO(tar)) as f:
    for t,r in picked.items():
     oldnative[t]=f.extractfile('native/'+t).read();oldraw[t]=f.extractfile('raw/'+t).read()
  else:
   for t in picked:oldnative[t]=z.read('native/'+t);oldraw[t]=z.read('raw/'+t)
  for t,r in picked.items():
   assert r['status']=='verified-native-and-raw' and r['native_sha256']==spec[t][2] and r['raw_sha256']==spec[t][3]
   assert sha(oldnative[t])==r['native_sha256'] and len(oldnative[t])==r['native_bytes'] and sha(oldraw[t])==r['raw_sha256'] and len(oldraw[t])==r['raw_bytes']
   priorrows[t]=r
assert set(priorrows)==set(wanted)
cmds={}
for l in (plan/'ninja-commands.txt').read_text().splitlines():
 try:a=shlex.split(l)
 except ValueError:continue
 if '-c' in a and '-o' in a and a[a.index('-o')+1] in wanted:
  t=a[a.index('-o')+1];assert t not in cmds or cmds[t]==a;cmds[t]=a
assert set(cmds)==set(wanted)
def symbols(b):
 assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1
 n,sz=struct.unpack_from('<II',b,16);pos=32;tables=[];plats=[]
 for _ in range(n):
  cmd,l=struct.unpack_from('<II',b,pos);assert l>=8 and pos+l<=32+sz
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,pos+8))
  if cmd==0x32:plats.append(struct.unpack_from('<II',b,pos+8))
  pos+=l
 assert plats==[(2,0xf0000)] and len(tables)==1
 so,sc,st,ss=tables[0];D={};U={}
 for i in range(sc):
  ix,ty,sect,de,val=struct.unpack_from('<IBBHQ',b,so+i*16)
  if ty&0xe0 or not ty&1:continue
  s=b[st+ix:b.index(b'\0',st+ix,st+ss)].decode()
  if ty&0xe==0 and val==0:U.setdefault(s,[]).append(bool(de&0x40))
  else:D.setdefault(s,[]).append(bool(de&0x80))
 return {k:sorted(v) for k,v in D.items()},{k:sorted(v) for k,v in U.items()}
# Literal exact old source. TextInput has a previously accepted four-line port;
# reproduce precisely, not an additional source-body change.
for t in wanted:
 r=priorrows[t];a=cmds[t];assert a==r['historical_driver']
 src=(build/a[a.index('-c')+1]).resolve()
 if t.endswith('FlutterTextInputPlugin.o'):
  if sha(src.read_bytes())!=r['source_sha256']:
   assert gitblob(src.read_bytes())==r['source_blob_sha'];s=src.read_text()
   for old,new in r['source_port_receipt']['replacements']:assert s.count(old)==1;s=s.replace(old,new)
   src.write_text(s)
  assert gitblob(src.read_bytes())==r['actual_source_blob_sha']
 else:assert gitblob(src.read_bytes())==r['source_blob_sha']
 assert sha(src.read_bytes())==r['source_sha256']
def compile_one(t,phase):
 r=priorrows[t];a=cmds[t]
 oldprefix='/home/runner/work/_temp/engine-3479-pure-linux';newprefix=str(checkout.parent)
 args=[v.replace(oldprefix,newprefix) for v in a]
 assert args[0]==str(tools/'clang++') and [v.replace(newprefix,oldprefix) for v in args]==a
 row={'target':t,'phase':phase,'historical_driver':a,'actual_driver':args,'path_only_rebase':True}
 logs=out/'logs'/phase/(t+'.json');logs.parent.mkdir(parents=True,exist_ok=True)
 destraw=out/phase/'raw'/t;destnative=out/phase/'native'/t
 destraw.parent.mkdir(parents=True,exist_ok=True);destnative.parent.mkdir(parents=True,exist_ok=True)
 target=build/t;target.parent.mkdir(parents=True,exist_ok=True);target.unlink(missing_ok=True)
 def run(name,cmd,timeout=240):
  z=subprocess.run(cmd,cwd=build,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
  row[name+'_exit']=z.returncode;row[name+'_log']=z.stdout.decode(errors='replace')
  assert z.returncode==0,(t,phase,name,row[name+'_log'][-3000:])
 try:
  run('cc1-proof',args+['-###']);cc=[shlex.split(l) for l in row['cc1-proof_log'].splitlines() if '"-cc1"' in l]
  assert len(cc)==1 and cc[0][cc[0].index('-triple')+1]=='arm64-apple-ios15.0.0';row['effective_cc1']=cc[0]
  run('compile',args);b=target.read_bytes();assert b[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b');destraw.write_bytes(b)
  lower=[str(tools/'clang'),'-target','arm64-apple-ios15.0','-Werror=override-module','-O2','-c','-x','ir',str(destraw),'-o',str(destnative)]
  previous=r['native_lower_command'];assert previous[1:8]==lower[1:8] and previous[-2]=='-o'
  row['native_lower_command']=lower;run('native-lower',lower)
  n=destnative.read_bytes();D,U=symbols(n);D0,U0=symbols(oldnative[t]);removed=spec[t][4];weak=spec[t][5];added={'__os_log_error_impl'} if t.endswith('FlutterViewController.o') else set()
  if phase=='control':
   assert D==D0 and U==U0,('control prior symbol mismatch',t,sorted(set(D)^set(D0)),sorted(set(U)^set(U0)))
  else:
   want={k:v for k,v in U0.items() if k not in removed}
   assert removed<=set(U0) and weak<=set(want)
   for k in weak:assert not any(want[k]);want[k]=[True]*len(want[k])
   for k in added:assert k not in U0;want[k]=[False]
   assert D==D0 and U==want,('corrected unrelated symbol or weakness delta',t,sorted(set(D)^set(D0)),sorted(set(U)^set(want)),[k for k in set(U)&set(want) if U[k]!=want[k]])
  row.update(status='verified-geometry-availability-control' if phase=='control' else 'verified-old-geometry-availability-replacement',
    source=r['source'],source_blob_sha=r['source_blob_sha'],source_sha256=r['source_sha256'],
    raw_bytes=len(b),raw_sha256=sha(b),native_bytes=len(n),native_sha256=sha(n),native_platform=[[2,983040]],canonical_eligible=False,unique_slot_credit=0,raw_lto_link_verified=False,
    removed_undefined=sorted(removed) if phase!='control' else [],added_undefined=sorted(added) if phase!='control' else [],removed_defined=[],added_defined=[],weak_imports_changed=sorted(weak) if phase!='control' else [],
    prior_native_sha256=r['native_sha256'],prior_raw_sha256=r['raw_sha256'],prior_artifact_id=artifact[spec[t][0]][0],prior_artifact_zip_sha256=artifact[spec[t][0]][2],
    actual_source_blob_sha=r.get('actual_source_blob_sha',r['source_blob_sha']),source_port_receipt=r.get('source_port_receipt'),
    old_native_symbols={'defined':D0,'undefined':U0},new_native_symbols={'defined':D,'undefined':U},
    control_same_raw=sha(b)==r['raw_sha256'] if phase=='control' else None,control_same_native=sha(n)==r['native_sha256'] if phase=='control' else None,
    raw_path=f'{phase}/raw/{t}',native_path=f'{phase}/native/{t}')
 except Exception as ex:
  row['status']='rejected';row['error']=str(ex);print('REJECTED',t,phase,str(ex)[:4000],flush=True)
 finally:logs.write_text(json.dumps(row,indent=2)+'\n')
 return row
def compile_phase(phase):
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(lambda t:compile_one(t,phase),wanted))
 (out/f'{group}-{phase}-provenance.json').write_text(json.dumps(result,indent=2)+'\n')
 print('PHASE',group,phase,[(r['target'],r['status']) for r in result],flush=True)
 return result
if group=='shell':
 # Restore exact selected old PlatformViews category declaration from its actual
 # prior verified artifact (GNUstep public signature, no implementation).
 tail=(prior/'prior-darwin-tail2.zip').read_bytes()
 assert len(tail)==481651 and sha(tail)=='7164c03873b5ce991f537a055b6a16550a07aeda0a44d282aca3543378a3e495'
 with zipfile.ZipFile(io.BytesIO(tail)) as z:
  assert z.testzip() is None
  decl=z.read('NSMutableSet-public-capacity-declaration.h');src=z.read('public-NSSet.h')
  assert sha(decl)=='6362fca1b5d0da9adac0cc1c9eed555a3026329da40d57ba202e30147d6259b7' and sha(src)=='63430b854871b9ed35e58ecc088b6334cd489d2941ef6a1290775a7b3c3768f8'
  assert gitblob(src)=='83305f72a16abccaabf056c79453d75d2acb9456' and b'- (instancetype) initWithCapacity: (NSUInteger)numItems;' in src and b'@interface NSMutableSet (FlutterLabPublicCapacity)' in decl
 f=sdk/'System/Library/Frameworks/Foundation.framework/Headers/Foundation.h'
 original=f.read_bytes();assert decl not in original;f.write_bytes(original+decl)
 (proofdir/'NSMutableSet-public-capacity-declaration.h').write_bytes(decl);(proofdir/'public-NSSet.h').write_bytes(src)
controls=compile_phase('control')
# Exact single declaration replacements, full source bodies are extracted from
# independent pinned open-source CoreGraphics.c. No external symbol definition.
framework=sdk/'System/Library/Frameworks'
geom=framework/'CoreGraphics.framework/Headers/CGGeometry.h';aff=framework/'CoreGraphics.framework/Headers/CGAffineTransform.h'
wanted_names={s[1:] for t in wanted for s in spec[t][4] if s.startswith('_CG')}
def patch_inline(path,names):
 old=path.read_text();new=old
 for name in sorted(names):
  decl=re.search(r'(?m)^CG_EXTERN ([^;\n]*\b'+name+r'\([^;\n]+\));$',new)
  body=re.search(r'(?m)^(?:bool|CGSize|CGPoint|CGAffineTransform) '+name+r'\([^\n]*\) \{[^\n]*\}$',public_cc)
  assert decl and body,(path,name)
  assert len(re.findall(r'(?m)^CG_EXTERN [^;\n]*\b'+name+r'\(',new))==1
  new=new[:decl.start()]+'CG_INLINE '+body.group(0)+new[decl.end():]
 if new!=old:
  path.write_text(new);(proofdir/f'{group}-{path.name}.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=path.name,tofile=path.name)))
patch_inline(geom,wanted_names&{'CGSizeEqualToSize','CGPointEqualToPoint'});patch_inline(aff,wanted_names&{'CGAffineTransformMake','CGSizeApplyAffineTransform','CGPointApplyAffineTransform'})
if group=='shell':
 for file,classes in [('UIEditMenuInteraction.h',['UIEditMenuConfiguration','UIEditMenuInteraction']),('UIOrientation.h',['UIWindowSceneGeometryPreferencesIOS'])]:
  path=framework/'UIKit.framework/Headers'/file;old=path.read_text();new=old
  for name in classes:
   needle='@interface '+name+' :';assert new.count(needle)==1
   new=new.replace(needle,'__attribute__((availability(ios,introduced=16.0)))\n'+needle)
  path.write_text(new);(proofdir/f'{group}-{file}.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=file,tofile=file)))
 # Exact independently proven severity-specific header correction, same
 # public-compatible pinned header and actual original old source format.
 logproof=prior/'prior-geometry-error-log.zip';assert sha(logproof.read_bytes())=='70a8c73ce53ae57ee5cc2ddafb657f7e53a4cfd6a096a40e75b1b24efccea9a0'
 with zipfile.ZipFile(logproof) as z:
  assert z.testzip() is None
  before=z.read('os-log.before.h');after=z.read('os-log.after.h')
  assert sha(before)=='edc9c73d8a5a44069fcc4aa1f6ae461491ce1d318adb6c541f0c3757fc11975f'
  assert sha(after)=='478880f64a461f17f6a21246aeceb902bc7531e9a2d7687cb5865723f78efce7'
  assert sha(z.read('official-point-log-instruction-proof.json'))=='c96b94204d4ddda2b49e3e5f2d81b1a6d88e8280d83b5d02f9e22ec638465f0d'
  (proofdir/'official-point-log-instruction-proof.json').write_bytes(z.read('official-point-log-instruction-proof.json'))
  logsrc=proofdir/'log-error-fixture.m';logsrc.write_bytes(z.read('point-log-proof/log.m'))
 oldlog=sdk/'usr/include/os/log.h'
 assert oldlog.read_bytes()==before and gitblob(before)=='685fc6cfe982a3f68bcd9563a62249652a0722ea'
 original_view=(checkout/'engine/src/flutter/shell/platform/darwin/ios/framework/Source/FlutterViewController.mm').read_text()
 assert original_view.count('os_log_error(OS_LOG_DEFAULT,')==1 and original_view.count('"Failed to change device orientation: %@", error')==1
 oldlog.write_bytes(after);(proofdir/'old-error-log-header.patch').write_text(''.join(difflib.unified_diff(before.decode().splitlines(True),after.decode().splitlines(True),fromfile='os/log.h',tofile='os/log.h.corrected')))
 logir=proofdir/'log-error-fixture.ll';logobj=proofdir/'log-error-fixture.o'
 subprocess.run([tools/'clang','-target','arm64-apple-ios15.0','-isysroot',sdk,'-fobjc-arc','-fblocks','-O2','-S','-emit-llvm',logsrc,'-o',logir],check=True)
 ir=logir.read_text();assert 'arm64-apple-ios15.0.0' in ir
 lines=ir.splitlines()
 guard=[x for x in lines if 'call ' in x and '@os_log_type_enabled' in x]
 calls=[x for x in lines if 'call ' in x and '@_os_log_error_impl' in x]
 assert len(guard)==len(calls)==1 and '16' in guard[0] and '16' in calls[0] and '12' in calls[0] and 'br i1' in ir and '<i8 2, i8 1, i8 64, i8 8>' in ir and '@_os_log_impl(' not in ir
 subprocess.run([tools/'clang','-target','arm64-apple-ios15.0','-isysroot',sdk,'-fobjc-arc','-fblocks','-O2','-c',logsrc,'-o',logobj],check=True)
 ld,lu=symbols(logobj.read_bytes());assert '__os_log_error_impl' in lu and not any(lu['__os_log_error_impl']) and '__os_log_impl' not in lu
 (proofdir/'log-error-fixture-symbols.json').write_text(json.dumps({'native_sha256':sha(logobj.read_bytes()),'source_sha256':sha(logsrc.read_bytes()),'severity':16,'buffer_bytes':12,'header_bytes':'02014008','actual_native_undefined':lu},indent=2)+'\n')
 # Actual public compatible headers compiled for iOS15 prove all three class weak.
 fixture=proofdir/'availability-fixture.m';fixture.write_text('#import <UIKit/UIKit.h>\nvoid probe(void) { if (@available(iOS 16.0,*)) { (void)[UIEditMenuConfiguration configurationWithIdentifier:nil sourcePoint:CGPointZero]; (void)[[UIEditMenuInteraction alloc] initWithDelegate:nil]; (void)[[UIWindowSceneGeometryPreferencesIOS alloc] initWithInterfaceOrientations:UIInterfaceOrientationMaskAll]; } }\n')
 dest=proofdir/'availability-fixture.o'
 # Use exact architecture/minimum, no link, actual source-backed declarations.
 subprocess.run([tools/'clang','-target','arm64-apple-ios15.0','-isysroot',sdk,'-fobjc-arc','-fblocks','-O0','-c',fixture,'-o',dest],check=True)
 fd,fu=symbols(dest.read_bytes());assert all(fu[k] and all(fu[k]) for k in ['_OBJC_CLASS_$_UIEditMenuConfiguration','_OBJC_CLASS_$_UIEditMenuInteraction','_OBJC_CLASS_$_UIWindowSceneGeometryPreferencesIOS'])
 (proofdir/'availability-fixture-symbols.json').write_text(json.dumps({'native_sha256':sha(dest.read_bytes()),'weak':fu},indent=2)+'\n')
corrected=compile_phase('corrected')
# Only admit if control symbol gate passed for exact same selected old slot.
ok={r['target'] for r in controls if r['status']=='verified-geometry-availability-control'}
for r in corrected:
 if r['target'] not in ok:r['status']='rejected-control-mismatch'
 elif r['status']=='verified-old-geometry-availability-replacement':
  # This recompile uses an explicitly modified public old header profile;
  # byte-exact control may differ when previous header provenance differs.
  c=next(z for z in controls if z['target']==r['target'])
  r.update(control_raw_sha256=c['raw_sha256'],control_native_sha256=c['native_sha256'],control_prior_raw_equal=c['control_same_raw'],control_prior_native_equal=c['control_same_native'],control_prior_external_names_and_strength_equal=True)
(out/f'{group}-geometry-availability-replacements.json').write_text(json.dumps(corrected,indent=2)+'\n')
# Remove only temporary control payload copies; preserve metadata and actual selected replacements.
import shutil
shutil.rmtree(out/'control',ignore_errors=True)
for r in corrected:
 if r['status']!='verified-old-geometry-availability-replacement':
  for k in ('raw_path','native_path'):
   if k in r:(out/r[k]).unlink(missing_ok=True)
print('VERIFIED_CORRECTIONS',group,len([r for r in corrected if r['status']=='verified-old-geometry-availability-replacement']),len(wanted),flush=True)
sys.exit(0 if all(r['status']=='verified-old-geometry-availability-replacement' for r in corrected) else 2)
