#!/usr/bin/env bash
# Exploratory alternative only: Scion emits MTLB containers for its own AIR-to-
# SPIR-V translator. They are NOT proven Apple GPU / iPhoneOS Metal libraries.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/scion-metal-probe"
out="$root/lab-output/engine-scion-metal"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
case "$(uname -m)" in
  x86_64) host=x86_64; sha=5025db12a9e608f5d7a13027619fb6cddcee4284531feb949803c2db803180da ;;
  aarch64) host=aarch64; sha=17a737175228a4577a8e670d5d9a664225ac71b30c4418abd132baf329d62a5c ;;
  *) exit 2 ;;
esac
version=0.6.3
archive="scion-$version-linux-$host.tar.xz"
curl -fLsS --retry 2 --max-time 120 "https://github.com/inigo99/scion/releases/download/v$version/$archive" -o "$work/$archive"
echo "$sha  $work/$archive" | sha256sum -c
tar -xJf "$work/$archive" -C "$work"
lib="$work/scion-$version-linux-$host/scion-msl.so"
test -s "$lib"
file "$lib"
ldd "$lib" | tee "$out/library-dependencies.txt"
! grep -F 'not found' "$out/library-dependencies.txt"
# Use the exact same source-derived MSL as the engine shader experiment.
python3 - "$lib" "$root/lab-output/engine-source-shaders/compiled" "$out" <<'PY'
import ctypes as C, pathlib, sys, json, struct, hashlib, re
lib,src,out=map(pathlib.Path,sys.argv[1:])
sc=C.CDLL(str(lib))
sc.mw_msl_version.restype=C.c_char_p
sc.mw_msl_compile.argtypes=[C.c_char_p,C.c_char_p,C.POINTER(C.c_size_t),C.c_char_p,C.c_size_t]
sc.mw_msl_compile.restype=C.c_void_p
sc.mw_msl_free.argtypes=[C.c_void_p]
sc.mw_msl_free.restype=None
print('Scion MSL compiler:',sc.mw_msl_version().decode())
llvm=C.CDLL('libLLVM.so.20.1')
llvm.LLVMCreateMemoryBufferWithMemoryRangeCopy.argtypes=[C.c_char_p,C.c_size_t,C.c_char_p]
llvm.LLVMCreateMemoryBufferWithMemoryRangeCopy.restype=C.c_void_p
llvm.LLVMParseBitcode2.argtypes=[C.c_void_p,C.POINTER(C.c_void_p)]
llvm.LLVMParseBitcode2.restype=C.c_int
llvm.LLVMGetTarget.argtypes=[C.c_void_p]
llvm.LLVMGetTarget.restype=C.c_char_p
llvm.LLVMPrintModuleToString.argtypes=[C.c_void_p]
llvm.LLVMPrintModuleToString.restype=C.c_void_p
for name in ['LLVMDisposeMessage','LLVMDisposeModule','LLVMDisposeMemoryBuffer']:
    getattr(llvm,name).argtypes=[C.c_void_p]
    getattr(llvm,name).restype=None
files=sorted(src.rglob('*.metal'))
assert len(files)==64,len(files)
results=[]
for f in files:
    rel=f.relative_to(src)
    size=C.c_size_t()
    diag=C.create_string_buffer(65536)
    ptr=sc.mw_msl_compile(f.read_bytes(),b'',C.byref(size),diag,len(diag))
    if not ptr:
        results.append(dict(shader=str(rel),result='compile-failed',diagnostic=diag.value.decode(errors='replace')))
        print('FAILED',rel,diag.value.decode(errors='replace'))
        continue
    b=C.string_at(ptr,size.value);sc.mw_msl_free(ptr)
    assert b[:4]==b'MTLB' and len(b)>=88
    total=struct.unpack_from('<Q',b,16)[0]
    offset,length=struct.unpack_from('<QQ',b,72)
    assert total==len(b) and offset+length==len(b)
    bc=b[offset:offset+length];assert bc[:4]==b'BC\xc0\xde'
    buf=llvm.LLVMCreateMemoryBufferWithMemoryRangeCopy(bc,len(bc),b'scion-shader')
    mod=C.c_void_p()
    assert llvm.LLVMParseBitcode2(buf,C.byref(mod))==0
    triple=llvm.LLVMGetTarget(mod).decode()
    ir_ptr=llvm.LLVMPrintModuleToString(mod)
    ir=C.string_at(ir_ptr).decode()
    stages=re.findall(r'^!air\.(vertex|fragment|kernel) = ',ir,re.M)
    assert stages,rel
    llvm.LLVMDisposeMessage(ir_ptr);llvm.LLVMDisposeModule(mod);llvm.LLVMDisposeMemoryBuffer(buf)
    dest=out/'experimental'/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.with_suffix('.candidate.metallib').write_bytes(b)
    dest.with_suffix('.llvm-ir.txt').write_text(ir)
    results.append(dict(shader=str(rel),result='structural-container-and-bitcode-ok',triple=triple,
                        stage=stages,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
                        apple_device_compatibility='NOT VERIFIED'))
    print('CONTAINER',rel,'LLVM triple:',triple,'stage:',stages,'bytes:',len(b))
(out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
passing=[r for r in results if r['result']=='structural-container-and-bitcode-ok']
triples=sorted({r['triple'] for r in passing})
print('SCION STRUCTURAL METALLIB CONTAINERS',len(passing),'/',len(files),'target triples=',triples)
print('NOT APPLE-VALIDATED METAL LIBRARIES; no real iPhone load, no shader library link, no engine framework')
assert len(passing)==len(files)
PY
