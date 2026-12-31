#!/usr/bin/env python3
"""Replay only missing public CFString declarations from pinned APSL source."""
import difflib,hashlib,json,pathlib,re,subprocess,sys
sdk,clang,out,ref=map(pathlib.Path,sys.argv[1:])
e=out/"public-cf-evidence"
cf=(e/"CFString.h").read_text();base=(e/"CFBase.h").read_text();availability=(e/"CFAvailability.h").read_text();impl=(e/"CFString.c").read_text()
assert re.search(r"typedef\s+unsigned int\s+UInt32;",base)
assert re.search(r"typedef\s+unsigned char\s+Boolean;",base)
assert re.search(r"typedef signed long CFIndex;",base)
assert re.search(r"typedef const struct CF_BRIDGED_TYPE\(NSString\) __CFString \* CFStringRef;",base)
assert "#define CF_EXPORT extern" in base
encoding=re.search(r"typedef UInt32 CFStringEncoding;",cf).group()
enum=re.search(r"typedef CF_ENUM\(CFStringEncoding, CFStringBuiltInEncodings\) \{.*?\n\};",cf,re.S).group()
assert "kCFStringEncodingUTF8 = 0x08000100" in enum
macros=availability[availability.index("// Enums and Options")+len("// Enums and Options"):availability.index("// Extension availability macros")].strip()
assert "#define CF_ENUM(_type, _name) enum _name : _type _name; enum _name : _type" in macros
declarations=[]
for name,pattern in [("CFStringGetCString",r"CF_EXPORT\s+Boolean CFStringGetCString\(CFStringRef theString, char \*buffer, CFIndex bufferSize, CFStringEncoding encoding\);"),("CFStringGetMaximumSizeForEncoding",r"CF_EXPORT\s+CFIndex CFStringGetMaximumSizeForEncoding\(CFIndex length, CFStringEncoding encoding\);")]:
    declarations.append(re.search(pattern,cf).group().replace("CF_EXPORT","extern",1))
    assert re.search(r"(?m)^(?:Boolean|CFIndex) "+name+r"\([^;]+\)\s*\{",impl)
official=json.loads((ref/"public-import-contract.json").read_text())
assert official["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
provider="/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
scope={}
for v,r in official["records"].items():
    scope[v]={}
    for name in ("_CFStringGetCString","_CFStringGetMaximumSizeForEncoding","_CFStringGetLength","_CFStringGetCStringPtr","_CFTimeZoneCopyDefault","_CFTimeZoneGetName","_CFRelease"):
        actual=r["observed_imports"].get(name,[])
        if actual:
            assert all(x["install_name"]==provider and x["ordinal"]>0 and not x["weak_reference"] for x in actual),(v,name,actual)
        scope[v][name]=actual
(out/"public-cf-observed-reference.json").write_text(json.dumps({"engine":official["engine"],"reference_archive":official["archive_sha256"],"observations":scope,"source_public_fallback":"CFString actual public header and implementation, iOS docs; no runtime claim"},indent=2)+"\n")
# Append only source-derived enum and declarations at the umbrella's completed
# public type scope. Never alter existing type definitions or use SDK binaries.
header=sdk/"System/Library/Frameworks/CoreFoundation.framework/Headers/CoreFoundation.h"
assert header.is_file()
before=header.read_text()
(out/"CF-umbrella-original.sha256.txt").write_text(hashlib.sha256(before.encode()).hexdigest()+"\n")
# Real compile probe gates existing public type layout, exact constant and
# function prototypes. Do not fabricate a header if original public types fail.
layout=out/"cf-type-gate.cc"
layout.write_text(r'''#include <CoreFoundation/CoreFoundation.h>
static_assert(sizeof(CFIndex)==8 && __is_same(CFIndex,signed long));
static_assert(sizeof(Boolean)==1 && __is_same(Boolean,unsigned char));
static_assert(sizeof(CFStringRef)==8 && __is_same(CFStringRef,const struct __CFString *));
''')
args=[str(clang),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-F",str(sdk/"System/Library/Frameworks"),"-isystem",str(sdk/"usr/include"),"-std=c++17","-Werror=return-type","-fsyntax-only"]
q=subprocess.run(args+[str(layout)],capture_output=True,text=True,timeout=40)
(out/"cf-type-gate.log").write_text(q.stdout+q.stderr)
assert q.returncode==0,q.stdout+q.stderr
# Keep exact public declaration linkage and enum spelling. CF_ENUM selection
# comes from pinned CFAvailability.h if the compatibility profile lacks it.
block="\n/* Pinned Apple public CoreFoundation source declarations only; no implementation. */\n#ifndef LAB_PUBLIC_CFSTRING_ENCODING_REPLAY\n#define LAB_PUBLIC_CFSTRING_ENCODING_REPLAY\n#ifndef CF_ENUM\n"+macros+"\n#endif\n#ifdef __cplusplus\nextern \"C\" {\n#endif\n"
# Identical typedef redeclarations are legal; preserve exact ABI from CFBase.
block+=re.search(r"typedef\s+unsigned int\s+UInt32;",base).group()+"\n"+encoding+"\n"+enum+"\n"+"\n".join(declarations)+"\n#ifdef __cplusplus\n}\n#endif\n#endif\n"
header.write_text(before+block)
(out/"public-cf-encoding-declarations.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),(before+block).splitlines(True),"a/CoreFoundation.h","b/CoreFoundation.h")))
abi=out/"abi-cf.cc"
abi.write_text(r'''#include <CoreFoundation/CoreFoundation.h>
static_assert(sizeof(CFIndex)==8 && __is_same(CFIndex,signed long));
static_assert(sizeof(Boolean)==1 && __is_same(Boolean,unsigned char));
static_assert(sizeof(CFStringEncoding)==4 && __is_same(CFStringEncoding,unsigned int));
static_assert(kCFStringEncodingUTF8==0x08000100);
static_assert(sizeof(CFStringRef)==8 && __is_same(CFStringRef,const struct __CFString *));
extern "C" CFIndex lab_cf_encoding_length(CFIndex n) { return CFStringGetMaximumSizeForEncoding(n,kCFStringEncodingUTF8); }
extern "C" Boolean lab_cf_copy_string(CFStringRef s,char *p,CFIndex n) { return CFStringGetCString(s,p,n,kCFStringEncodingUTF8); }
''')
q=subprocess.run(args+[str(abi)],capture_output=True,text=True,timeout=40)
(out/"abi-cf.exit").write_text(str(q.returncode)+"\n");(out/"abi-cf.log").write_text(q.stdout+q.stderr)
assert q.returncode==0,q.stdout+q.stderr
ir=out/"abi-cf.ll"
q=subprocess.run([x for x in args if x!="-fsyntax-only"]+["-S","-emit-llvm",str(abi),"-o",str(ir)],capture_output=True,text=True,timeout=40)
assert q.returncode==0,q.stdout+q.stderr
txt=ir.read_text();assert 'target triple = "arm64-apple-ios15.0.0"' in txt
assert re.search(r"call(?:\s+\w+)*\s+i64\s+@CFStringGetMaximumSizeForEncoding\(i64\b[^,]*,\s*i32\b[^)]*134217984\)",txt)
assert re.search(r"call(?:\s+\w+)*\s+i8\s+@CFStringGetCString\(ptr\b[^,]*,\s*ptr\b[^,]*,\s*i64\b[^,]*,\s*i32\b[^)]*134217984\)",txt)
print("PUBLIC_CF_ABI_GATE_PASS",str(header), "iOS ARM64 CFIndex signed long, Boolean unsigned byte, encoding UInt32 UTF8 constant, external actual imports",flush=True)
