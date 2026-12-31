import pathlib,sys,re,zipfile,json
sdk,out=map(pathlib.Path,sys.argv[1:3]);base=zipfile.ZipFile(sys.argv[3]);cf=out/'public-cf-source'
root=sdk/'System/Library/Frameworks/CoreFoundation.framework/Headers'
p=root/'CoreFoundation.h'; before=p.read_text()
assert base.read('compat-header-evidence/'+str(p.relative_to(sdk)))==p.read_bytes()
def line(file,pat):
 s=(cf/file).read_text();ms=re.findall(pat,s,re.M);assert len(ms)==1,(file,pat,ms)
 return ms[0].strip()
base_src=(cf/'CFBase.h').read_text()
assert '#define CF_BRIDGED_TYPE(T)' in base_src and 'typedef const struct CF_BRIDGED_TYPE(NSNull) __CFNull * CFNullRef;' in base_src
rows=[line('CFBase.h',r'^\s*(typedef int64_t\s+SInt64;)'),line('CFBase.h',r'^\s*(typedef double\s+Float64;)'),
      line('CFBase.h',r'^(typedef const struct CF_BRIDGED_TYPE\(NSNull\) __CFNull \* CFNullRef;)').replace('CF_BRIDGED_TYPE(NSNull) ',''),
      'extern '+line('CFBase.h',r'^(const CFNullRef kCFNull;)'),
      line('CFData.h',r'^(CFDataRef CFDataCreateWithBytesNoCopy\([^\n]+;).*'),
      line('CFString.h',r'^(CFStringRef CFStringCreateWithCStringNoCopy\([^\n]+;).*'),
      line('CFString.h',r'^(CFStringRef CFStringCreateFromExternalRepresentation\([^\n]+;).*'),
      line('CFString.h',r'^(CFIndex CFStringGetBytes\([^\n]+;).*')]
objc=(cf/'objc.h').read_text()
assert '#ifndef nil\n# if __has_feature(cxx_nullptr)\n#   define nil nullptr' in objc
# Source-recorded plain C++ branch only: no ObjC SDK declaration imported, no API implementation.
addition='\n#ifndef LAB_PUBLIC_CF_SUPPLEMENT\n#define LAB_PUBLIC_CF_SUPPLEMENT\n#ifdef __cplusplus\n#ifndef nil\n#if __has_feature(cxx_nullptr)\n#define nil nullptr\n#endif\n#endif\nextern "C" {\n'+ '\n'.join(rows)+'\n}\n#endif\n#endif\n'
p.write_text(before+addition)
(out/'public-cf-supplement.h').write_text(addition)
(out/'supplement-provenance.json').write_text(json.dumps({'method':'Exact pinned Apple APSL CF declaration signatures; bridge-only attribute elided for plain C++; nil exact public objc.h C++ branch; no implementations','baseline_umbrella_byte_identity':True,'declarations':rows},indent=2)+'\n')
print('PINNED_CF_PUBLIC_SUPPLEMENT',len(rows),flush=True)
