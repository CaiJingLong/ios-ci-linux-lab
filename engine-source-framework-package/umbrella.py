import hashlib,json,pathlib,re,shlex,struct,subprocess,sys,zipfile,difflib
w,o,sdk,tools=map(pathlib.Path,sys.argv[1:]); build=w/"source/engine/src/out/ios_release";build.mkdir(parents=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def run(cmd,cwd=build,timeout=120):return subprocess.run([str(x) for x in cmd],cwd=cwd,text=True,capture_output=True,timeout=timeout)
z=zipfile.ZipFile(w/"package.zip");m=json.loads(z.read("manifest.json"))
assert m["public_header_count"]==19 and not m["assembly_ready"]
# Apple framework layout used only as compiler header-search root; never a binary
# or artifact framework bundle. No executable is created in this header dir.
headers=build/"Flutter.framework"
for rel,r in m["inputs"].items():
 if not rel.startswith(("Headers/","Modules/")):continue
 b=z.read("payload/"+rel);assert sha(b)==r["sha256"] and len(b)==r["size"]
 p=headers/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
assert len(list((headers/"Headers").glob("*.h")))==19 and not (headers/"Flutter").exists()
source=z.read("source-proof/FlutterUmbrellaImport.m")
assert blob(source)=="849a05e5a052a23f22937673f816d77090632f98" and source.count(b"#import <Flutter/Flutter.h>")==1
(o/"FlutterUmbrellaImport.m").write_bytes(source)
# Prior public source-backed compatible declarations, not Apple SDK/runtime.
fw=sdk/"System/Library/Frameworks"
changes=[]
def append(p,text):
 before=p.read_text();after=before+text;p.write_text(after);changes.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=str(p)+".before",tofile=str(p)+".after"))
append(fw/"UIKit.framework/Headers/UIKit.h", "\n#import <CoreVideo/CoreVideo.h>\n@class UIUserNotificationSettings, UILocalNotification;\n#ifndef NS_EXTENSION_UNAVAILABLE_IOS\n#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))\n#endif\n")
append(fw/"CoreMedia.framework/Headers/CoreMedia.h","\n#include <CoreVideo/CVPixelBuffer.h>\n")
(o/"public-prior-compatibility-imports.patch").write_text("".join(changes))
hist=zipfile.ZipFile(w/"historical.zip")
rows=json.loads(hist.read("manifest.json"))
candidates=[r for r in rows if "FlutterUmbrellaImport" in str(r.get("target","")) or "FlutterUmbrellaImport" in str(r.get("source",""))]
profile={"original_source_git_blob":blob(source),"original_source_sha256":sha(source),"source_modified":False,"package_artifact":18335261027,"historical_GN_missing_artifact":18293510875,"original_link_graph_artifact":18246390530,"header_search_only_no_framework_binary":True,"target_count_adjustment":0,"compatibility_profile":"pinned independent public isim declaration headers + verified prior adapter and notification/CoreVideo declaration import; not Apple SDK"}
if candidates:
 assert len(candidates)==1
 r=candidates[0];rec=r["target_record"];old=json.loads(rec[3]);src=r["source"];target=r["target"]
 assert "FlutterUmbrellaImport.m" in src and "FlutterUmbrellaImport.o" in target
 assert "/source/engine/src/" in old[0]
 prefix=old[0].split("/source/engine/src/")[0]
 cmd=[x.replace(prefix,str(w)) for x in old]
 assert [x.replace(str(w),prefix) for x in cmd]==old
 assert cmd[cmd.index("-target")+1]=="arm64-apple-ios15.0"
 assert cmd[cmd.index("-c")+1]==src and cmd[cmd.index("-o")+1]==target
 assert pathlib.Path(cmd[0]).is_file() and cmd[0].startswith(str(tools))
 assert (build/cmd[cmd.index("-isysroot")+1]).resolve()==sdk
 profile.update({"historical_original_target":target,"historical_command":old,"path_rebase_only":True,"exact_architecture_and_source_driver":True})
else:
 # Reconstruction is explicitly labeled; never invent an ordinary GN identity.
 src="../../flutter/shell/platform/darwin/ios/framework/Source/FlutterUmbrellaImport.m";target="umbrella-independent.o"
 cmd=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-fobjc-arc","-fblocks","-fapplication-extension","-isysroot",str(sdk),"-F"+str(build),"-c",src,"-o",target]
 profile.update({"historical_original_target":None,"historical_command":None,"path_rebase_only":False,"independent_compile_flags":True})
srcfile=(build/src).resolve();srcfile.parent.mkdir(parents=True,exist_ok=True);srcfile.write_bytes(source)
dest=build/target;dest.parent.mkdir(parents=True,exist_ok=True)
(o/"driver-profile.json").write_text(json.dumps(profile,indent=2))
def verify_native(p):
 b=p.read_bytes();assert struct.unpack_from("<III",b)[:2]==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
 n,sz=struct.unpack_from("<II",b,16);off=32;versions=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz
  if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
  off+=s
 assert off==32+sz and versions==[(2,0xf0000)],versions
 return {"sha256":sha(b),"size":len(b),"platform":2,"minos":"15.0","filetype":"MH_OBJECT"}
def execute(name,argv,p):
 (o/(name+".argv.json")).write_text(json.dumps(argv,indent=2))
 d=run(argv+["-###"]);(o/(name+".driver.log")).write_text(d.stderr+d.stdout)
 r=run(argv);(o/(name+".log")).write_text(r.stdout+r.stderr)
 result={"name":name,"exit":r.returncode,"argv":argv,"errors":[x for x in r.stderr.splitlines() if "error:" in x][:20]}
 if r.returncode==0:
  b=p.read_bytes();(o/(name+".original-output.o")).write_bytes(b)
  result["original_output_sha256"]=sha(b)
  if b[:4]==b"\xcf\xfa\xed\xfe":native=p
  else:
   assert b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"),b[:4]
   native=o/(name+".lowered-native.o")
   lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-x","ir","-c",str(p),"-o",str(native)]
   l=run(lower);(o/(name+".lowering.log")).write_text(l.stdout+l.stderr)
   assert l.returncode==0,l.stderr
  result["native"]=verify_native(native)
  if name=="module-enabled":
   result["actual_module_pcm_files"]=[str(x.relative_to(w)) for x in (w/"module-cache").rglob("*.pcm")]
   result["actual_flutter_module_import_remark"]=any("module 'Flutter'" in x and ("importing" in x or "building" in x) for x in r.stderr.splitlines())
 print("UMBRELLA_RESULT",json.dumps(result),flush=True);return result
# Keep the exact prior native textual import proof. The modular compatibility
# split header must use one canonical existing UserNotifications declaration.
prior=zipfile.ZipFile(w/"prior.zip"); previous=json.loads(prior.read("summary.json"))
original=previous["historical"]; oldbytes=prior.read("historical-or-independent.original-output.o")
assert original["exit"]==0 and sha(oldbytes)==original["native"]["sha256"]=="2866173666317f3f2d799a9cde6a0e0b7a7546b4f5020e32906474198b11d458"
(o/"historical-or-independent.reused-native.o").write_bytes(oldbytes)
assert verify_native(o/"historical-or-independent.reused-native.o")==original["native"]
original["reused_exact_prior_artifact"]=18334209126
un=fw/"UserNotifications.framework/Headers"
umbrella=un/"UserNotifications.h";split=un/"UNUserNotificationCenter.h"
b=umbrella.read_bytes();s=b.decode();old=split.read_text()
(o/"existing-UserNotifications-umbrella.h").write_bytes(b)
(o/"existing-UserNotifications-umbrella-sha.txt").write_text(sha(b)+"\n")
assert "UNUserNotificationCenter.h" not in s, "umbrella already references split header"
protocol=re.search(r"(?ms)^\s*@protocol\s+UNUserNotificationCenterDelegate\b(?![ \t]*;).*?^\s*@end\b",s)
print("ACTUAL_COMPATIBLE_NOTIFICATION_PROTOCOL",protocol.group(0) if protocol else "NONE",flush=True)
assert protocol, "existing umbrella lacks actual protocol"
assert "UNNotificationPresentationOptions" in s
assert all(x in protocol.group(0) for x in ["willPresentNotification:","didReceiveNotificationResponse:","openSettingsForNotification:"]), "existing umbrella lacks one or more exact prior delegate methods"
enum=re.search(r"NS_OPTIONS\s*\(\s*NSUInteger\s*,\s*UNNotificationPresentationOptions\s*\)\s*\{.*?\}",s,re.S)
print("ACTUAL_COMPATIBLE_NOTIFICATION_ENUM",enum.group(0) if enum else "NONE",flush=True)
assert enum and all(x in enum.group(0) for x in ["UNNotificationPresentationOptionBadge","UNNotificationPresentationOptionSound","UNNotificationPresentationOptionAlert","UNNotificationPresentationOptionList","UNNotificationPresentationOptionBanner"]), "existing source enum ABI incomplete"
new="#pragma once\n#import <UserNotifications/UserNotifications.h>\n"
split.write_text(new)
(o/"public-split-header-forward.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="prior-duplicate-declarations",tofile="existing-actual-umbrella-forward")))

# Explicit module-enabled variant separately, not the original command unless
# upstream already enabled it. No final binary or linked consumer produced.
moddest=build/"umbrella-module-enabled.o"
module=list(cmd);module[module.index("-o")+1]=str(moddest)
module.extend(["-fmodules","-fimplicit-module-maps","-fmodules-cache-path="+str(w/"module-cache"),"-Rmodule-build","-Rmodule-import"])
mod=execute("module-enabled",module,moddest)
assert not (headers/"Flutter").exists()
result={"historical":original,"module_enabled":mod,"source_sha256":sha(srcfile.read_bytes()),"actual_original_source_unchanged":True,"public_headers":19,"no_framework_binary":True,"link_attempted":False,"runtime_attempted":False,"profile":profile}
(o/"summary.json").write_text(json.dumps(result,indent=2))
sys.exit(0 if original["exit"]==0 and mod["exit"]==0 and mod.get("actual_flutter_module_import_remark") else 1)
