#!/usr/bin/env python3
"""Recompile exactly one prior old-device TU after one public C-linkage declaration repair."""
import hashlib, json, pathlib, re, shlex, shutil, struct, subprocess, sys, urllib.request, difflib
checkout, build, tools, plan, out = map(pathlib.Path, sys.argv[1:6])
group = sys.argv[6]
specs = {
 "boringssl": ("obj/flutter/third_party/boringssl/src/crypto/bio/boringssl.socket_helper.o", "flutter/third_party/boringssl/src", "c7eb007fd10627f1abb41a3e368b85e24cd20af9", 18381152150, "fcntliiz", "fcntl"),
 "perfetto": ("obj/flutter/third_party/dart/third_party/perfetto/src/src/base/base.pipe.o", "flutter/third_party/dart/third_party/perfetto/src", "13ce0c9e13b0940d2476cd0cff2301708a9a2e2b", 18381586077, "fcntliiz", "fcntl"),
 "dart-io": ("obj/flutter/third_party/dart/runtime/bin/libdart_builtin.file_macos.o", "flutter/third_party/dart", "416e33b0ffaef062a60ec966bb8c82ed2b83f128", 18381045047, "utimesPKcPK7timeval", "utimes"),
 "libcxx": ("obj/flutter/third_party/libcxx/src/filesystem/libcxx.operations.o", "flutter/third_party/libcxx", "bd557f6f764d1e40b62528a13b124ce740624f8f", 18382286410, "utimesPKcPK7timeval", "utimes"),
}
target, source_root, rev, prior_art, encoding, name = specs[group]
old_name = "__Z" + str(len(name)) + encoding
new_name = "_" + name
src = checkout / "engine/src"
work = src.parents[2]
sdk = work / "isim-0.36.0-linux-x86_64/sdk"
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def blob(data):
    return hashlib.sha1(("blob " + str(len(data)) + "\0").encode()+data).hexdigest()
def git(*args):
    return subprocess.check_output(["git", *map(str,args)], text=True).strip()
def fetch_pub(path, expected_blob, filename):
    url = "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/" + path
    with urllib.request.urlopen(url, timeout=30) as r:
        data=r.read(1000000)
    assert blob(data)==expected_blob, (path, blob(data))
    (out/filename).write_bytes(data)
    return data.decode()
def run(argv, label, cwd=build, timeout=180):
    result=subprocess.run(list(map(str,argv)),cwd=cwd,capture_output=True,text=True,timeout=timeout)
    (out/(label+".log")).write_text(result.stdout+result.stderr)
    if result.returncode:
        print(label,result.returncode,result.stdout,result.stderr,flush=True)
        raise RuntimeError(label)
    return result.stdout+result.stderr
def nm(file,kind):
    flags=("--undefined-only" if kind=="undefined" else "--defined-only")
    return subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flags,"--format=posix",str(file)],text=True).splitlines()
def names(lines):
    return {x.split()[0] for x in lines if x.split()}
def native_meta(path):
    b=path.read_bytes()
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
    off=32; plats=[]
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        c,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
        if c==0x32:plats.append(struct.unpack_from("<II",b,off+8))
        off+=n
    assert plats==[(2,0xf0000)],plats
    return plats
assert sha(tools/"clang")=="a50ded9e62bb90048748f46106e31bf57f3e5262c5ab93134db9d8f082e89c4b"
ledger=json.loads((plan/"ordered-target-ledger.json").read_text())
prior=[r for r in ledger if r["target"]==target]
assert len(prior)==1 and prior[0]["artifact"]==prior_art
prior=prior[0]
assert old_name in names(prior["undefined_symbols"]), (old_name,prior["undefined_symbols"])
assert old_name not in names(prior["defined_symbols"])
graph=json.loads((plan/"ordered-link-object-census.json").read_text())
row=[r for r in graph if r["target"]==target]
assert len(row)==1 and row[0]["rule"]=="cxx" and row[0]["scope"]=="device-object"
row=row[0]
hist="/home/runner/work/_temp/engine-3479-pure-linux"
matches=[]
for line in (plan/"ninja-commands.txt").read_text().splitlines():
    try: a=shlex.split(line)
    except ValueError:continue
    if "-c" in a and "-o" in a and a[a.index("-o")+1]==target:matches.append(a)
assert matches and all(x==matches[0] for x in matches)
historical=matches[0]
assert historical[0]==hist+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++"
driver=[x.replace(hist,str(work)) for x in historical]
assert [x.replace(str(work),hist) for x in driver]==historical
assert driver[0]==str(tools/"clang++") and driver[driver.index("-target")+1]=="arm64-apple-ios15.0"
assert "-stdlib=libc++" in driver and "-nostdinc++" in driver
assert row["original_inputs"]["explicit"]==[driver[driver.index("-c")+1]]
source=(build/driver[driver.index("-c")+1]).resolve()
source_repo=src/source_root
assert source.is_relative_to(source_repo)
rel=str(source.relative_to(source_repo))
assert git("-C",source_repo,"rev-parse","HEAD")==rev
assert git("-C",source_repo,"rev-parse","HEAD:"+rel)==prior["source_blob_sha"]
assert git("hash-object",source)==prior["source_blob_sha"] and sha(source)==prior["source_sha256"]
assert git("-C",source_repo,"diff","--name-only","--",rel)==""  # original TU unchanged
(out/"prior-row.json").write_text(json.dumps(prior,indent=2)+"\n")
if name=="fcntl":
    header=sdk/"usr/include/fcntl.h"
    token="int fcntl(int, int, ...);"
    public=fetch_pub("bsd/sys/fcntl.h","0fceed9045da36a4295fd318715b8bd06212164a","public-fcntl.h")
    decl="int     fcntl(int, int, ...) __DARWIN_ALIAS_C(fcntl);"
    assert decl in public and "__BEGIN_DECLS" in public[:public.index(decl)].split("__END_DECLS")[-1]
    probe='#include <fcntl.h>\nextern "C" int call_public(int fd) { return fcntl(fd,F_GETFD); }\n'
else:
    header=sdk/"usr/include/sys/time.h"
    token="int utimes(const char *, const struct timeval *);"
    public=fetch_pub("bsd/sys/time.h","cf5e3d39a20fe64623ae71fff6871e6d64709156","public-time.h")
    decl="int     utimes(const char *, const struct timeval *);"
    assert decl in public and "__BEGIN_DECLS" in public[:public.index(decl)].split("__END_DECLS")[-1]
    public_fields=fetch_pub("bsd/sys/_types/_timeval.h","1b9a000a6be78efe2f68b326051010994af8cdb2","public-timeval.h")
    assert "__darwin_time_t" in public_fields and "tv_sec" in public_fields and "__darwin_suseconds_t" in public_fields and "tv_usec" in public_fields
    probe='#include <sys/time.h>\n#include <stddef.h>\nstatic_assert(sizeof(struct timeval)==16 && alignof(struct timeval)==8 && offsetof(struct timeval,tv_sec)==0 && offsetof(struct timeval,tv_usec)==8 && sizeof(((struct timeval*)0)->tv_usec)==4);\nextern "C" int call_public(const char *p,const struct timeval *t) { return utimes(p,t); }\n'
(out/"public-cabi-probe.cc").write_text(probe)
base=[tools/"clang++","-target","arm64-apple-ios15.0","-isysroot",sdk,"-std=c++20","-nostdinc++","-Werror",
      "-I"+str(src/"flutter/build/secondary/flutter/third_party/libcxx/config"),
      "-I"+str(src/"flutter/third_party/libcxx/include"),"-I"+str(src/"flutter/third_party/libcxxabi/include")]
def validate_probe(label, expected, forbidden):
    obj=out/(label+".o")
    run(base+["-c",out/"public-cabi-probe.cc","-o",obj],label+"-compile")
    u,d=nm(obj,"undefined"),nm(obj,"defined")
    assert expected in names(u) and forbidden not in names(u)
    assert expected not in names(d) and forbidden not in names(d)
    assert native_meta(obj)==[(2,0xf0000)]
    (out/(label+".symbols.txt")).write_text("\n".join(u+d)+"\n")
    (out/(label+".macho.txt")).write_text(subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--private-headers",str(obj)],text=True))
    obj.unlink()
validate_probe("before",old_name,new_name)
old_header=header.read_text()
assert old_header.count(token)==1
replacement='#ifdef __cplusplus\nextern "C" {\n#endif\n'+token+'\n#ifdef __cplusplus\n}\n#endif'
new_header=old_header.replace(token,replacement,1)
assert new_header.replace(replacement,token,1)==old_header
header.write_text(new_header)
(out/"only-c-linkage.patch").write_text("".join(difflib.unified_diff(old_header.splitlines(True),new_header.splitlines(True),fromfile=str(header)+".before",tofile=str(header)+".after")))
validate_probe("after",new_name,old_name)
cc=run(driver+["-###"],"driver",timeout=30)
cc1=[shlex.split(l) for l in cc.splitlines() if '"-cc1"' in l]
assert len(cc1)==1 and cc1[0][cc1[0].index("-triple")+1]=="arm64-apple-ios15.0.0"
raw=build/target; raw.parent.mkdir(parents=True,exist_ok=True)
run(driver,"compile")
assert raw.is_file()
retained=out/"raw"/target; retained.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(raw,retained)
native=out/"native"/target;native.parent.mkdir(parents=True,exist_ok=True)
if raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    ir=raw.with_suffix(".ll")
    run([tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",raw,"-o",ir],"ir-attestation")
    assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text()
    ir.unlink()
    lower=[tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",retained,"-o",native]
    run(lower,"native-lower")
    raw_kind="llvm-bitcode-ios-arm64-min15"
else:
    native_meta(retained);shutil.copyfile(retained,native);lower=[];raw_kind="macho-ios-arm64-min15"
plats=native_meta(native)
u,d=nm(native,"undefined"),nm(native,"defined")
prior_u,prior_d=names(prior["undefined_symbols"]),names(prior["defined_symbols"])
new_u,new_d=names(u),names(d)
removed_u=sorted(prior_u-new_u);added_u=sorted(new_u-prior_u)
removed_d=sorted(prior_d-new_d);added_d=sorted(new_d-prior_d)
r={"status":"verified-native-and-raw","target":target,"profile":"exact old recipe plus one C-linkage declaration","canonical_eligible":False,
   "unique_slot_credit":0,"replacement_for":{"artifact_id":prior_art,"artifact_sha256":prior["artifact_sha256"],"native_sha256":prior["native_sha256"],"raw_sha256":prior["raw_sha256"]},
   "source":str(source.relative_to(src)),"source_revision":rev,"source_blob_sha":prior["source_blob_sha"],"source_sha256":sha(source),
   "historical_driver":historical,"actual_driver":driver,"effective_cc1":cc1[0],"path_only_rebase":True,
   "raw_sha256":sha(retained),"raw_bytes":retained.stat().st_size,"raw_kind":raw_kind,
   "native_sha256":sha(native),"native_bytes":native.stat().st_size,"native_platform":plats,"native_lower_command":list(map(str,lower)),
   "defined_symbols":d,"undefined_symbols":u,"removed_undefined":removed_u,"added_undefined":added_u,"removed_defined":removed_d,"added_defined":added_d,
   "prior_header_sha256":hashlib.sha256(old_header.encode()).hexdigest(),"corrected_header_sha256":sha(header),"header_patch_sha256":sha(out/"only-c-linkage.patch"),
   "actual_system_link":False}
ok=new_u==(prior_u-{old_name})|{new_name} and new_d==prior_d and new_name in new_u and old_name not in new_u and new_name not in new_d and old_name not in new_d
if not ok:r["status"]="unexpected-symbol-delta"
(out/"abi-repair-provenance.json").write_text(json.dumps([r],indent=2)+"\n")
print("ABI_REPAIR",json.dumps({k:r[k] for k in ("target","status","raw_sha256","raw_bytes","native_sha256","native_bytes","removed_undefined","added_undefined","removed_defined","added_defined")}),flush=True)
if not ok:
    retained.unlink();native.unlink()
    raise RuntimeError("symbol set delta not isolated to intended ABI")
