#!/usr/bin/env python3
"""Compile exactly one complete original file_posix.cc TU with public openat C linkage repair, compare retained native object."""
import csv, hashlib, json, pathlib, shlex, shutil, struct, subprocess, sys
build, tools, out, inventory, baseline = map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:])
target = (out/"openat-cabi-device-targets.txt").read_text().strip()
assert target.startswith("obj/flutter/fml/platform/posix/") and target.endswith("file_posix.o"),target
rows=[r for r in csv.DictReader((inventory/"coverage-targets.csv").open()) if r["target"]==target]
assert len(rows)==1, rows
row=rows[0]
assert row["status"]=="retained-same-historical-plan-profile-not-final",row
def command(lines):
    found=[]
    for line in lines.splitlines():
        try: a=shlex.split(line)
        except ValueError: continue
        if "-c" in a and "-o" in a and a[a.index("-o")+1]==target:
            if a not in found: found.append(a)
    assert len(found)==1,(target,len(found))
    return found[0]
old=command((baseline/"ninja-commands.txt").read_text())
new=command(subprocess.check_output(["ninja","-C",str(build),"-t","commands",target],text=True))
src=(build/new[new.index("-c")+1]).resolve()
assert src == (build.parent.parent/"flutter/fml/platform/posix/file_posix.cc").resolve()
assert (build/row["source"]).resolve()==src
assert subprocess.check_output(['git','hash-object',str(src)],text=True).strip()=='110ef5589f043a184e46f8654682df1868dcf628'
assert pathlib.Path(new[0]).absolute() in (tools/"clang",tools/"clang++"),new[0]
assert pathlib.Path(new[0]).resolve() in ((tools/"clang").resolve(),(tools/"clang++").resolve()),new[0]
assert new[new.index("-target")+1]=="arm64-apple-ios15.0"
assert "-DNDEBUG" in new and "-stdlib=libc++" in new and "-nostdinc++" in new
def canonical(args):
    assert "/source/engine/src/" in args[0],args[0]
    prefix=args[0].split("/source/engine/src/",1)[0]
    return [v.replace(prefix,"<WORK>").replace("linux-x64/clang","linux-HOST/clang").replace("linux-arm64/clang","linux-HOST/clang") for v in args]
def effective(a):
    norm=canonical(a)
    if "--target=arm64-apple-darwin" in norm:
        assert all(i<norm.index("-target") for i,v in enumerate(norm) if v=="--target=arm64-apple-darwin")
        norm=[v for v in norm if v!="--target=arm64-apple-darwin"]
    return norm
(out/"actual-preserved-commands.json").write_text(json.dumps({"historical":old,"new":new,"coverage":row},indent=2))
assert effective(old)==effective(new),(effective(old),effective(new))
withshadow=[v for v in new if v!="--target=arm64-apple-darwin"]
for i,v in enumerate(old):
    if v=="--target=arm64-apple-darwin":withshadow.insert(i,v)
assert canonical(withshadow)==canonical(old)
def cc1(args):
    r=subprocess.run(args+["-###"],cwd=build,text=True,capture_output=True,check=True)
    c=[shlex.split(l) for l in (r.stdout+r.stderr).splitlines() if '"-cc1"' in l]
    assert len(c)==1,c
    return c[0]
before,after=cc1(withshadow),cc1(new)
assert before==after
assert after[after.index("-triple")+1]=="arm64-apple-ios15.0.0"
(out/"driver-proof.json").write_text(json.dumps({"historical_current_cc1_equal":True,"target_triple":"arm64-apple-ios15.0.0","cc1":after},indent=2))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest={"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","dart_source_commit":"a1c36d80a694895d4174b7229251261d7d524d2d","compiler_sha256":sha(tools/"clang"),"target":target,"source_sha256":sha(src),"command":new,"coverage":row,"profile":"Exact historical normalized driver and effective cc1; complete original source TU. Compatibility headers only, no Apple SDK/link/runtime."}
mf=out/"openat-cabi-provider-manifest.json"
def save():mf.write_text(json.dumps(manifest,indent=2)+"\n")
save()
dest=build/target
dest.parent.mkdir(parents=True,exist_ok=True)
r=subprocess.run(new,cwd=build,text=True,capture_output=True,timeout=180)
(out/"compile.log").write_text(r.stdout+r.stderr)
manifest["compile_exit"]=r.returncode
save()
print("COMPILE_EXIT",r.returncode,flush=True)
print(r.stdout+r.stderr,flush=True)
if r.returncode:sys.exit(r.returncode)
assert dest.is_file()
original=out/"file_posix.original.o"
native=out/"file_posix.native.o"
shutil.copyfile(dest,original)
manifest["original_sha256"]=sha(original)
magic=original.read_bytes()[:4]
if magic in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    ir=out/"file_posix.ll"
    subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(original),"-o",str(ir)],check=True)
    assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text()
    ir.unlink()
    lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)]
    manifest["lower_command"]=lower
    r=subprocess.run(lower,capture_output=True,text=True,timeout=120)
    (out/"lowering.log").write_text(r.stdout+r.stderr)
    manifest["lower_exit"]=r.returncode;save()
    if r.returncode:sys.exit(r.returncode)
else:
    shutil.copyfile(original,native)
with native.open("rb") as f:
    hdr=f.read(32);assert struct.unpack_from("<II",hdr)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",hdr,12)[0]==1
    ncmd,size=struct.unpack_from("<II",hdr,16);data=f.read(size)
off=0;platforms=[]
for _ in range(ncmd):
    c,s=struct.unpack_from("<II",data,off)
    assert s>=8 and off+s<=len(data)
    if c==0x32:platforms.append(struct.unpack_from("<II",data,off+8))
    off+=s
assert platforms==[(2,0xf0000)],platforms
manifest["native_sha256"]=sha(native)
manifest["platforms"]=platforms
for label,flag in (("defined","--defined-only"),("undefined","--undefined-only")):
    syms=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(native)],text=True)
    (out/(label+".txt")).write_text(syms)
    manifest[label+"_count"]=len(syms.splitlines())
    print(label.upper()+"\n"+syms,flush=True)
save()
print("VERIFIED_COMPLETE_ORIGINAL_PROVIDER",manifest["native_sha256"],flush=True)

# Prior exact actual loaded object, not a source rebuild or fake symbol.
import os
base=pathlib.Path(os.environ["RUNNER_TEMP"])
old=base/"cabi-fml-mapping"/"transitive-providers"/"fml.file_posix.o"
oldsha=sha(old);assert oldsha=="54717f3675e99b9590a98fd6974a0545acb2c576fa1ac295131107cead1e069b"
old_lto=baseline/"native-subset/objects"/target
assert sha(old_lto)=="f262c40504c7362fd37a4241584e1010ceb493db9012ed7a8800db8853810609"
def parse_nlist(p):
    b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    off=32;table=None;versions=[]
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        c,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
        if c==2:table=struct.unpack_from("<IIII",b,off+8)
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        off+=n
    assert versions==[(2,0xf0000)] and table
    symoff,nsyms,stroff,strsize=table
    strong=set();defined=set();undefined=set()
    for i in range(nsyms):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+i*16)
        if typ&0xe0 or not typ&1 or not ix:continue
        end=b.find(b"\0",stroff+ix,stroff+strsize);assert end>=0
        s=b[stroff+ix:end].decode("utf-8")
        if typ&0x0e:
            defined.add(s)
            if not desc&0x80:strong.add(s)
        elif val==0:undefined.add(s)
    return strong,defined,undefined
a,ad,au=parse_nlist(old);n,nd,nu=parse_nlist(native)
required_old="__Z6openatiPKciz";required_new="_openat"
result={
"target":target,"old_native_sha256":oldsha,"old_lto_sha256":sha(old_lto),"corrected_native_sha256":sha(native),
"old_strong_defined_count":len(a),"new_strong_defined_count":len(n),"strong_removed":sorted(a-n),"strong_added":sorted(n-a),
"all_extern_defined_removed":sorted(ad-nd),"all_extern_defined_added":sorted(nd-ad),
"old_undefined_count":len(au),"new_undefined_count":len(nu),"undefined_removed":sorted(au-nu),"undefined_added":sorted(nu-au),
"source_recompiled":1,"old_native_untouched":sha(old)==oldsha,"strict_link_performed":False,
"qualification":"Actual full original TU corrected public C header declaration only; _openat remains a real iPhoneOS system dependency, no fake implementation."
}
(out/"openat-cabi-comparison.json").write_text(json.dumps(result,indent=2)+"\n")
shutil.copyfile(old,out/"file_posix.previous-native.o")
manifest["comparison"]=result;save()
print("OPENAT_CABI_COMPARE",json.dumps(result),flush=True)
assert a==n and ad==nd,(a-n,n-a,ad-nd,nd-ad)
assert au-nu=={required_old} and nu-au=={required_new},(au-nu,nu-au)
print("EXACT_OPENAT_LINKAGE_ONLY_PASS",sha(native),flush=True)
