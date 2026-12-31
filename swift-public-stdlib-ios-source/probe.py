#!/usr/bin/env python3
"""Measure actual publicly sourced SwiftShims and one genuine SwiftCore source-module
frontier for arm64 iPhoneOS on Linux. Never manufacture an interface/runtime/SDK."""
import pathlib,sys,subprocess,hashlib,json,re,struct,os,shlex
src,tool,resource,clangresource,tmp,out=map(pathlib.Path,sys.argv[1:])
clang=tool/'usr/bin/clang';swift=tool/'usr/bin/swiftc';frontend=tool/'usr/bin/swift-frontend';shims=src/'stdlib/public/SwiftShims/swift/shims';core=src/'stdlib/public/core'
target='arm64-apple-ios15.0'
summary={'target':target,'source_pin':'51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2','upstream_configure_exit':int((out/'upstream-configure.exit').read_text()),'stock_trace_exit':int((out/'trace-stock.exit').read_text()),'apple_sdk_used':False,'host_linux_swiftmodule_used':False,'exact_original_flutter_swift_target_credit':0,'full_runtime_verified':False,'device_runtime_verified':False}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(name,args,seconds=60,cwd=None):
 path=out/(name+'.log');cmd=out/(name+'.argv.json')
 args=list(map(str,args));cmd.write_text(json.dumps(args,indent=2)+'\n')
 print('COMMAND',name,shlex.join(args[:15]),'argc',len(args),flush=True)
 try:
  q=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=seconds)
  data=q.stdout;ec=q.returncode
 except subprocess.TimeoutExpired as e:data=(e.stdout or b'')+b'\nCOMMAND TIMEOUT\n';ec=124
 path.write_bytes(data)
 print('EXIT',name,ec,'LOG',path.stat().st_size,flush=True)
 for line in data.decode(errors='replace').splitlines()[:35]:print(line,flush=True)
 return ec
def macho(p):
 b=p.read_bytes();assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b);assert cpu==0x0100000c and ft==1
 off=32;tables=[];versions=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if cmd==0x32:versions.append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,off+8))
  off+=z
 assert off==32+sz and len(tables)==1 and any(v[0]==2 and v[1]==0xf0000 for v in versions)
 symoff,nsyms,stroff,strsize=tables[0];defs=[];undef=[]
 for i in range(nsyms):
  strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,symoff+i*16)
  if ntype&0xe0 or not ntype&1:continue
  name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
  if ntype&0xe==0:undef.append(name)
  elif ntype&0xe in (2,0xe):defs.append(name)
 return {'path':str(p.relative_to(out)),'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0','native_external_definitions':defs,'native_undefined':undef}
# Actual Swift frontend PCM with genuine source modulemap and compiler resource only.
# No standard-library module or fake Foundation generated; this is a prerequisite.
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include')]
pcm=out/'shims/SwiftShims.pcm';shim_map=shims/'module.modulemap'
pcm_ec=run('swift-shims-frontend-pcm',[frontend,'-emit-pcm','-module-name','SwiftShims','-target',target,'-resource-dir',resource,*ccargs,'-o',pcm,shim_map],90)
summary['actual_swift_shims_pcm_exit']=pcm_ec
if pcm_ec==0:
 assert pcm.is_file() and pcm.stat().st_size>4096
 summary['actual_swift_shims_pcm']={'sha256':sha(pcm),'bytes':pcm.stat().st_size,'module_map_blob':'08c7fb259c3694b62a22355cc3db15f28e8680a7'}
# Independent actual native Clang consumer of public shim inline bodies. New harness
# invokes genuine exact shim functions; never presents itself as Swift runtime implementation.
probe=out/'shims/native-consumer.m';probe.write_text(r'''
@import SwiftShims;
__swift_size_t probe_strlen(const char *p) { return _swift_stdlib_strlen(p); }
__swift_size_t probe_malloc_size(const void *p) { return _swift_stdlib_malloc_size(p); }
int probe_memcmp(const void *a,const void *b,__swift_size_t n) {return _swift_stdlib_memcmp(a,b,n);}
int probe_objc_sync(id p) { return objc_sync_enter(p); }
''')
obj=out/'shims/native-consumer.o'
native_ec=run('swift-shims-native-consumer',[clang,'-target',target,'-fobjc-runtime=ios-15.0.0','-std=gnu11','-D__swift__','-fmodules','-fimplicit-module-maps','-fmodule-map-file='+str(shim_map),'-fmodules-cache-path='+str(tmp/'clang-module-cache'),'-nostdinc','-isystem',clangresource/'include','-O2','-c',probe,'-o',obj],90)
summary['actual_shims_native_consumer_exit']=native_ec
if native_ec==0:
 m=macho(obj);assert {'_strlen','_malloc_size','_memcmp','_objc_sync_enter'}<=set(m['native_undefined']),m
 summary['actual_shims_native_consumer']=m
# Only proceed if the real source Swift frontend PCM worked; no fake shim replacement.
if pcm_ec:
 summary['core_module_attempt']='not run: exact public source Swift frontend PCM prerequisite blocked'
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print('SWIFT_PUBLIC_SOURCE_RESULTS',json.dumps(summary),flush=True);sys.exit(0)
# Derive ordered real SwiftCore source list from exact upstream standalone CMake. The
# Runtimes symlink materialization is build machinery; use its actual source under
# stdlib/public/core. Preserve all Swift sources; skip only the .c linker metadata
# because this is a Swift module compile, not a final runtime link.
cmake=src/'Runtimes/Core/Core/CMakeLists.txt';s=cmake.read_text()
start=s.index('add_library(swiftCore\n')+len('add_library(swiftCore\n');end=s.index('"${CMAKE_CURRENT_BINARY_DIR}/Tuple.swift")',start)+len('"${CMAKE_CURRENT_BINARY_DIR}/Tuple.swift"')
sources=[];generated=[];source_manifest=[]
gyb=tmp/'gyb';gyb.mkdir()
for line in s[start:end].splitlines():
 x=line.split('#',1)[0].strip().strip('"')
 if not x:continue
 if x.startswith('${PROJECT_SOURCE_DIR}/') and x.endswith('.c'):continue
 if x.startswith('${CMAKE_CURRENT_BINARY_DIR}/'):
  generated.append(x.split('/')[-1]);sources.append(gyb/x.split('/')[-1]);continue
 assert x.endswith('.swift'),repr(x)
 sources.append(core/x)
# Exact Apple cache enables vector support and non-Linux DebugDescription.
sources.append(core/'ObjectIdentifier+DebugDescription.swift')
sources.append(core/'SIMDVector.swift')
for name in ['SIMDFloatConcreteOperations.swift','SIMDIntegerConcreteOperations.swift','SIMDMaskConcreteOperations.swift','SIMDVectorTypes.swift']:
 generated.append(name);sources.append(gyb/name)
assert len(sources)>210 and len(set(sources))==len(sources)
for name in generated:
 source=core/(name+'.gyb');assert source.is_file(),str(source)
 ec=run('gyb-'+name,[sys.executable,src/'utils/gyb','-DCMAKE_SIZEOF_VOID_P=8','-o',gyb/name,source],40,cwd=core)
 if ec:
  summary['core_module_attempt']='not run: upstream GYB template generation failed: '+name
  (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print('SWIFT_PUBLIC_SOURCE_RESULTS',json.dumps(summary),flush=True);sys.exit(0)
for p in sources:
 assert p.is_file(),str(p)
 source_manifest.append({'source':str(p.relative_to(src)) if p.is_relative_to(src) else 'generated/'+p.name,'sha256':sha(p)})
(out/'core-target/source-manifest.json').write_text(json.dumps(source_manifest,indent=2)+'\n')
# Real upstream availability definitions and strict Apple cache: no artificial
# lower availability overrides. Use source frontend build flags from both upstream
# Core/CMakeLists and ExperimentalFeatures. Manual driver replay intentionally
# excludes CMake dependency scanner/install/package/link steps (not a full build).
availability=[]
for line in (src/'utils/availability-macros.def').read_text().splitlines():
 if not line.strip() or line.lstrip().startswith('#'):continue
 availability+=['-Xfrontend','-define-availability','-Xfrontend',line]
 if line.startswith('SwiftStdlib '):
  availability+=['-Xfrontend','-define-availability','-Xfrontend',line.replace('SwiftStdlib','StdlibDeploymentTarget',1)]
exptext=(src/'Runtimes/Core/cmake/modules/ExperimentalFeatures.cmake').read_text()
features=re.findall(r'-enable-experimental-feature ([A-Za-z0-9]+)',exptext)
features+=['AddressableParameters','AddressableTypes','BorrowAndMutateAccessors','BorrowInout']
ef=[]
for flag in features:ef+=['-enable-experimental-feature',flag]
# Direct source-only module replay based on upstream standalone flags; explicit
# local modulemap path and no precompiled target SDK. Objective-C interop ON.
module=out/'core-target/Swift.swiftmodule'
flags=['-target',target,'-resource-dir',resource,'-module-name','Swift','-parse-as-library','-parse-stdlib','-nostdimport','-nostdlibimport','-whole-module-optimization','-enable-library-evolution','-library-level','api','-runtime-compatibility-version','none','-disable-autolinking-runtime-compatibility-dynamic-replacements','-strict-memory-safety','-Werror','StrictMemorySafety','-warn-implicit-overrides','-no-link-objc-runtime','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-autolinking-runtime-compatibility-concurrency','-Xfrontend','-enable-lexical-lifetimes=false','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import','-Xfrontend','-enforce-exclusivity=unchecked','-Xfrontend','-empty-abi-descriptor','-Xfrontend','-target-min-inlining-version','-Xfrontend','min','-Xfrontend','-enable-experimental-concise-pound-file','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-require-explicit-availability=ignore','-Xfrontend','-group-info-path','-Xfrontend',str(core/'GroupInfo.json'),'-Xfrontend','-previous-module-installname-map-file','-Xfrontend',str(core/'PreviousModuleInstallName.json'),'-D','SWIFT_OBJC_INTEROP','-D','SWIFT_ENABLE_REFLECTION','-D','SWIFT_LIBRARY_EVOLUTION','-D','SWIFT_STDLIB_ENABLE_VECTOR_TYPES','-D','SWIFT_STDLIB_HAS_STDIN','-D','SWIFT_STDLIB_SUPPORT_BACK_DEPLOYMENT','-D','SWIFT_STDLIB_ENABLE_UNICODE_DATA','-D','SWIFT_STDLIB_HAS_ENVIRON','-D','SWIFT_ENABLE_RUNTIME_FUNCTION_COUNTERS','-Xcc','-DswiftCore_EXPORTS','-I',str(shims),'-Xcc','-fmodule-map-file='+str(shim_map),*ccargs,*ef,*availability]
ec=run('swift-core-source-module',[swift,*flags,'-emit-module','-emit-module-path',module,*sources],240)
summary['core_module_attempt']='actual complete upstream ordered Swift source list plus actual generated GYB, manual source-only compile; no runtime link'
summary['core_source_count']=len(sources);summary['core_generated_count']=len(generated);summary['core_module_exit']=ec
if ec==0:
 assert module.is_file() and module.stat().st_size>65536
 summary['actual_swift_core_module']={'sha256':sha(module),'bytes':module.stat().st_size}
 # Actual ordinary Swift language consumer against this newly generated target
 # module, not Embedded. External Swift ABI imports remain unresolved by design.
 consumer=out/'core-target/consumer.swift';consumer.write_text('public func stringify(_ n: Int) -> String { String(n) }\npublic func copyArray<T>(_ values: [T]) -> [T] { values }\n')
 obj=out/'core-target/consumer.o'
 cec=run('core-module-native-consumer',[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-Xcc','-fmodule-map-file='+str(shim_map),*ccargs,'-parse-as-library','-module-name','SwiftCoreNativeConsumer','-emit-object',consumer,'-o',obj],90)
 summary['ordinary_native_consumer_exit']=cec
 if cec==0:summary['ordinary_native_consumer']=macho(obj)
 # Actual unchanged Flutter source imports Foundation and uses ObjC bridge from
 # FlutterTracing. Do not synthesize Foundation or a SwiftUI/Translation substitute.
 tec=run('exact-flutter-trace-with-source-core',[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-typecheck',out/'Tracing+TraceScope.swift'],40)
 summary['actual_flutter_trace_after_source_core_exit']=tec
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('SWIFT_PUBLIC_SOURCE_RESULTS',json.dumps(summary),flush=True)
