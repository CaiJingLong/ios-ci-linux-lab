import json,pathlib,re,sys
sdk,out=map(pathlib.Path,sys.argv[1:3]);ev=out/'public-foundation-evidence'
src=(ev/'Availability.h').read_text()
assert '#define __IOS_EXTENSION_UNAVAILABLE(_msg)  __OS_AVAILABILITY_MSG(ios_app_extension,unavailable,_msg)' in src
assert '#define __OS_AVAILABILITY_MSG(_target, _availability, _msg)  __attribute__((availability(_target,_availability,message=_msg)))' in src
macro='#define NS_EXTENSION_UNAVAILABLE_IOS(_msg) __attribute__((availability(ios_app_extension,unavailable,message=_msg)))'
gnu=(ev/'NSBundle.h').read_text();m=re.findall(r'^(- \(NSURL \*\) executableURL;)$',gnu,re.M);assert len(m)==1
p=sdk/'System/Library/Frameworks/Foundation.framework/Headers/Foundation.h'
before=p.read_text();(ev/'Foundation.original.h').write_text(before)
addition='\n#ifndef NS_EXTENSION_UNAVAILABLE_IOS\n'+macro+'\n#endif\n#if defined(__OBJC__) && !defined(LAB_PUBLIC_EXECUTABLE_URL_DECL)\n#define LAB_PUBLIC_EXECUTABLE_URL_DECL\n@interface NSBundle (LibPublicExecutableURL)\n'+m[0]+'\n@end\n#endif\n'
p.write_text(before+addition)
(ev/'declaration-supplement.h').write_text(addition)
(ev/'provenance.json').write_text(json.dumps({"method":"Exact Apple public availability macro semantics via documented Clang attribute, not disabled; GNUstep NSURL method declaration only","availability_source":"https://github.com/apple-oss-distributions/AvailabilityVersions/blob/149b1777f3e8c2133042d8e188f72e3adf6a7110/templates/Availability.h","availability_apple_documentation":"https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/ExtensionOverview.html","executableURL_apple_documentation":"https://developer.apple.com/documentation/foundation/bundle/executableurl.md","executableURL_apple_symbol":"c:objc(cs)NSBundle(py)executableURL","executableURL_introduced_iOS":"4.0","gnustep_header":"https://github.com/gnustep/libs-base/blob/09bf5dc2c0b648f27c52a601f30033e06feb2b99/Headers/Foundation/NSBundle.h","runtime":"none"},indent=2)+"\n")
