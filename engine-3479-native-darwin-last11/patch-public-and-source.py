import pathlib,sys,subprocess,re,json,difflib,urllib.request,hashlib
sdk,checkout,out=map(pathlib.Path,sys.argv[1:])
fw=sdk/"System/Library/Frameworks";src=checkout/"engine/src/flutter/shell/platform/darwin/ios"
ev=out/"public-tail-sources"
# Public typed MTLFeatureSet case number from fixed MIT/Apache Rust binding, exact Apple DocC identity.
m=(ev/"metal-device.rs").read_text();assert re.search(r"\biOS_GPUFamily1_v3 = 5,",m)
metal=fw/"Metal.framework/Headers/MTLDevice.h"
s=metal.read_text()
assert not re.search(r'\bMTLFeatureSet\b',s) and 'supportsFeatureSet:' not in s
match=re.search(r'(?m)^@protocol\s+MTLDevice\b[^;\n]*(?:\n|$)',s);assert match
end=s.find("@end",match.end());assert end!=-1
# Apple Metal Programming Guide Listing10-1 publicly documents exact NS_ENUM(NSUInteger, MTLFeatureSet).
# Pinned metal-rs repr(usize) and case=5; DocC precise supportsFeatureSet selector/typed argument.
assert re.search(r'#\[repr\(usize\)\][\s\S]{0,150}pub enum MTLFeatureSet',m)
decl='typedef NS_ENUM(NSUInteger, MTLFeatureSet) { MTLFeatureSet_iOS_GPUFamily1_v3 = 5 };\n'
method='- (BOOL)supportsFeatureSet:(MTLFeatureSet)featureSet;\n'
metal.write_text(s[:match.start()]+decl+s[match.start():end]+method+s[end:])
(out/"public-metal-feature-set-declarations.h").write_text(decl+method)
# MIT/APSL public MacTypes binding constant: all option flags false.
m=(ev/"mactypes.rs").read_text();assert "pub const kNilOptions: OptionBits = 0;" in m and "pub type OptionBits = UInt32;" in m

# Exact public libpthread API signatures; keep Darwin C linkage and no implementations.
p=(ev/"pthread.h").read_text();q=(ev/"qos.h").read_text()
a=re.findall(r"int pthread_getschedparam\(pthread_t , int \* _Nullable __restrict,\s*struct sched_param \* _Nullable __restrict\);",p)
b=re.findall(r"int pthread_setschedparam\(pthread_t, int, const struct sched_param \*\);",p)
c=re.findall(r"int\s+pthread_set_qos_class_self_np\(qos_class_t __qos_class,\s*int __relative_priority\);",q)
assert len(a)==len(b)==len(c)==1
supp='\n#ifdef __cplusplus\nextern "C" {\n#endif\n'+a[0]+'\n'+b[0]+'\n'+c[0]+'\n#ifdef __cplusplus\n}\n#endif\n'
hdr=sdk/"usr/include/lab_public_pthread_declarations.h"
assert not hdr.exists()
qtype=(ev/"sys-qos.h").read_text()
assert '__QOS_ENUM(qos_class, unsigned int,' in qtype and 'typedef enum : type { __VA_ARGS__ } name##_t' in qtype
# Public non-enum branch from Apple's own header uses unsigned int; fixed enum has same scalar ABI.
# Existing compatibility constants remain unchanged; narrow qOS declaration header only in FlutterEngine TU.
hdr.write_text('#pragma once\n#include <pthread.h>\ntypedef unsigned int qos_class_t;\n'+supp);(out/"public-pthread-declarations.h").write_text(supp)
# Public animation clock declaration: official Apple DocC exact C function identity and CFTimeInterval return.
url="https://developer.apple.com/documentation/quartzcore/cacurrentmediatime().md"
data=urllib.request.urlopen(url,timeout=25).read()
assert b"c:@F@CACurrentMediaTime" in data and b"CFTimeInterval" in data
clock='\n#ifdef __cplusplus\nextern "C" {\n#endif\nCFTimeInterval CACurrentMediaTime(void);\n#ifdef __cplusplus\n}\n#endif\n'
uikit=fw/"UIKit.framework/Headers/UIKit.h";uikit.write_text(uikit.read_text()+clock);(out/"public-animation-clock.h").write_text(clock)
# Explicitly recorded narrow source ports only after actual failures.
rows=[]
def port(path,blob,replacements,proof):
 p=src/path;orig=p.read_text();old=subprocess.check_output(["git","hash-object",str(p)],text=True).strip();assert old==blob,(path,old)
 after=orig
 for a,b in replacements:
  assert after.count(a)==1,(path,a,after.count(a));after=after.replace(a,b,1)
 p.write_text(after)
 actual=subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
 (out/(p.name+".explicit-source-port.patch")).write_text(''.join(difflib.unified_diff(orig.splitlines(True),after.splitlines(True),fromfile='original/'+path,tofile='port/'+path)))
 rows.append({"source":str(p.relative_to(checkout)),"original_git_blob":old,"actual_git_blob":actual,"replacements":replacements,"proof":proof,"not_unchanged_original":True})
port("rendering_api_selection.mm","5c77f93c117dcc85f48ac65875e8f703a1c11a63",[("#include <QuartzCore/CAEAGLLayer.h>\n","")],"Only occurrence of CAEAGLLayer in old file is this unused import; no class references. Metal/software behavior unchanged.")
port("framework/Source/FlutterMetalLayer.mm","5d02de63e9fd4bf1f8c8989a83270fd4d6925cf3",[("IOSurfaceCreate((CFDictionaryRef)options)","IOSurfaceCreate((__bridge CFDictionaryRef)options)")],"Verified prior actual public nonconsumed IOSurfaceCreate input; explicitly nontransferring cast retains original returned __bridge_transfer ownership.")
port("framework/Source/FlutterEngine.mm","3d31797785a8b914562d4a2df5bef02d41da07ae",[("#include <UIKit/UIKit.h>\n#include \"common/settings.h\"\n#define FML_USED_ON_EMBEDDER","#define FML_USED_ON_EMBEDDER\n#include <lab_public_pthread_declarations.h>\n#include <UIKit/UIKit.h>\n#include \"common/settings.h\"")],"Move existing embedder flag before first headers: fml/macros.h exact upstream blob291e193... defines only FML_EMBEDDER_ONLY [[deprecated]] when flag absent; no warning disabled globally and no runtime change.")
port("framework/Source/FlutterPlatformPlugin.mm","4d2db372d4e187733b8e7677bbd029617c230063",[("flutterApplication.statusBarHidden = hidden;","[flutterApplication setStatusBarHidden:hidden animated:NO];"),("[flutterApplication setStatusBarStyle:style];","[flutterApplication setStatusBarStyle:style animated:NO];")],"Actual prior current validated source-port same substitutions; Apple docs deprecated property changes take effect without animation. Existing public methods setStatusBarHidden:animated: and style:animated:. No local UIKit implementation.")
(out/"explicit-source-port-receipt.json").write_text(json.dumps(rows,indent=2)+"\n")
(out/"public-tail-evidence.json").write_text(json.dumps({"metal_public_enum":{"binding_blob":"7873f4b3117a2c92c9e141363e5e5dd9aed06368","value":5,"doc_id":"c:@E@MTLFeatureSet@MTLFeatureSet_iOS_GPUFamily1_v3","public_enum_type_url":"https://developer.apple.com/library/archive/documentation/Miscellaneous/Conceptual/MetalProgrammingGuide/WhatsNewiniOS9andOSX1011/WhatsNewiniOS9andOSX1011.html","public_method_id":"c:objc(pl)MTLDevice(im)supportsFeatureSet:"},"nil_options":{"binding_blob":"77417fe6b283c2acc0952cadb30e8bc7247c7537","value":0},"clock":{"url":url,"sha256":hashlib.sha256(data).hexdigest(),"id":"c:@F@CACurrentMediaTime"},"no_implementations":True},indent=2)+"\n")
