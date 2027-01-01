import hashlib,io,json,pathlib,zipfile,sys,struct,gzip,plistlib
root,out=map(pathlib.Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
assert (root/'app.zip').stat().st_size==6729401
z=zipfile.ZipFile(root/'app.zip');assert z.testzip() is None and len(z.namelist())==24
r=json.loads(z.read('old-unsigned-device-app-proof.json'))
assert r['engine_revision']=='89c39edfdfae2949f6806e4a315c0c08522238b7' and r['dart_revision']=='416e33b0ffaef062a60ec966bb8c82ed2b83f128'
assert r['framework_artifact']==18417656616 and r['strict_artifact']==18417144622
assert not any(r[k] for k in ['apple_sdk_used','stock_target_engine_used','stock_target_aot_used','mac_build_used','signed','device_runtime_verified','gpu_runtime_verified','production_validated'])
g=r['source_derived_old_aot_dynamic_external_definition_receipt'];assert g['actual_source_derived_old_export_and_provider_gate'];assert r['actual_runner_proof']['strict_exit']==0
ipa=z.read('OldFlutterEngineProbe-unsigned.ipa');assert len(ipa)==6730038 and sha(ipa)=='95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4' and r['ipa']=={'bytes':len(ipa),'sha256':sha(ipa)}
p='Payload/OldFlutterEngineProbe.app/'
with zipfile.ZipFile(io.BytesIO(ipa)) as q:
 assert q.testzip() is None and len(q.namelist())==16 and set(q.namelist())=={p+n for n in r['app_files']}
 for n,x in r['app_files'].items():
  b=q.read(p+n);assert len(b)==x['bytes'] and sha(b)==x['sha256'] and (q.getinfo(p+n).external_attr>>16)&0o777==int(x['mode'],8)
 assert not any('embedded.mobileprovision' in n or '_CodeSignature' in n for n in q.namelist())
 assert plistlib.loads(q.read(p+'Info.plist'))['CFBundleIdentifier']=='com.example.ioscilinuxlab.old3479'
 for n,h in {'Runner':'f6fc567eccdd51ef5fa8c28937e9210ab93d522429a609dc047c865611df1d19','Frameworks/Flutter.framework/Flutter':'cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c','Frameworks/App.framework/App':'98b92e924ec6d850ab020fa0fbe716cb159ef02066478f55599d87c365662a38'}.items():
  b=q.read(p+n);assert sha(b)==h and struct.unpack_from('<II',b)==(0xfeedfacf,0x100000c)
 notice=q.read(p+'Frameworks/App.framework/flutter_assets/NOTICES.Z')
 assert len(notice)==98127 and sha(notice)=='2bb684ae8d6e771f59eea2f583fde8d38f2e690c36c0d33802d7535ce453ae9a'
 raw=gzip.decompress(notice);assert len(raw)==1277140 and sha(raw)=='b277163068f14258fc28230f2f4dd7d0e6ab695f99859da4d91aa7341dd03164'
(out/'OldFlutterEngineProbe-unsigned.ipa').write_bytes(ipa)
(out/'App-NOTICES.Z').write_bytes(notice)
(out/'old-unsigned-device-app-proof.json').write_bytes(z.read('old-unsigned-device-app-proof.json'))
# Verified engine notice aggregate and source attribution bundle alongside IPA.
nn=out/'THIRD-PARTY-NOTICES.zip';assert nn.stat().st_size==140462 and sha(nn.read_bytes())=='ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4'
with zipfile.ZipFile(nn) as n:
 assert n.testzip() is None
 names=n.namelist();assert 'NOTICE-SOURCES.json' in names and 'SOURCE-AND-MODIFICATION-NOTICES.md' in names and 'licenses/Flutter-3.47.9-official-engine-aggregate-LICENSE' in names
 member_receipts=[{'member':name,'bytes':len(n.read(name)),'sha256':sha(n.read(name))} for name in names]
# Source license copies from original app outer artifact as independent separate small assets.
for name in ['LICENSE','LICENSE.icu-source','LICENSE.flutter-source']:(out/name).write_bytes(z.read(name))
assets=[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(out.iterdir()) if p.is_file()]
prov={'schema':'old-flutter-3479-pure-linux-device-app-prerelease-v1','tag':'lab-engine-v3.47.9-pure-linux-device-app-r1','source_app_artifact':18419156435,'source_app_run':53183331544,'source_app_commit':'6697b84e792f511c0a95dcf1ad262796a919116e','source_app_zip_sha256':'d961e3d82282c03f1efe84a4429fa64d267556e4efb0be63ab513a3f5c4066dc','source_app_zip_bytes':6729401,'source_aot_stage_artifact':18417629869,'source_compiler_artifact':18418742245,'source_framework_artifact':18417656616,'signing_helper_commit':'b38e55d17d8df5eb6829dca9496a2b5d29542a8c','third_party_notice_source_recipe_commit':'62e42d7750e39de6bdd2217d04d54b3fed95c4fe','third_party_notice_members':member_receipts,'no_Apple_SDK_or_OS_payloads':True,'developer_signed':False,'experimental':True,'latest':False,'physical_device_runtime_verified':False,'release_assets':assets}
(out/'APP-PROVENANCE.json').write_text(json.dumps(prov,indent=2,sort_keys=True)+'\n')
print('EXACT_OLD_APP_RELEASE_ADMISSION',json.dumps(prov),flush=True)
