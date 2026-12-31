#!/usr/bin/env python3
"""Generate only genuine Swift module/header with compiler internal access;
preserve exact previous native outputs bit-for-bit."""
import pathlib,sys,subprocess,hashlib,json,re
out,prior=map(pathlib.Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
native={'TraceScope.o':'5bc2e5bc7fcf96f512a9e9a88ed676ff6122e2c74d8820cb9941bed289a9c1d5','TracePort.o':'15623c71b886b445e8f36b7f4dd99d9569fad5f3ff23f8d96bba90d6b131f974'}
for file,digest in native.items():assert sha(out/file)==digest and sha(prior/file)==digest
for p in (prior/'port').rglob('*'):
 if p.is_file():assert sha(p)==sha(out/'port'/p.relative_to(prior/'port'))
old=json.loads((prior/'ordinary-swift-tracescope-port.argv.json').read_text())
assert '-emit-object' in old and '-emit-objc-header' in old
base=old[:old.index('-emit-object')]
header=out/'InternalFlutterSwiftCommon.generated-internal-port.h';module=out/'InternalFlutterSwiftCommon.header-only-port.swiftmodule'
# Flutter's original driver emits module+header with a bridging header. Swift
# upstream ModuleContentsWriter defaults to internal declarations for this
# mixed-target case, but our separate source port imports a real Clang module
# and not a fake implicit bridging header. Explicit compiler internal visibility
# requests exactly that access policy for the independently generated header.
cmd=base+['-Xfrontend','-emit-clang-header-min-access','-Xfrontend','internal','-emit-module','-emit-module-path',str(module),'-emit-objc-header','-emit-objc-header-path',str(header),str(out/'port/Tracing+TraceScope.swift')]
(out/'header-only.argv.json').write_text(json.dumps(cmd,indent=2)+'\n')
q=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
(out/'header-only.log').write_bytes(q.stdout)
print('HEADER_ONLY_EXIT',q.returncode,flush=True)
print('\n'.join(q.stdout.decode(errors='replace').splitlines()[-70:]),flush=True)
for file,digest in native.items():assert sha(out/file)==digest
e={'header_only_exit':q.returncode,'native_source_rebuilt':False,'native_preserved':native,'canonical_credit':0,'actual_device_runtime_verified':False,'header_setting':'-Xfrontend -emit-clang-header-min-access -Xfrontend internal','profile':'actual separate source-port compiler-generated internal header, not complete original Flutter common module'}
if q.returncode==0:
 assert header.is_file() and module.is_file()
 t=header.read_text(errors='replace')
 cls=re.search(r'@interface\s+FlutterTraceScope\b[^\n]*',t)
 selector=re.search(r'-\s*\(void\)\s*end\b[^\n]*',t)
 assert cls and selector,(t[-2000:],len(t))
 e.update(header_sha256=sha(header),header_bytes=header.stat().st_size,generated_class=cls.group(0),generated_end_selector=selector.group(0),module_sha256=sha(module),module_bytes=module.stat().st_size)
 (out/'header-class-evidence.txt').write_text(cls.group(0)+'\n'+selector.group(0)+'\n')
(out/'header-only-summary.json').write_text(json.dumps(e,indent=2)+'\n')
print('TRACE_ACTUAL_INTERNAL_HEADER',json.dumps(e),flush=True)
