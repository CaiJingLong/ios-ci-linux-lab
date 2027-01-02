"""Coherent 3.50.3 PRODUCT pure-Linux native strict diagnostic, source-derived Translation wrapper.
Only actual rehydrated prior unchanged native/IR objects and latest verified
source-port corrections; new PRODUCT604 replace all affected AOT/IO rows.
Provider projections are exact prior observed link-interface metadata, no SDK.
"""
import collections,concurrent.futures,hashlib,io,json,pathlib,posixpath,re,shutil,struct,subprocess,sys,tarfile,zipfile,os,base64
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'engine-3503-product-hybrid-strict-r1'))
from prior_assemble import macho
from mtlb_framing import parse as parse_mtlb
cfg=json.loads(pathlib.Path(sys.argv[1]).read_text());work,out,tools=map(pathlib.Path,sys.argv[2:]);work=work.resolve();out=out.resolve();tools=tools.resolve();work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(name,v):(out/name).write_text(json.dumps(v,indent=2)+'\n')
def check(b,digest,size=None):
 assert re.fullmatch(r'[0-9a-f]{64}',digest) and sha(b)==digest and (size is None or len(b)==size),(digest,sha(b),size,len(b))
 return b
base='https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/'
cache='lab-engine-v3.50.3-pure-linux-build-cache-r1';native='lab-engine-v3.50.3-pure-linux-native-objects-r1'
def get(tag,name,size,digest):
 p=work/name
 subprocess.run(['curl','-fLsS','--retry','2','--max-time','300',base+tag+'/'+name,'-o',str(p)],check=True)
 b=check(p.read_bytes(),digest,size)
 print('PUBLIC_EXACT_INPUT',name,len(b),flush=True)
 return b
def art(aid,size,digest):
 p=work/('artifact-'+str(aid)+'.zip')
 with p.open('wb') as f:subprocess.run(['gh','api',f'repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{aid}/zip'],stdout=f,check=True,timeout=300)
 b=check(p.read_bytes(),digest,size);z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None
 print('ACTION_EXACT_INPUT',aid,len(b),flush=True);return z
def safe(n):
 p=pathlib.PurePosixPath(n);assert not p.is_absolute() and '..' not in p.parts
 return n
def materialize(n,b,registry,origin):
 safe(n);assert n not in registry
 digest=sha(b);p=work/'input-objects'/(digest+'.o');p.parent.mkdir(exist_ok=True)
 if p.exists():assert sha(p.read_bytes())==digest
 else:p.write_bytes(b)
 if b[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b'):kind='ir'
 elif b[:8]==b'!<arch>\n':kind='archive'
 else:
  assert len(b)>=32 and struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1,(n,b[:8])
  kind='native'
 registry[n]={'path':p,'sha256':digest,'bytes':len(b),'kind':kind,'origin':origin}
 return registry[n]
# Verify published PRODUCT stage and all fresh RSP/member archives.
stage=get(*cfg['stage'])
with tarfile.open(fileobj=io.BytesIO(stage)) as t:
 assert len(t.getmembers())==50
 sm=json.load(t.extractfile('stage-manifest.json'));assert sm['objects']==495 and sm['payloads_changed']==157
 for n,v in sm['files'].items():check(t.extractfile(n).read(),v['sha256'],v['bytes'])
 aot=json.load(t.extractfile('stage/product-closure-receipt.json'));rsp=json.load(t.extractfile('stage/product-rsp-census.json'));archives=json.load(t.extractfile('stage/original-link-archives.json'))
 direct_raw=t.extractfile('stage/libFlutter.dylib.rsp.exact-in_newline').read();assert sha(direct_raw)==rsp['direct_ordered_filelist_sha256']=='1110718fc92542ab767e3270c63e6470f8834eaeeebd56af126bdb0fbad80c2a'
 aotraw=t.extractfile('stage/dart-aot-target-objects-and-archives.tar.gz').read();check(aotraw,aot['package_sha256'],aot['package_bytes'])
product={}
with tarfile.open(fileobj=io.BytesIO(aotraw)) as t:
 assert len(t.getmembers())==501
 for x in aot['all_object_receipts']:
  n=x['target'];b=check(t.extractfile(n).read(),x['product_raw_sha256'],x['bytes']);materialize(n,b,product,'verified PRODUCT Dart AOT published stage')
 aot_archive=aot['archives'][0];aot_archive_bytes=check(t.extractfile(aot_archive['path']).read(),aot_archive['sha256'])
assert len(product)==495
# Exact disjoint IO99+8+1+1. Do not import any old VM/IO object.
for aid,size,digest,inner_digest,count in cfg['io']:
 z=art(aid,size,digest);m=json.loads(z.read('product-io-receipt.json'));assert m['verified']==count and len(m['objects'])==count and not m['invalid']
 b=check(z.read('product-io-targets.tar.gz'),inner_digest)
 with tarfile.open(fileobj=io.BytesIO(b)) as t:
  for x in m['objects']:
   n=x['target'];materialize(n,check(t.extractfile(n).read(),x['sha256'],x['bytes']),product,'verified PRODUCT IO artifact '+str(aid))
assert len(product)==604 and set(product)-{x['target'] for x in aot['all_object_receipts']}==set(aot['remaining_changed_framework_targets'])
assert sum(v['kind']=='ir' for v in product.values())==603 and sum(v['kind']=='native' for v in product.values())==1
# Exact separate source-derived C ABI repair receipts; stage r1 historical remains immutable.
cabi=art(*cfg['cabi_artifact'][:3]);cabirec=json.loads(cabi.read('cabi-receipt.json'));assert cabirec['verified']==4 and cabirec['all_other_external_symbols_same']
cabi_tar=check(cabi.read('cabi-objects.tar.gz'),cfg['cabi_artifact'][3])
repair_targets=set();icu_rep={}
with tarfile.open(fileobj=io.BytesIO(cabi_tar)) as t:
 assert len(t.getmembers())==9
 for x in cabirec['objects']:
  n=x['target'];repair_targets.add(n);assert x['native_delta']['all_other_external_symbols_same']
  b=check(t.extractfile(n).read(),x['new_raw_sha256'],x['new_raw_bytes']);nb=check(t.extractfile(x['native_member']).read(),x['new_native_sha256'])
  assert n in product and product[n]['sha256']==x['old_raw_sha256'] and x['raw_delta']['all_other_external_symbols_same']
  del product[n];materialize(n,b,product,'exact PRODUCT graph public C ABI repair artifact')
assert len(repair_targets)==4 and len(product)==604
# Two additional actual dormant references found by independent all-604 raw scan.
dor=art(*cfg['cabi_dormant_artifact'][:3]);drec=json.loads(dor.read('cabi-receipt.json'));assert drec['verified']==2 and drec['all_other_external_symbols_same']
dtar=check(dor.read('cabi-objects.tar.gz'),cfg['cabi_dormant_artifact'][3])
with tarfile.open(fileobj=io.BytesIO(dtar)) as t:
 assert len(t.getmembers())==5
 for x in drec['objects']:
  n=x['target'];assert n in product and n not in repair_targets and x['raw_delta']['all_other_external_symbols_same'] and x['native_delta']['all_other_external_symbols_same']
  assert n in ('obj/flutter/third_party/icu/source/common/icuuc.putil.o','obj/flutter/third_party/dart/runtime/bin/common_embedder_dart_io.platform_macos.o') and product[n]['sha256']==x['old_raw_sha256']
  b=check(t.extractfile(n).read(),x['new_raw_sha256'],x['new_raw_bytes']);nb=check(t.extractfile(x['native_member']).read(),x['new_native_sha256'])
  repair_targets.add(n);del product[n];materialize(n,b,product,'exact PRODUCT graph dormant public C ABI repair artifact')
assert len(repair_targets)==6 and len(product)==604
# Recheck all 604 final raw/native slots; all measured erroneous names gone.
bad={'__Z12gettimeofdayP7timevalPv','__Z4openPKciz','__Z5fcntliiz','__Z6utimesPKcPK7timeval','_realpath'}
def badnames(v):
 return sorted(set(l.split()[0] for l in subprocess.check_output([str(tools/'llvm-nm'),'--format=posix','--extern-only','--undefined-only',str(v['path'])],text=True).splitlines() if l.strip()) & bad)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 results=dict(zip(product,ex.map(badnames,product.values())))
assert not any(results.values()),{n:v for n,v in results.items() if v}
write('exact-cabi-replacements.json',{'live':cabirec,'dormant':drec,'all_604_final_raw_bad_symbol_scan_empty':True,'measured_bad_symbols':sorted(bad)})
# Same actual 3038 expanded graph minus four measured test-only compute rows.
expanded=rsp['ordered_expanded'];test=set(cfg['test_only']);assert len(expanded)==3038 and len(test)==4 and test<=set(expanded)
production=[n for n in expanded if n not in test];assert len(production)==len(set(production))==3034 and set(product)<=set(production)
norm=posixpath.normpath
direct=[norm(n) for n in direct_raw.decode().splitlines() if norm(n) not in test]
assert len(direct)==2962 and len(set(direct))==2962
archive_keys={norm(a):a for a in archives};actual_expanded=[]
for n in direct:
 if n in archive_keys:actual_expanded+=list(map(norm,archives[archive_keys[n]]['ordered_members']))
 else:actual_expanded.append(n)
assert actual_expanded==production and len(archives)==6 and sum(len(x['ordered_members']) for x in archives.values())==78
relrsp='\n'.join(direct).encode();(out/'production-ordered-filelist.rsp').write_bytes(relrsp)
# Exact previous final Native selection receipt, verified artifact and gate.
prev=art(*cfg['previous_native_artifact'])
prevreceipt=json.loads(prev.read('native-selection-receipt.json'));prevlink=json.loads(prev.read('native-link-receipt.json'));prevproof=json.loads(prev.read('native-feature-proof/result.json'))
assert prevlink['sha256']==prevproof['candidate_sha256']=='8ecca2ce00c7da4734078ae9dc56964042fcaf273402983a1d80c7687aff9025' and prevlink['exit']==0 and prevlink['static_product_gate'] and prevproof['exact_bytes_equal']
assert prevreceipt['actual_slots']==3034 and prevreceipt['actual_product_slots']==604 and prevreceipt['actual_mac_translation_slots']==1 and prevreceipt['actual_relative_production_rsp_sha256']==sha(relrsp)
# Only remove the prior genuine Mac Translation target; no Mac object downloaded.
translation_target='obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/TranslateViewController.o'
assert translation_target in production and translation_target in direct and prevreceipt['selection'][translation_target]['sha256']=='99f3ecd5375de6f7b940f18592975793c56817e11f0838645fe55fa260c09229'
overlays={}
for n,(aid,size,digest,member,h) in cfg['overlay'].items():
 if n==translation_target:continue
 z=art(aid,size,digest);materialize(n,check(z.read(member),h),overlays,'verified latest source-profile artifact '+str(aid))
# Actual Linux-native 5-object producer, exact same objects separately strict
# linked against genuine Apple SDK on Mac (validation only; no Mac object reused).
wr=art(*cfg['linux_translation_artifact']);wrfacts=json.loads(wr.read('wrapper-object-facts.json'))
macref=art(*cfg['translation_mac_provider_artifact'])
assert macref.read('result.txt').decode().strip()=='ACTUAL_LINUX_OBJC_WRAPPER_AND_GENUINE_SWIFT_SOURCE_BRIDGE_STRICT_LINKED_NO_MAC_OBJECTS'
assert macref.read('negative-link.txt').decode().strip()=='MISSING_REAL_ADAPTER_LINK_REJECTED'
assert macref.read('input-verification.txt').decode().splitlines()==[n+': OK' for n in ('expression.o','allocator.o','bridge.o','adapter.o','controller.o')]
assert macref.read('linked-digest.txt').decode().strip()=='a7b6319ba3991ac8e9c1be3835121139b7303fdeabca5ea0883f4f0d4d0d4ab7'
wrapper_order=['expression.o','allocator.o','bridge.o','adapter.o','controller.o'];assert set(wrfacts['objects'])==set(wrapper_order)
wrmap={};extra={}
def native_exact_symbols(b):
 # Mach-O nlist names can contain spaces (Swift symbolic typeref); parse bytes
 # losslessly rather than splitting llvm-nm's human-readable representation.
 off=32;h=struct.unpack_from('<8I',b);sy=None
 for _ in range(h[4]):
  c,sz=struct.unpack_from('<II',b,off);assert sz>=8 and off+sz<=32+h[5]
  if c==2:assert sy is None;sy=struct.unpack_from('<4I',b,off+8)
  off+=sz
 assert off==32+h[5] and sy
 so,ns,st,ss=sy;assert so+ns*16<=len(b) and st+ss<=len(b);defined=set();undefined=set()
 for i in range(ns):
  ni,t,se,d,a=struct.unpack_from('<IBBHQ',b,so+i*16)
  if not ni or not (t&1) or t&0xe0:continue
  k=b[st+ni:b.index(b'\0',st+ni,st+ss)].decode()
  (undefined if t&0xe==0 and not a else defined).add(k)
 return sorted(defined),sorted(undefined)
def ext_symbols(p,flag):
 raw=subprocess.check_output([str(tools/'llvm-nm'),'--format=posix','--extern-only',flag,str(p)],text=True)
 return sorted(set(l.split()[0] for l in raw.splitlines() if l.strip()))
for stem in wrapper_order:
 v=wrfacts['objects'][stem];h,size=cfg['linux_translation_objects'][stem];assert v['sha256']==h and v['bytes']==size and v['platform']==[[2,983040,0]]
 n=translation_target if stem=='controller.o' else 'supplemental-pure-linux-translation/'+stem
 b=check(wr.read(stem),h,size);registry=overlays if stem=='controller.o' else extra
 o=materialize(n,b,registry,'actual Linux ARM64 iPhoneOS source-derived Translation wrapper artifact 18451814297:'+stem)
 assert o['kind']=='native'
 off=32;plat=[]
 for _ in range(struct.unpack_from('<I',b,16)[0]):
  cmd,sz=struct.unpack_from('<II',b,off);assert sz>=8
  if cmd==0x32:plat.append(list(struct.unpack_from('<III',b,off+8)))
  off+=sz
 assert plat==v['platform']
 d,u=native_exact_symbols(b);assert d==sorted(v['defined']) and u==sorted(v['undefined']),(stem,sorted(set(d)^set(v['defined'])),sorted(set(u)^set(v['undefined'])))
 wrmap[stem]=n
assert len(extra)==4 and len(overlays)==3
wrapper_external=set.union(*(set(v['undefined']) for v in wrfacts['objects'].values()))-set.union(*(set(v['defined']) for v in wrfacts['objects'].values()))
assert len(wrapper_external)==72 and '_OBJC_CLASS_$_FlutterTranslateViewController' in wrfacts['objects']['controller.o']['defined']
write('pure-linux-translation-objects.json',{'linux_producer_artifact':cfg['linux_translation_artifact'],'mac_reference_only_artifact':cfg['translation_mac_provider_artifact'],'actual_5_objects':wrfacts,'exact_replacement_order':wrmap,'original_mac_object_sha256':prevreceipt['selection'][translation_target]['sha256'],'actual_replacement_controller_sha256':overlays[translation_target]['sha256'],'no_mac_object_selected':True,'raw_external_references':sorted(wrapper_external)})
frame=art(*cfg['frame_artifact'])
for stem,(n,h,size,digest,count) in cfg['shader'].items():
 materialize(n,check(frame.read('generated-shader-framing-data/'+stem+'.o'),h),overlays,'verified prior current MTLB framing artifact')
 assert len(parse_mtlb(check(frame.read('generated-shader-framing-data/'+stem+'.metallib'),digest,size)))==count
ax=cfg['ax_public_companion'];axproof=json.loads(frame.read(ax['prior_exact_native_proof_member']));assert axproof['target']==ax['target'] and axproof['native']==ax['sha256'] and axproof['source_profile_selector_correction_only']
overlay_targets=set(overlays)|{ax['target']}
assert len(overlays)==6 and len(overlay_targets)==7 and not overlay_targets&set(product) and overlay_targets<=set(production)
# Reuse only unaffected historical selections; excluded old non-PRODUCT objects
# are never staged into any final profile or archive.
c=json.loads(get(cache,'current-cache-canonical-target-map.json',3579437,'effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d'))
n=json.loads(get(native,'pure-linux-native-replay-selection.json',910361,'29f04c80021f26c301ec28a3ed127951a1a726e039fb8ac803270b958c2e1da9'))
prior=n['all_selection'];assert len(prior)==3072 and set(prior)-set(production)==set(rsp['removed_expanded']) and len(rsp['removed_expanded'])==39
assert set(production)-set(prior)=={t for t in overlays if t.endswith('TranslateViewController.o')}
for a in archives:assert archives[a]['ordered_members']==c['original_archives'][a]['ordered_members']
unchanged={t:prior[t] for t in production if t not in product and t not in overlay_targets };assert len(unchanged)==2423
needed={v[k] for v in unchanged.values() for k in ('native','mixed')}|set(n['supplemental'].values())|{n['archive'],ax['sha256']}
stored={};pidx=c['payload_index'];fidx=c['fallback']['objects'];comp=n['selected']
assert needed<=set(pidx)|set(fidx)|set(comp)
def scan_tar(b,asset):
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
  for x in t:
   if not x.isfile():continue
   h=pathlib.PurePosixPath(x.name).name.split('.')[0]
   if h not in needed or h in stored:continue
   body=check(t.extractfile(x).read(),h)
   materialize(h,body,stored,asset+':'+x.name)
for item in c['original_shards']:
 if not item['essential']:continue
 b=get(cache,item['asset'],item['zip_bytes'],item['zip_sha256'])
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None
  scan_tar(check(z.read('verified-retained-link-inputs.tar.gz'),item['inner_sha256']),item['asset'])
scan_tar(get(cache,'current-cache-canonical-fallback-objects.tar.gz',37051872,'7886650af461c8ca26cad0ac32bdacb35972d2cfcb7e3280f3bb2756cd85ddf2'),'canonical fallback')
scan_tar(get(native,'pure-linux-selected-native-objects.tar.gz',22540616,'95fcec3d94cd95ce78f177b7394cb42e6e86629e1fee6d3bd6d05a5bcdd6831d'),'native companion')
assert set(stored)==needed,(len(stored),len(needed),sorted(needed-set(stored)))
assert stored[ax['sha256']]['origin'].startswith('native companion')
materialize(ax['target'],check(stored[ax['sha256']]['path'].read_bytes(),ax['sha256'],ax['bytes']),overlays,'public native companion exact AX selector correction, cross-verified previous framing receipt')
assert len(overlays)==7
print('PRODUCT_INPUT_UNION',len(production),len(product),len(overlays),len(unchanged),'extra_linux_wrapper_objects',len(extra),'distinct unaffected content',len(stored),flush=True)
# Prior provider projection retained byte exact first; add only actual new
# native wrapper external references observed in genuine isolated SDK link.
contract=json.loads(frame.read('independent-provider-link-interfaces.json'));oldsummary=json.loads(frame.read('strict-partial-summary.json'))
weak=set(oldsummary['observed_weak_library_loads']);providers=contract['providers'];assert len(providers)==39
interfaces=work/'observed-contracts';interfaces.mkdir();args=[];allowed={}
ver=lambda v:f"{v>>16}.{(v>>8)&255}.{v&255}"
def render(v,names):
 path=v['install_name']
 return '--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: '+json.dumps(path)+'\ncurrent-version: '+ver(v['current_version'])+'\ncompatibility-version: '+ver(v['compatibility_version'])+'\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ '+', '.join(json.dumps(x) for x in sorted(names))+' ]\n...\n'
for v in providers:
 path=v['install_name'];assert path.startswith(('/usr/lib/','/System/Library/Frameworks/'));check(render(v,v['symbols']).encode(),v['interface_sha256'])
 for sym in v['symbols']:allowed.setdefault(sym,set()).add(path)
# Unique basenames from existing observed full install names. Apple nm reports
# libSystem.B.dylib as libSystem, libobjc.A.dylib as libobjc. Prove those
# normalized names against already matched shared actual wrapper imports.
bybasename={}
for v in providers:
 path=v['install_name'];name=pathlib.PurePosixPath(path).name
 alias={'libSystem.B.dylib':'libSystem','libobjc.A.dylib':'libobjc'}.get(name,name.removesuffix('.dylib'))
 assert alias not in bybasename;bybasename[alias]=path
actual={}
for l in macref.read('linked-undefined.txt').decode().splitlines():
 m=re.fullmatch(r'\s*\(undefined\) (weak )?external (\S+) \(from ([^)]+)\)',l)
 if m:
  w,sym,name=m.groups();assert sym not in actual
  actual[sym]={'weak':bool(w),'observed_provider_basename':name,'mapped_existing_install_name':bybasename.get(name)}
assert len(actual)==116
fullref=art(*cfg['translation_mac_full_provider_artifact']);fullfacts=json.loads(fullref.read('provider-facts.json'))
assert fullfacts['input_artifact']==cfg['linux_translation_artifact'][0] and fullfacts['input_zip_sha256']==cfg['linux_translation_artifact'][2] and fullfacts['linked_sha256']==macref.read('linked-digest.txt').decode().strip()
numfacts={v['symbol']:v for v in fullfacts['symbols']};assert len(numfacts)==116 and set(numfacts)==set(actual) and sum(v['weak_reference'] for v in numfacts.values())==8
for sym,v in actual.items():
 q=numfacts[sym];assert q['weak_reference']==v['weak'] and q['provider_basename']==v['observed_provider_basename']
 if v['mapped_existing_install_name'] is not None:assert q['install_name']==v['mapped_existing_install_name']
write('actual-mac-wrapper-numeric-provider-facts.json',fullfacts)
local_expected={'___isPlatformVersionAtLeast','__swift_FORCE_LOAD_$_swiftCompatibility56'}
# Actual local supplemental definitions must come from retained Linux objects/
# source archive, not synthesized provider declarations.
crt=stored[n['supplemental']['compiler-rt']];compat=stored[n['archive']]
for sym,v in [('___isPlatformVersionAtLeast',crt),('__swift_FORCE_LOAD_$_swiftCompatibility56',compat)]:
 assert sym in ext_symbols(v['path'],'--defined-only'),sym
assert local_expected<=wrapper_external
# 22 newly required externs must each be actual observed genuine SDK reference.
fresh=wrapper_external-set(allowed)-local_expected;assert len(fresh)==22
new_by_provider={};newrows=[]
for sym in sorted(fresh):
 v=actual[sym];path=v['mapped_existing_install_name'];assert path is not None and not v['weak'],(sym,v)
 q=numfacts[sym];p=next(x for x in providers if x['install_name']==path);assert q['install_name']==path and not q['weak_reference'] and q['compatibility_version']==ver(p['compatibility_version'])
 new_by_provider.setdefault(path,set()).add(sym);newrows.append({'symbol':sym,**v,'actual_genuine_sdk_provider':q,'prior_preserved_provider_current_version':ver(p['current_version']),'prior_preserved_provider_compatibility_version':ver(p['compatibility_version']),'actual_sdk_current_version_differs':q['current_version']!=ver(p['current_version'])})
assert {k:len(v) for k,v in new_by_provider.items()}=={'/usr/lib/swift/libswiftCore.dylib':14,'/usr/lib/libSystem.B.dylib':1,'/System/Library/Frameworks/SwiftUI.framework/SwiftUI':7},new_by_provider
# Existing shared references must match genuine Mac provider when actually
# referenced; no changes to prior provider assignments or weakness.
for sym in sorted(wrapper_external-local_expected-fresh):
 if sym in actual and actual[sym]['mapped_existing_install_name'] not in allowed[sym]:
  raise AssertionError(('actual wrapper provider conflicts with prior exact contract',sym,actual[sym],sorted(allowed[sym])))
for i,v in enumerate(providers):
 path=v['install_name'];more=new_by_provider.get(path,set());p=interfaces/f'contract-{i}.tbd';s=render(v,set(v['symbols'])|more);p.write_text(s)
 for sym in more:allowed.setdefault(sym,set()).add(path)
 if path in weak:args.extend(['-weak_library',str(p)])
 else:args.append(str(p))
write('diagnostic-provider-contracts.json',{'provider_artifact':cfg['frame_artifact'][0],'actual_wrapper_Apple_SDK_reference_artifact':cfg['translation_mac_provider_artifact'][0],'actual_full_numeric_Apple_SDK_reference_artifact':cfg['translation_mac_full_provider_artifact'][0],'providers':[{k:v[k] for k in ('install_name','interface_sha256','current_version','compatibility_version')}|{'symbol_count_prior':len(v['symbols']),'symbol_count_new':len(set(v['symbols'])|new_by_provider.get(v['install_name'],set())),'actual_extended_interface_sha256':sha(render(v,set(v['symbols'])|new_by_provider.get(v['install_name'],set())).encode())} for v in providers],'actual_22_new_provider_references':newrows,'actual_two_existing_Linux_local_definitions':sorted(local_expected),'weak_libraries':sorted(weak),'exact_prior_interface_bytes_verified_before_extension':True,'scope':'actual observed genuine SDK wrapper references plus prior provider versions; diagnostic link only, no SDK files or provider implementation.'})
# Source-pinned original unexported list exact historical bytes.
url='https://llvm.googlesource.com/llvm-project/libcxxabi/+/a4dda1589d37a7e4b4f7a81ebad01b1083f2e726/lib/new-delete.exp?format=TEXT'
exp=work/'new-delete.exp';exp.write_bytes(check(base64.b64decode(subprocess.check_output(['curl','-fLsS','--retry','2','--max-time','60',url])),'c91e6574491b8b45f003e85a18f201b4ad3df976b4294fd609295a5df67b1a11'))
# Actual old framed export set minus measured official-comparison-only delta.
old_exports={l.split()[0] for l in frame.read('raw-ir-batched-source-profile.actual-exports.txt').decode().splitlines() if l.strip()}
delta=cfg['official_delta'];assert len(old_exports)==475 and len(delta['lab_only'])==340 and not delta['official_only'] and set(delta['lab_only'])<=old_exports
required=old_exports-set(delta['lab_only']);assert len(required)==135
# Actual unsigned App AOT sample snapshot header used only for comparison.
ipa=get(*cfg['app'][:4])
with zipfile.ZipFile(io.BytesIO(ipa)) as z:
 names=[n for n in z.namelist() if n.endswith('/App.framework/App')];assert len(names)==1
 app=check(z.read(names[0]),cfg['app'][4])
header=app[0x100014:app.find(b'\0',0x100014)].decode();assert header=='6b959e9909a17b8e29b0663a6d99e646product no-asan no-msan no-tsan no-shared_data no-code_comments no-dwarf_stack_traces arm64 ios no-compressed-pointers'
snapshot_hash=header[:32]
# Exact raw product FeaturesString proof before link, never substitute literal.
dart=product['obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.dart.o']
assert dart['sha256']=='e114e3d683279104de93a2262a3268ea0b55ec340cb3d70f89091b90315fc690'
ir=subprocess.check_output([str(tools/'clang'),'-target','arm64-apple-ios15.0','-Werror=override-module','-S','-emit-llvm','-x','ir',str(dart['path']),'-o','-'],text=True,timeout=90)
globals_product=re.findall(r'(?m)^(@[^ ]+) = .*c"product\\00"',ir)
funcs=re.findall(r'(?ms)^define [^\n]*@_ZN4dart4Dart14FeaturesString[^\n]*\{.*?^\}',ir)
assert globals_product and len(funcs)==1 and any(g in funcs[0] for g in globals_product) and 'BaseTextBuffer9AddString' in funcs[0]
write('raw-product-features-proof.json',{'actual_dart_object_sha256':dart['sha256'],'product_globals':globals_product,'actual_product_FeaturesString_AddString_lines':[l.strip() for l in funcs[0].splitlines() if 'BaseTextBuffer9AddString' in l and any(g in l for g in globals_product)],'actual_app_full_features_header':header,'app_sha256':cfg['app'][4]})
# Actual Mach-O sections/symbols for static feature mode and shader linkage.
def tables(b):
 h=struct.unpack_from('<8I',b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==6
 off=32;sections=[];sym=None
 for _ in range(h[4]):
  c,sz=struct.unpack_from('<II',b,off);assert sz>=8 and off+sz<=32+h[5]
  if c==0x19:
   for j in range(struct.unpack_from('<I',b,off+64)[0]):
    p=off+72+80*j;sn=b[p:p+16].rstrip(b'\0').decode();sg=b[p+16:p+32].rstrip(b'\0').decode()
    va,size,fo,align,reloff,nrel,flags,r1,r2,r3=struct.unpack_from('<QQIIIIIIII',b,p+32);sections.append({'name':sn,'segment':sg,'va':va,'size':size,'offset':fo})
  if c==2:sym=struct.unpack_from('<4I',b,off+8)
  off+=sz
 assert sym
 so,ns,st,ss=sym;names={}
 for i in range(ns):
  ix,t,sect,desc,val=struct.unpack_from('<IBBHQ',b,so+16*i)
  if not ix or t&0xe0 or t&0x0e!=0x0e or not 1<=sect<=len(sections):continue
  name=b[st+ix:b.index(b'\0',st+ix,st+ss)].decode(errors='replace')
  names[name]=(val,sections[sect-1])
 return sections,names
def address(b,sections,va,size):
 for s in sections:
  d=va-s['va']
  if s['offset'] and 0<=d and d+size<=s['size']:return b[s['offset']+d:s['offset']+d+size]
 return b''
def str_at(b,sections,va):
 for s in sections:
  d=va-s['va']
  if s['offset'] and 0<=d<s['size']:
   return b[s['offset']+d:s['offset']+min(s['size'],d+128)].split(b'\0',1)[0]
 return b''
def signed(x,n):return x-(1<<n) if x&(1<<(n-1)) else x
def feature_machine(b,sections,syms):
 funcs={n:v for n,v in syms.items() if v[1]['name']=='__text' and (n.startswith('__Z') or n.startswith('_Dart'))}
 wanted={k:[(n,v[0]) for n,v in funcs.items() if frag in n] for k,frag in [('features','Dart14FeaturesString'),('verify','SnapshotHeaderReader14VerifyFeatures'),('read','FullSnapshotReader19ReadProgramSnapshot'),('add','BaseTextBuffer9AddString'),('version','Version14SnapshotString')]}
 def inspect(pair):
  n,va=pair;nexts=[v[0] for v in funcs.values() if v[0]>va];end=min([va+16384]+nexts);raw=address(b,sections,va,end-va);words=[struct.unpack_from('<I',raw,i)[0] for i in range(0,len(raw)-3,4)];calls=[];lits=[]
  for i,w in enumerate(words):
   pc=va+4*i
   if w&0xfc000000==0x94000000:calls.append({'pc':hex(pc),'target':hex(pc+signed(w&0x3ffffff,26)*4),'word':f'{w:08x}'})
   if w&0x9f000000==0x90000000:
    reg=w&31;off=signed(((w>>29)&3)|(((w>>5)&0x7ffff)<<2),21)<<12;page=(pc&~0xfff)+off
    for j in range(i+1,min(i+8,len(words))):
     q=words[j]
     if q&0xffc00000==0x91000000 and ((q>>5)&31)==reg:
      literal_va=page+((q>>10)&0xfff)*(4096 if (q>>22)&1 else 1);literal=str_at(b,sections,literal_va)
      if literal in (b'product',b'release',snapshot_hash.encode()):lits.append({'pc':hex(pc),'add_pc':hex(va+4*j),'literal_va':hex(literal_va),'literal':literal.decode(),'instruction_words':[f'{w:08x}',f'{q:08x}']})
   if w&0x9f000000==0x10000000:
    off=signed(((w>>29)&3)|(((w>>5)&0x7ffff)<<2),21);literal_va=pc+off;literal=str_at(b,sections,literal_va)
    if literal in (b'product',b'release',snapshot_hash.encode()):lits.append({'pc':hex(pc),'literal_va':hex(literal_va),'literal':literal.decode(),'instruction_words':[f'{w:08x}']})
  return {'name':n,'start':hex(va),'calls':calls,'literals':lits}
 details={k:[inspect(p) for p in v] for k,v in wanted.items()}
 def call(a,b):return any(c['target']==hex(y[1]) for v in details[a] for c in v['calls'] for y in wanted[b])
 product_ref=any(x['literal']=='product' for v in details['features'] for x in v['literals'])
 release_ref=any(x['literal']=='release' for v in details['features'] for x in v['literals'])
 snapshot_offsets=[m.start() for m in re.finditer(re.escape(snapshot_hash.encode()+b'\0'),b)]
 returnable={'actual_features_product_reference':product_ref,'actual_features_release_reference':release_ref,'actual_verify_features_calls_features':call('verify','features'),'actual_read_program_calls_verify':call('read','verify'),'actual_features_calls_add_string':call('features','add'),'actual_snapshot_hash_offsets':snapshot_offsets,'actual_app_full_features_header':header,'details':details,'runtime_features_suffix_not_executed':True}
 return returnable
def verify_shaders(b,sections,syms):
 r={}
 for stem,(_n,_h,size,digest,count) in cfg['shader'].items():
  data='_impeller_'+stem+'_shaders_data';length='_impeller_'+stem+'_shaders_length'
  assert data in syms and length in syms
  payload=check(address(b,sections,syms[data][0],size),digest,size);assert struct.unpack('<Q',address(b,sections,syms[length][0],8))[0]==size
  assert len(parse_mtlb(payload))==count;r[stem]={'sha256':digest,'bytes':size,'entries':count,'data_symbol':hex(syms[data][0]),'length_symbol':hex(syms[length][0])}
 return r
# Native backend lowering of new raw inputs only; old unchanged objects not recompiled.
lowered={}
def lower(item):
 n,v=item
 if v['kind']=='native':return n,v
 p=work/'lowered'/safe(n);p.parent.mkdir(parents=True,exist_ok=True)
 command=[str(tools/'clang'),'-target','arm64-apple-ios15.0','-Werror=override-module','-c','-x','ir',str(v['path']),'-o',str(p)]
 q=subprocess.run(command,text=True,capture_output=True,timeout=120)
 if q.returncode:raise RuntimeError(n+': '+q.stderr[-5000:])
 b=p.read_bytes();assert struct.unpack_from('<II',b)==(0xfeedfacf,0x100000c) and struct.unpack_from('<I',b,12)[0]==1
 return n,{**v,'path':p,'sha256':sha(b),'bytes':len(b),'kind':'native','raw_source_sha256':v['sha256'],'origin':'actual pinned LLVM24 raw PRODUCT backend lowering'}
def layout(mode):
 root=work/mode;root.mkdir()
 chosen={}
 for t in production:
  if t in product:v=lowered[t]
  elif t in overlays:v=overlays[t]
  else:v=stored[unchanged[t][mode]]
  p=root/safe(t);p.parent.mkdir(parents=True,exist_ok=True);os.link(v['path'],p);check(p.read_bytes(),v['sha256'],v['bytes']);chosen[t]={k:v[k] for k in ('sha256','bytes','kind','origin')}
 assert len(chosen)==3034
 # All 3033 other original GN slots exactly match prior actual Native bytes.
 prior_selection=prevreceipt['selection']
 assert set(chosen)==set(prior_selection)
 diffs=[t for t in production if any(chosen[t][k]!=prior_selection[t][k] for k in ('sha256','bytes','kind'))]
 assert diffs==[translation_target],diffs
 # Four additional wrapper sub-objects only, in isolated validation order.
 for t,v in extra.items():
  p=root/safe(t);p.parent.mkdir(parents=True,exist_ok=True);os.link(v['path'],p);check(p.read_bytes(),v['sha256'],v['bytes']);chosen[t]={k:v[k] for k in ('sha256','bytes','kind','origin')}
 assert len(chosen)==3038
 receipt=[]
 ar=str(tools/'llvm-ar')
 for a,key in archive_keys.items():
  ms=list(map(norm,archives[key]['ordered_members']));p=root/safe(a);p.parent.mkdir(parents=True,exist_ok=True)
  subprocess.run([ar,'--format=darwin','rcsD',str(p),*[str(root/m) for m in ms]],check=True,timeout=120)
  listing=subprocess.check_output([ar,'t',str(p)],text=True).splitlines();assert listing==[pathlib.Path(m).name for m in ms]
  for m,name in zip(ms,listing):check(subprocess.check_output([ar,'p',str(p),name]),chosen[m]['sha256'],chosen[m]['bytes'])
  receipt.append({'archive':a,'sha256':sha(p.read_bytes()),'ordered_members':[{ 'target':m,'sha256':chosen[m]['sha256']} for m in ms]})
 # Exact same independent supplemental object/archive order, outside GN count.
 supplemental=[('supplemental-compiler-rt/os_version_check.ios-arm64.o',n['supplemental']['compiler-rt']),('supplemental-tracescope/TracePort.o',n['supplemental']['TracePort']),('supplemental-swiftCompatibility56/libswiftCompatibility56-candidate.a',n['archive'])]
 for path,h in supplemental:
  p=root/path;p.parent.mkdir(exist_ok=True);os.link(stored[h]['path'],p);check(p.read_bytes(),h)
 assert receipt==prevreceipt['archives'] and supplemental==[tuple(x) for x in prevreceipt['supplemental']]
 # Preserve every old direct entry in order, replace single old controller
 # with exact five-object isolated reference order; no other insertion.
 final_direct=[]
 for t in direct:final_direct.extend([wrmap[k] for k in wrapper_order] if t==translation_target else [t])
 assert len(final_direct)==2966 and [x for x in final_direct if x not in extra]==direct
 final_rel='\n'.join(final_direct).encode();(out/'pure-production-ordered-filelist.rsp').write_bytes(final_rel)
 filelist=root/'ordered-filelist.txt';filelist.write_text('\n'.join([str(root/x) for x in final_direct]+[str(root/x[0]) for x in supplemental])+'\n')
 write(mode+'-selection-receipt.json',{'actual_original_GN_slots':3034,'actual_ordered_selected_objects':3038,'actual_product_slots':604,'actual_linux_overlays':7+4,'exact_product_cabi_repairs':sorted(repair_targets),'actual_mac_translation_slots':0,'all_3033_other_original_slots_exact_prior_native_sha_bytes':True,'only_replaced_original_target':translation_target,'four_inserted_support_objects':[wrmap[k] for k in wrapper_order if k!='controller.o'],'actual_wrapper_group_order':[wrmap[k] for k in wrapper_order],'archived_members':78,'direct_ordered_entries':2966,'supplemental':supplemental,'archives':receipt,'selection':chosen,'prior_relative_production_rsp_sha256':sha(relrsp),'actual_relative_production_rsp_sha256':sha(final_rel),'prior_binaries_not_reused_as_output':True})
 return filelist
def link(mode):
 rf=layout(mode);dest=work/(mode+'.dylib');mapfile=out/(mode+'.map')
 cmd=[str(tools/'ld64.lld'),'-unexported_symbols_list',str(exp),'-arch','arm64','-platform_version','ios','15.0','15.0','-dylib','-application_extension','-install_name','@rpath/Flutter.framework/Flutter','-dead_strip','-undefined','error','--error-limit=0','-why_load','-filelist',str(rf),'-map',str(mapfile),*args,'-o',str(dest)]
 write(mode+'-command.json',cmd)
 try:
  p=subprocess.run(cmd,capture_output=True,text=True,timeout=420);log=p.stdout+p.stderr;rc=p.returncode
 except subprocess.TimeoutExpired as e:
  log=(e.stdout or b'').decode(errors='replace')+(e.stderr or b'').decode(errors='replace');rc=124
 (out/(mode+'.link.log')).write_text(log)
 undefined=sorted(set(re.findall(r'undefined symbol: (.+)',log)));dups=sorted(set(re.findall(r'duplicate symbol: (.+)',log)))
 rec={'mode':mode,'exit':rc,'undefined':undefined,'duplicates':dups,'other_errors':[l for l in log.splitlines() if 'error:' in l and 'undefined symbol:' not in l and 'duplicate symbol:' not in l][:40],'scope':'actual pure-Linux source-derived PRODUCT strict diagnostic; genuine Apple SDK validation of wrapper only; no device runtime'}
 if rc==0 and not undefined and not dups and dest.is_file():
  b=dest.read_bytes();shutil.copyfile(dest,out/(mode+'-PRODUCT-pure-linux-diagnostic.dylib'))
  rec.update({'bytes':len(b),'sha256':sha(b)})
  try:
   observed=macho(b);sections,syms=tables(b);features=feature_machine(b,sections,syms);shader=verify_shaders(b,sections,syms)
   missing=sorted(required-set(observed['exports']));unexpected_providers={s:p for s,p in observed['imports'].items() if p not in allowed.get(s,set())}
   rec.update({'required_official_exports_count':len(required),'missing_official_exports':missing,'actual_exports':len(observed['exports']),'actual_Dart_C_exports':[s for s in observed['exports'] if s.startswith('_Dart_')],'actual_system_imports':len(observed['imports']),'unexpected_observed_provider_imports':unexpected_providers,'shader':shader,'features':features,'class_table_six_columns_observed':any('CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEhPKc' in s for s in syms),'static_product_gate':features['actual_features_product_reference'] and not features['actual_features_release_reference'] and features['actual_verify_features_calls_features'] and features['actual_read_program_calls_verify'] and features['actual_features_calls_add_string'] and bool(features['actual_snapshot_hash_offsets']) and not missing and not unexpected_providers and not any('CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEhPKc' in s for s in syms)})
   write(mode+'-actual-macho.json',observed)
  except Exception as e:rec['static_gate_error']=str(e);rec['static_product_gate']=False
 write(mode+'-link-receipt.json',rec)
 print('COHERENT_PRODUCT_LINK',json.dumps({k:v for k,v in rec.items() if k not in ('features','shader','actual_Dart_C_exports')},sort_keys=True),flush=True)
 return rec
reports=[]
# Native backend lowering is a separate diagnostic, not source recompilation.
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for t,v in pool.map(lower,sorted(product.items())):
  lowered[t]=v
  if len(lowered)%100==0:print('PRODUCT_NATIVE_LOWERING',len(lowered),'/',len(product),flush=True)
assert len(lowered)==604
reports.append(link('native'))
write('coherent-product-summary.json',{'status':'pure-Linux native source-derived diagnostic; no full runtime acceptance','exact_product_objects':604,'fresh_graph_slots':3038,'production_slots':3034,'actual_selected_with_wrapper_support':3038,'actual_mac_object_slots':0,'excluded_compute_test_slots':sorted(test),'latest_port_overlays':list(overlays),'exact_cabi_replacements':sorted(repair_targets),'source_audit_caveat':cfg['source_audit'],'profile_reports':reports,'no_real_device_test':True})
assert any(x.get('exit')==0 and x.get('static_product_gate') for x in reports),'no complete static product guard: inspect retained diagnostics'
