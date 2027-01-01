import json,pathlib,re,subprocess,sys,hashlib
sdk,out=map(pathlib.Path,sys.argv[1:]);old='416e33b0ffaef062a60ec966bb8c82ed2b83f128';engine='89c39edfdfae2949f6806e4a315c0c08522238b7'
sha=lambda b:hashlib.sha256(b).hexdigest()
a=(out/'actual-old-gen-snapshot-args.gn').read_text()
required={'target_os':'"linux"','target_cpu':'"x64"','host_cpu':'"x64"','dart_target_arch':'"arm64"','dart_use_compressed_pointers':'false','is_debug':'false','dart_debug':'false','is_release':'false','is_product':'true','dart_runtime_mode':'"release"','verify_sdk_hash':'true','dart_sdk_verification_hash':'"416e33b0ff"','dart_xcross_target_os_ios':'true','dart_dynamic_modules':'false'}
for k,v in required.items():assert re.search(r'(?m)^'+k+r' = '+re.escape(v)+r'$',a),k
b=json.loads((out/'compiler/build.json').read_text())
assert b['engine']==engine and b['dart']==old and b['mode']=='release' and b['host']=='linux-x64'
deps=b['pins']
for k,v in {'clang':'git_revision:deb6854eec93529b2bd30178d400ad2ee7665cd4','gn':'git_revision:b8becbd4f7979f63ab3542524b2b4d8db2ce3b52','ninja':'version:3@1.13.2.chromium.4','third_party/zlib':'3008c4b3a06bd65392c31db8846000a21e3d03c5','third_party/boringssl/src':'c7eb007fd10627f1abb41a3e368b85e24cd20af9','third_party/icu':'a86a32e67b8d1384b33f8fa48c83a6079b86f8cd','third_party/perfetto/src':'13ce0c9e13b0940d2476cd0cff2301708a9a2e2b','sysroot':'git_revision:fa7a5a9710540f30ff98ae48b62f2cdf72ed2acd','sysroot:focal':'git_revision:fa7a5a9710540f30ff98ae48b62f2cdf72ed2acd'}.items():
 assert k in deps and (deps[k]==v or deps[k].endswith('@'+v)),(k,deps.get(k))
stamps={}
for p in sorted((sdk/'buildtools').rglob('*.cipd_version')):
 rel=str(p.relative_to(sdk));d=json.loads(p.read_text());stamps[rel]=d
assert len(stamps)>=5,stamps
(out/'actual-cipd-instance-pins.json').write_text(json.dumps(stamps,indent=2,sort_keys=True)+'\n')
# Read actual compiler invocations generated for old host x64 and iOS ARM64.
ninja=sdk/'buildtools/ninja/ninja'
q=subprocess.Popen([str(ninja),'-C',str(sdk/'out/xgs_release'),'-t','commands','gen_snapshot'],stdout=subprocess.PIPE,text=True)
matches=[];count=0
for line in q.stdout:
 if '-DDART_TARGET_OS_MACOS_IOS' in line and '-DTARGET_ARCH_ARM64' in line and '-DPRODUCT' in line:
  count+=1
  if len(matches)<4:matches.append(line.rstrip())
assert q.wait()==0 and count>0,(count,len(matches))
(out/'actual-gen-snapshot-ios-target-command-sample.json').write_text(json.dumps({'actual_matching_command_count':count,'representative_commands':matches},indent=2)+'\n')
# The compiler is a host executable, not the target device artifact.
exe=out/'compiler/gen_snapshot';x=exe.read_bytes();assert x[:4]==b'\x7fELF' and x[4:6]==b'\x02\x01' and int.from_bytes(x[18:20],'little')==62
assert sha(x)==b['executable_sha256']
m={'schema':'old-3479-exact-pinned-gen-snapshot-source-build-v1','flutter_version':'3.47.9','flutter_framework_revision':'c197ca5199e9ee5661e865596c9c07294dfab51c','engine_revision':engine,'dart_revision':old,'dart_version':'3.13.7','host':'linux-x64','actual_target_profile':'ios-arm64-release','actual_source_build':True,'fully_original_unmodified_source':False,'source_patch_origin':'arxdeus/xcross_gen_snapshot','xcross_source_commit':'71b6a479369a4a43dbf81d537450c16376bd570b','source_patch_sha256':sha((out/'upstream-xcross-dart-sdk.patch').read_bytes()),'source_diff_sha256':sha((out/'actual-old-dart-source-port.diff').read_bytes()),'original_dart_deps_git_blob':'2f3b907b3be0c34f5088e7290375c1363b3d8ec1','actual_gn_args':required,'actual_target_command_count':count,'compiler_native_host_executable_sha256':sha(x),'compiler_native_host_executable_bytes':len(x),'compiler_path':'compiler/gen_snapshot','actual_cipd_instances':stamps,'public_git_deps_pins':deps,'apple_sdk_used':False,'stock_engine_used':False,'current_aot_reused':False,'mac_build_used':False,'actual_target_app_macho_generated':False,'device_runtime_verified':False}
(out/'source-built-compiler-receipt.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
