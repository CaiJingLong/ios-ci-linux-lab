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
 'link':(18452412813,7569884,'30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350',53265928285,'de6d84993e269b5079d1f3e46008ca6efc3d5081'),
 'normal':(18451719468,13170048,'b2339f0af07329dc10019968fe4b5b816367b37c5e8cd088e67f2de2c40e4753',53266684230,'14cc118949c1c3ecdf43e86e3c84c7d0892ab869'),
 'translation':(18452737497,7288993,'d0ab25f6616f8f10a7b89daba1e9e8cde249b3d4c74c96c43ccbe8ccfe9df647',53266684230,'14cc118949c1c3ecdf43e86e3c84c7d0892ab869'),
 'sdk':(18452078728,27662,'9d44c6f3beedda375694ad504a0d48fa3710838298072b1fe4b617f0a543099a',53266684230,'14cc118949c1c3ecdf43e86e3c84c7d0892ab869'),
 'wrapper':(18451814297,18389,'ab9946e02d4d36dbe93ecd171e72ad9609cb56b9dc6850baa6f234030e11b511',53264792585,'9b0a728e9a28da4e95c0ae5436862911a6529ee7'),
 'wrapper_adapter':(18452066774,14464,'35e5b341fea89c8e9e940b6a8b07628672bf59907be895f8ddb5ce088e2fe3dd',53264326487,'8430247d486be2002f6fb2d000e44db7164d9174'),
 'wrapper_bridge':(18451743290,17671,'84a7571f4489ebd8f31bb07f1dc5dbd95f52cf34c746cb480e73df9ba170e389',53263843314,'68a133fdc20ebf0e7584020598cc81725cd117f9'),
 'wrapper_core':(18450319716,6074,'6d4db2dd82fd9b9d12ceddbc479fcabee9201b42f7673d13296877cc269d855e',53262589192,'56bc8d33bc2b777f82ac28708fa131b27e4c1a1a')}
Z={};provenance={}
for k,s in specs.items():Z[k],provenance[k]=art(*s)
def read(k,n):return Z[k].read(n)
def J(k,n):return json.loads(read(k,n))
def text(v):return (v.strip()+'\n').encode()
def zipbytes(files):
 o=io.BytesIO()
 with zipfile.ZipFile(o,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n,b in sorted(files.items()):
   i=zipfile.ZipInfo(n);i.compress_type=zipfile.ZIP_DEFLATED;i.create_system=3;i.external_attr=0o100644<<16;z.writestr(i,b)
 with zipfile.ZipFile(o) as z:
  assert z.testzip() is None and set(z.namelist())==set(files)
  for n,b in files.items():assert z.read(n)==b
 return o.getvalue()
N='ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9'
APP='f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2';TRANS='d76be34a2eef5a70590f29be72184b5d574766550f686b1c77ffc62f092a7b22';RUNNER='25c11f00ef93ad964e3d9a74cf514649fa4e1fa727e22ccc931559cba0f3998d'
n=J('link','native-link-receipt.json');f=J('link','native-feature-proof/result.json');call=J('link','native-snapshot-call-proof.json');s=J('link','native-selection-receipt.json')
assert n['exit']==0 and not n['undefined'] and not n['duplicates'] and n['static_product_gate'] and n['sha256']==N and n['actual_exports']==174 and n['actual_system_imports']==924 and not n['missing_official_exports'] and n['required_official_exports_count']==135
assert s['actual_mac_translation_slots']==0 and s['actual_original_GN_slots']==3034 and s['actual_ordered_selected_objects']==3038 and s['all_3033_other_original_slots_exact_prior_native_sha_bytes'] and s['actual_product_slots']==604 and len(s['archives'])==6
assert f['candidate_sha256']==call['candidate_sha256']==N and f['original_app_sha256']==APP and f['actual_AOT_instruction_count']==102 and f['exact_bytes_equal'] and f['actual_JIT_different_negative_control'] and call['actual_version_and_feature_compare_imports_verified']
sdk=J('sdk','current-product-native-official-sdk-summary.json');sp=J('sdk','actual-924-import-provider-facts.json')
assert sdk['framework_sha256']==N and sdk['actual_apple_sdk_version']=='27.1' and sdk['actual_import_provider_matches']==sdk['actual_import_strength_matches']==sdk['actual_import_count']==924 and sdk['actual_30_all_verified'] and sdk['public_consumer_compile_exit']==sdk['public_consumer_strict_link_exit']==0 and not sdk['actual_unmatched_imports']
assert len(sp)==924 and all(x['exact_provider'] and x.get('actual_reference_weak')==x['requested_weak'] for x in sp)
assert {x['symbol']:x['requested_provider'] for x in sp}==J('link','native-actual-macho.json')['imports']
assert not sdk['sdk_files_exported'] and not sdk['mac_engine_recompiled'] and not sdk['device_runtime_verified']
normal=J('normal','candidate-provenance.json');tr=J('translation','translation-candidate-provenance.json');tf=J('translation','translation-aot-proof/result.json')
assert normal['framework_sha256']==N and normal['actual_AOT_sha256']==APP and normal['15_other_ipa_files_byte_and_mode_identical']
assert tr['only_changed_runtime_file']==normal['only_changed_ipa_path']=='Frameworks/Flutter.framework/Flutter' and tr['all_15_other_members_identical_bytes_and_modes'] and tf['candidate_sha256']==N and tf['original_app_sha256']==TRANS and tf['exact_bytes_equal'] and tf['actual_JIT_different_negative_control'] and tf['actual_AOT_instruction_count']==102
FWT='pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz';IP='PureLinuxFlutter-PRODUCT-native-unsigned.ipa';TP='PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa'
fw=check(read('normal',FWT),'2c56eeebd29ccdd3afe105d7bb867af0c2354b43404181f093a1201e93844875',5991161)
ipa=check(read('normal',IP),'accc5d15eeee67b4d3293680905a44c7d1f52b48483d506877479d22d5a32ca6',6996803)
tipa=check(read('translation',TP),'be7f08566a3487eaf528c3b3f9c269a12f2db68d9581ad8eaf9e9cb9e748082c',7093846)
with tarfile.open(fileobj=io.BytesIO(fw)) as t:
 mm=json.load(t.extractfile('diagnostic-package-manifest.json'));assert len(mm['files'])==28
 for name,r in mm['files'].items():check(t.extractfile(name).read(),r['sha256'],r['bytes']);assert oct(t.getmember(name).mode)==r['mode']
 assert sha(t.extractfile('Flutter.framework/Flutter').read())==N
def appfacts(data,mem,bundle,aot):
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  assert z.testzip() is None and len(z.infolist())==16;prefix='Payload/HybridFlutter.app/'
  for x in z.infolist():
   assert x.filename.startswith(prefix);name=x.filename[len(prefix):];r=mem[name];check(z.read(x),r['sha256'],r['bytes']);assert oct((x.external_attr>>16)&0o777)==r['mode']
  assert plistlib.loads(z.read(prefix+'Info.plist'))['CFBundleIdentifier']==bundle
  result={}
  for name,h in [('Runner',RUNNER),('Frameworks/Flutter.framework/Flutter',N),('Frameworks/App.framework/App',aot)]:
   b=check(z.read(prefix+name),h);hd=struct.unpack_from('<8I',b);off=32;us=[]
   for _ in range(hd[4]):
    c,s=struct.unpack_from('<II',b,off)
    if c==0x1b:us.append(str(uuid.UUID(bytes=b[off+8:off+24])).upper())
    off+=s
   assert len(us)==1 and off==32+hd[5];result[name]={'sha256':h,'uuid':us[0]}
  return result
u=appfacts(ipa,normal['ipa_files'],'com.example.ioscilinuxlab',APP);tu=appfacts(tipa,tr['new_ipa_members'],'com.example.ioscilinuxlab.translationprobe',TRANS)
assert u==normal['actual_binary_uuids'] and tu==tr['actual_binary_uuids']
sign=check(read('normal','sign-device-app.sh'),'dff3bfa584c843bf108b51b705770a705961aa4118e684a04fe3a00d1dd3d71f',2317)
tsign=check(read('translation','sign-device-app.sh'),'33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb',2250)
oldnot=check(read('normal','THIRD-PARTY-NOTICES-prior-v3.zip'),'06369d9d224571ec2509010bce99a0e4010679428677590332455de0843684b6',149531)
generated_prodnot=check(read('normal','PRODUCT-source-notices.zip'),'ebe1fe7f4f6ce810e262c30297bc9c0f84c2d6829a4d50fb8ad2f1c37bf6e5b3',88822)
def get(url,h,size=None):
 return check(subprocess.check_output(['curl','-fLsS','--retry','2','--max-time','180',url]),h,size)
prodnot=get('https://github.com/'+repo+'/releases/download/lab-engine-v3.50.3-hybrid-product-framework-r2/PRODUCT-source-notices.zip','d92497f8dc9a521704236d5f920e1cd1718880cfe1c297cc8283f429524decb0',88822)
# Independently measured exact 38 nested member bytes equal; only regenerated ZIP timestamp headers differ.
with zipfile.ZipFile(io.BytesIO(prodnot)) as a,zipfile.ZipFile(io.BytesIO(generated_prodnot)) as b:
 assert a.testzip()==b.testzip()==None and len(a.namelist())==len(b.namelist())==38 and set(a.namelist())==set(b.namelist()) and all(a.read(n)==b.read(n) for n in a.namelist())
cabinot=get('https://github.com/'+repo+'/releases/download/lab-engine-v3.50.3-hybrid-product-framework-r2/CABI-public-source-notices.zip','a96cb087331df5ca166cac247b361bddd0b8d628be7fbb3d424e428992103d55',44746)
swiftlic=get('https://raw.githubusercontent.com/swiftlang/swift/51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2/LICENSE.txt','770af8291f708538d8ff885a0bbc4e045cd700531741c4f99528d435c14d7f55')
for b in (oldnot,prodnot,cabinot):assert zipfile.ZipFile(io.BytesIO(b)).testzip() is None
wsource=json.loads("[{\"pin\":\"56bc8d33bc2b777f82ac28708fa131b27e4c1a1a\",\"path\":\"engine-3503-translation-linux-public-abi-core/expression.ll\",\"git_blob_sha\":\"d88bd5e5d28f119b70121a2191e4b4653ceb4e60\",\"bytes\":11215},{\"pin\":\"56bc8d33bc2b777f82ac28708fa131b27e4c1a1a\",\"path\":\"engine-3503-translation-linux-public-abi-core/allocator.c\",\"git_blob_sha\":\"cd4209e7f347ec7361b92d5523208669b9ea04a7\",\"bytes\":1667},{\"pin\":\"68a133fdc20ebf0e7584020598cc81725cd117f9\",\"path\":\"engine-3503-translation-source-bridge/Bridge.swift\",\"git_blob_sha\":\"387d81d94bfb78728866b331c51bc746c979bcfc\",\"bytes\":2225},{\"pin\":\"8430247d486be2002f6fb2d000e44db7164d9174\",\"path\":\"engine-3503-translation-wrapper/adapter.ll\",\"git_blob_sha\":\"69a46b809079eb87811ec901b39c506553da9709\",\"bytes\":1461},{\"pin\":\"9b0a728e9a28da4e95c0ae5436862911a6529ee7\",\"path\":\"engine-3503-translation-wrapper/Controller.m\",\"git_blob_sha\":\"8097fa950c5589beafa6fe9a4569bb6fa2486df0\",\"bytes\":6907}]")
wrows=J('link','pure-linux-translation-objects.json')['actual_5_objects']['objects']
for i,name in enumerate(('expression.o','allocator.o','bridge.o','adapter.o','controller.o')):
 r=wrows[name];check(read('wrapper',name),r['sha256'],r['bytes']);wsource[i]['object']={'name':name,'sha256':r['sha256'],'bytes':r['bytes']}
 # Read exact public pinned OWN lab source only for provenance; do not package source or SDK declarations.
 a=wsource[i];raw=subprocess.check_output(['curl','-fLsS','--retry','2','--max-time','90','https://raw.githubusercontent.com/'+repo+'/'+a['pin']+'/'+a['path']]);assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()==a['git_blob_sha'];a['source_sha256']=sha(raw)
wrnotice=zipbytes({'SWIFT-LICENSE.txt':swiftlic,'TRANSLATION-WRAPPER-SOURCE-PROVENANCE.json':dump({'scope':'Own Linux source-derived five native objects, source paths only; no Apple SDK, headers, Swift interfaces, binaries or Apple system implementation distributed. Dynamically imported Apple public ABI. Original Flutter BSD and relevant dependency notices in companion ZIPs. Swift public source module used during compile at exact Swift 6.4.3 pin; Apache 2.0 with Runtime Library Exceptions, included. Own experimental lab source provenance does not assert a separate license grant.','swift_source_pin':'51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2','swift_toolchain_archive_sha256':'9456e95bcbf73849dde44c90e94c6e4f747f72b35f70891eb7ea8562a2aea202','swift_public_module_artifact':{'id':18332821458,'run':52970997053,'commit':'97ff28f5f1febd7f90103ac41b165db6c2152294','zip_sha256':'b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6'},'source_artifact_provenance':{k:provenance[k] for k in ('wrapper','wrapper_adapter','wrapper_bridge','wrapper_core')},'sources':wsource})})
ev=zipbytes({**{'link/'+n:read('link',n) for n in Z['link'].namelist() if n.endswith('.json')},**{'sdk/'+n:read('sdk',n) for n in ('current-product-native-official-sdk-summary.json','actual-924-import-provider-facts.json','actual-public-consumer-proof.json','actual-xcode-version.json')},'package/candidate-provenance.json':read('normal','candidate-provenance.json')})
tev=zipbytes({n:read('translation',n) for n in Z['translation'].namelist() if n.startswith('translation-aot-proof/') or n in ('translation-candidate-provenance.json','compiler-manifest.json')})
shared={'THIRD-PARTY-NOTICES-prior-v3.zip':oldnot,'PRODUCT-source-notices.zip':prodnot,'CABI-public-source-notices.zip':cabinot,'TRANSLATION-wrapper-source-notices.zip':wrnotice,'native-product-diagnostic-receipts.zip':ev}
common='Experimental Flutter 3.50.3 iPhoneOS ARM64 PRODUCT pure-Linux source-derived native candidate. All 3038 selected objects, including five Translation compatibility wrapper objects, produced on Linux; no Mac-produced Engine objects. Exact 3033 other native slots unchanged vs prior hybrid. Native strict link zero undefined/duplicates; 174 exports including all135 observed official exports; 924 system imports. Genuine Xcode27.1 static validation only: all924/924 exact provider and strength; public header consumer compile and strict link pass; all30 actual Flutter imports and 57 public exports. No SDK files exported. Actual original App AOT default-path feature diagnostic 102 ARM64 instructions, exact original snapshot version and all10 tokens, JIT negative; not full VM execution. Translation compatibility wrapper is not identical stock Swift source; native iPhone/iPad behavior, signing, Metal GPU, language conversion not physically verified. This is not a production/App Store validated binary.'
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

base_record={'engine_revision':'95122026668d749d712dbdb069255e7385e5029f','native_framework_sha256':N,'native_sdk_verification':{'sdk':'27.1','exact_provider_matches':924,'exact_import_strength_matches':924,'actual_imports':924,'full_static_sdk_gate_passed':True,'actual_consumer_imports':30},'physical_device_verified':False,'mac_engine_objects':0,'pure_linux_source_derived_translation_wrapper':True,'producer_evidence':provenance}
index={}
tag_fw='lab-engine-v3.50.3-pure-linux-product-framework-r2';tag_ip='lab-engine-v3.50.3-pure-linux-product-device-app-r2';tag_tp='lab-engine-v3.50.3-pure-linux-product-translation-probe-r2'
index[tag_fw]=make(tag_fw,{FWT:fw,**shared,'README-RELEASE.md':text('# Native PRODUCT pure-Linux Framework r2\n\n'+common+'\n\nContains exact 22 source resources plus generated Info.plist unchanged. Actual LC_UUID '+u['Frameworks/Flutter.framework/Flutter']['uuid']+'.')},{**base_record,'type':'native diagnostic Framework','actual_uuid':u['Frameworks/Flutter.framework/Flutter']})
index[tag_ip]=make(tag_ip,{IP:ipa,**shared,'sign-device-app.sh':sign,'SHA256SUMS':text(sha(ipa)+'  '+IP),'README-RELEASE.md':text('# Ordinary unsigned pure-Linux device app r2\n\n'+common+'\n\nOnly Flutter runtime file changed; original Runner, ordinary App AOT and all15 other files unchanged. First-frame/asset/counter/Metal smoke test on iPhone; capture failure logs.\n\n'+instruction(IP,'com.example.ioscilinuxlab',sha(sign)))},{**base_record,'type':'ordinary unsigned native device IPA','actual_binary_uuids':u,'exact_signing_helper_sha256':sha(sign),'ipa_members':normal['ipa_files'],'only_changed_runtime_file':'Frameworks/Flutter.framework/Flutter'})
index[tag_tp]=make(tag_tp,{TP:tipa,**shared,'translation-specific-aot-receipts.zip':tev,'sign-device-app.sh':tsign,'main.dart':read('translation','main.dart'),'SHA256SUMS':text(sha(tipa)+'  '+TP),'README-RELEASE.md':text('# Separate unsigned pure-Linux Translation probe r2\n\n'+common+'\n\nIndependent original Translation App AOT and separate bundle ID; exact own ten-token diagnostic. Device acceptance: first frame and asset, empty-term no sheet, English opens sheet, dismiss, callback/counter works, Spanish reopens then dismiss, background/foreground repeat. Callback returning is not visible sheet proof or actual language conversion/installed language/iPad popover behaviour.\n\n'+instruction(TP,'com.example.ioscilinuxlab.translationprobe',sha(tsign)))},{**base_record,'type':'separate Translation unsigned IPA','actual_binary_uuids':tu,'exact_signing_helper_sha256':sha(tsign),'ipa_members':tr['new_ipa_members'],'separate_bundle_identifier':tr['bundle_identifier'],'only_changed_runtime_file':'Frameworks/Flutter.framework/Flutter'})
(O/'release-asset-sets.json').write_bytes(dump({'scope':'three verified pure-Linux candidates ready for owner draft review, no publication','assets':index}))
print('PURE_LINUX_SCOPED_RELEASE_ASSETS_PREPARED',json.dumps({k:len(v) for k,v in index.items()}),flush=True)
