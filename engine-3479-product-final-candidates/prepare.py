import pathlib,sys,json,zipfile,tarfile,io,hashlib,struct,shutil,plistlib,subprocess,gzip
P=pathlib.Path;work,out,repo=map(P,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(x):return (json.dumps(x,indent=2,sort_keys=True)+'\n').encode()
def save(p,x):p.write_bytes(dump(x))
def check(b,n,h):assert len(b)==n and sha(b)==h;return b
def safe(n):assert n and not n.startswith('/') and '..' not in P(n).parts and '\\' not in n
fw=out/'framework-release';ipa=out/'ipa-release';overlay=out/'cabi-overlay-release'
for p in [fw,ipa,overlay]:p.mkdir()
with zipfile.ZipFile(work/'18447848141.zip') as z:
 assert z.testzip() is None
 result=json.loads(z.read('result.json'));assert result['actual_strict_link_exit']==0 and result['actual_required_public_exports_verified']==57 and result['actual_corrected_shader_data_verified'] and result['actual_first_Dart_feature']=='product' and result['actual_six_column_ClassTable_symbols']==0
 native=check(z.read('coherent-product-native.dylib'),16033016,'7a0ec59704ff455ed056fb935dc6ed07a24f14cd3ec19d9a506661de285dfad3')
 fwname='flutter-3.47.9-ios-arm64-coherent-product-framework-diagnostic.tar.gz'
 archive=check(z.read(fwname),5429678,'ee04da6d24fa3a244919d448a6eb4687e5daa50003063e974a7d8f7198256f63')
 receipts={n:z.read(n) for n in ['result.json','actual-linked-Dart-PRODUCT-features.json','coherent-product-native.candidate-macho.json','coherent-product-native.link-metrics.json','exact-three-cabi-replacements.json','physical-selected-product-receipts.json','corrected-archive-receipt.json','unchanged-five-archives.json','exact-link-response-receipt.json','product-production.rsp','provider-projection-receipt.json','coherent-product-section-facts.json']}
with zipfile.ZipFile(work/'18447878547.zip') as z:
 assert z.testzip() is None;f=json.loads(z.read('result.json'));assert f['exact_bytes_equal'] and f['candidate_sha256']==sha(native) and f['actual_AOT_token_count']==10 and f['actual_JIT_different_negative_control']
 for n in z.namelist():
  safe(n);receipts['feature-path/'+n]=z.read(n)
# Independently measured sibling same-pin official-vs-new candidate facts.
factbytes=(repo/'engine-3479-product-final-candidates/official-comparison-facts.json').read_bytes()
assert sha(factbytes)=='b5e1597642d75339c42d4167b783b950938529e167b473987359b581db7d6f4a'
facts=json.loads(factbytes)
assert facts['counts']['candidate']['exports']==254 and facts['counts']['candidate']['imports_nlist']==924 and facts['counts']['shared']['metal_metadata_sections']==6
assert facts['all_313_prior_extra_dart_exports_removed'] and facts['lab_four_column_ClassTable_present'] and not facts['lab_six_column_ClassTable_present']
receipts['independent-official-comparison-facts.json']=factbytes
receipts['independent-official-comparison-provenance.json']=dump({'candidate_sha256':sha(native),'actual_fact_git_blob':'fe4e9e5a03dbd92f6e488ba0c5f96d705fc388c9','fact_sha256':sha(factbytes),'independent_fact_archive_sha256':'288cede7eac8814ed5e0edfbfa2e454bef56bdd87b34e34c5cacc1569cc6063c','comparison_version':'3.47.9 same pinned official release/dSYM','remaining_differences_are_not_runtime_acceptance':True})
# The actual linkage candidate Framework package has exact old source
# resources and the genuine new native binary. Verify all recorded bytes.
with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as t:
 pm={}
 for m in t:
  safe(m.name);assert m.isfile() and m.name not in pm;pm[m.name]=(t.extractfile(m).read(),m.mode)
 manifest=json.loads(pm['diagnostic-package-manifest.json'][0]);assert set(pm)==set(manifest['files'])|{'diagnostic-package-manifest.json'}
 for n,x in manifest['files'].items():check(pm[n][0],x['bytes'],x['sha256']);assert oct(pm[n][1])==x['mode']
 assert pm['Flutter.framework/Flutter'][0]==native and len(pm)==29
(fw/fwname).write_bytes(archive)
# C linkage repair provenance and actual overlay raw/native data kept in
# a separate stage, preserving previous PRODUCT AOT r1 byte identities.
cabi_rows={};cabi_files={};notice_files={}
for aid in [18447588329,18447128225,18447527577]:
 with zipfile.ZipFile(work/(str(aid)+'.zip')) as z:
  assert z.testzip() is None;r=json.loads(z.read('product-affected-object-receipts.json'))[0]
  key=r['target'];assert r['status']=='verified-product-object' and r['actual_cabi_only_symbol_delta']['all_other_undefined_symbols_and_weak_flags_unchanged']
  with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['zstd','-dc'],input=z.read('verified-product-aot.tar.zst'))),mode='r:') as t:
   for k in ['raw','native']:
    path=k+'/'+key;safe(path);cabi_files[path]=check(t.extractfile(path).read(),r[k+'_bytes'],r[k+'_sha256'])
  cabi_rows[key]=r
  for n in z.namelist():
   if n.startswith('cabi-public-evidence/') and (n.endswith(('.patch','.json','.cpp','.symbols')) or n.endswith(('xnu-fcntl.h','xnu-time.h'))):
    notice_files[str(aid)+'/'+n]=z.read(n)
assert len(cabi_rows)==3
actual=json.loads(receipts['exact-three-cabi-replacements.json'])
assert set(actual)==set(cabi_rows)
for t,r in cabi_rows.items():assert r['native_sha256']==actual[t]['new']['native_sha256']
notice_files['licenses/XNU-APPLE_LICENSE']=(work/'XNU-APPLE_LICENSE').read_bytes()
notice_files['recipe/patch-cabi.py']=(repo/'engine-3479-product-cabi-r1/patch-cabi.py').read_bytes()
notice_files['recipe/compile.py']=(repo/'engine-3479-product-cabi-r1/compile.py').read_bytes()
notice_files['recipe/build.sh']=(repo/'engine-3479-product-cabi-r1/build.sh').read_bytes()
notice_files['README.txt']=b'Exact hash-pinned Apple OSS XNU public declaration evidence and own narrow C linkage-only source adapters. Unchanged source bodies, no system implementations or Apple SDK, no operating-system artifacts. Retain APSL 2.0 and all public-source notices with this overlay.\n'
def deterministic_zip(path,items):
 with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as w:
  for n,b in sorted(items.items()):
   safe(n);i=zipfile.ZipInfo(n,(2027,1,2,0,0,0));i.create_system=3;i.external_attr=0o100644<<16;i.compress_type=zipfile.ZIP_DEFLATED
   w.writestr(i,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
 with zipfile.ZipFile(path) as z:assert z.testzip() is None and set(z.namelist())==set(items) and all(z.read(n)==v for n,v in items.items())
deterministic_zip(overlay/'C-LINKAGE-SOURCE-NOTICES.zip',notice_files)
save(overlay/'exact-three-cabi-replacements.json',actual)
cp=overlay/'product-cabi-overlay.tar'
with tarfile.open(cp,'w') as t:
 for n,v in sorted(cabi_files.items()):
  m=tarfile.TarInfo(n);m.size=len(v);m.mode=0o644;m.mtime=0;t.addfile(m,io.BytesIO(v))
subprocess.run(['zstd','-3','-T2','-f',str(cp),'-o',str(overlay/'product-cabi-overlay.tar.zst')],check=True);cp.unlink()
with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['zstd','-dc',str(overlay/'product-cabi-overlay.tar.zst')]))) as t:
 assert {m.name:t.extractfile(m).read() for m in t}==cabi_files
for d in [fw,ipa,overlay]:
 shutil.copyfile(work/'framework-r1/THIRD-PARTY-NOTICES.zip',d/'THIRD-PARTY-NOTICES.zip')
 shutil.copyfile(work/'product-dart-aot-r1/product-dart-aot-source-notices.tar.zst',d/'PRODUCT-SOURCE-NOTICES.tar.zst')
 if d!=overlay:shutil.copyfile(overlay/'C-LINKAGE-SOURCE-NOTICES.zip',d/'C-LINKAGE-SOURCE-NOTICES.zip')
# Preserve exact baseline Runner and App AOT, replacing only the engine
# executable inside the owner-requested unsigned IPA.
old=work/'device-app-r1/OldFlutterEngineProbe-unsigned.ipa';new=ipa/'OldFlutterEngineProbe-product-unsigned-r2.ipa'
with zipfile.ZipFile(old) as z:
 assert z.testzip() is None and len(z.infolist())==16
 oldmap={i.filename:z.read(i) for i in z.infolist()};metadata={i.filename:i for i in z.infolist()}
 assert len(oldmap)==16 and all(not i.is_dir() for i in metadata.values())
 appbase='Payload/OldFlutterEngineProbe.app/'
 target=appbase+'Frameworks/Flutter.framework/Flutter'
 assert sha(oldmap[target])=='cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c'
 assert sha(oldmap[appbase+'Runner'])=='f6fc567eccdd51ef5fa8c28937e9210ab93d522429a609dc047c865611df1d19'
 assert sha(oldmap[appbase+'Frameworks/App.framework/App'])=='98b92e924ec6d850ab020fa0fbe716cb159ef02066478f55599d87c365662a38'
 assert not any('_CodeSignature/' in n or n.endswith('embedded.mobileprovision') for n in oldmap)
 for n,b in oldmap.items():
  safe(n)
  if n.startswith(appbase+'Frameworks/Flutter.framework/') and n!=target:
   assert b==pm[n.removeprefix(appbase+'Frameworks/')][0],n
with zipfile.ZipFile(new,'w') as z:
 for n,b in oldmap.items():
  i=metadata[n];z.writestr(i,native if n==target else b,compress_type=i.compress_type,compresslevel=6)
with zipfile.ZipFile(new) as z:
 assert z.testzip() is None
 newmap={i.filename:z.read(i) for i in z.infolist()}
 assert set(newmap)==set(oldmap) and {n for n in newmap if newmap[n]!=oldmap[n]}=={target}
 for i in z.infolist():assert i.external_attr==metadata[i.filename].external_attr and i.create_system==metadata[i.filename].create_system
 assert newmap[target]==native
# Mach-O native provider/load-command validation of existing Runner/App;
# never infer runtime correctness from the unchanged app bytes alone.
def macho(b):
 h=struct.unpack_from('<8I',b);assert h[:2]==(0xfeedfacf,0x100000c)
 off=32;deps=[];st=None;plat=[];sig=False;install=None
 for _ in range(h[4]):
  c,n=struct.unpack_from('<II',b,off);assert n>=8 and off+n<=32+h[5]
  if c in (0xc,0x80000018,0x8000001f,0x20,0x80000023,0xd):
   x=struct.unpack_from('<I',b,off+8)[0];name=b[off+x:b.index(bytes([0]),off+x,off+n)].decode()
   if c==0xd:install=name
   else:deps.append(name)
  if c==2:st=struct.unpack_from('<4I',b,off+8)
  if c==0x32:plat.append(struct.unpack_from('<III',b,off+8))
  if c==0x1d:sig=True
  off+=n
 assert len(plat)==1 and plat[0][:2]==(2,0xf0000)
 so,ns,ss,sl=st;imports=[]
 for j in range(ns):
  x,t,se,de,v=struct.unpack_from('<IBBHQ',b,so+j*16)
  if x and not t&0xe0 and t&1 and t&0xe==0 and v==0:
   ord=(de>>8)&255
   if 0<ord<=len(deps):imports.append({'symbol':b[ss+x:b.index(bytes([0]),ss+x)].decode(),'provider':deps[ord-1],'weak':bool(de&0x40)})
 return {'filetype':h[3],'iPhoneOS_platform':plat,'install_name':install,'dylibs':deps,'code_signature_command':sig,'imports':imports}
runner=macho(newmap[appbase+'Runner']);app=macho(newmap[appbase+'Frameworks/App.framework/App']);engine=macho(native)
assert runner['filetype']==2 and app['filetype']==6 and engine['filetype']==6 and engine['install_name']=='@rpath/Flutter.framework/Flutter' and not engine['code_signature_command'] and not runner['code_signature_command']
exports=set(json.loads(receipts['coherent-product-native.candidate-macho.json'])['actual_export_trie_symbols'])
flutter_imports=[r for r in runner['imports'] if r['provider']=='@rpath/Flutter.framework/Flutter']
assert len(flutter_imports)==4 and all(r['symbol'] in exports for r in flutter_imports)
assert all('Flutter.framework' not in r['provider'] for r in app['imports'])
for path in ['Info.plist','Frameworks/Flutter.framework/Info.plist','Frameworks/App.framework/Info.plist']:plistlib.loads(newmap[appbase+path])
ipa_sha=sha(new.read_bytes())
# Copy exact previous helper with only new IPA/engine hash and name changes.
sign=(work/'device-app-r1/sign-old3479-device-app.sh').read_text()
for oldtext,newv in [('95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4',ipa_sha),('cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c',sha(native)),('sign-old3479-device-app.sh','sign-old3479-product-device-app.sh')]:
 assert sign.count(oldtext)==1;sign=sign.replace(oldtext,newv)
signpath=ipa/'sign-old3479-product-device-app.sh';signpath.write_text(sign)
subprocess.run(['bash','-n',str(signpath)],check=True)
for n in ['App-NOTICES.Z','LICENSE','LICENSE.flutter-source','LICENSE.icu-source']:shutil.copyfile(work/'device-app-r1'/n,ipa/n)
receipts['old-app-original-provenance.json']=(work/'device-app-r1/APP-PROVENANCE.json').read_bytes()
receipts['old-app-original-static-proof.json']=(work/'device-app-r1/old-unsigned-device-app-proof.json').read_bytes()
receipts['old-framework-source-input-manifest.json']=(work/'framework-r1/source-input-manifest.json').read_bytes()
app_receipt={'prior_ipa_sha256':sha(old.read_bytes()),'candidate_ipa_sha256':ipa_sha,'candidate_ipa_bytes':new.stat().st_size,'actual_total_members':len(newmap),'only_changed_member':target,'immutable_old_runner_sha256':sha(newmap[appbase+'Runner']),'immutable_old_app_aot_sha256':sha(newmap[appbase+'Frameworks/App.framework/App']),'actual_corrected_engine_sha256':sha(native),'runner_flutter_imports_all_exported':flutter_imports,'runner_unsigned':not runner['code_signature_command'],'flutter_engine_unsigned':not engine['code_signature_command'],'old_dart_app_intrinsic_code_signature_unchanged':app['code_signature_command'],'iPhoneOS_minimum':15,'actual_AOT_default_feature_exact_match':True,'actual_nonnull_isolate_group_or_physical_runtime_verified':False,'all_member_receipts':{n:{'bytes':len(b),'sha256':sha(b),'mode':metadata[n].external_attr>>16,'unchanged':n!=target} for n,b in newmap.items()}}
receipts['new-ipa-static-package-receipt.json']=dump(app_receipt)
save(ipa/'APP-PROVENANCE.json',app_receipt)
deterministic_zip(fw/'FRAMEWORK-VALIDATION.zip',receipts)
shutil.copyfile(fw/'FRAMEWORK-VALIDATION.zip',ipa/'FRAMEWORK-VALIDATION.zip')
fw_receipt={'engine_commit':'89c39edfdfae2949f6806e4a315c0c08522238b7','dart_commit':'416e33b0ffaef062a60ec966bb8c82ed2b83f128','framework_tar_sha256':sha(archive),'framework_tar_bytes':len(archive),'actual_candidate':result,'actual_feature_path_diagnostic':f,'independent_official_comparison_facts_sha256':sha(factbytes),'actual_framework_member_hashes':manifest['files'],'strict_link_run':53254020897,'feature_proof_run':53254463111,'source_cabi_run':53253703858,'historical_releases_unchanged':True,'no_Apple_SDK_or_official_binary_bundled':True,'physical_runtime_verified':False}
save(fw/'FRAMEWORK-PROVENANCE.json',fw_receipt)
for d,n in [(fw,'framework'),(ipa,'ipa'),(overlay,'overlay')]:
 shutil.copyfile(repo/'engine-3479-product-final-candidates'/('README-'+n+'.md'),d/('README-SIGN-AND-TEST.md' if n=='ipa' else 'README.md'))
 (d/'SHA256SUMS').write_text(''.join(sha(p.read_bytes())+'  '+p.name+'\n' for p in sorted(d.iterdir()) if p.is_file()))
tags=[(fw,'lab-engine-v3.47.9-pure-linux-product-framework-r2'),(ipa,'lab-engine-v3.47.9-pure-linux-product-device-app-r2'),(overlay,'lab-engine-v3.47.9-pure-linux-product-cabi-overlay-r1')]
save(out/'publication-candidate-manifest.json',{'no_publication':True,'packages':[{'directory':d.name,'proposed_tag':tag,'assets':[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(d.iterdir()) if p.is_file()]} for d,tag in tags]})
print('ACTUAL_UNSIGNED_PRODUCT_IPA_CANDIDATE',json.dumps(app_receipt),flush=True)
