"""Release-only packaging from retained resources plus freshly linked native candidate.
No historical Flutter Mach-O reused as output. Reference binary read only for comparison."""
import pathlib,sys,json,hashlib,io,zipfile,tarfile,gzip,struct,uuid
from release_input_reader import Reader,check,sha
P=pathlib.Path; linkout,work,out=map(P,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True);reader=Reader(work,out)
new=(linkout/'native-PRODUCT-pure-linux-diagnostic.dylib').read_bytes()
receipt=json.loads((linkout/'native-link-receipt.json').read_text());proof=json.loads((linkout/'native-feature-proof/result.json').read_text())
assert receipt['sha256']==sha(new)==proof['candidate_sha256'] and receipt['exit']==0 and receipt['static_product_gate'] and not receipt['undefined'] and not receipt['duplicates'] and receipt['actual_exports']==174 and receipt['actual_system_imports']==924 and proof['exact_bytes_equal'] and proof['actual_JIT_different_negative_control']
F='lab-engine-v3.50.3-pure-linux-product-framework-r2';D='lab-engine-v3.50.3-pure-linux-product-device-app-r2';T='lab-engine-v3.50.3-pure-linux-product-translation-probe-r2'
def desc(b):return {'bytes':len(b),'sha256':sha(b)}
def zipread(b):
 z=zipfile.ZipFile(io.BytesIO(b));assert len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None
 return {n:(z.read(n),z.getinfo(n).external_attr>>16) for n in z.namelist()}
def tarread(b):
 t=tarfile.open(fileobj=io.BytesIO(b));assert len(set(t.getnames()))==len(t.getnames())
 return {m.name:(t.extractfile(m).read(),m.mode) for m in t if m.isfile()}
def u(b):
 off=32;us=[]
 for _ in range(struct.unpack_from('<I',b,16)[0]):
  c,s=struct.unpack_from('<II',b,off)
  if c==0x1b:us.append(str(uuid.UUID(bytes=b[off+8:off+24])).upper())
  off+=s
 assert len(us)==1;return us[0]
def sections(b):
 off=32;rows={}
 for _ in range(struct.unpack_from('<I',b,16)[0]):
  c,z=struct.unpack_from('<II',b,off)
  if c==0x19:
   n=struct.unpack_from('<I',b,off+64)[0]
   for i in range(n):
    p=off+72+80*i;name=b[p:p+16].split(b'\0')[0].decode();seg=b[p+16:p+32].split(b'\0')[0].decode()
    addr,size,fo=struct.unpack_from('<QQI',b,p+32);flags=struct.unpack_from('<I',b,p+64)[0]
    rows[seg+','+name]={'address':addr,'size':size,'sha256':sha(b[fo:fo+size]) if flags&0xff not in (1,0xc,0x12) and fo+size<=len(b) else None}
  off+=z
 return rows
expected_fw=reader.fetch(F,'pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz',5991161,'2c56eeebd29ccdd3afe105d7bb867af0c2354b43404181f093a1201e93844875')
published=tarread(expected_fw);runtime='Flutter.framework/Flutter';reference=published[runtime][0]
assert sha(reference)=='ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9'
# Recheck published current resource bytes against the original source-built hybrid template,
# not merely against itself; previous hybrid runtime never selected.
oldfw=reader.fetch('lab-engine-v3.50.3-hybrid-framework-r1','hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz',6400615,'5ad3311f9555bca78375bdbbf6dddc2b87ae254dc599aca409c67cc99a6056fe')
old=tarread(oldfw)
assert set(old)==set(published)
for n in published:
 if n not in (runtime,'README-DIAGNOSTIC.txt','diagnostic-package-manifest.json'):assert old[n]==published[n],n
files=dict(published);files[runtime]=(new,published[runtime][1])
# Keep historical recipe manifest byte-exact when actual runtime matches, otherwise record actual replacement only.
manifestname='diagnostic-package-manifest.json';man=json.loads(published[manifestname][0])
assert man['files'][runtime]['sha256']==sha(reference)
if new!=reference:
 man['files'][runtime].update(desc(new));files[manifestname]=((json.dumps(man,indent=2,sort_keys=True)+'\n').encode(),published[manifestname][1])
fwpath=out/'pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz'
with tarfile.open(fwpath,'w:gz') as t:
 for n,(b,m) in sorted(files.items()):
  ti=tarfile.TarInfo(n);ti.size=len(b);ti.mode=m;ti.mtime=0;t.addfile(ti,io.BytesIO(b))
assert tarread(fwpath.read_bytes())==files
def package_ipa(name,resource_rows,reference_bytes):
 ref=zipread(reference_bytes);assert len(ref)==16 and len(resource_rows)==15
 rt='Payload/HybridFlutter.app/Frameworks/Flutter.framework/Flutter';assert set(resource_rows)==set(ref)-{rt}
 assert all(resource_rows[n]==ref[n] for n in resource_rows)
 app=dict(resource_rows);app[rt]=(new,ref[rt][1]);dest=out/name
 with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as p:
  for n,(b,m) in sorted(app.items()):
   zi=zipfile.ZipInfo(n);zi.create_system=3;zi.external_attr=m<<16;zi.compress_type=zipfile.ZIP_DEFLATED;p.writestr(zi,b)
 assert zipread(dest.read_bytes())==app
 return {'actual':desc(dest.read_bytes()),'published':desc(reference_bytes),'byte_exact':dest.read_bytes()==reference_bytes,'all_15_nonruntime_bytes_modes_exact':True,'runtime_produced_by_replay':True}
# Ordinary unchanged resources from exact previously published v3. No historical runtime extracted into output.
ordinary_old=reader.fetch('lab-engine-v3.50.3-hybrid-device-app-r1','HybridFlutter-unsigned.ipa',7406839,'229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346')
rt='Payload/HybridFlutter.app/Frameworks/Flutter.framework/Flutter';ordinary_resources=zipread(ordinary_old);ordinary_resources.pop(rt)
ordinary_ref=reader.fetch(D,'PureLinuxFlutter-PRODUCT-native-unsigned.ipa',6996803,'accc5d15eeee67b4d3293680905a44c7d1f52b48483d506877479d22d5a32ca6')
ordinary=package_ipa('PureLinuxFlutter-PRODUCT-native-unsigned.ipa',ordinary_resources,ordinary_ref)
# Original Translation probe projected exact 15 resources, original runtime never retained.
g=reader.inventory['groups']['18444314766']['translation_template_projection'];ref=reader.fetch(T,'PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa',7093846,'be7f08566a3487eaf528c3b3f9c269a12f2db68d9581ad8eaf9e9cb9e748082c')
rr=zipread(ref);assert set(g['exact_15_resources_and_modes'])==set(rr)-{rt}
resources={}
for n,row in g['exact_15_resources_and_modes'].items():
 b,m=rr[n];check(b,row['bytes'],row['sha256']);assert m==row['mode'];resources[n]=(b,m)
translation=package_ipa('PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa',resources,ref)
# exact originally published Translation source/proof and notice members read back via Reader
orig=reader.artifact(18444314766,7479952,'323ad38cc9e3488f5fa0372977b657788eff1db91f635152aac9067994a128e1')
for n in ('proof.json','README.md','compiler-manifest.json','main.dart','sign-device-app.sh'):
 b=orig.read(n);(out/('original-probe-'+n)).write_bytes(b)
for row in reader.inventory['notices_public_exact']:
 (out/row['asset']).write_bytes(reader.fetch(row['tag'],row['asset'],row['asset_bytes'],row['asset_sha256']))
fwresult={'actual':desc(fwpath.read_bytes()),'published':desc(expected_fw),'byte_exact':fwpath.read_bytes()==expected_fw,'tar_payload_exact':gzip.decompress(fwpath.read_bytes())==gzip.decompress(expected_fw),'all_nonruntime_recipe_members_exact':all(files[n]==published[n] for n in files if n not in (runtime,manifestname)),'gzip_header_mtime_actual':struct.unpack_from('<I',fwpath.read_bytes(),4)[0],'gzip_header_mtime_published':struct.unpack_from('<I',expected_fw,4)[0]}
s1=sections(reference);s2=sections(new);diffs={n:{'prior':s1.get(n),'replay':s2.get(n)} for n in sorted(set(s1)|set(s2)) if s1.get(n)!=s2.get(n)}
summary={'scope':'Actual fresh Linux strict Native candidate packaged again from exact public resource members; original pure binary used ONLY for comparison; no SDK/Actions/cache inputs','actual_candidate':desc(new)|{'uuid':u(new)},'published_reference':desc(reference)|{'uuid':u(reference)},'candidate_byte_exact':new==reference,'section_differences':diffs,'Framework':fwresult,'ordinary_ipa':ordinary,'translation_ipa':translation,'original_translation_template_sha256':g['sha256'],'source_recipe_commit':'14cc118949c1c3ecdf43e86e3c84c7d0892ab869','actual_native_feature_proof':True,'physical_runtime_verified':False}
(out/'release-only-package-comparison.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print('RELEASE_ONLY_PACKAGE_COMPARISON',json.dumps({k:v for k,v in summary.items() if k!='section_differences'},sort_keys=True))
