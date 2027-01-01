import pathlib,sys,subprocess,re,json,difflib,urllib.request,hashlib
sdk,checkout,out=map(pathlib.Path,sys.argv[1:])
fw=sdk/"System/Library/Frameworks";src=checkout/"engine/src/flutter/shell/platform/darwin/ios"
ev=out/"public-tail-sources"
# Public typed MTLFeatureSet case number from fixed MIT/Apache Rust binding, exact Apple DocC identity.
m=(ev/"metal-device.rs").read_text();assert re.search(r"\biOS_GPUFamily1_v3 = 5,",m)
metal=fw/"Metal.framework/Headers/Metal.h"
metal.write_text(metal.read_text()+'\n#ifdef __OBJC__\nstatic const MTLFeatureSet MTLFeatureSet_iOS_GPUFamily1_v3=(MTLFeatureSet)5;\n#endif\n')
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
hdr.write_text('#pragma once\n#include <pthread.h>\n'+supp);(out/"public-pthread-declarations.h").write_text(supp)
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
port("framework/Source/FlutterEngine.mm","3d31797785a8b914562d4a2df5bef02d41da07ae",[("#include <UIKit/UIKit.h>\n#include \"common/settings.h\"\n#define FML_USED_ON_EMBEDDER","#define FML_USED_ON_EMBEDDER\n#include <lab_public_pthread_declarations.h>\n#include <UIKit/UIKit.h>\n#include \"common/settings.h\"")],"Move existing embedder flag before first headers: fml/macros.h exact upstream blob291e193... defines only FML_EMBEDDER_ONLY [[deprecated]] when flag absent; no warning disabled globally and no runtime change.")
port("framework/Source/FlutterPlatformPlugin.mm","4d2db372d4e187733b8e7677bbd029617c230063",[("flutterApplication.statusBarHidden = hidden;","[flutterApplication setStatusBarHidden:hidden animated:NO];"),("[flutterApplication setStatusBarStyle:style];","[flutterApplication setStatusBarStyle:style animated:NO];")],"Actual prior current validated source-port same substitutions; Apple docs deprecated property changes take effect without animation. Existing public methods setStatusBarHidden:animated: and style:animated:. No local UIKit implementation.")
port("framework/Source/FlutterTextInputPlugin.mm","d454ada1c2ba2a37ca5f7f12db3b6927b20f6166",[("options:kNilOptions","options:0"),("MAX(range.location, 0)","MAX(range.location, static_cast<NSUInteger>(0))"),("MAX(0, position - 1)","MAX(static_cast<NSUInteger>(0), position - 1)"),("MAX(0, _closestRectIndex - 1)","MAX(static_cast<NSUInteger>(0), _closestRectIndex - 1)")],"Original unsigned arithmetic preserved exactly, including any unsigned underflow semantics. Only zero constant explicitly converted to existing NSUInteger operand type; public kNilOptions exact source-pinned numeric zero, no broad warning suppression.")
(out/"explicit-source-port-receipt.json").write_text(json.dumps(rows,indent=2)+"\n")
(out/"public-tail-evidence.json").write_text(json.dumps({"metal_public_enum":{"binding_blob":"7873f4b3117a2c92c9e141363e5e5dd9aed06368","value":5,"doc_id":"c:@E@MTLFeatureSet@MTLFeatureSet_iOS_GPUFamily1_v3"},"nil_options":{"binding_blob":"77417fe6b283c2acc0952cadb30e8bc7247c7537","value":0},"no_implementations":True},indent=2)+"\n")
