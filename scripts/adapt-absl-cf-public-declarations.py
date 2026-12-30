#!/usr/bin/env python3
"""Narrow public declaration-only compatibility correction for actual cctz errors."""
import difflib,hashlib,json,pathlib,re,sys
sdk,out=map(pathlib.Path,sys.argv[1:])
cf=out/"public-cf-evidence"
string=(cf/"CFString.h").read_text()
base=(cf/"CFBase.h").read_text()
assert re.search(r"\bkCFStringEncodingUTF8\s*=\s*0x08000100\b",string)
exact=[
"Boolean CFStringGetCString(CFStringRef theString, char *buffer, CFIndex bufferSize, CFStringEncoding encoding);",
"CFIndex CFStringGetMaximumSizeForEncoding(CFIndex length, CFStringEncoding encoding);",
]
for declaration in exact:assert re.search(r"CF_EXPORT\s+"+re.escape(declaration),string)
assert re.search(r"typedef\s+UInt32\s+CFStringEncoding\s*;",string)
assert re.search(r"typedef\s+unsigned char\s+Boolean\s*;",base)
assert re.search(r"typedef\s+unsigned int\s+UInt32\s*;",base)
assert re.search(r"typedef\s+signed long\s+CFIndex\s*;",base)
assert re.search(r'#define CF_EXTERN_C_BEGIN extern "C" \{',base)
headers=sdk/"System/Library/Frameworks/CoreFoundation.framework/Headers"
assert headers.is_dir()
# Patch only the actual compatibility header that already declares the
# visible CFStringGetLength API. Do not replace CF types or any implementations.
candidates=[]
for f in headers.glob("*.h"):
    raw=f.read_text(errors="strict")
    if re.search(r"\bCFIndex\s+CFStringGetLength\s*\([^;]*\)\s*;",raw):
        candidates.append((f,raw))
assert len(candidates)==1,[str(f) for f,_ in candidates]
path,before=candidates[0]
for s in ("kCFStringEncodingUTF8","CFStringGetMaximumSizeForEncoding","CFStringGetCString"):
    assert not re.search(r"\b"+s+r"\b",before),(path,s)
# C++ assertions prove existing public-compatible typedef widths and exact
# C ABI scalar identities on the real Apple arm64 target. No substitute or
# implementation of any CoreFoundation API.
append="""
// Declaration-only correction for cctz source under iPhoneOS device target.
// Public declarations extracted from Apple OSS CF commit
// dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3, CFString.h; CFBase.h ABI types.
#ifndef LAB_PUBLIC_CF_STRING_CCTZ_DECLARATIONS
#define LAB_PUBLIC_CF_STRING_CCTZ_DECLARATIONS
#ifdef __cplusplus
static_assert(__is_same(CFIndex, signed long), "CFIndex LP64 public C ABI");
static_assert(__is_same(CFStringEncoding, unsigned int), "CFStringEncoding UInt32 public C ABI");
static_assert(__is_same(Boolean, unsigned char), "Boolean public C ABI");
static_assert(sizeof(CFStringRef)==8, "CFStringRef pointer width");
enum : CFStringEncoding { kCFStringEncodingUTF8 = 0x08000100 };
extern "C" {
#else
enum { kCFStringEncodingUTF8 = 0x08000100 };
#endif
"""+exact[0]+"\n"+exact[1]+"""
#ifdef __cplusplus
}
#endif
#endif
"""
after=before+"\n"+append
path.write_text(after)
rel=str(path.relative_to(sdk))
diff="".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),"a/"+rel,"b/"+rel))
(out/"cf-public-declaration-only.patch").write_text(diff)
(out/"cf-public-declaration-provenance.json").write_text(json.dumps({"source":"https://github.com/apple-oss-distributions/CF/tree/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3","CFString_git_blob":"9aaa942f2609bdb061fb3096f9d6531716a057be","CFBase_git_blob":"aaca68ba7a1beaa6e6f1672b11a6f43cb7eda83a","header":rel,"original_sha256":hashlib.sha256(before.encode()).hexdigest(),"corrected_sha256":hashlib.sha256(after.encode()).hexdigest(),"declarations":exact,"constant":"kCFStringEncodingUTF8 = 0x08000100","implementation_provided":False},indent=2)+"\n")
print("CF_PUBLIC_DECLARATION_ONLY_PATCH",rel,"CFStringEncoding UTF8 exact 0x08000100","NO_IMPLEMENTATIONS",flush=True)
