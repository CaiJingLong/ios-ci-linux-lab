"""Prepare four scoped verified release asset sets; deliberately no publication."""
import pathlib,hashlib,io,json,subprocess,sys,tarfile,zipfile,struct,uuid,re,plistlib
P=pathlib.Path;W,O=map(P,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True)
repo='CaiJingLong/ios-ci-linux-lab';sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(v):return (json.dumps(v,indent=2,sort_keys=True)+'\n').encode()
def check(b,h,n=None):assert sha(b)==h and (n is None or len(b)==n),(h,sha(b),n,len(b));return b
def art(aid,n,h,run,head):
 m=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/artifacts/{aid}']))
 assert m['id']==aid and m['size_in_bytes']==n and m['digest']=='sha256:'+h and m['workflow_run']['id']==run and m['workflow_run']['head_sha']==head and not m['expired']
 p=W/(str(aid)+'.zip')
 with p.open('wb') as f:subprocess.run(['gh','api',f'repos/{repo}/actions/artifacts/{aid}/zip'],stdout=f,check=True)
 z=zipfile.ZipFile(io.BytesIO(check(p.read_bytes(),h,n)));assert z.testzip() is None
 return z,{'artifact_id':aid,'run':run,'head':head,'zip_sha256':h,'zip_bytes':n,'crc_verified':True}
specs={
'link':(18449730809,14575970,'53a8f55bdfd01eace62fc76954a4db4a1db44480a93635cf3be14b5aa0a39d8c',53257517592,'1ab99cb9b3e2e995a479a40908e9402c268aa722'),
'normal':(18449088193,13179523,'6fb0ee10ea1a156b04ab54e55d65d9a8ce093df694c5ff700cbc8b03b072d29a',53258566855,'87c11536d2aea2c2fa019781c5f6c45418f04498'),
'translation':(18448914674,7294002,'3a5ea8a0dad3059dc5528ab10c28ff8cd2e97990882e6bd8daa74a0210b7cffb',53259175399,'faf0012662ebe9574e41af032e3ffa03259baae6'),
'sdk':(18448559419,29989,'4006ccb9821f7c6926483b56552bba242249d6be1040015661c0838fe6150555',53258566855,'87c11536d2aea2c2fa019781c5f6c45418f04498'),
'cgfloat':(18449821470,11615,'8ff27b4d47c9876bbcb0205cfb8275388cb7166891db11e76cef8a389cb82cc0',53258996171,'3cfc6dfb9c70c5fba29f07aa5fd385d5865e0792'),
'driver':(18450560352,6503,'3ad58842d03a035b57c1f4f576e8021883609c1c87d5dfc02ea4eaf12bf0b764',53259389758,'75214eb1adb3aeb44ebc919a72a892cdb375fc17'),
'cabi_live':(18449241637,2064791,'8149d0aeb053b79e798f48ae7989392ef1edfb33b50852f1ce79d88f2f93676f',53256088437,'3489f4e135be8a81d245c608a9d8f30aef2f98f1'),
'cabi_dormant':(18448932100,1082929,'1cf063ac6aac77415d7c5eadbdef662e91ebf98478da805b256fd231c88a1f59',53257015455,'61dcda9b11704f2163a1d87bd3edd207e10ecf81')}
Z={};provenance={}
for k,s in specs.items():Z[k],provenance[k]=art(*s)
def read(k,n):return Z[k].read(n)
def J(k,n):return json.loads(read(k,n))
N='8ecca2ce00c7da4734078ae9dc56964042fcaf273402983a1d80c7687aff9025';APP='f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2';TRANSLATION='d76be34a2eef5a70590f29be72184b5d574766550f686b1c77ffc62f092a7b22';RUNNER='25c11f00ef93ad964e3d9a74cf514649fa4e1fa727e22ccc931559cba0f3998d'
native=J('link','native-link-receipt.json');feature=J('link','native-feature-proof/result.json');call=J('link','native-snapshot-call-proof.json');cabi=J('link','exact-cabi-replacements.json')
assert native['sha256']==feature['candidate_sha256']==call['candidate_sha256']==N and native['exit']==0 and native['static_product_gate'] and not native['undefined'] and not native['duplicates'] and feature['exact_bytes_equal'] and feature['actual_JIT_different_negative_control'] and feature['original_app_sha256']==APP and feature['actual_AOT_instruction_count']==102 and cabi['all_604_final_raw_bad_symbol_scan_empty']
sdk=J('sdk','current-product-native-official-sdk-summary.json');cg=J('cgfloat','CGFloat-provider-diagnostic-summary.json');driver=J('driver','actual-CGFloat-driver-summary.json')
assert sdk['framework_sha256']==N and sdk['actual_import_count']==967 and sdk['actual_import_provider_matches']==sdk['actual_import_strength_matches']==966 and sdk['actual_30_all_verified'] and sdk['public_consumer_strict_link_exit']==0
assert len(sdk['actual_unmatched_imports'])==1 and sdk['actual_unmatched_imports'][0]['symbol']=='_$s12CoreGraphics7CGFloatVMn'
assert cg['actual_public_source_result']['link_exit']==0 and cg['actual_public_source_result']['exact_VM_descriptor_provider']['weak_reference']
assert [(r['target'],r['actual_symbol_import']['provider'],r['actual_symbol_import']['weak_reference']) for r in driver['driver_rows'] if not r['explicit_no_weak_imports']]==[('arm64-apple-ios15.0','/usr/lib/swift/libswiftCoreGraphics.dylib',True),('arm64-apple-ios27.0','/usr/lib/swift/libswiftCoreFoundation.dylib',False)]
normal=J('normal','candidate-provenance.json');trans=J('translation','translation-candidate-provenance.json');tf=J('translation','translation-aot-proof/result.json')
assert normal['framework_sha256']==N and normal['actual_AOT_sha256']==APP and normal['actual_runner_sha256']==RUNNER and normal['15_other_ipa_files_byte_and_mode_identical']
assert tf['candidate_sha256']==N and tf['original_app_sha256']==TRANSLATION and tf['exact_bytes_equal'] and tf['actual_JIT_different_negative_control'] and trans['all_15_other_members_identical_bytes_and_modes']
FWT='hybrid-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz';IP='HybridFlutter-PRODUCT-native-hybrid-unsigned.ipa';TP='HybridTranslationProbe-PRODUCT-native-hybrid-unsigned.ipa'
fw=check(read('normal',FWT),'868b147f81d67181339b761476291cb04a3a9f3c2ed15fb1337d69c7ba13a75b',5996084)
ipa=check(read('normal',IP),'7dbdfc58177b7d2ed3935cb3e137e4e34e33703c42167c3c7c30e79aae49e0fb',7001258)
tipa=check(read('translation',TP),'99757ce6b0e31f684cf4b4e1807b776cc99792463fa84975cc180a1e5ef5bb5f',7098301)
with tarfile.open(fileobj=io.BytesIO(fw)) as t:
 m=json.load(t.extractfile('diagnostic-package-manifest.json'));assert len(m['files'])==28
 for n,r in m['files'].items():check(t.extractfile(n).read(),r['sha256'],r['bytes']);assert oct(t.getmember(n).mode)==r['mode']
 assert sha(t.extractfile('Flutter.framework/Flutter').read())==N
def uid(b):
 h=struct.unpack_from('<8I',b);off=32;ids=[]
 for _ in range(h[4]):
  c,s=struct.unpack_from('<II',b,off)
  if c==0x1b:ids.append(str(uuid.UUID(bytes=b[off+8:off+24])).upper())
  off+=s
 assert len(ids)==1 and off==32+h[5];return ids[0]
def appfacts(b,files,aot,bundle):
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None and len(z.infolist())==16
  r={};pre='Payload/HybridFlutter.app/'
  for f in z.infolist():
   n=f.filename.removeprefix(pre);x=z.read(f);j=files[n]
   check(x,j['sha256'],j['bytes']);assert oct((f.external_attr>>16)&0o777)==j['mode']
   if n in ('Runner','Frameworks/App.framework/App','Frameworks/Flutter.framework/Flutter'):r[n]={'uuid':uid(x),'sha256':sha(x),'bytes':len(x)}
  assert r['Runner']['sha256']==RUNNER and r['Frameworks/App.framework/App']['sha256']==aot and r['Frameworks/Flutter.framework/Flutter']['sha256']==N
  assert plistlib.loads(z.read(pre+'Info.plist'))['CFBundleIdentifier']==bundle
  return r
uuids=appfacts(ipa,normal['ipa_files'],APP,'com.example.ioscilinuxlab')
tu=appfacts(tipa,trans['new_ipa_members'],TRANSLATION,'com.example.ioscilinuxlab.translationprobe')
assert uuids['Frameworks/Flutter.framework/Flutter']==tu['Frameworks/Flutter.framework/Flutter'] and uuids['Runner']==tu['Runner']
sign=check(read('normal','sign-device-app.sh'),'dff3bfa584c843bf108b51b705770a705961aa4118e684a04fe3a00d1dd3d71f',2317)
tsign=check(read('translation','sign-device-app.sh'),'33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb',2250)
oldnot=check(read('normal','THIRD-PARTY-NOTICES-prior-v3.zip'),'06369d9d224571ec2509010bce99a0e4010679428677590332455de0843684b6',149531)
prodnot=check(read('normal','PRODUCT-source-notices.zip'),'d92497f8dc9a521704236d5f920e1cd1718880cfe1c297cc8283f429524decb0',88822)
def zipbytes(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n,v in sorted(files.items()):
   assert '..' not in P(n).parts and not P(n).is_absolute()
   q=zipfile.ZipInfo(n);q.create_system=3;q.external_attr=0o100644<<16;q.compress_type=zipfile.ZIP_DEFLATED;z.writestr(q,v)
 b=b.getvalue()
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None and set(z.namelist())==set(files)
  for n,v in files.items():assert z.read(n)==v
 return b
# Only diagnostic JSON/text: no official binary, SDK/tbd, or mixed dylib.
diag={}
for k in ('link','sdk','cgfloat','driver'):
 for n in Z[k].namelist():
  if n.endswith(('.json','.rsp','.log')) and not n.endswith('.macho'):diag[k+'/'+n]=read(k,n)
diag['SOURCE-RECEIPTS.json']=dump({k:provenance[k] for k in ('link','sdk','cgfloat','driver')})
evidence=zipbytes(diag)
translate_evidence=zipbytes({n:read('translation',n) for n in Z['translation'].namelist() if n.startswith('translation-aot-proof/') or n in ('translation-candidate-provenance.json','compiler-manifest.json')})
# Merge exact six replacement raw/native object pairs. No object recompile.
objects={};cr={}
for k,inner in (('cabi_live','6cd67588c9c6f3486eb4dc3bff14791de7332531e90ca6a29ed0429a01c2e428'),('cabi_dormant','d34be1f7c201545d9b52e1d6e79e44350475615ffafbe1fe20faea229bf1b5c5')):
 rec=J(k,'cabi-receipt.json');assert rec['verified']==(4 if k=='cabi_live' else 2) and rec['all_other_external_symbols_same']
 with tarfile.open(fileobj=io.BytesIO(check(read(k,'cabi-objects.tar.gz'),inner))) as t:
  assert json.load(t.extractfile('cabi-receipt.json'))==rec
  for r in rec['objects']:
   n=r['target'];assert n not in cr and r['raw_delta']['all_other_external_symbols_same'] and r['native_delta']['all_other_external_symbols_same'];cr[n]=r
   objects[n]=check(t.extractfile(n).read(),r['new_raw_sha256'],r['new_raw_bytes']);objects[r['native_member']]=check(t.extractfile(r['native_member']).read(),r['new_native_sha256'])
assert len(cr)==6 and len(objects)==12 and {r['target'] for q in ('live','dormant') for r in cabi[q]['objects']}==set(cr)
cabi_manifest={'scope':'EXACT six native/raw source-derived Linux PRODUCT graph C ABI overlay; not Engine or pure-current Translation','engine_revision':'95122026668d749d712dbdb069255e7385e5029f','original_stage':'lab-engine-v3.50.3-pure-linux-product-dart-aot-r1','old_raw_match_required':True,'all_604_final_raw_wrong_symbols_removed':True,'targets':cr,'producer':{k:provenance[k] for k in ('cabi_live','cabi_dormant','link')},'public_declaration_only_profile_source':{'live_commit':'3489f4e135be8a81d245c608a9d8f30aef2f98f1','dormant_commit':'61dcda9b11704f2163a1d87bd3edd207e10ecf81'},'no_apple_sdk_or_system_implementation_included':True}
objects['cabi-overlay-manifest.json']=dump(cabi_manifest)
tbuf=io.BytesIO()
with tarfile.open(fileobj=tbuf,mode='w:gz') as t:
 for n,v in sorted(objects.items()):
  f=tarfile.TarInfo(n);f.size=len(v);f.mode=0o644;f.mtime=0;t.addfile(f,io.BytesIO(v))
overlay=tbuf.getvalue()
with tarfile.open(fileobj=io.BytesIO(overlay)) as t:
 assert set(t.getnames())==set(objects)
 for n,b in objects.items():assert t.extractfile(n).read()==b
# Public Apple declaration source notices only, never full header bodies.
# Verify exact git blob ID and explicit pinned source provenance in next table.

X='apple-oss-distributions/xnu';L='apple-oss-distributions/Libc';C='apple-oss-distributions/copyfile';CURRENT='f6217f891ac0bb64f3d375211650a4c1ff8ca1ea';OLD='e7776783b89a353188416a9a346c6cdb4928faad'
table={}
def add(n,repo,pin,path,blob):table[n]=(repo,pin,path,blob)
for path,blob in [
 ('bsd/sys/syslimits.h','2953c2f5c60748e8eacb7b70fd03c658902121f1'),('bsd/sys/stat.h','23b01a1fe3f447d30b3ff023f3d623e97e665a8d'),('bsd/sys/_types/_u_int.h','161b3baf14192e3b90c355409581d89dd83f1457'),('bsd/sys/_types/_s_ifmt.h','1139cb25b76e22215df0f6b98905a85f2f76015f'),('bsd/netinet6/in6.h','b9f255f5e925d517a9228769058a8e16d2e021d5'),('bsd/sys/socket.h','2dcc0c0bde60a4776c310dd406affdeca2d3b23b'),('bsd/sys/ttycom.h','da2afe5069eae9f85416887b59ffb97bca8f3659'),('bsd/sys/ioccom.h','f9d23260e300cdf39ea874db89969877068483dc'),('bsd/sys/_types.h','5aa02f270135bca45af4d073df9ca7279091ef6e'),('bsd/arm/_types.h','51cc23c7cf756e56652cdcf3c0149e22329f10dd')]:
 add('public-xnu-source-evidence/'+path,X,CURRENT,path,blob)
add('public-file-socket-evidence/copyfile-166.h',C,'f4dd71b87416a556494aaefec8df22e8780d6f88','copyfile.h','1e98a995190e2b207dc64f04fb50c4e3f084bf79')
add('public-file-socket-evidence/utime-1507.h',L,'dbde50970329ace8793fca2b63d708d280c33d88','include/utime.h','106e494940b9ad03d9749cfab0fa09d6d2f9e322')
for dest,path,blob in [('ioctl.h','bsd/sys/ioctl.h','b5482799a6c13be3d1b7b025a6efb8806cb61807'),('filio.h','bsd/sys/filio.h','27257d82cc4656f0aa88dc4a41258110aac44b00'),('fcntl.h','bsd/sys/fcntl.h','0fceed9045da36a4295fd318715b8bd06212164a'),('mman.h','bsd/sys/mman.h','c40ffd34a63b1c690afd386c8cd30a7c06bda9f9')]:add('public-file-socket-evidence/new/'+dest,X,CURRENT,path,blob)
for dest,path,blob in [('socket.h','bsd/sys/socket.h','39fb2f9916d6a01f1c6df63e70a7fe1b7578d7f3'),('iovec.h','bsd/sys/_types/_iovec_t.h','f89c7306f2000b99c9ba7427003cae75b71ea87f'),('fcntl.h','bsd/sys/fcntl.h','67c657679f328103751e19e95932f3d5b6b26db2'),('cdefs.h','bsd/sys/cdefs.h','84d5aecf9a5e7651c52c44928df1f9c145776bc7'),('arm-param.h','bsd/arm/_param.h','a11527191954f37c7721ed75e05eae1bfd74ec27'),('arm-types.h','bsd/arm/_types.h','44575038a90992ab4960f58baf8d497dd3ae3263'),('mman.h','bsd/sys/mman.h','4ec0f06f3c14f66aa59ffd1ca085b1d39712ce70')]:add('public-file-socket-evidence/old/'+dest,X,OLD,path,blob)
add('base-cabi/cabi-public-evidence/xnu-fcntl.h',X,CURRENT,'bsd/sys/fcntl.h','0fceed9045da36a4295fd318715b8bd06212164a')
add('public-signal-evidence/current-signal.h',X,CURRENT,'bsd/sys/signal.h','9ecad9af653c7167650ce23a5066f2041d41e69c')
add('public-signal-evidence/old-signal.h',X,OLD,'bsd/sys/signal.h','594d6a67049bf9df024fc002d9cf1ab57b096dd2')
add('time-realpath-evidence/bsd/sys/time.h',X,CURRENT,'bsd/sys/time.h','cf5e3d39a20fe64623ae71fff6871e6d64709156')
add('time-realpath-evidence/bsd/sys/cdefs.h',X,CURRENT,'bsd/sys/cdefs.h','8b810050fab1aaf227de97edcfd0e55f6ae3fc2b')
add('time-realpath-evidence/include/_stdlib.h',L,'71bbe350ab79eef58113991d817ccc6165061a64','include/_stdlib.h','4745c3154f9d7241101fb7b21631b1c05c7377bf')
prefixes=('public-xnu-source-evidence/','public-file-socket-evidence/','public-signal-evidence/','time-realpath-evidence/','base-cabi/cabi-public-evidence/')
notices={};ns={}
for k in ('cabi_live','cabi_dormant'):
 names={n for n in Z[k].namelist() if n.startswith(prefixes) and n.endswith('.h')}
 assert names<=set(table),(k,names-set(table))
 for n in sorted(names):
  repo_,pin,path,blob=table[n];b=read(k,n);actual=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();assert actual==blob,(n,actual,blob)
  # Preserve complete contiguous leading copyright/license blocks including
  # subsequent BSD/USL notices, not a header declaration or implementation.
  end=0
  while m:=re.match(rb'\s*/\*[\s\S]*?\*/',b[end:]):end+=m.end()
  notice=b[:end].strip()+b'\n';assert end and b'Copyright' in notice and len(notice)<len(b)
  key=repo_.split('/')[-1]+'-'+pin[:12]+'-'+path.replace('/','_')+'.notice.txt'
  if key in notices:assert notices[key]==notice
  notices[key]=notice;ns.setdefault(key,{'source_url':'https://raw.githubusercontent.com/'+repo_+'/'+pin+'/'+path,'repo':repo_,'pin':pin,'source_path':path,'verified_git_blob':blob,'source_sha256':sha(b),'notice_sha256':sha(notice),'source_artifact_members':[]})['source_artifact_members'].append({'artifact':k,'member':n})
assert {n for n in table if n in Z['cabi_live'].namelist()}==set(table)
notices['SOURCE-NOTICE-INVENTORY.json']=dump({'scope':'Leading source copyright/license comments only; no public header body or proprietary SDK bundled. Apple APSL2 and compatibility/third-party full licenses in accompanying PRODUCT-source-notices.zip; source declaration adapters and exact source revision references publicly available in listed lab commits.','sources':ns})
cabinot=zipbytes(notices)
receipts={}
for k in ('cabi_live','cabi_dormant'):
 for n in ('cabi-receipt.json','cabi-preflight.json','product-cabi-inputs.json','product-cabi-raw-scan.json'):
  if n in Z[k].namelist():receipts[k+'/'+n]=read(k,n)
receipts['final-exact-cabi-replacements.json']=read('link','exact-cabi-replacements.json')
cabi_receipts=zipbytes(receipts)
sdk_limit="""Actual Xcode 27.1 public consumer compile and strict link verified all 30 expected imports / 57 public exports, and 966/967 exact strong system provider/strength references. The sole SDK fixture unresolved import is `_$s12CoreGraphics7CGFloatVMn` (libswiftCoreGraphics), a real strong import also present in both exact same-pin official framework variants. Actual public Swift source emitted the exact descriptor: minimum iOS15 links it WEAK to libswiftCoreGraphics, minimum iOS27 links it STRONG to libswiftCoreFoundation; the SDK libswiftCoreGraphics stub reexports CoreGraphics and neither tested stub directly lists the descriptor. This is a measured deployment-conditioned provider/strength difference, not proof of the actual iPhone dynamic linker/runtime. No alias, weakened candidate import, or SDK body was substituted. Do not claim complete SDK pass or production/App Store safety."""
common="""Experimental Flutter 3.50.3 iPhoneOS ARM64 PRODUCT hybrid native candidate; one genuine Mac-compiled SwiftUI Translation TU, remaining selected Engine inputs Linux. Actual native strict link: zero undefined/duplicates, 162 exports including all135 observed official exports, 967 system imports. All604 final PRODUCT graph raw slots checked for the five measured wrong C ABI names; six exact source targets corrected. Native actual original AOT version and full ten-token feature string match under bounded 102-instruction ARM64 default path diagnostic (real TextBuffer management boundaries intercepted, three original BSS flags00, JIT negative), not complete VM execution. Mixed strict candidate is not the distributed native binary. Physical device/Metal GPU/signing/iPad/Translation behavior not verified."""
tag_fw='lab-engine-v3.50.3-hybrid-product-framework-r2';tag_ip='lab-engine-v3.50.3-hybrid-product-device-app-r2';tag_tp='lab-engine-v3.50.3-hybrid-product-translation-probe-r2';tag_ca='lab-engine-v3.50.3-pure-linux-product-cabi-overlay-r1'
shared={'THIRD-PARTY-NOTICES-prior-v3.zip':oldnot,'PRODUCT-source-notices.zip':prodnot,'CABI-public-source-notices.zip':cabinot}
def text(s):return (s.strip()+'\n').encode()
def make(tag,assets,record):
 dest=O/tag;dest.mkdir()
 record.update({'tag':tag,'release_state':'prepared verified assets only; no public release or tag created by this workflow','experimental_prerelease_only':True,'asset_files':{n:{'sha256':sha(v),'bytes':len(v)} for n,v in assets.items()}})
 assets['release-manifest.json']=dump(record)
 assets['asset-sha256.json']=dump({n:{'sha256':sha(v),'bytes':len(v)} for n,v in assets.items()})
 for n,v in assets.items():
  assert '/' not in n;(dest/n).write_bytes(v);assert (dest/n).read_bytes()==v
 return {n:{'sha256':sha(v),'bytes':len(v)} for n,v in assets.items()}
def instruction(filename,bundle,helper):
 return f"""## Local signing (not performed here)
1. Verify SHA256SUMS / asset-sha256.json. Unzip `{filename}`.
2. Use your own registered development bundle ID, provisioning profile with the test iPhone, and local Apple Development signing identity. Default probe ID `{bundle}`; if using another registered ID, launch that identical ID. Never send signing secrets.
```bash
unzip {filename} -d probe
BUNDLE_ID={bundle}
bash sign-device-app.sh probe/Payload/HybridFlutter.app /path/dev.mobileprovision 'Apple Development: YOUR NAME (TEAM)' "$BUNDLE_ID"
xcrun devicectl device install app --device DEVICE_ID probe/Payload/HybridFlutter.app
xcrun devicectl device process launch --device DEVICE_ID --console "$BUNDLE_ID"
```
Exact supplied original signing helper SHA256: `{helper}`. The helper and app are not signed/tested on a device here.
"""
base_record={'engine_revision':'95122026668d749d712dbdb069255e7385e5029f','native_framework_sha256':N,'native_sdk_verification':{'sdk':'27.1','strong_exact':966,'imports':967,'unresolved_same_official_symbol':'_$s12CoreGraphics7CGFloatVMn','candidate_and_official_actual_strong_provider':'/usr/lib/swift/libswiftCoreGraphics.dylib','actual_public_sdk_minimum15_provider':'/usr/lib/swift/libswiftCoreGraphics.dylib','actual_public_sdk_minimum15_weak':True,'actual_public_sdk_minimum27_provider':'/usr/lib/swift/libswiftCoreFoundation.dylib','actual_public_sdk_minimum27_weak':False,'full_sdk_gate_passed':False},'physical_device_verified':False,'mac_only_translation':True,'producer_evidence':{k:provenance[k] for k in ('link','normal','sdk','cgfloat','driver')}}
index={}
index[tag_fw]=make(tag_fw,{FWT:fw,**shared,'native-product-diagnostic-receipts.zip':evidence,'README-RELEASE.md':text('# Native PRODUCT Hybrid Framework r2\n\n'+common+'\n\n'+sdk_limit+'\n\nContains exact previous 22 source resources plus generated Info.plist unchanged; only Framework runtime binary updated. Public interface headers for development, not app signing. Actual LC_UUID '+uuids['Frameworks/Flutter.framework/Flutter']['uuid']+'.')},{**base_record,'type':'native diagnostic Framework','actual_uuid':uuids['Frameworks/Flutter.framework/Flutter']})
index[tag_ip]=make(tag_ip,{IP:ipa,**shared,'native-product-diagnostic-receipts.zip':evidence,'sign-device-app.sh':sign,'SHA256SUMS':text(sha(ipa)+'  '+IP),'README-RELEASE.md':text('# Ordinary unsigned app diagnostic r2\n\n'+common+'\n\n'+sdk_limit+'\n\nOnly Flutter runtime file changed; prior actual Runner and original App AOT and other15 file bytes/modes identical. First-frame/asset/counter/Metal smoke test on iPhone; capture failure logs if any.\n\n'+instruction(IP,'com.example.ioscilinuxlab',sha(sign)))},{**base_record,'type':'ordinary unsigned IPA diagnostic','actual_binary_uuids':uuids,'exact_signing_helper_sha256':sha(sign),'ipa_members':normal['ipa_files'],'only_changed_runtime_file':'Frameworks/Flutter.framework/Flutter'})
index[tag_tp]=make(tag_tp,{TP:tipa,**shared,'native-product-diagnostic-receipts.zip':evidence,'translation-specific-aot-receipts.zip':translate_evidence,'sign-device-app.sh':tsign,'main.dart':read('translation','main.dart'),'SHA256SUMS':text(sha(tipa)+'  '+TP),'README-RELEASE.md':text('# Optional separate Translation unsigned probe r2\n\n'+common+'\n\n'+sdk_limit+'\n\nSeparate App AOT and independent 102-instruction default feature proof. Separate bundle ID. Physical: first frame and asset, empty-term no sheet, English opens sheet, dismiss, callback/counter still works, Spanish opens again, dismiss, background/foreground repeat. Callback returned is not visible sheet verification; visible sheet is not actual language conversion, installed language availability, offline support or iPad selected-range popover verification.\n\n'+instruction(TP,'com.example.ioscilinuxlab.translationprobe',sha(tsign)))},{**base_record,'producer_translation':provenance['translation'],'type':'separate Translation unsigned IPA diagnostic','actual_binary_uuids':tu,'exact_signing_helper_sha256':sha(tsign),'ipa_members':trans['new_ipa_members'],'separate_bundle_identifier':trans['bundle_identifier'],'only_changed_runtime_file':'Frameworks/Flutter.framework/Flutter'})
index[tag_ca]=make(tag_ca,{'product-six-target-cabi-overlay.tar.gz':overlay,'cabi-overlay-manifest.json':dump(cabi_manifest),'cabi-source-receipts.zip':cabi_receipts,'CABI-public-source-notices.zip':cabinot,'PRODUCT-source-notices.zip':prodnot,'README-RELEASE.md':text('# Exact six C ABI overlay (Linux-produced stage only)\n\nApply only to exact old raw hashes and target paths in manifest, replacing corresponding raw/native pair and rebuilding any original ordered archive with changed member. Three AOT closure rows and three IO rows; no old non-PRODUCT objects or changed graph mixing. Actual final all604 raw wrong-name scan empty. This is not Flutter.framework or pure Linux current Translation; no SDK or Apple provider implementation. Exact pin/header declaration adapters in producer branches, public source notice inventory and full license notices included.')},{'type':'six-target source-derived Linux C ABI overlay stage only','producer_evidence':{k:provenance[k] for k in ('cabi_live','cabi_dormant','link')},'no_sdk_or_system_provider_implementations':True,'actual_raw_native_pairs':6})
(O/'all-release-candidate-index.json').write_bytes(dump({'scope':'four verified scoped asset sets; not published','proposed_tags':index,'asset_producers':provenance,'sdk_strong_limitation':base_record['native_sdk_verification']}))
print('FOUR_VERIFIED_RELEASE_ASSET_SETS',json.dumps({k:{'assets':len(v),'bytes':sum(x['bytes'] for x in v.values())} for k,v in index.items()}),flush=True)
