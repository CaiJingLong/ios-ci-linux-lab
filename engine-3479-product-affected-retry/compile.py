#!/usr/bin/env python3
"""Build a deterministic subset of real corrected Dart AOT GN object commands."""
import concurrent.futures,contextlib,hashlib,json,pathlib,shlex,struct,subprocess,sys,tarfile,threading,os
P=pathlib.Path
build,out,plan,tools,shard=map(P,sys.argv[1:])
index=int(str(shard));assert index in range(5)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hexb(x):return hashlib.sha256(x).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
def read(p):return json.loads(p.read_text())
summary=read(plan/"product-graph-delta.json")
assert sha(plan/"product-graph-delta.json")=="7794073d1afb98d016ebd03323c67dc1920034e4851085ace1617d3dcf3b33c6"
assert summary["product"]["unique_link_object_members"]==3031 and summary["product_profile"]["dart_runtime_product"]==282
assert sha(plan/"target-delta.json")=="9cbee78858b132ea2bc5a1e1e3648573c9905a16e1cbb61d964b08361bf73ceb"
deltas={r["target"]:r for r in read(plan/"target-delta.json")}
census={r["target"] for r in read(plan/"product/ordered-link-object-census.json")}
assert len(census)==3031 and sha(plan/"product/libFlutter.dylib.rsp.exact-in_newline")=="485333d6c92dab20f86cacdba9265aaecf1ce907b184324356415424385173e1"
commands={};generator=[]
for line in (plan/"product/ninja-commands.txt").read_text().splitlines():
 if not line.strip():continue
 try:a=shlex.split(line)
 except ValueError:continue
 if len(a)>2 and a[0]=="/usr/bin/python3" and a[1].endswith("/tools/make_version.py") and "gen/flutter/third_party/dart/runtime/version.cc" in a:
    generator.append(a)
 if "-o" not in a:continue
 t=a[a.index("-o")+1]
 if t not in census:continue
 if not (t=='obj/flutter/lib/io/io.dart_io.o' or (deltas[t]['status'] not in ('removed','command-changed') and (deltas[t]['status']=='graph-dirty' or any(x.startswith('-I') and 'third_party/dart/runtime' in x for x in a)))):continue
 assert t not in commands
 assert a[0] in (str(tools/"clang"),str(tools/"clang++"))
 norm=[x.replace(str(build.parents[2]),"<WORK>") for x in a]
 # The known work root is /home/runner/work/_temp/engine-3479-pure-linux.
 work=build.parents[4];norm=[x.replace(str(work),"<WORK>") for x in a]
 assert hexb(json.dumps(norm,separators=(",",":")).encode())==deltas[t]["new_command_sha256"],(t,norm[:3],work)
 commands[t]=a
assert len(commands)==227 and len(generator)==1
lanes=[["obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterAppDelegate.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterEngine.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterHeadlessDartRunner.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterKeyboardInsetManager.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterMetalLayer.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformPlugin.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.accessibility_bridge.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.vsync_waiter_ios.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.platform_view_ios.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.rendering_api_selection.o"],["obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterChannelKeyResponder.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterEmbedderKeyResponder.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterEngineGroup.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterKeyboardManager.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSceneLifeCycle.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.TextInputSemanticsObject.o"],["obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterDartProject.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterOverlayView.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformViewsController.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPluginAppLifeCycleDelegate.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSceneDelegate.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSharedApplication.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextureRegistryRelay.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.SemanticsObject.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.overlay_layer_pool.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_context.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_context_metal_impeller.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_context_noop.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_texture_metal.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_view_embedder.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_noop.o","obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinExternalTextureMetal.o","obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalImpeller.o"],["obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformViews.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextInputPlugin.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterView.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterViewController.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_metal_impeller.o"],["obj/flutter/shell/gpu/gpu_surface_metal.gpu_surface_metal_delegate.o","obj/flutter/shell/platform/embedder/embedder_as_internal_library.embedder.o","obj/flutter/shell/platform/embedder/embedder_as_internal_library.embedder_external_texture_metal.o","obj/flutter/shell/platform/embedder/embedder_as_internal_library.embedder_surface_metal_impeller.o"]]
assert list(map(len,lanes))==[10,6,18,5,4]
assert len({t for lane in lanes for t in lane})==43 and all(t in commands for lane in lanes for t in lane)
save(out/"product-affected-retry-map.json",{"graph_artifact":18446345175,"retry_only_from_run":53251130909,"lanes":lanes,"no_prior_object_reuse":True,"success_184_not_rebuilt":True})
lane=lanes[index];rawdir=out/"payloads/raw";nativedir=out/"payloads/native";logs=out/"target-logs";logs.mkdir(parents=True,exist_ok=True)
def run(label,args,timeout=240):
 q=subprocess.run(list(map(str,args)),cwd=build,capture_output=True,timeout=timeout)
 (logs/(label+".log")).write_bytes(q.stdout+q.stderr)
 return q
version="obj/BUILD_DIR/gen/flutter/third_party/dart/runtime/libdart_aotruntime.version.o"
if version in lane:
 p=build/"gen/flutter/third_party/dart/runtime/version.cc";p.parent.mkdir(parents=True,exist_ok=True)
 assert not p.exists()
 q=run("version-generator",generator[0],120)
 good_version=q.returncode==0 and p.exists() and b"0451907c2eaa8467e848c0067bfe8ed4" in p.read_bytes()
 save(out/"version-cc-receipt.json",{"actual_generator_argv":generator[0],"generator_exit":q.returncode,"generated_sha256":sha(p) if p.exists() else None,"generated_bytes":p.stat().st_size if p.exists() else 0,"expected_snapshot_version":"0451907c2eaa8467e848c0067bfe8ed4","matches_existing_app_version":good_version,"source_pin":"416e33b0ffaef062a60ec966bb8c82ed2b83f128"})
 if p.exists():
  (out/"version.cc").write_bytes(p.read_bytes())
  if not good_version:p.unlink()
def macho(p):
 b=p.read_bytes();h=struct.unpack_from("<8I",b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==1;off=32;v=[]
 for _ in range(h[4]):
  c,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=32+h[5]
  if c==0x32:v.append(struct.unpack_from("<III",b,off+8))
  off+=n
 assert off==32+h[5] and len(v)==1 and v[0][:2]==(2,0xf0000)
 return v[0]
def compile_target(t):
 a=commands[t];label=t.replace("/","__")
 row={"target":t,"actual_argv":a,"normalized_argv_sha256":deltas[t]["new_command_sha256"],"status":"pending","source_profile":"PRODUCT graph affected Flutter consumer actual GN command; old pinned public compatibility input headers; generated file deps independently hashed, no prior object reused"}
 try:
  assert "-c" in a
  src=(build/a[a.index("-c")+1]).resolve();assert src.is_file(),src
  row["source_sha256"]=sha(src)
  raw=build/t;assert not raw.exists();raw.parent.mkdir(parents=True,exist_ok=True)
  q=run(label+".driver",a+["-###"],30);driver=q.stderr.decode(errors="replace")
  assert q.returncode==0 and "arm64-apple-ios15.0.0" in driver 
  q=run(label+".compile",a)
  if q.returncode:row.update(status="source-compile-failed",exit_code=q.returncode,diagnostic_excerpt=(q.stdout+q.stderr).decode(errors="replace")[-1600:]);return row
  assert raw.is_file()
  # Actual Ninja -MMD depfile preserves user/generated header provenance.
  depfile=build/a[a.index('-MF')+1];assert depfile.is_file()
  row['depfile_sha256']=sha(depfile); (logs/(label+'.actual-depfile.d')).write_bytes(depfile.read_bytes())
  text=depfile.read_text().replace(chr(92)+chr(10),' ')
  # Generated inputs are not silently credited, preserve exact file identities.
  deps=shlex.split(text.split(':',1)[1]);row['generated_dependencies']=[{'path':x,'sha256':sha(build/x)} for x in deps if x.startswith('gen/') and (build/x).is_file()]
  row['dart_dependencies']=[{'path':x,'sha256':sha(build/x)} for x in deps if 'third_party/dart/' in x and (build/x).is_file()]
  rp=rawdir/t;rp.parent.mkdir(parents=True,exist_ok=True);rp.write_bytes(raw.read_bytes());row.update(raw_sha256=sha(rp),raw_bytes=rp.stat().st_size)
  np=nativedir/t;np.parent.mkdir(parents=True,exist_ok=True)
  if rp.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    row["raw_kind"]="llvm-bitcode"
    ir=build/(t+".ll");q=run(label+".ir",[tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",rp,"-o",ir])
    assert q.returncode==0 and ir.is_file()
    # A literal triple attestation from genuine LLVM output; never keep
    # debug text, only its digest and original raw bitcode.
    with ir.open() as f:
     pre="".join(f.readline() for _ in range(12))
    assert 'target triple = "arm64-apple-ios15.0.0"' in pre
    row["ir_sha256"]=sha(ir);ir.unlink()
    q=run(label+".native",[tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",rp,"-o",np])
    if q.returncode:row.update(status="native-lower-failed",exit_code=q.returncode,diagnostic_excerpt=(q.stdout+q.stderr).decode(errors="replace")[-1600:]);return row
  else:
    row["raw_kind"]="macho-arm64-ios";macho(rp);np.write_bytes(rp.read_bytes())
  row["native_platform"]=macho(np);row.update(native_sha256=sha(np),native_bytes=np.stat().st_size)
  nm=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--format=posix",str(np)],text=True)
  (logs/(label+".symbols.txt")).write_text(nm)
  # Do not silently accept a known six-column structure in newly rebuilt VM.
  assert "CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEhPKcEE" not in nm
  row["status"]="verified-product-object"
 except Exception as ex:row["status"]="verification-failed";row["diagnostic_excerpt"]=str(ex)[-1600:]
 finally:
  if row["status"]!="verified-product-object":
    for q in (rawdir/t,nativedir/t):
     if q.is_file():q.unlink()
  print("PRODUCT_AOT_TARGET",index,t,row["status"],flush=True)
 return row
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 for row in pool.map(compile_target,lane):
  rows.append(row);save(out/"product-affected-object-receipts.json",rows)
good=[r for r in rows if r["status"]=="verified-product-object"]
payloads=out/"payloads"
bytes_total=sum(p.stat().st_size for p in payloads.rglob("*") if p.is_file())
assert bytes_total<=900_000_000,bytes_total
if good:
 tar=out/"verified-product-aot.tar"
 with tarfile.open(tar,"w") as z:
  for r in sorted(good,key=lambda x:x["target"]):
   for k,d in (("raw",rawdir),("native",nativedir)):
    p=d/r["target"];assert sha(p)==r[k+"_sha256"]
    info=z.gettarinfo(str(p),arcname=k+"/"+r["target"]);info.uid=0;info.gid=0;info.uname="";info.gname="";info.mtime=0
    with p.open("rb") as f:z.addfile(info,f)
 compressed=out/"verified-product-aot.tar.zst";subprocess.run(["zstd","-3","-T2","-f",str(tar),"-o",str(compressed)],check=True);assert compressed.stat().st_size<=650_000_000
 packed={"packed_sha256":sha(compressed),"packed_bytes":compressed.stat().st_size,"tar_sha256":sha(tar),"tar_bytes":tar.stat().st_size}
 tar.unlink()
 for p in payloads.rglob("*"):
  if p.is_file():p.unlink()
else:packed={}
summary={"lane":index,"planned":len(lane),"verified":len(good),"failed":[{"target":r["target"],"status":r["status"],"diagnostic_excerpt":r.get("diagnostic_excerpt","")} for r in rows if r["status"]!="verified-product-object"],"retained_expanded_payload_bytes":bytes_total,"packed":packed,"actual_graph_artifact":18446345175,"no_link_no_runtime":True}
save(out/"product-affected-lane-summary.json",summary);print("PRODUCT_AOT_LANE_RESULT",json.dumps(summary),flush=True)
assert len(good)==len(lane)
