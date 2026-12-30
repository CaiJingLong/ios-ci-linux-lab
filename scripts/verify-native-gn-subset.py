#!/usr/bin/env python3
"""Build all actual GN-generated FML and Impeller geometry C++ object targets."""
import pathlib,sys,subprocess,concurrent.futures,re,hashlib,json,shutil
build,clang,out=map(pathlib.Path,sys.argv[1:4])
out.mkdir(parents=True,exist_ok=True)
targets=[]
for p in [build/'obj/flutter/fml/fml.ninja',build/'obj/flutter/impeller/geometry/geometry.ninja']:
 targets+=re.findall(r'^build ([^:]+\.o): cxx ',p.read_text(),re.M)
assert len(targets)==69,len(targets)
with (out/'ninja-native.log').open('w') as log:
 result=subprocess.run(['ninja','-C',str(build),'-j4','-k','0',*targets],stdout=log,stderr=subprocess.STDOUT,timeout=300)
def verify(t):
 p=build/t
 if not p.is_file(): return {'object':t,'result':'missing'}
 b=p.read_bytes()
 # Exact compiler parses the LTO bitcode. Werror explicitly rejects changing
 # a mismatched target triple during IR reading.
 r=subprocess.run([str(clang),'-target','arm64-apple-ios15.0','-Werror=override-module','-S','-emit-llvm','-x','ir',str(p),'-o','-'],capture_output=True,text=True)
 if r.returncode or 'target triple = "arm64-apple-ios15.0.0"' not in r.stdout:
    return {'object':t,'result':'invalid-target','error':r.stderr}
 dest=out/'objects'/t
 dest.parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(p,dest)
 return {'object':t,'result':'verified-iphoneos-arm64-lto','sha256':hashlib.sha256(b).hexdigest(),'triple':'arm64-apple-ios15.0.0'}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 results=list(pool.map(verify,targets))
(out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
ok=[r for r in results if r['result']=='verified-iphoneos-arm64-lto']
print('UPSTREAM_NINJA_NATIVE_LTO_OBJECTS',len(ok),'/',len(targets))
print('FML:',sum('/fml/' in r['object'] for r in ok),'Impeller geometry:',sum('/geometry/' in r['object'] for r in ok))
sys.exit(0 if len(ok)==len(targets) and result.returncode==0 else 1)
