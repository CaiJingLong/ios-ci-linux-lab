import concurrent.futures, hashlib, json, pathlib, re, shutil, struct, subprocess, sys
w,o,sdk=map(pathlib.Path,sys.argv[1:]); swift=w/"swift"; llvm=w/"llvm"
def run(args,**kw): return subprocess.run([str(x) for x in args],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**kw)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p): return run(["git","hash-object",p],check=True).stdout.strip()
base=swift/"stdlib/toolchain/Compatibility56"; td=swift/"stdlib/toolchain/CompatibilityThreading"
assert blob(base/"CMakeLists.txt")=="a1a55abd56c5da86940dd50956736a735aae6de7"
assert blob(td/"CMakeLists.txt")=="7f2fa7dc062f7442d7076c9c62c6c2d05f589418"
assert blob(base/"Overrides.cpp")=="f30d16eadebe668499e2a6c4a3a4a59d84bce75f"
sources=[base/p for p in re.findall(r"^\s*([A-Za-z/0-9]+\.cpp)$",(base/"CMakeLists.txt").read_text(),re.M)]
thread=[swift/p for p in re.findall(r'"\$\{SWIFT_SOURCE_DIR\}/([^"\n]+\.cpp)"',(td/"CMakeLists.txt").read_text())]
assert len(sources)==11 and len(thread)==4
assert 'INCORPORATE_OBJECT_LIBRARIES swiftCompatibilityThreading' in (base/"CMakeLists.txt").read_text()
# Actual upstream templates, configure for an explicit public target profile. No
# SDK headers, no private ABI declarations, no source changes or fake providers.
gen=w/"generated"; (gen/"swift/Runtime").mkdir(parents=True)
assert blob(swift/"include/swift/Runtime/CMakeConfig.h.in")=="187cad30743873dd6d7c14b3fe3dc25063f75c8e"
config=w/"configure.cmake"
config.write_text('set(SWIFT_VERSION_MAJOR 6)\nset(SWIFT_VERSION_MINOR 4)\nconfigure_file("'+str(swift/"include/swift/Runtime/CMakeConfig.h.in")+'" "'+str(gen/"swift/Runtime/CMakeConfig.h")+'" @ONLY)\n')
# Upstream libc++ compiler-independent config template, explicit public Apple-compatible settings.
# The target matches this consumer's iOS15 min, not Apple's full binary toolchain.
cfg={"_LIBCPP_ABI_VERSION":1,"_LIBCPP_ABI_NAMESPACE":"__1","_LIBCPP_HAS_THREADS":1,"_LIBCPP_HAS_MONOTONIC_CLOCK":1,"_LIBCPP_HAS_TERMINAL":1,"_LIBCPP_HAS_FILESYSTEM":1,"_LIBCPP_HAS_RANDOM_DEVICE":1,"_LIBCPP_HAS_LOCALIZATION":1,"_LIBCPP_HAS_UNICODE":1,"_LIBCPP_HAS_WIDE_CHARACTERS":1,"_LIBCPP_HAS_TIME_ZONE_DATABASE":1,"_LIBCPP_HAS_VENDOR_AVAILABILITY_ANNOTATIONS":1,"_LIBCPP_PSTL_BACKEND_LIBDISPATCH":1,"_LIBCPP_HARDENING_MODE_DEFAULT":"_LIBCPP_HARDENING_MODE_NONE"}
with config.open("a") as f:
    for k,v in cfg.items():f.write(f'set({k} "{v}")\n')
    f.write('configure_file("'+str(llvm/"libcxx/include/__config_site.in")+'" "'+str(gen/"__config_site")+'" @ONLY)\n')
run(["cmake","-P",config],check=True)
assert blob(llvm/"libcxx/vendor/llvm/default_assertion_handler.in")=="d352405e905b55b1b6df39c1554ad749fdffd6f1"
shutil.copyfile(llvm/"libcxx/vendor/llvm/default_assertion_handler.in",gen/"__assertion_handler")
assert re.search(r"^#define\s+_POSIX_THREADS\s+200112L", (o/"public-Apple-Libc-unistd.h").read_text(), re.M)
assert (sdk/"usr/include/pthread.h").is_file()
(o/"configuration.cmake.txt").write_text(config.read_text())
(o/"public-libcxx-config.txt").write_text((gen/"__config_site").read_text())
(o/"swift-cmake-config.txt").write_text((gen/"swift/Runtime/CMakeConfig.h").read_text())

# Exact historical compatibility-header dedup; preserve single original layout.
prev=(w/"prior-adapter.py").read_text()
old="typedef union { char __mbstate8[128]; long long _mbstateL; } __mbstate_t;\ntypedef __mbstate_t mbstate_t;"
assert "return s.replace(old,'#include <sys/_types/_mbstate_t.h>')" in prev
wchar=sdk/"usr/include/wchar.h"; text=wchar.read_text()
assert text.count(old)==1
wchar.write_text(text.replace(old,"#include <sys/_types/_mbstate_t.h>"))
(o/"wchar-after.h").write_text(wchar.read_text())
# Public, pinned libpthread's opaque types and declared operations, not a local implementation.
# Use exact LP64 definitions and retain otherwise unchanged public compatibility declarations.
pt=(o/"public-apple-pthread_types.h").read_text()
ph=(o/"public-apple-pthread.h").read_text()
pi=(o/"public-apple-pthread_impl.h").read_text()
lp64=pt.split("#if defined(__LP64__)",1)[1].split("#else",1)[0]
extract=[]
for name in ("RWLOCK","RWLOCKATTR"):
    extract.append(re.search(r"^#define __PTHREAD_"+name+r"_SIZE__\s+\d+",lp64,re.M).group())
for suffix in ("rwlock_t","rwlockattr_t"):
    extract.append(re.search(r"struct _opaque_pthread_"+suffix+r"\s*\{.*?\};",pt,re.S).group())
    extract.append(re.search(r"typedef struct _opaque_pthread_"+suffix+r" __darwin_pthread_"+suffix+r";",pt).group())
    extract.append("typedef __darwin_pthread_"+suffix+" pthread_"+suffix+";")
extract.append(re.search(r"^#define _PTHREAD_RWLOCK_SIG_init\s+\S+",pi,re.M).group())
extract.append(re.search(r"^#define PTHREAD_RWLOCK_INITIALIZER\s+.*$",ph,re.M).group())
declarations=re.findall(r"^int pthread_rwlock(?:attr)?_[a-z_]+\([^;]*?;",ph,re.M|re.S)
assert len(declarations)>=7 and all(";" in x for x in declarations)
cdefs=(o/"public-xnu-cdefs.h").read_text()
iphone=cdefs.split("#ifdef XNU_PLATFORM_iPhoneOS",1)[1].split("#endif /* XNU_PLATFORM_iPhoneOS */",1)[0]
assert re.search(r"^#define __DARWIN_ONLY_UNIX_CONFORMANCE\s+1",iphone,re.M)
assert re.search(r"#\s*define __DARWIN_SUF_UNIX03\s+/\* nothing \*/",cdefs)
assert re.search(r'#define __DARWIN_ALIAS\(sym\)\s+__asm\("_" __STRING\(sym\) __DARWIN_SUF_UNIX03\)',cdefs)
# The exact upstream iPhoneOS branch has an empty UNIX03 suffix. Expand only
# these actual rwlock declaration aliases to their real unsuffixed Mach-O imports.
declarations=[re.sub(r"__DARWIN_ALIAS\((pthread_rwlock_[a-z_]+)\)",lambda m:'__asm("_'+m[1]+'")',decl) for decl in declarations]
assert not any("__DARWIN_ALIAS" in decl for decl in declarations)
extract+=['#ifdef __cplusplus','extern "C" {','#endif',*declarations,'#ifdef __cplusplus','}','#endif']
patch="\n#ifndef SWIFT56_PUBLIC_PTHREAD_RWLOCK_PROFILE\n#define SWIFT56_PUBLIC_PTHREAD_RWLOCK_PROFILE\n"+"\n".join(extract)+"\n#endif\n"
pthread=sdk/"usr/include/pthread.h"; old_pt=pthread.read_text()
assert "pthread_rwlock_t" not in old_pt and "PTHREAD_RWLOCK_INITIALIZER" not in old_pt
pthread.write_text(old_pt+patch)
(o/"public-rwlock-declarations-only.h").write_text(patch)
# Real ABI check: expected LP64 type sizes derive from exact upstream opaque struct lengths + long signature.
abi=w/"public-pthread-abi-check.cpp"
abi.write_text('#include <pthread.h>\nstatic_assert(sizeof(pthread_rwlock_t)==200);\nstatic_assert(alignof(pthread_rwlock_t)==8);\nstatic_assert(sizeof(pthread_rwlockattr_t)==24);\nstatic_assert(sizeof(pthread_mutex_t)==64);\nstatic_assert(sizeof(pthread_cond_t)==48);\nstatic_assert(alignof(pthread_mutex_t)==8);\nstatic_assert(alignof(pthread_cond_t)==8);\n')
assert blob(swift/"stdlib/CMakeLists.txt")=="4b44f5eb6e919896845146c692eea2204fa97c1a"
assert blob(swift/"stdlib/include/llvm/Support/Compiler.h")=="86534d2b4ff4257a23f9f8089a8c819f9c43f439"
assert blob(swift/"stdlib/include/llvm/ADT/StringRef.h")=="f94e7b4ea0083acfc2a29d50aa26220d3ef9b3c4"

clang=w/"toolchain/usr/bin/clang++"; resource=run([clang,"-print-resource-dir"],check=True).stdout.strip()
flags=["-target","arm64-apple-ios15.0","-std=c++17","-O2","-DNDEBUG","-fvisibility=hidden","-fvisibility-inlines-hidden","-DSWIFT_COMPATIBILITY56","-DSWIFT_COMPATIBILITY_LIBRARY=1","-DSWIFT_THREADING_IS_COMPATIBILITY_LIBRARY","-D__STDC_WANT_LIB_EXT1__=1","-ferror-limit=4","-fno-color-diagnostics","-nostdinc","-nostdinc++","-D_POSIX_THREADS=200112L","-DHAVE_PTHREAD_H=1","-isystem",str(gen),"-isystem",str(llvm/"libcxx/include"),"-isystem",str(llvm/"libcxxabi/include"),"-isystem",str(pathlib.Path(resource)/"include"),"-isystem",str(sdk/"usr/include"),"-I",str(swift/"include"),"-I",str(base/"include"),"-I",str(base),"-I",str(swift/"stdlib"),"-I",str(swift/"stdlib/public/SwiftShims"),"-DLLVM_DISABLE_ABI_BREAKING_CHECKS_ENFORCING=1","-I",str(swift/"stdlib/include")]
abi_result=run([clang,*flags,"-fsyntax-only",abi],timeout=60)
(o/"public-pthread-abi-check.log").write_text(abi_result.stdout)
print("PUBLIC_PTHREAD_ABI_CHECK",abi_result.returncode,abi_result.stdout,flush=True)
(o/"profile.json").write_text(json.dumps({"target":"arm64-apple-ios15.0","upstream_default_compat_min":"7.0","profile":"candidate consumer-specific public declarations; not full Xcode toolchain","flags":flags,"swift_source":"51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2","llvm_release_source":"fb5f84d903a3b4e7aea15cd5666598a46f56c833","libcxx_apple_cache_sha256":sha(llvm/"libcxx/cmake/caches/Apple.cmake"),"targets":[{"path":str(p.relative_to(swift)),"blob":blob(p),"sha256":sha(p)} for p in sources+thread]},indent=2))

# Preserve previous active and intentional empty native evidence by exact profile,
# exact source hash and exact retained object bytes. Restore missing source only.
oldprofile=json.loads((w/"prior/profile.json").read_text())
newprofile=json.loads((o/"profile.json").read_text())
assert oldprofile==newprofile, "compile profile mismatch; cannot reuse prior native"
previous=json.loads((w/"prior/summary.json").read_text())
prior_ok={r["path"]:r for r in previous["results"] if r["exit"]==0}
assert len(prior_ok)==14
# The actual original source includes public ASL but no implementation uses it.
# Preserve its exact API/concurrency logic, record source-port-only one-line change.
tasklocal=base/"Concurrency/TaskLocal.cpp"
assert blob(tasklocal)=="ce75279ac717f1ba28997f7c40c7f49531ffcc0e"
before=tasklocal.read_bytes()
assert before.count(b"#include <asl.h>\n")==1
after=before.replace(b"#include <asl.h>\n",b"")
assert not re.search(rb"\b(?:asl|ASL)[A-Za-z_0-9]*\b",after)
tasklocal.write_bytes(after)
diff=run(["git","-C",swift,"diff","--",tasklocal.relative_to(swift)],check=True).stdout
assert [l for l in diff.splitlines() if l.startswith("-") and not l.startswith("---")]==["-#include <asl.h>"]
assert not [l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
(o/"TaskLocal-unused-asl-sourceport.diff").write_text(diff)
tasklocal_provenance={"original_source_sha256":hashlib.sha256(before).hexdigest(),"port_source_sha256":hashlib.sha256(after).hexdigest(),"original_git_blob":"ce75279ac717f1ba28997f7c40c7f49531ffcc0e","modified_source_port":True,"original_source_credit":False,"removed_unused_include":"asl.h"}
(o/"TaskLocal-sourceport.json").write_text(json.dumps(tasklocal_provenance,indent=2))
def native_audit(dst):
    b=dst.read_bytes()
    magic,cpu,sub,filetype,ncmds,sizecmd,flags0,res=struct.unpack_from("<IIIIIIII",b)
    assert magic==0xfeedfacf and cpu==0x0100000c and filetype==1, dst
    off=32; platform=None; minos=None; syms=None; sections=[]
    for i in range(ncmds):
        cmd,sz=struct.unpack_from("<II",b,off)
        if cmd==0x32: platform,minos=struct.unpack_from("<II",b,off+8)
        if cmd==0x25: platform=2; minos=struct.unpack_from("<I",b,off+8)[0]
        if cmd==2: syms=struct.unpack_from("<IIII",b,off+8)
        if cmd==0x19:
            ns=struct.unpack_from("<I",b,off+64)[0]
            for j in range(ns): sections.append(b[off+72+80*j:off+88+80*j].split(b"\0",1)[0].decode())
        off+=sz
    assert platform==2 and minos==0xf0000, (dst,platform,minos)
    undefined=[]; defined=[]
    if syms:
        so,n,stroff,strsize=syms
        for i in range(n):
            strx,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
            if t&1 and not t&0xe0:
                end=b.find(b"\0",stroff+strx,stroff+strsize)
                name=b[stroff+strx:end].decode(errors="replace")
                (undefined if t&0xe==0 else defined).append(name)
    return {"platform":platform,"minos":minos,"undefined":sorted(set(undefined)),"defined":sorted(set(defined)),"sections":sections}

objects=o/"native"; objects.mkdir()
def try_one(p):
    tag=str(p.relative_to(swift)).replace("/","_")
    dst=objects/(tag+".o")
    path=str(p.relative_to(swift))
    if path in prior_ok:
        old=prior_ok[path]; old_object=w/"prior/native"/(tag+".o")
        assert sha(old_object)==old["native_sha256"]
        shutil.copyfile(old_object,dst)
        audit=native_audit(dst)
        if p.name=="MutexPThread.cpp":
            must={"_pthread_rwlock_init","_pthread_rwlock_destroy","_pthread_rwlock_rdlock","_pthread_rwlock_wrlock","_pthread_rwlock_unlock"}
            assert must<=set(audit["undefined"]),audit
            assert not any("UNIX2003" in x for x in audit["undefined"])
        result=old|{"reused_verified_previous":True,"native_audit":audit}
        print("REUSED_NATIVE",json.dumps(result),flush=True);return result
    args=[clang,*flags,"-c",p,"-o",dst]
    r=run(args,timeout=120)
    (o/(tag+".log")).write_text(r.stdout)
    (o/(tag+".argv.json")).write_text(json.dumps([str(a) for a in args]))
    result={"path":str(p.relative_to(swift)),"exit":r.returncode,"first_errors":[l for l in r.stdout.splitlines() if "error:" in l][:4]}
    if r.returncode==0:
        assert dst.read_bytes()[:4]==b"\xcf\xfa\xed\xfe",p
        result["native_sha256"]=sha(dst)
        result["native_audit"]=native_audit(dst)
        if p.name=="TaskLocal.cpp":
            assert not any(re.search(r"\basl_|_asl_",x,re.I) for x in result["native_audit"]["undefined"]+result["native_audit"]["defined"])
            result.update(tasklocal_provenance)
        if (w/"toolchain/usr/bin/llvm-nm").exists():
            nm=run([w/"toolchain/usr/bin/llvm-nm","-a",dst],check=True)
            (o/(tag+".nm")).write_text(nm.stdout)
    print(json.dumps(result),flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(try_one,sources+thread))
summary={"represented":len(results),"compiled_this_run":sum(not r.get("reused_verified_previous") for r in results),"reused":sum(bool(r.get("reused_verified_previous")) for r in results),"passed":sum(r["exit"]==0 for r in results),"results":results,"genuine_full_archive":False}
if abi_result.returncode==0 and summary["passed"]==15 and not any(r.get("native_sha256")=="ce1b09138d710fbb43d53960bca9c7322f6d2f4a2c6b464ab9c241e3daa7fa1c" and r["path"] in [str(p.relative_to(swift)) for p in sources if p.name!="AsyncLet.cpp"] for r in results):
    # Even all compiled only becomes a verified source closure if target members
    # and hook tables/actual runtime imports can be independently examined.
    ar=w/"toolchain/usr/bin/llvm-ar"
    if ar.exists():
        archive=o/"libswiftCompatibility56-candidate.a"
        run([ar,"rcs",archive,*sorted(objects.glob("*.o"))],check=True)
        summary["archive_sha256"]=sha(archive)
        members=run([ar,"t",archive],check=True).stdout.splitlines()
        assert len(members)==15 and set(members)=={p.name for p in objects.glob("*.o")}
        for member in members:
            got=subprocess.check_output([str(ar),"p",str(archive),member])
            assert hashlib.sha256(got).hexdigest()==sha(objects/member)
        override=next(r for r in results if r["path"].endswith("/Overrides.cpp"))["native_audit"]
        assert {"__s_async_hook","__swift56_hooks"}<=set(override["sections"])
        assert {"_Swift56ConcurrencyOverrides","_Swift56RuntimeOverrides","__swift_FORCE_LOAD_$_swiftCompatibility56"}<=set(override["defined"])
        defined=set().union(*(set(r["native_audit"]["defined"]) for r in results))
        undefined=set().union(*(set(r["native_audit"]["undefined"]) for r in results))
        external=sorted(undefined-defined)
        summary["actual_archive_member_count"]=len(members)
        summary["real_hook_sections"]=override["sections"]
        summary["external_unresolved_imports"]=external
        summary["actual_internal_resolved"]=len(undefined&defined)
        summary["genuine_full_archive_candidate"]=True
(o/"summary.json").write_text(json.dumps(summary,indent=2))
print("ACTUAL_COMPATIBILITY56_SOURCE_GROUP",json.dumps(summary),flush=True)
sys.exit(0 if summary.get("genuine_full_archive_candidate") else 1)
