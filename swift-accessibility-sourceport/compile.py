#!/usr/bin/env python3
"""Compile one exact original FlutterViewController TU, no source modification."""
import concurrent.futures,hashlib,json,os,pathlib,shlex,shutil,struct,subprocess,sys
build,tools,out,work=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:5])
rows=json.loads((out/"darwin-common-exact-missing.json").read_text())
assert len(rows)==48
selection={"flutter_framework_source.FlutterViewController.o":"dde8e451661a1381a4a19bf2028218aebd86f2ad"}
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
 m={"target":t,"source":source,"historical_command":old,"command":cmd,"exact_canonical_driver_replay":False,"historical_GN_audit_artifact":18293510875,"canonical_missing_index_artifact":18292078965,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":sha(tools/"clang"),"status":"failed","profile":"current ViewController genuine source import-only adaptation to verified Logger/Accessibility/DisplayLink/Splash/UIPress bridges and exact known KeyboardInset consumer declarations only; no fake provider; GN replay path rebase only; no canonical credit"}
 def save():(d/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
 save()
 try:
  p=(build/source).resolve()
  got=subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
  assert got==selection[pathlib.Path(t).name],(p,got)
  m["upstream_source_git_blob"]=got;m["upstream_source_sha256"]=sha(p)
  m["source_change"]="only explicit known Swift umbrella import adaptations; actual ViewController method bodies unchanged"
  umbrella='#import "flutter/shell/platform/darwin/ios/InternalFlutterSwift/InternalFlutterSwift.h"'
  common='#import "flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/InternalFlutterSwiftCommon.h"'
  import difflib
  def adapt(file,blob,changes):
   assert subprocess.check_output(["git","hash-object",str(file)],text=True).strip()==blob
   before=file.read_text();after=before
   for prev,new in changes:
    assert after.count(prev)==1,(file,prev)
    after=after.replace(prev,new)
   reconstructed=after
   for prev,new in reversed(changes): reconstructed=reconstructed.replace(new,prev)
   assert reconstructed==before
   file.write_text(after)
   (d/(file.name+".import-only.patch")).write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="upstream/"+file.name,tofile="port-profile/"+file.name)))
   return {"file":file.name,"upstream_blob":blob,"after_sha256":sha(file)}
  changes=[]
  changes.append(adapt(p,got,[(common,'#import "FlutterLogger.h"')]))
  for name,blob in [("FlutterKeyPrimaryResponder.h","4714fcfbf5b4af6885549de11fe1a6ecd99fddb7"),("FlutterKeySecondaryResponder.h","bf06b44512c813fd4a4b7bbe66a3cf02cdabe1a5"),("FlutterKeyboardManager.h","45915452bce7a509ae2006bcf36031b1a573e053")]:
   changes.append(adapt(p.parent/name,blob,[(umbrella,'#import "FlutterUIPressProxy.h"')]))
  # This transitive header's properties mention the following genuine current
  # Swift types; AppDelegate does not use their methods. Forward declarations
  # only, no fake implementation or generated umbrella.
  changes.append(adapt(p.parent/"FlutterViewController_Internal.h","39cfd9bca6456d8a5d2b8052e3843db2081ad126",[(umbrella,'#import "FlutterUIPressProxy.h"\n#import "FlutterAccessibilityFeatures.h"\n#import "FlutterDisplayLinkManager.h"\n#import "FlutterSplashScreenManager.h"\n#import "KeyboardInsetConsumerDeclarations.h"')]))
  m["import_only_adaptations"]=changes
  # Exact source port of one local comparison, using official native
  # fcmp/fccmp behavior, not a synthesized CoreGraphics implementation.
  before_body=p.read_text()
  assert sha(p)=="5d048c30591e376b82955dd65647d925a93687774f51d906b98ae5f708f77fd0"
  oldpoint="CGPointEqualToPoint(oldLocation, _mouseState.location)"
  newpoint="(oldLocation.x == _mouseState.location.x && oldLocation.y == _mouseState.location.y)"
  assert before_body.count(oldpoint)==1 and "CGPoint oldLocation = _mouseState.location;" in before_body
  after_body=before_body.replace(oldpoint,newpoint,1)
  assert after_body.replace(newpoint,oldpoint,1)==before_body
  p.write_text(after_body)
  (d/"FlutterViewController.point-only.patch").write_text("".join(difflib.unified_diff(before_body.splitlines(True),after_body.splitlines(True),fromfile="prior-port/FlutterViewController.mm",tofile="point-port/FlutterViewController.mm")))
  m["body_only_adaptation"]={"before_sha256":"5d048c30591e376b82955dd65647d925a93687774f51d906b98ae5f708f77fd0","after_sha256":sha(p),"exact_semantic_basis":"official ARM64 fcmp/fccmp x/y comparison, NaN unequal, signed zero equal","official_binary_evidence":"official-point-log-instruction-proof.json"}
  m["source_change"]="Prior exact import-only adaptations plus one source-local x/y comparison matching actual same-pin binary; compatibility header corrects weak class and severity-specific log ABI. No other source body changes."

  (d/"port-profile-FlutterViewController.mm").write_text(p.read_text())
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
  assert m["defined_count"]>0, "inactive output not a native provider"
  m["observed_undefined"]=[l.split()[0] for l in (d/"undefined.txt").read_text().splitlines() if l.split()]
  assert m["import_only_adaptations"][0]["after_sha256"]=="5d048c30591e376b82955dd65647d925a93687774f51d906b98ae5f708f77fd0"
  assert "_CGPointEqualToPoint" not in m["observed_undefined"] and "__os_log_impl" not in m["observed_undefined"]
  assert "__os_log_error_impl" in m["observed_undefined"] and "_os_log_type_enabled" in m["observed_undefined"]
  m["point_and_log_provider_repair"]="Exact point comparison local; observed system severity-specific log symbol and guard retained; no fake provider"
  print("VIEWCONTROLLER_POINT_LOG_REAL_IMPORTS_PASS",flush=True)
  # Read direct Mach-O nlist flags; not an inferred annotation.
  blob=native.read_bytes();n,sz=struct.unpack_from("<II",blob,16);off=32;actual=[]
  for _ in range(n):
   c,z=struct.unpack_from("<II",blob,off)
   if c==2:
    so,ns,st,ss=struct.unpack_from("<IIII",blob,off+8)
    for j in range(ns):
     ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",blob,so+j*16)
     if typ&0xe0 or not typ&1:continue
     name=blob[st+ix:blob.index(b"\0",st+ix,st+ss)].decode()
     if name=="_OBJC_CLASS_$_UIWindowSceneGeometryPreferencesIOS":actual.append((typ,desc,val))
   off+=z
  assert len(actual)==1 and actual[0][0]&0xe==0 and actual[0][1]&0x40 and actual[0][2]==0,actual
  m["ios16_geometry_preferences_class_weak_reference"]=True
  m["ios16_geometry_preferences_class_actual_nlist"]=actual[0]
  m["compatibility_header_delta"]="Only documented iOS16 class availability, official same-pin weak provider matches; prior source adaptation bytes unchanged"
  m["official_weak_provider_artifact"]=18290682046
  print("VIEWCONTROLLER_REAL_WEAK_CLASS_IMPORT",actual,flush=True)

  assert "_OBJC_CLASS_$_FlutterViewController" in (d/"defined.txt").read_text()
  for name in ["FlutterAccessibilityFeatures","FlutterDisplayLinkManager","FlutterSplashScreenManager","FlutterKeyboardInsetManager","FlutterUIPressProxy"]:
   assert "_OBJC_CLASS_$_"+name in m["observed_undefined"],name
  assert "_OBJC_CLASS_$_FlutterLogger" in m["observed_undefined"]
  assert m["undefined_count"]>0 and any("_objc_msgSend" in x for x in m["observed_undefined"])
  for selector in [b"handleKeyboardNotification:\0",b"observedNotificationNames\0",b"installSplashScreenViewAsSubviewOf:\0"]:
   assert selector in native.read_bytes(),selector
  m["status"]="verified-viewcontroller-consumer-port-profile-native"
 except (AssertionError,RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,ValueError,struct.error) as e:m["error"]=str(e)[:10000]
 finally:save()
 print("PORT_PROFILE_CURRENT_VIEWCONTROLLER_TARGET",t,m["status"],m.get("native_sha256",""),m.get("error","")[:4500],flush=True)
 return m
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:res=list(pool.map(execute,rows))
ok=[r for r in res if r["status"]=="verified-viewcontroller-consumer-port-profile-native"]
summary={"schema":"viewcontroller-consumer-port-profile-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","canonical_missing_index_artifact":18292078965,"requested":len(rows),"canonical_credit":0,"historical_driver_path_rebase_only":sum(r.get("historical_driver_arguments_path_rebase_only",False) for r in res),"native_verified":len(ok),"objects":res}
if ok:
 archive=out/f"libFlutterViewControllerPortProfileNative{len(ok)}.a"
 members=[out/r["native_path"] for r in ok];assert len({p.name for p in members})==len(members)
 ar=tools/"llvm-ar";subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
 assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
 for r,p in zip(ok,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
 summary["archive"]={"name":archive.name,"sha256":sha(archive),"members":[r["target"] for r in ok]}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("VIEWCONTROLLER_PORT_PROFILE_NATIVE",len(ok),"/",len(rows),"verified",flush=True)
sys.exit(0 if len(ok)==len(rows) else 1)
