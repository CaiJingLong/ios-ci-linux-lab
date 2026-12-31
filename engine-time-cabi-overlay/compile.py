#!/usr/bin/env python3
"""Replay actual selected original TUs with the prior compiler/profile and one public declaration delta."""
import hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
lane=sys.argv[1]
work,build,tools,out,sdk,evidence,script=map(pathlib.Path,sys.argv[2:])
table={
"dart":("obj/flutter/third_party/dart/runtime/bin/libdart_builtin.file_macos.o","33c802e7fcd9da4fb07730c821892feb75955185","0317686e0dd14a009c97ee49774fa75286dda398cc288f629ee3c88cb5ae9ca7","2cdc79e72fabf130d36a6a84273166bf74db17272ce430068bfa490906ddbb63",{"__Z6utimesPKcPK7timeval":"_utimes","_realpath":"_realpath$DARWIN_EXTSN"}),
"boringssl":("obj/flutter/third_party/boringssl/src/ssl/boringssl.ssl_lib.o","4a53066c1d675c1e2a1c8d34f29ebe81ba142a91","1639a01081bfaa163c593635528f8681158b525ce4088e0860ee111e13621280",None,{"__Z12gettimeofdayP7timevalPv":"_gettimeofday"}),
"tonic":("obj/flutter/third_party/tonic/filesystem/filesystem/tonic.path_posix.o","8b1639e9e30f4f4139c90d0a1bdc49b018064b8d","fa4df904ae456ec236d2875f3649ef55d64b9a951e9ae50a093da4628d3f2894","25f7be8fd0db69014cac9534d0aec40448c53d2a923da00d157cbaea5d511cdf",{"_realpath":"_realpath$DARWIN_EXTSN"})
}
target,sourceblob,old_native_sha,old_raw_sha,changes=table[lane]
name=pathlib.Path(target).name
old=work/"old"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
if lane=="dart":
 records=read(old/"native-object-manifest.json");row=next(r for r in records if r["target"]==target)
 old_native=old/"native"/name;old_raw=old/"original"/name
 previous=row["command"]
elif lane=="tonic":
 records=read(old/"tonic-device-stage-manifest.json")["objects"];row=next(r for r in records if r["target"]==target)
 old_native=old/"tonic-native"/target;old_raw=old/"tonic-original"/target
 previous=row["command"]
else:
 row=next(r for r in read(old/"raw/boringssl-source-stage-manifest.json")["objects"] if r["path"]==target)
 old_native=old/"native"/target;old_raw=old/"raw"/target
 old_raw_sha=row["sha256"]
 nrow=next(r for r in read(old/"native/native-device-object-manifest.json")["objects"] if r["path"]==target)
 assert nrow["sha256"]==old_native_sha and nrow["source_sha256"]==old_raw_sha
 commands=[]
 for line in (old/"raw/ninja-commands.txt").read_text().splitlines():
  try:args=shlex.split(line)
  except ValueError:continue
  if args and "-o" in args and "-c" in args and args[args.index("-o")+1]==target and args[0].endswith("/clang++"):
   if "-target" in args and args[args.index("-target")+1]=="arm64-apple-ios15.0":commands.append(args)
 assert len(commands)==1,len(commands)
 previous=commands[0]
assert sha(old_native)==old_native_sha and sha(old_raw)==old_raw_sha
assert "/source/engine/src/" in previous[0]
prefix=previous[0].split("/source/engine/src/",1)[0]
cmd=[x.replace(prefix,str(work)) for x in previous]
assert [x.replace(str(work),prefix) for x in cmd]==previous
assert pathlib.Path(cmd[0])==tools/"clang++"
assert cmd[cmd.index("-o")+1]==target and cmd[cmd.index("-target")+1]=="arm64-apple-ios15.0"
assert (build/cmd[cmd.index("-isysroot")+1]).resolve()==sdk.resolve()
source=(build/cmd[cmd.index("-c")+1]).resolve()
assert source.is_relative_to(build.parent.parent)
assert subprocess.check_output(["git","hash-object",str(source)],text=True).strip()==sourceblob
if lane!="boringssl":assert sha(source)==row["source_sha256"]
drv=subprocess.run(cmd+["-###"],cwd=build,capture_output=True,text=True,check=True,timeout=30)
cc1=[shlex.split(l) for l in (drv.stdout+drv.stderr).splitlines() if '"-cc1"' in l]
assert len(cc1)==1 and cc1[0][cc1[0].index("-triple")+1]=="arm64-apple-ios15.0.0"
(out/"driver-proof.json").write_text(json.dumps({"previous":previous,"rebased":cmd,"cc1":cc1[0],"root_path_rebase_only":True},indent=2)+"\n")
m={"lane":lane,"target":target,"engine_commit":"95122026668d749d712dbdb069255e7385e5029f","upstream_source_git_blob":sourceblob,"upstream_source_sha256":sha(source),"source_change":"none","historical_driver_root_path_rebase_only":True,"compiler_sha256":sha(tools/"clang"),"status":"failed","old_native_sha256":old_native_sha,"old_raw_sha256":old_raw_sha,"canonical_new_target_count":0,"profile":"exact original source body, prior validated public compatibility profile plus narrow declaration-only public ABI correction; not original Apple SDK, no implementation or runtime supplied","expected_import_replacements":changes}
def save():(out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
save()
def macho(p):
 b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
 assert struct.unpack_from("<I",b,12)[0]==1
 n,sz=struct.unpack_from("<II",b,16);off=32;v=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz
  if c==0x32:v.append(struct.unpack_from("<II",b,off+8))
  off+=s
 assert off==32+sz and v==[(2,0xf0000)],v
def syms(p,flag):
 result=subprocess.check_output([str(tools/"llvm-nm"),flag,"--format=posix",str(p)],text=True,timeout=50)
 return {l.split()[0] for l in result.splitlines() if l.split()},result
def make(label):
 dest=build/target;dest.parent.mkdir(parents=True,exist_ok=True)
 q=subprocess.run(cmd,cwd=build,capture_output=True,text=True,timeout=150)
 (out/(label+".compile.log")).write_text(q.stdout+q.stderr)
 if q.returncode:raise RuntimeError(q.stdout+q.stderr)
 raw=out/(label+"-raw")/target;raw.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,raw)
 native=out/(label+"-native")/target;native.parent.mkdir(parents=True,exist_ok=True)
 if raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
  ll=work/(label+".ll")
  subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ll)],check=True,timeout=120)
  txt=ll.read_text();assert 'target triple = "arm64-apple-ios15.0.0"' in txt
  (out/(label+".ir-abi-lines.txt")).write_text("\n".join(x for x in txt.splitlines() if re.search(r"gettimeofday|utimes|realpath|@open\(|@fcntl\(",x))+"\n");ll.unlink()
  args=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module",("-fno-lto" if lane=="boringssl" else "-O2"),"-c","-x","ir",str(raw),"-o",str(native)]
  q=subprocess.run(args,capture_output=True,text=True,timeout=150)
  (out/(label+".lower.log")).write_text(q.stdout+q.stderr)
  if q.returncode:raise RuntimeError(q.stdout+q.stderr)
 else:shutil.copyfile(raw,native)
 macho(native)
 return raw,native
def compare_exact(base,new,raw=False):
 b,_=syms(base,"--undefined-only");a,_=syms(new,"--undefined-only")
 if raw:
  # LLVM nm on bitcode uses the Darwin target spelling; validate each actual old
  # spelling and exactly one expected replacement, allowing its documented IR
  # representation with explicit asm-label escape.
  mapped={}
  for prior,after in changes.items():
   old_candidates=[prior,prior[1:]];new_candidates=[after,after[1:], "\\01"+after]
   olds=[s for s in old_candidates if s in b];news=[s for s in new_candidates if s in a]
   assert len(set(olds))==1 and len(set(news))==1,(prior,after,olds,news)
   mapped[olds[0]]=news[0]
 else:mapped=changes
 assert mapped.keys()<=b,(mapped,b)
 assert a==(b-mapped.keys())|set(mapped.values()),(sorted(b-a),sorted(a-b),mapped)
 bd,_=syms(base,"--defined-only");ad,_=syms(new,"--defined-only")
 assert bd==ad,(sorted(bd-ad),sorted(ad-bd))
 return {"old_count":len(b),"new_count":len(a),"removed":sorted(b-a),"added":sorted(a-b),"defined_symbols_unchanged":len(bd)}
try:
 macho(old_native)
 old_native_symbols,old_native_text=syms(old_native,"--undefined-only")
 (out/"prior-native-undefined.txt").write_text(old_native_text)
 print("PHASE baseline control single TU",target,flush=True)
 ctrl_raw,ctrl_native=make("control")
 for flag in ("--undefined-only","--defined-only"):
  assert syms(ctrl_native,flag)[0]==syms(old_native,flag)[0], (flag,sorted(syms(ctrl_native,flag)[0]-syms(old_native,flag)[0]),sorted(syms(old_native,flag)[0]-syms(ctrl_native,flag)[0]))
  assert syms(ctrl_raw,flag)[0]==syms(old_raw,flag)[0], (flag,"previous raw/control mismatch")
 m["control_matches_prior_all_defined_and_undefined_symbols"]=True
 m["control_raw_sha256"]=sha(ctrl_raw);m["control_native_sha256"]=sha(ctrl_native)
 save()
 if lane in ("dart","boringssl"):subprocess.run([sys.executable,str(script/"repair.py"),str(sdk),str(evidence),str(out)],check=True)
 if lane in ("dart","tonic"):subprocess.run([sys.executable,str(script/"repair-realpath.py"),str(sdk),str(evidence),str(out)],check=True)
 # Independent actual ABI fixture verifies public LP64 timeval layout, both
 # function signatures and final Mach-O import spellings. No definitions.
 fixture=out/"public-abi-fixture.cpp"
 lines=[]
 if lane in ("dart","boringssl"):
  lines.extend(["#include <sys/time.h>","#include <stddef.h>","static_assert(sizeof(timeval)==16 && offsetof(timeval,tv_sec)==0 && sizeof(((timeval*)0)->tv_sec)==8 && offsetof(timeval,tv_usec)==8 && sizeof(((timeval*)0)->tv_usec)==4);","using Get=int(*)(timeval*,void*);","using Put=int(*)(const char*,const timeval*);","static_assert(__is_same(decltype(&gettimeofday),Get) && __is_same(decltype(&utimes),Put));","int actual_time_imports(const char* p,timeval* tv){return gettimeofday(tv,nullptr)+utimes(p,tv);}"])
 if lane in ("dart","tonic"):
  lines.extend(["#include <stdlib.h>","using Path=char*(*)(const char*,char*);","static_assert(__is_same(decltype(&realpath),Path));","char* actual_path_import(const char* p,char* b){return realpath(p,b);}"])
 fixture.write_text("\n".join(lines)+"\n")
 fobj=fixture.with_suffix(".o")
 subprocess.run([str(tools/"clang++"),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-nostdinc++","-Werror","-std=c++20","-c",str(fixture),"-o",str(fobj)],check=True,timeout=50)
 macho(fobj);fs,ft=syms(fobj,"--undefined-only")
 expected_fixture=set()
 if lane in ("dart","boringssl"):expected_fixture|={"_gettimeofday","_utimes"}
 if lane in ("dart","tonic"):expected_fixture|={"_realpath$DARWIN_EXTSN"}
 assert fs==expected_fixture,(fs,expected_fixture)
 (out/"public-abi-fixture.undefined.txt").write_text(ft)
 print("PHASE exact corrected actual source",target,flush=True)
 raw,native=make("corrected")
 m["native_symbol_delta"]=compare_exact(old_native,native)
 m["raw_symbol_delta"]=compare_exact(old_raw,raw,raw=True)
 m["fixture_imports"]=sorted(fs)
 (out/"corrected-native-undefined.txt").write_text(syms(native,"--undefined-only")[1])
 (out/"corrected-native-defined.txt").write_text(syms(native,"--defined-only")[1])
 if lane=="dart":
  us=syms(native,"--undefined-only")[0]
  assert {"_open","_fcntl","_utimes","_realpath$DARWIN_EXTSN"}<=us
  assert not {"__Z4openPKciz","__Z5fcntliiz","__Z6utimesPKcPK7timeval","_realpath"}&us
 m.update(status="verified-exact-source-cabi-overlay",native_path=str(native.relative_to(out)),native_sha256=sha(native),original_path=str(raw.relative_to(out)),original_sha256=sha(raw),mach_o={"arch":"ARM64","platform":2,"minimum":"15.0.0"})
 save()
 # Trim controls only after every verification; selected previous byte hashes
 # and exact comparison remain in the manifest. No repeat archive compilation.
 shutil.rmtree(out/"control-raw");shutil.rmtree(out/"control-native")
 print("ACTUAL_PUBLIC_ABI_CORRECTED",json.dumps(m),flush=True)
except Exception as e:
 m["error"]=str(e)[:8000];save();raise
