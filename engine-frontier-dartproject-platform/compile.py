#!/usr/bin/env python3
"""Two real current FlutterDartProject and FlutterPlatformPlugin source-port consumers."""
import concurrent.futures,hashlib,json,os,pathlib,shlex,shutil,struct,subprocess,sys
build,tools,out,work=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:5])
rows=json.loads((out/"darwin-common-exact-missing.json").read_text())
assert len(rows)==48
selection={"flutter_framework_source.FlutterDartProject.o":"387b4f91391209a3c422474700fd849a348d76aa","flutter_framework_source.FlutterPlatformPlugin.o":"72973b410b329a00d63c1cb898f7b4a1e0719d13"}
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
# Shared source profile import adaptations, done once before two independent compilations.
tudir=build.parent.parent/"flutter/shell/platform/darwin/ios/framework/Source"
umbrella='#import "flutter/shell/platform/darwin/ios/InternalFlutterSwift/InternalFlutterSwift.h"'
common='#import "flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/InternalFlutterSwiftCommon.h"'
import difflib
def adapt(p,blob,old,new):
 assert subprocess.check_output(["git","hash-object",str(p)],text=True).strip()==blob
 before=p.read_text();assert before.count(old)==1
 after=before.replace(old,new);assert after.replace(new,old)==before
 p.write_text(after)
 (out/(p.name+".import-only.patch")).write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="upstream/"+p.name,tofile="port-profile/"+p.name)))
 return {"file":p.name,"upstream_blob":blob,"modified_sha256":sha(p)}
headerchanges=[]
for name,blob in [("FlutterKeyPrimaryResponder.h","4714fcfbf5b4af6885549de11fe1a6ecd99fddb7"),("FlutterKeySecondaryResponder.h","bf06b44512c813fd4a4b7bbe66a3cf02cdabe1a5"),("FlutterKeyboardManager.h","45915452bce7a509ae2006bcf36031b1a573e053")]:
 headerchanges.append(adapt(tudir/name,blob,umbrella,'#import "FlutterUIPressProxy.h"'))
headerchanges.append(adapt(tudir/"FlutterViewController_Internal.h","39cfd9bca6456d8a5d2b8052e3843db2081ad126",umbrella,'#import "FlutterUIPressProxy.h"\n#import "FlutterAccessibilityFeatures.h"\n#import "FlutterDisplayLinkManager.h"\n#import "FlutterSplashScreenManager.h"\n#import "KeyboardInsetConsumerDeclarations.h"\n#import "FlutterTranslateConsumerDeclarations.h"'))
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
 m={"target":t,"source":source,"historical_command":old,"command":cmd,"exact_canonical_driver_replay":False,"historical_GN_audit_artifact":18293510875,"canonical_missing_index_artifact":18295300536,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":sha(tools/"clang"),"status":"failed","profile":"historical GN driver path-only; explicit validated Logger and prior UIKit bridge imports; PlatformPlugin two documented equivalent no-animation calls; source-derived Translate declaration only; no canonical credit"}
 def save():(d/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
 save()
 try:
  p=(build/source).resolve()
  got=subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
  assert got==selection[pathlib.Path(t).name],(p,got)
  m["upstream_source_git_blob"]=got;m["upstream_source_sha256"]=sha(p)
  m["source_change"]="only one reversible Logger umbrella redirect; original body unchanged"
  m["source_import_adaptation"]=adapt(p,got,common,'#import "FlutterLogger.h"')
  m["transitive_header_import_adaptations"]=headerchanges
  if "FlutterPlatformPlugin" in t:
   old=p.read_text()
   changes=[("flutterApplication.statusBarHidden = hidden;","[flutterApplication setStatusBarHidden:hidden animated:NO];"),("[flutterApplication setStatusBarStyle:style];","[flutterApplication setStatusBarStyle:style animated:NO];")]
   adapted=old
   for before,after in changes:assert adapted.count(before)==1;adapted=adapted.replace(before,after)
   check=adapted
   for before,after in reversed(changes):check=check.replace(after,before)
   assert check==old
   p.write_text(adapted)
   (d/"documented-deprecated-equivalent-no-animation.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),adapted.splitlines(True),fromfile="port-profile/"+p.name,tofile="port-profile-equivalent/"+p.name)))
   m["source_change"]="Logger import plus two explicitly documented equivalent no-animation legacy status-bar method calls; other original method bodies unchanged; modified source-port profile"
  m["source_sha256"]=sha(p)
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
  original=out/"exact-source-raw"/t;native=out/"exact-source-native"/t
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
  assert m["defined_count"]>0
  defined=subprocess.check_output([str(tools/"llvm-nm"),"--defined-only","--format=posix",str(native)],text=True)
  (d/"all-defined.txt").write_text(defined)
  cls="FlutterDartProject" if "FlutterDartProject" in t else "FlutterPlatformPlugin"
  assert "_OBJC_CLASS_$_"+cls in defined and "_OBJC_METACLASS_$_"+cls in defined
  m["observed_undefined"]=[l.split()[0] for l in (d/"undefined.txt").read_text().splitlines() if l.split()]
  assert "_OBJC_CLASS_$_FlutterLogger" in m["observed_undefined"] and any("_objc_msgSend" in x for x in m["observed_undefined"])
  if cls=="FlutterDartProject":
   for n in ("runConfiguration","lookupKeyForAsset:","domainNetworkPolicy:"):assert n in defined,n
  else:
   for n in ("kOrientationUpdateNotificationName","kOrientationUpdateNotificationKey","kOverlayStyleUpdateNotificationName","kOverlayStyleUpdateNotificationKey"):assert "__ZN7flutter"+str(len(n))+n+"E" in defined,n
   assert "_OBJC_CLASS_$_FlutterTranslateViewController" in m["observed_undefined"]
  m["status"]="verified-dartproject-platform-port-profile-native"
 except (AssertionError,RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,ValueError,struct.error) as e:m["error"]=str(e)[:10000]
 finally:save()
 print("DARTPROJECT_PLATFORM_PORT_PROFILE_TARGET",t,m["status"],m.get("native_sha256",""),m.get("error","")[:4500],flush=True)
 return m
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:res=list(pool.map(execute,rows))
ok=[r for r in res if r["status"]=="verified-dartproject-platform-port-profile-native"]
summary={"schema":"dartproject-platform-port-profile-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","canonical_missing_index_artifact":18295300536,"requested":len(rows),"canonical_credit":0,"historical_driver_path_rebase_only":sum(r.get("historical_driver_arguments_path_rebase_only",False) for r in res),"native_verified":len(ok),"objects":res}
if ok:
 archive=out/f"libFlutterDartProjectPlatformPortProfileNative{len(ok)}.a"
 members=[out/r["native_path"] for r in ok];assert len({p.name for p in members})==len(members)
 ar=tools/"llvm-ar";subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
 assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
 for r,p in zip(ok,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
 summary["archive"]={"name":archive.name,"sha256":sha(archive),"members":[r["target"] for r in ok]}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("DARTPROJECT_PLATFORM_PORT_PROFILE_NATIVE",len(ok),"/",len(rows),"verified",flush=True)
sys.exit(0 if len(ok)==len(rows) else 1)
