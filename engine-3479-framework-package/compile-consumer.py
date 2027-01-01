#!/usr/bin/env python3
"""Old original public header/module and real C/ObjC consumer compile only."""
import hashlib,json,pathlib,sys,struct,subprocess,shutil,difflib,re
inp,out,work,sdk,tools=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:]);out.mkdir(parents=True,exist_ok=True);work.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
m=json.loads((inp/"manifest.json").read_text());assert m["engine_revision"]=="89c39edfdfae2949f6806e4a315c0c08522238b7" and m["public_header_count"]==19 and len(m["required_public_export_symbols"])==57 and not m["assembly_ready"]
payload=inp/"payload";headerroot=work/"header-search";fw=headerroot/"Flutter.framework";assert not fw.exists();fw.mkdir(parents=True)
for rel,r in m["inputs"].items():
 if not rel.startswith(("Headers/","Modules/")):continue
 b=(payload/rel).read_bytes();assert len(b)==r["size"] and sha(b)==r["sha256"]
 p=fw/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
# Public compatibility header repairs follow actual prior declaration-only
# import policy, not modified Flutter package headers, no SDK runtime.
system=sdk/"System/Library/Frameworks";diff=[]
def rewrite(p,after):
 before=p.read_text();p.write_text(after);diff.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=str(p)+".before",tofile=str(p)+".after"))
u=system/"UIKit.framework/Headers/UIKit.h"
rewrite(u,u.read_text()+"\n#import <CoreVideo/CoreVideo.h>\n@class UIUserNotificationSettings, UILocalNotification;\n#ifndef NS_EXTENSION_UNAVAILABLE_IOS\n#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))\n#endif\n")
c=system/"CoreMedia.framework/Headers/CoreMedia.h"
rewrite(c,c.read_text()+"\n#include <CoreVideo/CVPixelBuffer.h>\n")
un=system/"UserNotifications.framework/Headers";umbrella=un/"UserNotifications.h"
s=umbrella.read_text();assert "UNUserNotificationCenter.h" not in s
protocol=re.search(r"(?ms)^\s*@protocol\s+UNUserNotificationCenterDelegate\b(?![ \t]*;).*?^\s*@end\b",s)
assert protocol and all(v in protocol.group(0) for v in ("willPresentNotification:","didReceiveNotificationResponse:","openSettingsForNotification:"))
enum=re.search(r"NS_OPTIONS\s*\(\s*NSUInteger\s*,\s*UNNotificationPresentationOptions\s*\)\s*\{.*?\}",s,re.S)
assert enum and all(v in enum.group(0) for v in ("UNNotificationPresentationOptionBadge","UNNotificationPresentationOptionSound","UNNotificationPresentationOptionAlert","UNNotificationPresentationOptionList","UNNotificationPresentationOptionBanner"))
split=un/"UNUserNotificationCenter.h";assert not split.exists()
split.write_text("#pragma once\n#import <UserNotifications/UserNotifications.h>\n");diff.extend(difflib.unified_diff([],split.read_text().splitlines(True),fromfile="/dev/null",tofile=str(split)))
(out/"compatibility-declaration-imports.patch").write_text("".join(diff))
orig=inp/"source-proof/FlutterUmbrellaImport.m";b=orig.read_bytes();assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()=="849a05e5a052a23f22937673f816d77090632f98"
(out/"FlutterUmbrellaImport.m").write_bytes(b)
required=set(m["required_public_export_symbols"]);classes=sorted(n.split("$_",1)[1] for n in required if n.startswith("_OBJC_CLASS_$_"));globals_=sorted(n[1:] for n in required if not n.startswith("_OBJC_"))
assert len(classes)==27 and len(globals_)==3
src='#import <Flutter/Flutter.h>\nconst void *FlutterOldPublicProbe(unsigned i) { switch(i) {\n'
for i,n in enumerate(classes):src+=f' case {i}: return (const void *)[{n} class];\n'
for i,n in enumerate(globals_,len(classes)):src+=f' case {i}: return (const void *){n};\n'
src+=' default: return 0; }}\n'
src+='FlutterEngine *FlutterOldEngineProbe(NSString *name) { FlutterEngine *engine=[[FlutterEngine alloc] initWithName:name]; [engine run]; return engine; }\nFlutterMethodChannel *FlutterOldChannelProbe(NSString *name, FlutterEngine *engine) { return [FlutterMethodChannel methodChannelWithName:name binaryMessenger:engine.binaryMessenger]; }\n'
(out/"PublicConsumer.m").write_text(src)
compiler=subprocess.check_output([str(tools/"clang"),"--version"],text=True);assert "80743bd43fd5b38fedc503308e7a652e23d3ec93" in compiler
(out/"compiler-version.txt").write_text(compiler)
def check_obj(p):
 b=p.read_bytes();assert struct.unpack_from("<IIII",b)==(0xfeedfacf,0x0100000c,0,1); pos=32;platform=[]
 for _ in range(struct.unpack_from("<I",b,16)[0]):
  c,s=struct.unpack_from("<II",b,pos);assert s>=8 and pos+s<=len(b)
  if c==0x32:platform.append(struct.unpack_from("<II",b,pos+8))
  pos+=s
 assert platform==[(2,0xf0000)]
 return {"bytes":len(b),"sha256":sha(b),"platform":2,"minimum_ios":"15.0","filetype":"MH_OBJECT"}
results={}
for n in ("FlutterUmbrellaImport","PublicConsumer"):
 arg=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-fno-objc-arc" if n=="PublicConsumer" else "-fobjc-arc","-fblocks","-fapplication-extension","-isysroot",str(sdk),"-F"+str(headerroot),"-fmodules","-fimplicit-module-maps","-fmodules-cache-path="+str(work/"module-cache"),"-Rmodule-build","-Rmodule-import","-c",str(out/(n+".m")),"-o",str(out/(n+".o"))]
 q=subprocess.run(arg,capture_output=True,text=True,timeout=180);(out/(n+".compile.log")).write_text(q.stdout+q.stderr);assert q.returncode==0,q.stderr
 assert "module 'Flutter'" in q.stderr
 results[n]={"native":check_obj(out/(n+".o")),"command":arg,"module_actual_import":True}
u=subprocess.check_output([str(tools/"llvm-nm"),"-u","-j",str(out/"PublicConsumer.o")],text=True);(out/"PublicConsumer.undefined.txt").write_text(u)
undef=set(u.splitlines());expected={"_OBJC_CLASS_$_"+n for n in classes}|{"_"+n for n in globals_};assert expected<=undef,(expected-undef)
for rel,r in m["inputs"].items():
 if rel.startswith(("Headers/","Modules/")):assert sha((fw/rel).read_bytes())==r["sha256"]
assert not (fw/"Flutter").exists()
summary={"engine_revision":m["engine_revision"],"source_input_manifest_sha256":sha((inp/"manifest.json").read_bytes()),"public_headers":19,"public_export_requirements":57,"expected_consumer_flutter_imports":sorted(expected),"actual_consumer_undefined":sorted(undef),"results":results,"actual_module_import":True,"compiler":compiler,"apple_sdk_used":False,"binary_package_created":False,"consumer_strict_link_attempted":False,"device_runtime_verified":False}
(out/"header-consumer-compile-receipt.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
print("OLD_ACTUAL_PUBLIC_HEADER_CONSUMER_COMPILED",json.dumps({"required_exports":57,"expected_consumer_flutter_imports":len(expected),"native":results["PublicConsumer"]["native"],"umbrella":results["FlutterUmbrellaImport"]["native"]}),flush=True)
