import concurrent.futures, hashlib, json, pathlib, re, shutil, subprocess, sys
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
clang=w/"toolchain/usr/bin/clang++"; resource=run([clang,"-print-resource-dir"],check=True).stdout.strip()
flags=["-target","arm64-apple-ios15.0","-std=c++17","-O2","-DNDEBUG","-fvisibility=hidden","-fvisibility-inlines-hidden","-DSWIFT_COMPATIBILITY56","-DSWIFT_COMPATIBILITY_LIBRARY=1","-DSWIFT_THREADING_IS_COMPATIBILITY_LIBRARY","-D__STDC_WANT_LIB_EXT1__=1","-ferror-limit=4","-fno-color-diagnostics","-nostdinc","-nostdinc++","-D_POSIX_THREADS=200112L","-DHAVE_PTHREAD_H=1","-isystem",str(gen),"-isystem",str(llvm/"libcxx/include"),"-isystem",str(llvm/"libcxxabi/include"),"-isystem",str(pathlib.Path(resource)/"include"),"-isystem",str(sdk/"usr/include"),"-I",str(swift/"include"),"-I",str(base/"include"),"-I",str(base),"-I",str(swift/"stdlib"),"-I",str(swift/"stdlib/public/SwiftShims"),"-I",str(llvm/"llvm/include")]
(o/"profile.json").write_text(json.dumps({"target":"arm64-apple-ios15.0","upstream_default_compat_min":"7.0","profile":"candidate consumer-specific public declarations; not full Xcode toolchain","flags":flags,"swift_source":"51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2","llvm_release_source":"fb5f84d903a3b4e7aea15cd5666598a46f56c833","libcxx_apple_cache_sha256":sha(llvm/"libcxx/cmake/caches/Apple.cmake"),"targets":[{"path":str(p.relative_to(swift)),"blob":blob(p),"sha256":sha(p)} for p in sources+thread]},indent=2))
objects=o/"native"; objects.mkdir()
def try_one(p):
    tag=str(p.relative_to(swift)).replace("/","_")
    dst=objects/(tag+".o")
    args=[clang,*flags,"-c",p,"-o",dst]
    r=run(args,timeout=120)
    (o/(tag+".log")).write_text(r.stdout)
    (o/(tag+".argv.json")).write_text(json.dumps([str(a) for a in args]))
    result={"path":str(p.relative_to(swift)),"exit":r.returncode,"first_errors":[l for l in r.stdout.splitlines() if "error:" in l][:4]}
    if r.returncode==0:
        assert dst.read_bytes()[:4]==b"\xcf\xfa\xed\xfe",p
        result["native_sha256"]=sha(dst)
        if (w/"toolchain/usr/bin/llvm-nm").exists():
            nm=run([w/"toolchain/usr/bin/llvm-nm","-a",dst],check=True)
            (o/(tag+".nm")).write_text(nm.stdout)
    print(json.dumps(result),flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(try_one,sources+thread))
summary={"attempted":len(results),"passed":sum(r["exit"]==0 for r in results),"results":results,"genuine_full_archive":False}
if summary["passed"]==15 and not any(r.get("native_sha256")=="ce1b09138d710fbb43d53960bca9c7322f6d2f4a2c6b464ab9c241e3daa7fa1c" and r["path"] in [str(p.relative_to(swift)) for p in sources if p.name!="AsyncLet.cpp"] for r in results):
    # Even all compiled only becomes a verified source closure if target members
    # and hook tables/actual runtime imports can be independently examined.
    ar=w/"toolchain/usr/bin/llvm-ar"
    if ar.exists():
        archive=o/"libswiftCompatibility56-candidate.a"
        run([ar,"rcs",archive,*sorted(objects.glob("*.o"))],check=True)
        summary["archive_sha256"]=sha(archive)
        summary["genuine_full_archive_candidate"]=True
(o/"summary.json").write_text(json.dumps(summary,indent=2))
print("ACTUAL_COMPATIBILITY56_SOURCE_GROUP",json.dumps(summary),flush=True)
sys.exit(0 if summary.get("genuine_full_archive_candidate") else 1)
