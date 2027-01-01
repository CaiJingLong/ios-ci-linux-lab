from pathlib import Path,PurePosixPath
import hashlib,json,zipfile,io,tarfile,struct,gzip,sys
root,out=map(Path,sys.argv[1:]);sha=lambda b:hashlib.sha256(b).hexdigest()
z=zipfile.ZipFile(root/'aot.zip');assert z.testzip() is None and len(z.namelist())==8
raw=z.read('old-3479-source-AOT-stage.tar.gz');assert len(raw)==6309213 and sha(raw)=='781066bedbdb3412524e6763a8e7e849d88e3fe895216e45ec2f6cccff8f01b8'
g=json.loads(z.read('old-aot-native-measurement.json'));assert g['actual_source_derived_old_export_and_provider_gate'] and not g['device_dlsym_runtime_verified']
compiler=json.loads(z.read('source-built-compiler-receipt.json'));assert compiler['engine_revision']=='89c39edfdfae2949f6806e4a315c0c08522238b7' and compiler['dart_revision']=='416e33b0ffaef062a60ec966bb8c82ed2b83f128' and compiler['actual_source_build'] and not compiler['apple_sdk_used'] and not compiler['stock_engine_used'] and not compiler['current_aot_reused']
members={};data={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
 for m in t:
  path=PurePosixPath(m.name);assert not path.is_absolute() and '..' not in path.parts
  if m.isdir():continue
  assert m.isfile() and not m.name in members and not m.issym()
  b=t.extractfile(m).read();members[m.name]={'bytes':len(b),'sha256':sha(b),'mode':oct(m.mode)};data[m.name]=b
assert len(members)==11 and set(members)=={'App.framework/App','app.o','app.dill','App.framework/flutter_assets/NativeAssetsManifest.json','App.framework/flutter_assets/.last_build_id','App.framework/flutter_assets/assets/lab.txt','App.framework/flutter_assets/FontManifest.json','App.framework/flutter_assets/shaders/ink_sparkle.frag','App.framework/flutter_assets/shaders/stretch_effect.frag','App.framework/flutter_assets/NOTICES.Z','App.framework/flutter_assets/AssetManifest.bin'}
for n,h in {'App.framework/App':'98b92e924ec6d850ab020fa0fbe716cb159ef02066478f55599d87c365662a38','app.o':'9a8a9621f7271116b57d847dfbbf83070a06650a641d03c01608af0639343363','app.dill':'e5f2d61e48aad0adb696bea942ec3284a3bb5d9e7b8b9faeac7075c52036112e'}.items():assert members[n]['sha256']==h
for n,kind in [('App.framework/App',6),('app.o',1)]:
 b=data[n];assert struct.unpack_from('<II',b)==(0xfeedfacf,0x100000c) and struct.unpack_from('<I',b,12)==(kind,)
 m=g['actual_outputs']['App' if kind==6 else 'app.o'];assert m['sha256']==sha(b) and m['platform'][0][:2]==[2,0xf0000] and m['actual_undefined_count']==0 and set(m['actual_dynamic_external_definitions'])=={'_kDartSnapshotData','_kDartSnapshotText'}
notice=data['App.framework/flutter_assets/NOTICES.Z'];assert len(notice)==98127 and sha(notice)=='2bb684ae8d6e771f59eea2f583fde8d38f2e690c36c0d33802d7535ce453ae9a'
assert sha(gzip.decompress(notice))=='b277163068f14258fc28230f2f4dd7d0e6ab695f99859da4d91aa7341dd03164'
(out/'old-3479-source-AOT-stage.tar.gz').write_bytes(raw);(out/'App-NOTICES.Z').write_bytes(notice)
for n in ['old-aot-native-measurement.json','source-built-compiler-receipt.json','host-flutter-version.json','frontend-input-hashes.txt','aot-file-hashes.txt']:(out/n).write_bytes(z.read(n))
n=out/'THIRD-PARTY-NOTICES.zip';assert n.stat().st_size==140462 and sha(n.read_bytes())=='ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4'
with zipfile.ZipFile(n) as nz:assert nz.testzip() is None and 'NOTICE-SOURCES.json' in nz.namelist()
p={'schema':'old-flutter-3479-pure-linux-device-aot-stage-r1','tag':'lab-engine-v3.47.9-pure-linux-aot-r1','actual_source_artifact':18417629869,'actual_source_run':53183331544,'actual_source_head':'6697b84e792f511c0a95dcf1ad262796a919116e','actual_source_zip_sha256':'06337b29449e737eb4718860a94362923c354c37094d2ecf30be099c8c89b9a7','actual_source_zip_bytes':6280024,'compiler_artifact':18418742245,'engine_revision':compiler['engine_revision'],'dart_revision':compiler['dart_revision'],'actual_stage_tar_sha256':sha(raw),'actual_stage_tar_bytes':len(raw),'actual_stage_members':members,'no_flutter_framework_or_runner_in_stage':True,'apple_sdk_used':False,'stock_target_aot_used':False,'device_runtime_verified':False,'reusable_only_exact_old_matched_runtime':True,'third_party_notice_bundle_sha256':sha(n.read_bytes()),'experimental':True,'latest':False,'release_assets':[{'name':x.name,'bytes':x.stat().st_size,'sha256':sha(x.read_bytes())} for x in sorted(out.iterdir())]}
(out/'AOT-PROVENANCE.json').write_text(json.dumps(p,indent=2,sort_keys=True)+'\n');print('ACTUAL_REUSABLE_OLD_AOT_ADMISSION',json.dumps(p),flush=True)
