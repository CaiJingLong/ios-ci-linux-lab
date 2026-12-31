#!/usr/bin/env python3
"""Compile one real current FlutterChannelKeyResponder TU using explicit tested port headers; never canonical credit."""
import concurrent.futures,hashlib,json,os,pathlib,shlex,shutil,struct,subprocess,sys
build,tools,out,work=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:5])
rows=json.loads((out/"darwin-common-exact-missing.json").read_text())
assert len(rows)==48
selection={"flutter_framework_source.FlutterChannelKeyResponder.o":"107686ca3bf841c0beda47d247b114b4ea9ea690"}
rows=[r for r in rows if pathlib.Path(r["target"]).name in selection]
assert len(rows)==len(selection)
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def macho(p):
 b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
 assert struct.unpack_from("<I",b,12)[0]==1
 n,sz=struct.unpack_from("<II",b,16);off=32;v=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz
  if c==0x32:v.append(struct.unpack_from("<II",b,off+8))
  off+=s
 assert off==32+sz and v==[(2,0xf0000)],v
 return {"cpu":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"}
def execute(r):
 t=r["target"];row=r["target_record"];source=r["source"]
 assert row[:2]==[t,source]
 old=json.loads(row[3])
 assert "/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++" in old[0]
 prefix=old[0].split("/source/engine/src/")[0]
 cmd=[x.replace(prefix,str(work)) for x in old]
 assert [x.replace(str(work),prefix) for x in cmd]==old, "only root path relocation"
 assert pathlib.Path(cmd[0])==tools/"clang++"
 assert cmd[cmd.index("-c")+1]==source and cmd[cmd.index("-o")+1]==t
 assert cmd[cmd.index("-target")+1]=="arm64-apple-ios15.0"
 assert (build/cmd[cmd.index("-isysroot")+1]).resolve()==work/"isim-0.36.0-linux-x86_64/sdk"
 assert "-flto" in cmd and "-nostdinc++" in cmd and "-fobjc-arc" in cmd
 d=out/"per-target"/t.removesuffix(".o");d.mkdir(parents=True,exist_ok=True)
 m={"target":t,"source":source,"historical_command":old,"command":cmd,"exact_canonical_driver_replay":False,"historical_GN_audit_artifact":18293510875,"canonical_missing_index_artifact":18292078965,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":sha(tools/"clang"),"status":"failed","profile":"modified consumer: historical driver arguments with root path rebasing only; one explicit Swift umbrella import replaced by one genuine explicit source-port header; no canonical credit; no Apple SDK or link"}
 def save():(d/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
 save()
 try:
  p=(build/source).resolve()
  got=subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
  assert got==selection[pathlib.Path(t).name],(p,got)
  m["upstream_source_git_blob"]=got;m["upstream_source_sha256"]=sha(p)
  oldsrc=p.read_text()
  umbrella='#import "flutter/shell/platform/darwin/ios/InternalFlutterSwift/InternalFlutterSwift.h"'
  replacement='#import "FlutterUIPressProxy.h"'
  assert oldsrc.count(umbrella)==1
  newsrc=oldsrc.replace(umbrella,replacement)
  assert newsrc.replace(replacement,umbrella)==oldsrc
  p.write_text(newsrc)
  contract=p.parent/"FlutterKeyPrimaryResponder.h"
  assert subprocess.check_output(["git","hash-object",str(contract)],text=True).strip()=="4714fcfbf5b4af6885549de11fe1a6ecd99fddb7"
  contract_before=contract.read_text()
  assert contract_before.count(umbrella)==1
  contract_after=contract_before.replace(umbrella,replacement)
  assert contract_after.replace(replacement,umbrella)==contract_before
  contract.write_text(contract_after)
  import difflib
  (d/"port-contract-import-only.patch").write_text("".join(difflib.unified_diff(contract_before.splitlines(True),contract_after.splitlines(True),fromfile="upstream/FlutterKeyPrimaryResponder.h",tofile="port-profile/FlutterKeyPrimaryResponder.h")))
  m["contract_import_adaptation"]={"original_blob":"4714fcfbf5b4af6885549de11fe1a6ecd99fddb7","modified_sha256":sha(contract)}
  import difflib
  (d/"port-import-only.patch").write_text("".join(difflib.unified_diff(oldsrc.splitlines(True),newsrc.splitlines(True),fromfile="upstream/FlutterChannelKeyResponder.mm",tofile="port-profile/FlutterChannelKeyResponder.mm")))
  (d/"port-profile-FlutterChannelKeyResponder.mm").write_text(newsrc)
  m.update(port_source_sha256=sha(p),source_change="only replace one generated Swift umbrella import each in TU and transitively used primary responder header with one explicit Objective-C source-port header",port_headers={"FlutterUIPressProxy.h":sha(p.parent/"FlutterUIPressProxy.h")})
  drv=subprocess.run(cmd+["-###"],cwd=build,text=True,capture_output=True,check=True,timeout=30)
  cc1=[shlex.split(l) for l in (drv.stdout+drv.stderr).splitlines() if '"-cc1"' in l]
  assert len(cc1)==1 and cc1[0][cc1[0].index("-triple")+1]=="arm64-apple-ios15.0.0" and "-fobjc-arc" in cc1[0]
  (d/"driver-proof.json").write_text(json.dumps({"historical":old,"rebased":cmd,"cc1":cc1[0],"path_rebase_only":True},indent=2)+"\n")
  m["target_triple"]="arm64-apple-ios15.0.0";m["historical_driver_arguments_path_rebase_only"]=True
  dest=build/t;dest.parent.mkdir(parents=True,exist_ok=True)
  result=subprocess.run(cmd,cwd=build,text=True,capture_output=True,timeout=180)
  (d/"compile.log").write_text(result.stdout+result.stderr)
  m["compile_exit"]=result.returncode;save()
  if result.returncode: raise RuntimeError("compiler exit "+str(result.returncode)+" "+(result.stdout+result.stderr)[-4500:])
  assert dest.is_file()
  original=out/"port-profile-raw"/t;native=out/"port-profile-native"/t
  original.parent.mkdir(parents=True,exist_ok=True);native.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(dest,original);m.update(original_path=str(original.relative_to(out)),original_sha256=sha(original))
  if original.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
   ir=d/"device.ll";subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(original),"-o",str(ir)],check=True,timeout=90)
   assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text()
   ir.unlink()
   lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)]
   m["lower_command"]=lower; rr=subprocess.run(lower,capture_output=True,text=True,timeout=180)
   (d/"lowering.log").write_text(rr.stdout+rr.stderr);m["lower_exit"]=rr.returncode;save()
   if rr.returncode:raise RuntimeError("native lowering error "+(rr.stdout+rr.stderr)[-2000:])
  else:shutil.copyfile(original,native)
  m["mach_o"]=macho(native)
  m.update(native_path=str(native.relative_to(out)),native_sha256=sha(native))
  for label,flag in (("defined","--defined-only"),("undefined","--undefined-only")):
   syms=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(native)],text=True,timeout=40)
   (d/(label+".txt")).write_text(syms);m[label+"_count"]=len(syms.splitlines())
  assert m["defined_count"]>0, "inactive output not a native provider"
  m["observed_undefined"]=[l.split()[0] for l in (d/"undefined.txt").read_text().splitlines() if l.split()]
  assert any("_objc_msgSend" in x for x in m["observed_undefined"]),m["observed_undefined"]
  assert any("FlutterChannelKeyResponder" in k for k in (d/"defined.txt").read_text().splitlines())
  for selector in [b"phase\x00",b"key\x00",b"modifierFlags\x00",b"sendMessage:reply:\x00"]:
   assert selector in native.read_bytes(),selector
  m["status"]="verified-port-profile-native"
 except (AssertionError,RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,ValueError,struct.error) as e:m["error"]=str(e)[:10000]
 finally:save()
 print("PORT_PROFILE_CURRENT_KEYBOARD_CONSUMER_TARGET",t,m["status"],m.get("native_sha256",""),m.get("error","")[:4500],flush=True)
 return m
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:res=list(pool.map(execute,rows))
ok=[r for r in res if r["status"]=="verified-port-profile-native"]
summary={"schema":"modified-uipress-consumer-port-profile-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","canonical_missing_index_artifact":18292078965,"requested":len(rows),"canonical_credit":0,"historical_driver_path_rebase_only":sum(r.get("historical_driver_arguments_path_rebase_only",False) for r in res),"native_verified":len(ok),"objects":res}
if ok:
 archive=out/f"libFlutterUIPressConsumerPortProfileNative{len(ok)}.a"
 members=[out/r["native_path"] for r in ok];assert len({p.name for p in members})==len(members)
 ar=tools/"llvm-ar";subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
 assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
 for r,p in zip(ok,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
 summary["archive"]={"name":archive.name,"sha256":sha(archive),"members":[r["target"] for r in ok]}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("UIPress_CURRENT_CONSUMER_PORT_PROFILE_NATIVE",len(ok),"/",len(rows),"verified",flush=True)
sys.exit(0 if len(ok)==len(rows) else 1)
