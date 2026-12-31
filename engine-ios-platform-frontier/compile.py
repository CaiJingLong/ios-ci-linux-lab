#!/usr/bin/env python3
"""Real current iOS platform integration and Metal source-port implementation groups."""
import concurrent.futures,hashlib,json,os,pathlib,re,shlex,shutil,struct,subprocess,sys
build,tools,out,work=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:5]);group=sys.argv[5]
rows=json.loads((out/"darwin-common-exact-missing.json").read_text())
assert len(rows)==48
groups={
"external":{"flutter_framework_source.ios_external_texture_metal.o":"3414f7fd159c04af1d05db1ccbc57a7338560fc5"},
"rendering":{"flutter_framework_source.rendering_api_selection.o":"1417099d26c3fc4ecc328736f0b0ef46faa958e8"},
"platform":{
"flutter_framework_source.ios_surface.o":"37e9cf6b41f40be75c927fab7f08dc3e7f3fdbda",
"flutter_framework_source.ios_context.o":"7ae306c6d8269321f8dcc9f052c726a2c83a1606",
"flutter_framework_source.platform_view_ios.o":"0f7f1ab6b27654b6f945b2854855ab0d01545a5a"},
"metal":{
"flutter_framework_source.rendering_api_selection.o":"1417099d26c3fc4ecc328736f0b0ef46faa958e8",
"flutter_framework_source.ios_context_metal_impeller.o":"116ba7d07090219dbca0255057288451c76e4f4b",
"flutter_framework_source.ios_surface_metal_impeller.o":"e4d47641dd82db07f95e4f66429f0509ea77a625",
"flutter_framework_source.FlutterMetalLayer.o":"5f7a665230413e1de74ac1232f9e8689047e916f"}}
selection=groups[group]
original_names={"flutter_framework_source.ios_context_metal_impeller.o","flutter_framework_source.ios_surface_metal_impeller.o","flutter_framework_source.ios_external_texture_metal.o"}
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
tudir=build.parent.parent/"flutter/shell/platform/darwin/ios/framework/Source"
umbrella='#import "flutter/shell/platform/darwin/ios/InternalFlutterSwift/InternalFlutterSwift.h"'
common='#import "flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/InternalFlutterSwiftCommon.h"'
import difflib
def adapt(p,blob,changes,out_dir):
 assert subprocess.check_output(["git","hash-object",str(p)],text=True).strip()==blob
 before=p.read_text();after=before
 for old,new in changes:
  assert after.count(old)==1,(p,old)
  after=after.replace(old,new)
 reconstructed=after
 # Reversible by line replacement; empty import removal must retain explicit marker.
 for old,new in reversed(changes):
  assert new and reconstructed.count(new)==1,(p,new)
  reconstructed=reconstructed.replace(new,old)
 assert reconstructed==before
 p.write_text(after)
 (out_dir/(p.name+".import-only.patch")).write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="upstream/"+p.name,tofile="port-profile/"+p.name)))
 return {"file":str(p),"upstream_blob":blob,"modified_sha256":sha(p)}
headerchanges=[]
if group=="platform":
 # Only PlatformViewIOS includes these known generated-header consumers.
 for name,blob in [("FlutterKeyPrimaryResponder.h","4714fcfbf5b4af6885549de11fe1a6ecd99fddb7"),("FlutterKeySecondaryResponder.h","bf06b44512c813fd4a4b7bbe66a3cf02cdabe1a5"),("FlutterKeyboardManager.h","45915452bce7a509ae2006bcf36031b1a573e053")]:
  headerchanges.append(adapt(tudir/name,blob,[(umbrella,'#import "FlutterUIPressProxy.h"')],out))
 headerchanges.append(adapt(tudir/"FlutterViewController_Internal.h","39cfd9bca6456d8a5d2b8052e3843db2081ad126",[(umbrella,'#import "FlutterUIPressProxy.h"\n#import "FlutterAccessibilityFeatures.h"\n#import "FlutterDisplayLinkManager.h"\n#import "FlutterSplashScreenManager.h"\n#import "KeyboardInsetConsumerDeclarations.h"')],out))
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
 m={"target":t,"source":source,"historical_command":old,"command":cmd,"exact_canonical_driver_replay":False,"historical_GN_audit_artifact":18293510875,"canonical_missing_index_artifact":18327445632,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":sha(tools/"clang"),"status":"failed","profile":"real current original source, exact historical GN path-only; explicit prior verified public header profile and bridge import adaptations only where needed; original Metal candidates separate, no automatic canonical credit"}
 def save():(d/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
 save()
 try:
  p=(build/source).resolve()
  got=subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
  assert got==selection[pathlib.Path(t).name],(p,got)
  m["upstream_source_git_blob"]=got;m["upstream_source_sha256"]=sha(p)
  m["source_change"]="none"
  is_original=pathlib.Path(t).name in original_names
  changes=[]
  if "platform_view_ios" in t:
   assert "FlutterDisplayLinkManager.shared" in p.read_text()
   changes=[(common,"// unused common Swift umbrella omitted in explicit port profile"),(umbrella,'#import "flutter/shell/platform/darwin/ios/framework/Source/FlutterDisplayLinkManager.h"')]
  elif "FlutterMetalLayer" in t:
   assert "FlutterLogger" in p.read_text()
   changes=[(common,'#import "FlutterLogger.h"'),(umbrella,"// unused iOS Swift umbrella omitted in explicit port profile")]
  elif "ios_surface.o" in t or "ios_context.o" in t:
   assert not re.search(r"FlutterLogger|FlutterDisplayLinkManager|FlutterTracing|FlutterTraceScope",p.read_text())
   changes=[(common,'#import "flutter/shell/platform/darwin/common/framework/Headers/FlutterMacros.h"')]
  elif "rendering_api_selection" in t:
   assert not re.search(r"FlutterLogger|FlutterDisplayLinkManager|FlutterTracing|FlutterTraceScope",p.read_text())
   old_eagl="#include <QuartzCore/CAEAGLLayer.h>"
   assert p.read_text().count(old_eagl)==1
   assert not re.search(r"\bCAEAGLLayer\b",p.read_text().replace(old_eagl,"")), "real source reference cannot be removed"
   changes=[(common,"// unused common Swift umbrella omitted in explicit port profile"),(old_eagl,"// unused legacy CAEAGLLayer header omitted; no source references")]
  if changes:
   m["source_import_adaptation"]=adapt(p,got,changes,d)
   m["source_change"]="explicit import-only known bridge/unused umbrella adaptation; original implementation bodies unchanged"
  assert is_original==(not bool(changes)),(t,changes)
  m["source_sha256"]=sha(p)
  m["exact_canonical_driver_replay"]=is_original
  m["canonical_original_candidate"]=is_original
  m["transitive_header_import_adaptations"]=headerchanges
  drv=subprocess.run(cmd+["-###"],cwd=build,text=True,capture_output=True,check=True,timeout=30)
  cc1=[shlex.split(l) for l in (drv.stdout+drv.stderr).splitlines() if '"-cc1"' in l]
  assert len(cc1)==1 and cc1[0][cc1[0].index("-triple")+1]=="arm64-apple-ios15.0.0" and "-fobjc-arc" in cc1[0]
  (d/"driver-proof.json").write_text(json.dumps({"historical":old,"rebased":cmd,"cc1":cc1[0],"path_rebase_only":True},indent=2)+"\n")
  m["target_triple"]="arm64-apple-ios15.0.0";m["historical_driver_arguments_path_rebase_only"]=True
  dest=build/t;dest.parent.mkdir(parents=True,exist_ok=True)
  if group=="rendering":
   # Inspect only preprocessed lines mapped to the exact original TU; imported
   # public compatibility headers may mention unrelated types.
   precmd=list(cmd)
   assert precmd.count("-c")==1 and precmd.count("-o")==1
   precmd.remove("-c");precmd[precmd.index("-o")+1]="-"
   precmd.extend(["-E","-Wno-error=unused-command-line-argument"])
   m["preprocess_probe_command"]=precmd
   pre=subprocess.run(precmd,cwd=build,text=True,capture_output=True,timeout=120)
   (d/"preprocess.log").write_text(pre.stderr)
   assert pre.returncode==0,pre.stderr[-5000:]
   source_lines=[];current=False
   for line in pre.stdout.splitlines():
    mline=re.match(r'^#\s+\d+\s+"([^"]+)"',line)
    if mline:
     current=mline.group(1).endswith("/rendering_api_selection.mm");continue
    if current:source_lines.append(line)
   prebody="\n".join(source_lines)
   assert "GetCoreAnimationLayerClass" in prebody and "FlutterMetalLayer" in prebody and "CAMetalLayer" in prebody
   assert not re.search(r"\bCAEAGLLayer\b",prebody)
   (d/"preprocessed-actual-tu.txt").write_text(prebody+"\n")
   m["preprocessed_actual_tu_no_legacy_CAEAGLLayer_reference"]=True
   m["preprocessed_original_tu_sha256"]=sha(d/"preprocessed-actual-tu.txt")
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
  m["observed_undefined"]=[l.split()[0] for l in (d/"undefined.txt").read_text().splitlines() if l.split()]
  required=[]
  if "platform_view_ios" in t:
   required=["__ZN7flutter15PlatformViewIOS10attachViewEP11FlutterView","__ZN7flutter15PlatformViewIOS22SetOwnerViewControllerEP21FlutterViewController","__ZN7flutter15PlatformViewIOS23RegisterExternalTextureExPU25objcproto14FlutterTexture8NSObject","__ZN7flutter15PlatformViewIOSC1ERNS_12PlatformView8DelegateEP30FlutterPlatformViewsControllerRKNS_11TaskRunnersERKNSt4__fl10shared_ptrIKN3fml10SyncSwitchEEE","__ZN7flutter15PlatformViewIOSC1ERNS_12PlatformView8DelegateERKNSt4__fl10shared_ptrINS_10IOSContextEEEP30FlutterPlatformViewsControllerRKNS_11TaskRunnersE"]
   assert "_OBJC_CLASS_$_FlutterDisplayLinkManager" in m["observed_undefined"]
  elif "rendering_api_selection" in t:
   required=["__ZN7flutter26GetCoreAnimationLayerClassEv"]
   assert "_OBJC_CLASS_$_FlutterMetalLayer" in m["observed_undefined"]
   assert "_MTLCreateSystemDefaultDevice" in m["observed_undefined"]
   dis=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--disassemble",str(native)],text=True,timeout=40)
   (d/"native-metal-selection-disassembly.txt").write_text(dis)
   assert re.search(r"\bmov\s+[wx]2,\s*#(?:0x)?5\b",dis), "actual native supportsFeatureSet value not found"
   m["actual_metal_featureset_constant_arg"]=5
  elif "ios_external_texture_metal" in t:
   required=["__ZN7flutter23IOSExternalTextureMetalC1EP33FlutterDarwinExternalTextureMetal","IOSExternalTextureMetalD1","IOSExternalTextureMetal5Paint","MarkNewFrameAvailable","OnGrContextCreated","OnTextureUnregistered"]
   assert "_objc_msgSend" in m["observed_undefined"]
  elif "ios_surface_metal_impeller" in t:
   required=["IOSSurfaceMetalImpeller","CreateGPUSurface","GetCAMetalLayer"]
  elif "ios_context_metal_impeller" in t:
   required=["IOSContextMetalImpeller","GetImpellerContext","GetAiksContext","CreateExternalTexture"]
   assert "_OBJC_CLASS_$_FlutterDarwinContextMetalImpeller" in m["observed_undefined"]
  elif "ios_surface.o" in t:
   required=["__ZN7flutter10IOSSurface6CreateERKNSt4__fl10shared_ptrINS_10IOSContextEEEP7CALayer"]
   assert any("IOSSurfaceMetalImpeller" in x for x in m["observed_undefined"])
  elif "ios_context.o" in t:
   required=["__ZN7flutter10IOSContext6Create","GetImpellerContext","GetAiksContext"]
   assert any("IOSContextMetalImpeller" in x for x in m["observed_undefined"])
  else:
   required=["_OBJC_CLASS_$_FlutterMetalLayer","_OBJC_METACLASS_$_FlutterMetalLayer","enabled","nextDrawable"]
   assert "_OBJC_CLASS_$_FlutterLogger" in m["observed_undefined"]
  assert all(n in defined for n in required),(t,required)
  m["required_real_definitions"]=required
  assert not any(re.search(r"\bimpeller_(?:entity|framebuffer_blend|modern)_shaders_(?:data|length)\b",l.lstrip("_")) for l in defined.splitlines()),"No offline shader payload can be generated by this compile"
  m["status"]="verified-exact-source-native" if is_original else "verified-ios-integration-port-native"
 except (AssertionError,RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,ValueError,struct.error) as e:m["error"]=str(e)[:10000]
 finally:save()
 print("IOS_PLATFORM_FRONTIER_TARGET",t,m["status"],m.get("native_sha256",""),m.get("error","")[:4500],flush=True)
 return m
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:res=list(pool.map(execute,rows))
ok=[r for r in res if r["status"] in ("verified-exact-source-native","verified-ios-integration-port-native")]
summary={"schema":"ios-platform-integration-frontier-v1","group":group,"canonical_candidates":sum(r["status"]=="verified-exact-source-native" for r in ok),"modified_port_candidates":sum(r["status"]=="verified-ios-integration-port-native" for r in ok),"engine":"95122026668d749d712dbdb069255e7385e5029f","canonical_missing_index_artifact":18327445632,"requested":len(rows),"canonical_credit":0,"historical_driver_path_rebase_only":sum(r.get("historical_driver_arguments_path_rebase_only",False) for r in res),"native_verified":len(ok),"objects":res}
if ok:
 archive=out/f"libFlutterIOSPlatformFrontierNative{len(ok)}.a"
 members=[out/r["native_path"] for r in ok];assert len({p.name for p in members})==len(members)
 ar=tools/"llvm-ar";subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
 assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
 for r,p in zip(ok,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
 summary["archive"]={"name":archive.name,"sha256":sha(archive),"members":[r["target"] for r in ok]}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("IOS_PLATFORM_FRONTIER_NATIVE",len(ok),"/",len(rows),"verified",flush=True)
sys.exit(0 if len(ok)==len(rows) else 1)
