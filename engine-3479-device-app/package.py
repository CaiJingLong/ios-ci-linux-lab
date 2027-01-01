from pathlib import Path
import hashlib,json,os,plistlib,shutil,sys,tarfile,zipfile
from runner import inspect,sha
w,out,tools=map(Path,sys.argv[1:]);src=Path(__file__).resolve().parent
def dump(n,v):(out/n).write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
fw=w/'framework-stage/Flutter.framework';af=w/'App.framework';runner=w/'Runner'
rp=json.loads((out/'old-runner-proof.json').read_text());assert rp['strict_exit']==0 and sha(runner.read_bytes())==rp['actual_runner']
assert sha((fw/'Flutter').read_bytes())=='cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c'
aa=inspect((af/'App').read_bytes(),6);ao=inspect((w/'app.o').read_bytes(),1)
assert aa['platform'][:2]==(2,0xf0000) and aa['install_name']==['@rpath/App.framework/App']
assert set(aa['rpaths'])=={'@executable_path/Frameworks','@loader_path/Frameworks'}
# Exact older source writer emits the LC_DYSYMTAB external defined range, not a modern export trie.
from aot_gate import inspect_old
g=json.loads((out/'old-aot-native-measurement.json').read_text()); assert g['actual_source_derived_old_export_and_provider_gate']
assert json.loads(json.dumps(inspect_old((af/'App').read_bytes(),6)))==g['actual_outputs']['App']
assert json.loads(json.dumps(inspect_old((w/'app.o').read_bytes(),1)))==g['actual_outputs']['app.o']
assert not aa['exports'] and [r['path'] for r in aa['loads']]==['/usr/lib/libSystem.B.dylib']
assert ao['platform'][:2]==(2,0xf0000)
assets=af/'flutter_assets';assert (assets/'assets/lab.txt').read_bytes()==(src/'app/assets/lab.txt').read_bytes()
assert b'assets/lab.txt' in (assets/'AssetManifest.bin').read_bytes()
ma=assets/'NativeAssetsManifest.json'
if ma.exists():assert json.loads(ma.read_text())['native-assets']=={}
assert not any(p.is_symlink() for p in af.rglob('*'))
assert all(not p.name.endswith(('.dylib','.so','.framework','.a','.o','.dill','.exe')) and 'kernel_blob' not in p.name and 'Flutter.framework' not in p.name for p in assets.rglob('*') if p.is_file())
(af/'App').chmod(0o755)
(af/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleDevelopmentRegion='en',CFBundleExecutable='App',CFBundleIdentifier='io.flutter.flutter.app',CFBundleInfoDictionaryVersion='6.0',CFBundleName='App',CFBundlePackageType='FMWK',CFBundleShortVersionString='1.0',CFBundleVersion='1',CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='15.0')))
app=w/'Payload/OldFlutterEngineProbe.app';(app/'Frameworks/Flutter.framework').mkdir(parents=True)
shutil.copy2(runner,app/'Runner');(app/'Runner').chmod(0o755)
shutil.copytree(af,app/'Frameworks/App.framework')
for n in ('Flutter','Info.plist','PrivacyInfo.xcprivacy','icudtl.dat'):shutil.copy2(fw/n,app/'Frameworks/Flutter.framework'/n)
(app/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleName='OldFlutterEngineProbe',CFBundleDisplayName='Flutter 3.47.9',CFBundleIdentifier='com.example.ioscilinuxlab.old3479',CFBundleExecutable='Runner',CFBundlePackageType='APPL',CFBundleVersion='1',CFBundleShortVersionString='1.0.0',CFBundleInfoDictionaryVersion='6.0',CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='15.0',LSRequiresIPhoneOS=True,UIDeviceFamily=[1,2],UILaunchScreen={},UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'],UIApplicationSceneManifest={'UIApplicationSupportsMultipleScenes':False,'UISceneConfigurations':{'UIWindowSceneSessionRoleApplication':[{'UISceneConfigurationName':'Flutter Scene','UISceneDelegateClassName':'OldLabSceneDelegate'}]}})))
assert sorted(x.name for x in (app/'Frameworks').iterdir())==['App.framework','Flutter.framework']
assert not any(p.is_symlink() or p.name in ('embedded.mobileprovision','_CodeSignature') for p in app.rglob('*'))
files={str(p.relative_to(app)):{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes()),'mode':oct(p.stat().st_mode&0o777)} for p in sorted(app.rglob('*')) if p.is_file()}
ipa=out/'OldFlutterEngineProbe-unsigned.ipa'
with zipfile.ZipFile(ipa,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(app.rglob('*')):
  if p.is_file():z.write(p,arcname='Payload/'+app.name+'/'+str(p.relative_to(app)))
with zipfile.ZipFile(ipa) as z:
 assert z.testzip() is None and set(z.namelist())=={'Payload/'+app.name+'/'+n for n in files}
 for n,r in files.items():
  name='Payload/'+app.name+'/'+n;assert sha(z.read(name))==r['sha256'] and (z.getinfo(name).external_attr>>16)&0o777==int(r['mode'],8)
# One IPA only to avoid redundant retention. User can unzip on Mac for signing.
proof={'engine_revision':'89c39edfdfae2949f6806e4a315c0c08522238b7','flutter_version':'3.47.9','dart_revision':'416e33b0ffaef062a60ec966bb8c82ed2b83f128','dart_version':'3.13.7','framework_artifact':18417656616,'strict_artifact':18417144622,'compiler_receipt':json.loads((out/'source-built-compiler-receipt.json').read_text()),'source_derived_old_aot_dynamic_external_definition_receipt':g,'actual_old_fresh_AOT':{k:v for k,v in aa.items() if k!='defined'},'actual_old_AOT_native_object':{k:v for k,v in ao.items() if k!='defined'},'actual_kernel_sha256':sha((w/'app.dill').read_bytes()),'actual_source_sha256':sha((src/'app/lib/main.dart').read_bytes()),'actual_asset_source_sha256':sha((src/'app/assets/lab.txt').read_bytes()),'actual_runner_proof':rp,'app_files':files,'ipa':{'bytes':ipa.stat().st_size,'sha256':sha(ipa.read_bytes())},'strict_undefined_policy':'error','apple_sdk_used':False,'stock_target_engine_used':False,'stock_target_aot_used':False,'mac_build_used':False,'signed':False,'device_runtime_verified':False,'gpu_runtime_verified':False,'production_validated':False,'voucher_SPI_not_app_safe':True}
dump('old-unsigned-device-app-proof.json',proof)
(out/'SHA256SUMS').write_text(sha(ipa.read_bytes())+'  '+ipa.name+'\n')
for n in ('LICENSE','LICENSE.flutter-source','LICENSE.icu-source'):shutil.copy2(w/'framework-stage'/n,out/n)
for n in ('Runner.m','README.md'):shutil.copy2(src/n,out/n)
shutil.copy2(src/'app/lib/main.dart',out/'main.dart')
print('ACTUAL_OLD_UNSIGNED_DEVICE_APP_CREATED',json.dumps({'ipa':proof['ipa'],'files':len(files),'actual_AOT_sha':aa['sha256'],'runner_sha':rp['actual_runner'],'device_runtime_verified':False}),flush=True)
