import pathlib,sys,hashlib,re,subprocess,struct,json
out,tools=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:])
e=out/"evidence";src=e/"os_version_check.c"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
native=out/"os_version_check.ios-arm64.o";ir=out/"os_version_check.ios-arm64.ll"
assert digest(native)=="ed7de6759a6870c357e7717a135609d9ac5da3962a47de7c9f3d57f232e4e72d"
assert digest(ir)=="b797cabc776cdd4d44d0d0ae305923943025147464e9ae91ed521a00fccf6325"
assert subprocess.check_output(["git","hash-object",str(src)],text=True).strip()=="b10f23a81a9c6fa918dd7c2a08c7398686099765"
# Genuine iOS availability implementation must preserve both the runtime API
# and the fallback; no constant available/unavailable return substitute.
text=ir.read_text()
assert re.search(r'(?m)^target triple = "arm64-apple-ios15\.0\.0"',text)
assert re.search(r"(?m)^define hidden(?: range\(i32 0, 2\))? i32 @__isPlatformVersionAtLeast\(",text)
assert re.search(r"(?m)^define hidden(?: range\(i32 0, 2\))? i32 @__isOSVersionAtLeast\(",text)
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
manifest={"status":"actual native compiler-rt supplementary object","canonical_credit":0,"source_modified":False,"source_pin":"07d67299a15ce03b053736e2d31a668ee0576987","source_blob":"b10f23a81a9c6fa918dd7c2a08c7398686099765","source_sha256":digest(src),"source_path":"compiler-rt/lib/builtins/os_version_check.c","native_path":native.name,"native_sha256":digest(native),"ir_path":ir.name,"ir_sha256":digest(ir),"archive_path":archive.name,"archive_sha256":digest(archive),"archive_readback_verified":True,"mach_o":{"platform":2,"minimum":"15.0.0"},"defined":defs,"undefined":refs,"original_compile_flags":["-target","arm64-apple-ios15.0","-std=c11","-fblocks","-O2","-fvisibility=hidden","-Werror=implicit-function-declaration","-Werror=incompatible-pointer-types"],"compiler_ir_ident":[l for l in text.splitlines() if "clang version" in l],"artifact_input_id":18326111020,"artifact_input_sha256":"f4930d0351c2e6682a7761db3dab56ea4736d48084f31512de22ceec08c67a3c","no_recompile":True,"source_implementation_verified":True,"actual_target_runtime_not_verified":True,"header_profile":"public-compatible definitions, no SDK or system implementations","behavior_evidence":"Original availability version query and plist fallback remain in actual IR; weak import preserved; no forced return value. Device runtime untested."}
(out/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("COMPILER_RT_AVAILABILITY_NATIVE",json.dumps(manifest),flush=True)
