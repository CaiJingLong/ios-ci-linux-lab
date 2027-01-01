import pathlib,re,sys,json,hashlib
sdk,out=map(pathlib.Path,sys.argv[1:3])
cfsource=out/'public-cf-source';gnusource=out/'public-foundation-declarations'
def line(root,path,pattern):
 s=(root/path).read_text()
 m=re.findall(pattern,s,re.M);assert len(m)==1,(path,pattern,m)
 return m[0].strip()
cf=sdk/'System/Library/Frameworks/CoreFoundation.framework/Headers/CoreFoundation.h'
foundation=sdk/'System/Library/Frameworks/Foundation.framework/Headers/Foundation.h'
# Independently verified exact prior public CF baseline from artifact18292187753,
# same 1038-byte declaration-only header. No proprietary SDK source.
assert len(cf.read_bytes())==1038 and hashlib.sha256(cf.read_bytes()).hexdigest()=="b2d748a904d0af3f37fe4f226c4a39d0b20eeac4eb8e39d725ee129ff463fc69"
before=cf.read_text()
base=(cfsource/'CFBase.h').read_text()
assert re.search(r'#define CF_BRIDGED_TYPE\(T\)\s+__attribute__\(\(objc_bridge\(T\)\)\)',base)
decls=[
 line(cfsource,'CFBase.h',r'^\s*(typedef uint64_t\s+UInt64;)'),
 line(cfsource,'CFBase.h',r'^(typedef const struct CF_BRIDGED_TYPE\(NSNull\) __CFNull \* CFNullRef;)').replace('CF_BRIDGED_TYPE(NSNull)','__attribute__((objc_bridge(NSNull)))'),
 'extern '+line(cfsource,'CFBase.h',r'^(const CFNullRef kCFNull;)'),
 line(cfsource,'CFDictionary.h',r'^(typedef void \(\*CFDictionaryApplierFunction\)\([^\n]+;)'),
 line(cfsource,'CFDictionary.h',r'^(void CFDictionaryApplyFunction\([^\n]+;)')
]
# Objective-C++ ARC preserves the actual CF bridge and callback types.
supplement='\n#if defined(__OBJC__) && !defined(LAB_OBJC_CF_DECLS)\n#define LAB_OBJC_CF_DECLS\n@class NSNull;\n#ifdef __cplusplus\nextern "C" {\n#endif\n'+'\n'.join(decls)+'\n#ifdef __cplusplus\n}\n#endif\n#endif\n'
cf.write_text(before+supplement);(out/'objc-cf-public-supplement.h').write_text(supplement)
b=line(gnusource,'NSBundle.h',r'^(\+ \(NSBundle\*\) bundleWithURL: \(NSURL\*\)url;)')
p=line(gnusource,'NSBundle.h',r'^(- \(NSURL \*\) privateFrameworksURL;)')
u=line(gnusource,'NSURL.h',r'^(- \(NSURL\*\) URLByDeletingLastPathComponent;)')
# The Apple documentation verifies each selector, iOS 4.0 availability, and object type.
# Only original declarations, no implementations, categories are a source-compatible extension.
methods='\n#if defined(__OBJC__) && !defined(LAB_PUBLIC_FOUNDATION_DECLS)\n#define LAB_PUBLIC_FOUNDATION_DECLS\n@interface NSBundle (LabPublicDocumentedMethods)\n'+b+'\n'+p+'\n@end\n@interface NSURL (LabPublicDocumentedMethods)\n'+u+'\n@end\n#endif\n'
(out/'Foundation.original.h').write_bytes(foundation.read_bytes());foundation.write_text(foundation.read_text()+methods)
(out/'objc-foundation-public-supplement.h').write_text(methods)
(out/'objc-public-declaration-provenance.json').write_text(json.dumps({"CF":{"source":"https://github.com/apple-oss-distributions/CF/tree/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3","declarations":decls},"Foundation":{"source":"https://github.com/gnustep/libs-base/tree/09bf5dc2c0b648f27c52a601f30033e06feb2b99/Headers/Foundation","declarations":[b,p,u],"officialAppleDocumentedAPIs":[{"selector":"c:objc(cs)NSBundle(cm)bundleWithURL:","url":"https://developer.apple.com/documentation/foundation/bundle/init(url:)-a2t0.md","iosIntroduced":"4.0"},{"selector":"c:objc(cs)NSBundle(py)privateFrameworksURL","url":"https://developer.apple.com/documentation/foundation/bundle/privateframeworksurl.md","iosIntroduced":"4.0"},{"selector":"c:objc(cs)NSURL(py)URLByDeletingLastPathComponent","url":"https://developer.apple.com/documentation/foundation/nsurl/deletinglastpathcomponent.md","iosIntroduced":"4.0"}]},"runtime":"no Foundation or CF implementations added; selectors and genuine unresolved imports retained"},indent=2)+"\n")
print('PUBLIC_CF_FOUNDATION_DECLARATIONS',len(decls),3,flush=True)
