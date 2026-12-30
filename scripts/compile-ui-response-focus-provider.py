#!/usr/bin/env python3
"""Compile one of three complete pinned UI response/focus GN translation units and audit actual providers."""
import csv, hashlib, json, pathlib, shlex, shutil, struct, subprocess, sys
build, tools, out, inventory, baseline = map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:6])
target=sys.argv[6]
if target.startswith("obj/flutter/lib/ui/") and target.endswith("view_focus.o"):
    source_path="flutter/lib/ui/window/view_focus.cc"
    required={"__ZN7flutter22ViewFocusChangeRequestC1ExNS_14ViewFocusStateENS_18ViewFocusDirectionE"}
elif target.startswith("obj/flutter/lib/ui/") and target.endswith("platform_message_response_dart.o"):
    source_path="flutter/lib/ui/window/platform_message_response_dart.cc"
    required={"__ZN7flutter27PlatformMessageResponseDartC1EN5tonic19DartPersistentValueEN3fml6RefPtrINS3_10TaskRunnerEEERKNSt4__fl12basic_stringIcNS7_11char_traitsIcEENS7_9allocatorIcEEEE"}
elif target.startswith("obj/flutter/lib/ui/") and target.endswith("platform_message_response_dart_port.o"):
    source_path="flutter/lib/ui/window/platform_message_response_dart_port.cc"
    required={"__ZN7flutter31PlatformMessageResponseDartPortC1ExxRKNSt4__fl12basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE"}
else:
    raise AssertionError(target)
rows=[r for r in csv.DictReader((inventory/"coverage-targets.csv").open()) if r["target"]==target]
assert len(rows)==1, rows
row=rows[0]
assert row["status"]=="missing-retained-target-evidence" and int(row["native_occurrences"])==int(row["bitcode_occurrences"])==0,row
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
assert src == (build.parent.parent/source_path).resolve()
assert (build/row["source"]).resolve()==src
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
mf=out/"provider-manifest.json"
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
original=out/(pathlib.Path(target).stem+".original.o")
native=out/(pathlib.Path(target).stem+".native.o")
shutil.copyfile(dest,original)
manifest["original_sha256"]=sha(original)
magic=original.read_bytes()[:4]
if magic in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    ir=out/"provider.ll"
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
    if label=="defined":assert required<={l.split()[0] for l in syms.splitlines() if l.strip()}
save()
print("VERIFIED_COMPLETE_ORIGINAL_PROVIDER",target,manifest["native_sha256"],manifest["defined_count"],manifest["undefined_count"],flush=True)
