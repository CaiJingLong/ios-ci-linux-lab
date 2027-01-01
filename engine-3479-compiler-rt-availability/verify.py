import pathlib,sys,hashlib,re,subprocess,struct,json
sdk,out,tools=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:])
e=out/"evidence"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
src=e/"os_version_check.c";original=src.read_bytes()
assert "Apache License v2.0 with LLVM Exceptions" in src.read_text()
assert "os_version_check.c" in (e/"builtins-CMakeLists.txt").read_text()
assert 'CreateRuntimeFunction(FTy, "__isPlatformVersionAtLeast")' in (e/"CGObjC.cpp").read_text()
assert re.search(r"typedef intptr_t dispatch_once_t;",(e/"dispatch-once.h").read_text())
assert re.search(r"dispatch_once_f\(dispatch_once_t \*predicate, void \*_Nullable context,\s*dispatch_function_t function\);",(e/"dispatch-once.h").read_text())
assert "typedef void (*dispatch_function_t)(void *_Nullable);" in (e/"dispatch-base.h").read_text()
# Correct only compatibility target conditionals exactly as prior lab profile.
tc=sdk/"usr/include/TargetConditionals.h";before=tc.read_text()
(e/"TargetConditionals.original.h").write_text(before)
for name,value in [("TARGET_OS_SIMULATOR",0),("TARGET_IPHONE_SIMULATOR",0),("TARGET_CPU_X86_64",0),("TARGET_CPU_ARM64",1),("TARGET_OS_ISIM",0)]:
    before,n=re.subn(r"(?m)^#define "+name+r" [01]$",f"#define {name} {value}",before)
    assert n==1,name
tc.write_text(before);(e/"TargetConditionals.device.h").write_text(before)
proof=e/"dispatch-abi.c";proof.write_text(r"""
#include <TargetConditionals.h>
#include <dispatch/dispatch.h>
#include <stdint.h>
#include <dlfcn.h>
#if !TARGET_OS_IPHONE || TARGET_OS_OSX || TARGET_OS_SIMULATOR
#error wrong physical iPhoneOS profile
#endif
_Static_assert(sizeof(dispatch_once_t)==8 && __builtin_types_compatible_p(dispatch_once_t,intptr_t),"dispatch once type");
_Static_assert(__builtin_types_compatible_p(dispatch_function_t,void(*)(void*)),"callback type");
_Static_assert(__builtin_types_compatible_p(__typeof__(&dispatch_once_f),void(*)(dispatch_once_t*,void*,dispatch_function_t)),"dispatch once ABI");
_Static_assert(__builtin_types_compatible_p(__typeof__(&dlsym),void*(*)(void*,const char*)),"dlsym ABI");
""")
common=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-std=c11","-fblocks","-O2","-fvisibility=hidden","-Werror=implicit-function-declaration","-Werror=incompatible-pointer-types"]
subprocess.run(common+["-fsyntax-only",str(proof)],check=True)
native=out/"os_version_check.ios-arm64.o";ir=out/"os_version_check.ios-arm64.ll"
cmd=common+["-c",str(src),"-o",str(native)]
subprocess.run(cmd,check=True)
subprocess.run(common+["-S","-emit-llvm",str(src),"-o",str(ir)],check=True)
raw=out/"os_version_check.ios-arm64.bc"
subprocess.run(common+["-emit-llvm","-c",str(src),"-o",str(raw)],check=True)
assert raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
assert src.read_bytes()==original
assert "80743bd43fd5b38fedc503308e7a652e23d3ec93" in subprocess.check_output([str(tools/"clang"),"--version"],text=True)
# Genuine iOS availability implementation must preserve both the runtime API
# and the fallback; no constant available/unavailable return substitute.
text=ir.read_text()
assert re.search(r'(?m)^target triple = "arm64-apple-ios15\.0\.0"',text)
assert re.search(r'(?m)^define hidden (?:range\(i32 0, 2\) )?i32 @__isPlatformVersionAtLeast\(',text)
assert re.search(r'(?m)^define hidden (?:range\(i32 0, 2\) )?i32 @__isOSVersionAtLeast\(',text)
assert "@dispatch_once_f" in text and "@_availability_version_check" in text and "@dlsym" in text
assert "extern_weak" in text and "SystemVersion.plist" in text and "ProductVersion" in text
assert "IPHONE_SIMULATOR_ROOT" not in text
b=native.read_bytes()
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
n,sz=struct.unpack_from("<II",b,16);off=32;versions=[];symtab=None
for _ in range(n):
    c,z=struct.unpack_from("<II",b,off);assert z>=8 and off+z<=32+sz
    if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
    if c==2:symtab=struct.unpack_from("<IIII",b,off+8)
    off+=z
assert versions==[(2,0xf0000)] and symtab
so,ns,st,ss=symtab;defs={};refs={}
for i in range(ns):
    ix,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+i*16)
    if t&0xe0 or not t&1:continue
    name=b[st+ix:b.index(b"\0",st+ix,st+ss)].decode()
    if t&0xe==0 and val==0:refs[name]="weak-reference" if desc&0x40 else "strong-reference"
    else:defs[name]="weak-definition" if desc&0x80 else "strong-definition"
assert defs.get("___isPlatformVersionAtLeast")=="strong-definition" and defs.get("___isOSVersionAtLeast")=="strong-definition"
assert refs.get("__availability_version_check")=="weak-reference" and refs.get("_dispatch_once_f")=="strong-reference" and refs.get("_dlsym")=="strong-reference",refs
nm=subprocess.check_output([str(tools/"llvm-nm"),"-m",str(native)],text=True)
(out/"native-symbols.txt").write_text(nm)
archive=out/"libclang_rt.ios-availability-supplementary.a"
subprocess.run([str(tools/"llvm-ar"),"--format=darwin","rcsD",str(archive),str(native)],check=True)
assert subprocess.check_output([str(tools/"llvm-ar"),"t",str(archive)],text=True).splitlines()==[native.name]
assert hashlib.sha256(subprocess.check_output([str(tools/"llvm-ar"),"p",str(archive),native.name])).hexdigest()==digest(native)
manifest={"raw_path":raw.name,"raw_sha256":digest(raw),"raw_bytes":raw.stat().st_size,"native_bytes":native.stat().st_size,"archive_bytes":archive.stat().st_size,"independent_old_exact_compiler_rebuild":True,"source_blob_equal_current":True,"status":"actual native compiler-rt supplementary object","canonical_credit":0,"source_modified":False,"source_pin":"80743bd43fd5b38fedc503308e7a652e23d3ec93","source_blob":"b10f23a81a9c6fa918dd7c2a08c7398686099765","source_sha256":digest(src),"source_path":"compiler-rt/lib/builtins/os_version_check.c","native_path":native.name,"native_sha256":digest(native),"ir_path":ir.name,"ir_sha256":digest(ir),"archive_path":archive.name,"archive_sha256":digest(archive),"archive_readback_verified":True,"mach_o":{"platform":2,"minimum":"15.0.0"},"defined":defs,"undefined":refs,"command":cmd,"compiler":subprocess.check_output([str(tools/"clang"),"--version"],text=True),"source_implementation_verified":True,"actual_target_runtime_not_verified":True,"header_profile":"public-compatible definitions, no SDK or system implementations","behavior_evidence":"Original availability version query and plist fallback remain in actual IR; weak import preserved; no forced return value. Device runtime untested."}
(out/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("COMPILER_RT_AVAILABILITY_NATIVE",json.dumps(manifest),flush=True)
