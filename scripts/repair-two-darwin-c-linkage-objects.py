#!/usr/bin/env python3
"""Repair only exact two measured C ABI declaration linkage errors."""
import difflib,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys,tarfile,tempfile
group=sys.argv[1]
build,tools,sdk,out,tonic,dartold,dart=map(pathlib.Path,sys.argv[2:])
build=build.resolve();tools=tools.absolute();out=out.resolve()
clang=tools/"clang";nm=tools/"llvm-nm"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def syms(p,defined):
    return {x.split()[0] for x in subprocess.check_output([str(nm),"--extern-only","--defined-only" if defined else "--undefined-only","--format=posix",str(p)],text=True).splitlines() if x.strip()}
def verify(p):
    b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    off=32;versions=[]
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        c,n=struct.unpack_from("<II",b,off)
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        off+=n
    assert versions==[(2,0xf0000)],(p,versions)
def canonical(args):
    tool=args[0]
    if "/source/engine/src/" not in tool: return args
    prefix=tool.split("/source/engine/src/",1)[0]
    return [s.replace(prefix,"<WORK>").replace("linux-x64/clang","linux-HOST/clang").replace("linux-arm64/clang","linux-HOST/clang") for s in args]
def effective_target_normalized(args):
    norm=canonical(args)
    if "--target=arm64-apple-darwin" in norm:
        assert "-target" in norm and all(i<norm.index("-target") for i,v in enumerate(norm) if v=="--target=arm64-apple-darwin") and norm[norm.index("-target")+1]=="arm64-apple-ios15.0"
        norm=[v for v in norm if v!="--target=arm64-apple-darwin"]
    return norm
def cc1_driver_proof(args,reference,t):
    # Prove the historical extra target is shadowed, not a semantically
    # different Apple target. Same real compiler, cwd, include/profile flags.
    assert effective_target_normalized(args)==effective_target_normalized(reference)
    with_shadow=[v for v in args if v!="--target=arm64-apple-darwin"]
    for idx,v in enumerate(reference):
        if v=="--target=arm64-apple-darwin":with_shadow.insert(idx,v)
    assert canonical(with_shadow)==canonical(reference),(t,canonical(with_shadow),canonical(reference))
    def cc1(a):
        r=subprocess.run(a+["-###"],cwd=build,capture_output=True,text=True,check=True)
        commands=[]
        for line in (r.stdout+r.stderr).splitlines():
            if not any(v in line for v in ('"-cc1"', " -cc1 ", '"-cc1as"', " -cc1as ")):continue
            commands.append(shlex.split(line))
        assert len(commands) in (1,2),(t,r.stderr)
        return commands,r.stderr
    oldall,rawold=cc1(with_shadow);newall,rawnew=cc1(args)
    assert len(oldall)==len(newall)
    if len(oldall)==2:
        # For an actual .S compilation only, map the compiler-generated
        # ephemeral preprocessor output onto the exact matching assembler input.
        def paired(cmds):
            pp,assembler=cmds
            assert "-cc1" in pp and "-cc1as" in assembler and "-E" in pp
            assert pp[-1].endswith(".S") and "-o" in pp
            tmp=pp[pp.index("-o")+1]
            stem=re.escape(pathlib.Path(pp[-1]).stem)
            assert re.fullmatch(r"/tmp/"+stem+r"-[0-9a-f]+\.s",tmp),tmp
            assert pp.count(tmp)==1 and assembler.count(tmp)==1
            return [[("<driver-temp-assembly>" if v==tmp else v) for v in c] for c in cmds]
        assert paired(oldall)==paired(newall),(t,oldall,newall)
    else:assert oldall==newall,(t,oldall,newall)
    old,new=oldall[0],newall[0]
    assert "-triple" in new and new[new.index("-triple")+1]=="arm64-apple-ios15.0.0",(t,new)
    folder=out/"driver-proofs";folder.mkdir(exist_ok=True)
    (folder/(pathlib.Path(t).name+".json")).write_text(json.dumps({"cc1_equal":True,"effective_triple":new[new.index("-triple")+1],"historical_shadowed_target":True,"original_cc1":old,"current_cc1":new,"assembly_preprocessor_and_assembler":len(newall)==2,"raw_original_stages":oldall,"raw_current_stages":newall},indent=2)+"\n")
    print("CC1_EXACT_EQUAL_SHADOWED_TARGET",group,t,flush=True)

if group=="tonic":
    target="obj/flutter/third_party/tonic/filesystem/filesystem/tonic.file.o"
    manifest=json.loads((tonic/"tonic-device-stage-manifest.json").read_text())
    assert manifest["compiler_sha256"]==digest(clang)
    old=next(r for r in manifest["objects"] if r["target"]==target)
    reference=old["command"]
    old_native=tonic/"tonic-native"/target
    old_original=tonic/"tonic-original"/target
    assert digest(old_native)==old["native_sha256"] and digest(old_original)==old["original_sha256"]
    expected_old="__Z4openPKciz";expected_new="_open"
    header=sdk/"usr/include/fcntl.h"
    original_decl="int open(const char *, int, ...);"
    corrected_decl=original_decl
    probe_src='#include <fcntl.h>\nextern "C" int lab_call(const char* p) { return open(p,O_RDONLY); }\n'
    lowering=["-O2"]
    public_reference="XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/fcntl.h: open in __BEGIN_DECLS; __DARWIN_ALIAS_C open on ARM64 default conformance"
elif group=="dart":
    target="obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.os_macos.o"
    oldline=[]
    for line in (dartold/"ninja-commands.txt").read_text().splitlines():
        a=shlex.split(line)
        if "-o" in a and a[a.index("-o")+1]==target and "-c" in a and "-target" in a and a[a.index("-target")+1]=="arm64-apple-ios15.0":oldline.append(a)
    assert len(oldline)==1,len(oldline);reference=oldline[0]
    old_native=out/"dart-old-native.o";old_original=out/"dart-old-original.o"
    tarpath=dart/"native/dart-aot-native-device-objects.tar.gz"
    assert digest(tarpath)=="3111ac55a24a5107cd31e1f57610ce8c8dc8a2ddfbbc94ee726b959e3332ad62"
    with tarfile.open(tarpath,"r:gz") as t:
        old=next(r for r in json.load(t.extractfile("native-device-object-manifest.json"))["objects"] if r["path"]==target)
        old_native.write_bytes(t.extractfile(target).read())
    assert digest(old_native)==old["sha256"]
    oldtar=dartold/"dart-aot-target-objects-and-archives.tar.gz"
    assert digest(oldtar)=="ecd1d1ed3316017c861c440b7bdfd61991633533b62da11fd8d153b77f80bfe3"
    with tarfile.open(oldtar,"r:gz") as t:old_original.write_bytes(t.extractfile(target).read())
    assert digest(old_original)==old["source_sha256"]
    expected_old="__Z12gettimeofdayP7timevalPv";expected_new="_gettimeofday"
    header=sdk/"usr/include/sys/time.h"
    original_decl="int gettimeofday(struct timeval *, void *);"
    corrected_decl="int gettimeofday(struct timeval * __restrict, void * __restrict);"
    probe_src='#include <sys/time.h>\n#include <stddef.h>\nstatic_assert(sizeof(timeval)==16 && alignof(timeval)==8 && offsetof(timeval,tv_sec)==0 && offsetof(timeval,tv_usec)==8 && sizeof(((timeval*)0)->tv_usec)==4);\nextern "C" int lab_call(timeval* t) { return gettimeofday(t,nullptr); }\n'
    lowering=["-fno-lto"]
    public_reference="XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/time.h gettimeofday in __BEGIN_DECLS; bsd/sys/_types/_timeval.h field ABI"
else:raise AssertionError(group)
verify(old_native)
assert expected_old in syms(old_native,False) and expected_new not in syms(old_native,False)
oldnative=out/(group+"-previous-native.o")
shutil.copyfile(old_native,oldnative)
oldoriginal=out/(group+"-previous-original.o")
shutil.copyfile(old_original,oldoriginal)
dest=build/target
commands=[]
for line in subprocess.check_output(["ninja","-C",str(build),"-t","commands",target],text=True).splitlines():
    args=shlex.split(line)
    if args and "-c" in args and "-o" in args and (build/args[args.index("-o")+1]).resolve()==dest.resolve() and pathlib.Path(args[0]).absolute() in (tools/"clang",tools/"clang++"):commands.append(args)
assert len(commands)==1
args=commands[0]
assert effective_target_normalized(args)==effective_target_normalized(reference)
cc1_driver_proof(args,reference,target)
source=(build/args[args.index("-c")+1]).resolve()
assert source.name==("file.cc" if group=="tonic" else "os_macos.cc")
if group=="tonic":assert digest(source)==old["source_sha256"]
# Real pinned public source header declarations: one exact declaration only.
initial=header.read_text()
assert initial.count(original_decl)==1
(out/(group+"-before-header.h")).write_text(initial)
probe=out/(group+"-abi-probe.cc");probe.write_text(probe_src)
probes={}
def probe_abi(label,symbol):
    p=out/(group+"-"+label+"-probe.o")
    cmd=[str(tools/"clang++"),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-std=c++20","-nostdinc++","-Werror","-c",str(probe),"-o",str(p)]
    subprocess.run(cmd,check=True,cwd=build)
    verify(p);u=syms(p,False);assert symbol in u,(u,symbol)
    probes[label]={"undefined":sorted(u),"sha256":digest(p),"command":cmd}
probe_abi("before",expected_old)
new=initial.replace(original_decl,'__BEGIN_DECLS\n'+corrected_decl+'\n__END_DECLS')
new=new.replace("#pragma once\n","#pragma once\n#include <sys/cdefs.h>\n",1)
assert new!=initial
header.write_text(new)
(out/(group+"-after-header.h")).write_text(new)
(out/(group+"-public-c-linkage.patch")).write_text("".join(difflib.unified_diff(initial.splitlines(True),new.splitlines(True),fromfile=str(header.name)+".before",tofile=str(header.name)+".after")))
probe_abi("after",expected_new)
assert expected_old not in probes["after"]["undefined"]
# Compile only the affected original exact source, not any other device units.
dest.parent.mkdir(parents=True,exist_ok=True)
q=subprocess.run(args,cwd=build,text=True,capture_output=True,timeout=180)
(out/(group+"-compile.log")).write_text(q.stdout+q.stderr)
assert q.returncode==0,(group,q.stderr[:3000])
neworig=out/(group+"-corrected-original.o");shutil.copyfile(dest,neworig)
newnative=out/(group+"-corrected-native.o")
if dest.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    ll=out/(group+"-target-triple.ll")
    subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(dest),"-o",str(ll)],check=True)
    assert 'target triple = "arm64-apple-ios15.0.0"' in ll.read_text()
    ll.unlink()
    subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module",*lowering,"-c","-x","ir",str(dest),"-o",str(newnative)],check=True)
else:shutil.copyfile(dest,newnative)
verify(newnative)
before_u=syms(oldnative,False);after_u=syms(newnative,False);before_d=syms(oldnative,True);after_d=syms(newnative,True)
for tag,values in (("before-undefined",before_u),("after-undefined",after_u),("before-defined",before_d),("after-defined",after_d)):
    (out/(group+"-"+tag+".txt")).write_text("\n".join(sorted(values))+"\n")
assert before_d==after_d,(group,before_d-after_d,after_d-before_d)
assert before_u-after_u=={expected_old} and after_u-before_u=={expected_new},(group,before_u-after_u,after_u-before_u)
m={"group":group,"target":target,"source":str(source),"source_sha256":digest(source),"compiler_sha256":digest(clang),"public_reference":public_reference,"old_original_sha256":digest(oldoriginal),"old_native_sha256":digest(oldnative),"new_original_sha256":digest(neworig),"new_native_sha256":digest(newnative),"old_symbol":expected_old,"new_symbol":expected_new,"defined_identical":True,"undefined_removed":sorted(before_u-after_u),"undefined_added":sorted(after_u-before_u),"probe":probes,"driver_current":args,"driver_reference":reference,"lowering":lowering}
(out/(group+"-repair-manifest.json")).write_text(json.dumps(m,indent=2)+"\n")
print("TWO_C_ABI_REPAIR",group,target,expected_old,"->",expected_new,"DEFINITIONS_IDENTICAL",len(before_d),"OTHER_IMPORTS_IDENTICAL",len(before_u)-1,flush=True)
