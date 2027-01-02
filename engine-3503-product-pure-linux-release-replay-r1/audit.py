#!/usr/bin/env python3
"""Minimal subset of exact consumed build inputs; no historical Engine or Mac object retained."""
import pathlib, sys, hashlib, io, zipfile, tarfile, json, gzip, subprocess, concurrent.futures
P=pathlib.Path; root=P(sys.argv[1]).resolve(); out=P(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True); A=root/'artifacts'; Q=root/'public'; A.mkdir(parents=True,exist_ok=True);Q.mkdir(parents=True,exist_ok=True)
cfg=json.loads((P(__file__).parent/'config.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
def desc(b):return {'bytes':len(b),'sha256':sha(b)}
def insist(b,h,size):assert sha(b)==h and len(b)==size,(sha(b),len(b),h,size);return b
def zfile(b):z=zipfile.ZipFile(io.BytesIO(b));assert len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None;return z
def tfile(b):t=tarfile.open(fileobj=io.BytesIO(b));assert len(set(t.getnames()))==len(t.getnames());return t
def safe(n):assert not P(n).is_absolute() and '..' not in P(n).parts;return n
sources=[*cfg['io'],cfg['frame_artifact'],cfg['cabi_artifact'],cfg['cabi_dormant_artifact'],cfg['previous_native_artifact'],*list(cfg['overlay'].values())[:2],cfg['linux_translation_artifact'],cfg['translation_mac_provider_artifact'],cfg['translation_mac_full_provider_artifact']]
assert len(sources)==13 and len({x[0] for x in sources})==13
pack=[[18444314766,7479952,'323ad38cc9e3488f5fa0372977b657788eff1db91f635152aac9067994a128e1'],[18452412813,7569884,'30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350'],[18449088193,13179523,'6fb0ee10ea1a156b04ab54e55d65d9a8ce093df694c5ff700cbc8b03b072d29a']]
F='lab-engine-v3.50.3-pure-linux-product-framework-r2';H='lab-engine-v3.50.3-hybrid-product-framework-r2';C='lab-engine-v3.50.3-pure-linux-product-cabi-overlay-r1';T='lab-engine-v3.50.3-pure-linux-product-translation-probe-r2';N='lab-engine-v3.50.3-pure-linux-native-objects-r1';D='lab-engine-v3.50.3-pure-linux-product-device-app-r2'
public_specs={
(C,'product-six-target-cabi-overlay.tar.gz'):(1238923,'054c96a4ddb6b53e451eb808173b574de4fce8440cd608df54b2b3c3e06b8232'),
(C,'cabi-source-receipts.zip'):(11523,'3084a5c289bfeb39f5fe172fc8a96ef16169b5f0330e42715a8557c7b2616c33'),
(H,'native-product-diagnostic-receipts.zip'):(470128,'ba1fbd5a6f8ba7b3eab28c20548cd98d87508455ee84b9e09bc9b94bd890cdae'),
(F,'native-product-diagnostic-receipts.zip'):(230214,'fd39946f73936db6dee2bae6c2d2030f2e923f0b2167753adfbf94f2d1a2370b'),
(F,'pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz'):(5991161,'2c56eeebd29ccdd3afe105d7bb867af0c2354b43404181f093a1201e93844875'),
(F,'THIRD-PARTY-NOTICES-prior-v3.zip'):(149531,'06369d9d224571ec2509010bce99a0e4010679428677590332455de0843684b6'),
(F,'PRODUCT-source-notices.zip'):(88822,'d92497f8dc9a521704236d5f920e1cd1718880cfe1c297cc8283f429524decb0'),
(F,'CABI-public-source-notices.zip'):(44746,'a96cb087331df5ca166cac247b361bddd0b8d628be7fbb3d424e428992103d55'),
(F,'TRANSLATION-wrapper-source-notices.zip'):(6206,'61c27fee0ef3098341f7e09a7449ab8211951daac034e382a333492b08f2c624'),
(T,'translation-specific-aot-receipts.zip'):(8960,'f0bae83ba23f36aaad214caa141d29b571d172338aab250f6ede289b427c4fab'),
(T,'PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa'):(7093846,'be7f08566a3487eaf528c3b3f9c269a12f2db68d9581ad8eaf9e9cb9e748082c'),
(T,'main.dart'):(3099,'95a47f1cd588fb63c6b59b1911ecdb9fd941ab70981743823c2c1555ce0e9613'),
(T,'sign-device-app.sh'):(2250,'33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb'),
(D,'PureLinuxFlutter-PRODUCT-native-unsigned.ipa'):(6996803,'accc5d15eeee67b4d3293680905a44c7d1f52b48483d506877479d22d5a32ca6'),
(N,'pure-linux-selected-native-objects.tar.gz'):(22540616,'95fcec3d94cd95ce78f177b7394cb42e6e86629e1fee6d3bd6d05a5bcdd6831d'),
(N,'pure-linux-native-replay-selection.json'):(910361,'29f04c80021f26c301ec28a3ed127951a1a726e039fb8ac803270b958c2e1da9'),
('lab-engine-v3.50.3-pure-linux-build-cache-r1','current-cache-canonical-target-map.json'):(3579437,'effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d')}
def getart(x):
 aid,size,h=x[:3];p=A/f'{aid}.zip'
 if not p.is_file():
  with p.open('wb') as f:subprocess.run(['gh','api',f'repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{aid}/zip'],stdout=f,check=True,timeout=300)
 b=insist(p.read_bytes(),h,size);return aid,zfile(b)
def getpub(x):
 (tag,name),(size,h)=x;p=Q/tag/name;p.parent.mkdir(parents=True,exist_ok=True)
 if not p.is_file():
  if (Q/name).is_file():p.write_bytes((Q/name).read_bytes())
  else:subprocess.run(['curl','-fLsS','--retry','2','--max-time','300',f'https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/{tag}/{name}','-o',str(p)],check=True)
 return (tag,name),insist(p.read_bytes(),h,size)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 arts=dict(ex.map(getart,sources+pack));pub=dict(ex.map(getpub,public_specs.items()))
groups={str(aid):{'original_zip_bytes':size,'original_zip_sha256':h,'all_original_zip_crc_verified':True,'consumed':{}} for aid,size,h,*rest in sources+pack}
delta={};used_public=set()
def pub_loc(tag,asset,member=None,fmt='direct'):
 size,h=public_specs[(tag,asset)];used_public.add((tag,asset));return {'kind':'release','tag':tag,'asset':asset,'asset_bytes':size,'asset_sha256':h,'format':fmt,**({'member':member} if member is not None else {})}
def public_bytes(tag,asset,member=None,fmt='direct'):
 b=pub[(tag,asset)]
 if fmt=='zip':return zfile(b).read(member)
 if fmt=='tar':return tfile(b).extractfile(member).read()
 assert fmt=='direct' and member is None;return b
def record(aid,n,b,source):
 safe(n);g=groups[str(aid)]['consumed'];assert n not in g;g[n]={**desc(b),'source':source}
def keep(aid,n):
 b=arts[aid].read(n);name=f'artifacts/{aid}/{safe(n)}';assert name not in delta;delta[name]=b;record(aid,n,b,{'kind':'delta','member':name})
def reuse(aid,n,tag,asset,member=None,fmt='direct'):
 b=arts[aid].read(n);assert public_bytes(tag,asset,member,fmt)==b,(aid,n)
 record(aid,n,b,pub_loc(tag,asset,member,fmt))
# IO exact inner archive bytes (outer 69MB includes unrelated redundant artifacts).
for aid,size,h,ih,count in cfg['io']:
 z=arts[aid];b=z.read('product-io-targets.tar.gz');assert sha(b)==ih;m=json.loads(z.read('product-io-receipt.json'));assert m['verified']==count and not m['invalid'] and len(m['objects'])==count
 t=tfile(b);assert set(t.getnames())=={x['target'] for x in m['objects']}|{'product-io-receipt.json'}
 assert t.extractfile('product-io-receipt.json').read()==z.read('product-io-receipt.json')
 for x in m['objects']:insist(t.extractfile(x['target']).read(),x['sha256'],x['bytes'])
 groups[str(aid)]['io_target_count']=count
 for n in ('product-io-targets.tar.gz','product-io-receipt.json'):keep(aid,n)
# CABI full published combined exact raw/native member projection, original inner tar wrapper not reproduced.
for aid,_,_,ih in (cfg['cabi_artifact'],cfg['cabi_dormant_artifact']):
 pref='cabi_live' if aid==cfg['cabi_artifact'][0] else 'cabi_dormant';rname='cabi-receipt.json'
 reuse(aid,rname,C,'cabi-source-receipts.zip',pref+'/'+rname,'zip');z=arts[aid];b=z.read('cabi-objects.tar.gz');assert sha(b)==ih;t=tfile(b);r=json.loads(z.read(rname))
 assert len(t.getmembers())==2*r['verified']+1
 nested={}
 for x in t.getmembers():
  assert x.isfile();n=x.name;body=t.extractfile(x).read()
  if n==rname:assert body==z.read(rname);loc=pub_loc(C,'cabi-source-receipts.zip',pref+'/'+rname,'zip')
  else:assert body==public_bytes(C,'product-six-target-cabi-overlay.tar.gz',n,'tar');loc=pub_loc(C,'product-six-target-cabi-overlay.tar.gz',n,'tar')
  nested[n]={**desc(body),'source':loc}
 groups[str(aid)]['original_nested_archive']={'member':'cabi-objects.tar.gz',**desc(b),'members':nested,'original_container_bytes_not_retained':True}
# Only specific 3 prior hybrid receipt JSONs; no Mach-O or object selected.
for n in ('native-selection-receipt.json','native-link-receipt.json','native-feature-proof/result.json'):reuse(cfg['previous_native_artifact'][0],n,H,'native-product-diagnostic-receipts.zip','link/'+n,'zip')
# Source-built Swift pair not in public companion/cache hash inventory.
cache=json.loads(pub[('lab-engine-v3.50.3-pure-linux-build-cache-r1','current-cache-canonical-target-map.json')]);native=json.loads(pub[(N,'pure-linux-native-replay-selection.json')])
native_tar=tfile(pub[(N,'pure-linux-selected-native-objects.tar.gz')])
for target,(aid,size,h,member,objh) in list(cfg['overlay'].items())[:2]:
 b=arts[aid].read(member);assert sha(b)==objh and objh not in cache['payload_index'] and objh not in cache['fallback']['objects'] and objh not in native['selected']
 assert not any(x.isfile() and x.size==len(b) and native_tar.extractfile(x).read()==b for x in native_tar.getmembers())
 keep(aid,member)
# Frame only ten consumed shader data/objects and factual observed provider projection.
aid=cfg['frame_artifact'][0]
for n in ['actual-selected-ax-selector-only-replacement.json','independent-provider-link-interfaces.json','strict-partial-summary.json','raw-ir-batched-source-profile.actual-exports.txt']+['generated-shader-framing-data/'+stem+'.'+suffix for stem in cfg['shader'] for suffix in ('o','metallib')]:keep(aid,n)
# Actual five Linux wrapper objects and strict Apple-local fact receipts only.
aid=cfg['linux_translation_artifact'][0]
for n in list(cfg['linux_translation_objects'])+['wrapper-object-facts.json']:keep(aid,n)
aid=cfg['translation_mac_provider_artifact'][0]
for n in ('result.txt','negative-link.txt','input-verification.txt','linked-digest.txt','linked-undefined.txt'):keep(aid,n)
keep(cfg['translation_mac_full_provider_artifact'][0],'provider-facts.json')
# Packaging provenance: historical final candidate/receipts exist publicly; never use finalized Mach-O as replay output.
aid=18452412813
for n in ('native-link-receipt.json','native-feature-proof/result.json','native-snapshot-call-proof.json','exact-cabi-replacements.json','native-actual-macho.json'):reuse(aid,n,F,'native-product-diagnostic-receipts.zip','link/'+n,'zip')
reuse(aid,'native-PRODUCT-pure-linux-diagnostic.dylib',F,'pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz','Flutter.framework/Flutter','tar');groups[str(aid)]['historical_reference_only_not_replay_input']=True
for n in ('THIRD-PARTY-NOTICES-prior-v3.zip','PRODUCT-source-notices.zip'):reuse(18449088193,n,F,n)
# Original Translation probe resource byte/mode equality, historical hybrid Engine runtime explicitly excluded.
aid=18444314766
for n in ('proof.json','README.md'):keep(aid,n)
reuse(aid,'compiler-manifest.json',T,'translation-specific-aot-receipts.zip','compiler-manifest.json','zip')
for n in ('main.dart','sign-device-app.sh'):reuse(aid,n,T,n)
n='HybridTranslationProbe-unsigned.ipa';b=arts[aid].read(n);o=zfile(b);new=zfile(pub[(T,'PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa')]);assert set(o.namelist())==set(new.namelist()) and len(o.namelist())==16
runtime='Payload/HybridFlutter.app/Frameworks/Flutter.framework/Flutter';rows={}
for name in o.namelist():
 safe(name);old=o.read(name);newb=new.read(name);mode=o.getinfo(name).external_attr>>16;assert mode==new.getinfo(name).external_attr>>16
 if name==runtime:assert old!=newb;continue
 assert old==newb;rows[name]={**desc(old),'mode':mode}
groups[str(aid)]['translation_template_projection']={'original_member':n,**desc(b),'stored_original_IPA':False,'excluded_old_runtime_member':runtime,'excluded_old_runtime':desc(o.read(runtime)),'exact_15_resources_and_modes':rows,'public_template':pub_loc(T,'PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa')}
# Companion published notice archive references even when not consumed in link.
notices=[pub_loc(F,n) for n in ('THIRD-PARTY-NOTICES-prior-v3.zip','PRODUCT-source-notices.zip','CABI-public-source-notices.zip','TRANSLATION-wrapper-source-notices.zip')]
assert sum(v['io_target_count'] for v in groups.values() if 'io_target_count' in v)==109
assert sum(len(v) for v in delta.values())<15_000_000
manifest={'schema':1,'source_strict_commit':'de6d84993e269b5079d1f3e46008ca6efc3d5081','source_packaging_commit':'14cc118949c1c3ecdf43e86e3c84c7d0892ab869','strict_action_outer_total_bytes':sum(x[1] for x in sources),'strict_artifact_count':len(sources),'packaging_action_outer_total_bytes':sum(x[1] for x in pack),'groups':groups,'delta_member_count':len(delta),'delta_member_uncompressed_bytes':sum(map(len,delta.values())),'notices_public_exact':notices,'scope':'Only original consumed exact bytes missing from published Releases. Historical original Mac Translation object, old/final Flutter binary, Apple SDK or proprietary implementation not in delta. Existing public stock-derived metadata is only observed interface facts. Historical originals not claimed container-byte-equivalent where projections are used.','public_source_pin_facts':'Source and LLVM toolchain pinned; backend lowering only, no source rebuild.'}
(out/'release-only-input-inventory.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
dst=out/'flutter3503-product-pure-linux-replay-delta-r1.tar.gz'
with dst.open('wb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0,compresslevel=9) as gz,tarfile.open(fileobj=gz,mode='w') as t:
 for n,b in sorted(delta.items()):
  ti=tarfile.TarInfo(n);ti.size=len(b);ti.mode=0o644;ti.mtime=0;t.addfile(ti,io.BytesIO(b))
t=tfile(dst.read_bytes());assert set(t.getnames())==set(delta)
for n,b in delta.items():assert t.extractfile(n).read()==b
for row in notices:
 name=row['asset'];(out/name).write_bytes(pub[(row['tag'],name)])
(out/'README-RELEASE.md').write_bytes((P(__file__).parent/'README-RELEASE.md').read_bytes())
asset={p.name:desc(p.read_bytes()) for p in sorted(out.iterdir()) if p.is_file() and p.name!='asset-sha256.json'};(out/'asset-sha256.json').write_text(json.dumps(asset,indent=2,sort_keys=True)+'\n')
print(json.dumps({'strict_outer_action_bytes':manifest['strict_action_outer_total_bytes'],'delta_members':len(delta),'delta_uncompressed':manifest['delta_member_uncompressed_bytes'],'delta_asset':asset[dst.name],'projection_exact_public':len(used_public)},indent=2))
