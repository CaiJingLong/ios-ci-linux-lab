#!/usr/bin/env python3
"""Narrow genuine source port: explicit public leaf includes and equal success constant."""
import pathlib,sys,re,hashlib,json,difflib
sdk,evidence,out=map(pathlib.Path,sys.argv[1:])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
headers=sdk/"System/Library/Frameworks/Security.framework/Headers"
manifest=[]
for n in ("SecCertificate.h","SecTrust.h","SecPolicy.h"):
    src=evidence/("current-"+n)
    assert "Apple Public Source License" in src.read_text()
    dest=headers/n
    prior=digest(dest) if dest.exists() else None
    dest.write_bytes(src.read_bytes())
    assert digest(dest)==digest(src)
    manifest.append({"name":n,"prior_sha256":prior,"public_sha256":digest(src)})
# Use the intact public CoreFoundation dictionary leaf (already validated pin).
cf=evidence/"CFDictionary-public.h"
assert "Apple Public Source License" in cf.read_text()
cf_dst=sdk/"System/Library/Frameworks/CoreFoundation.framework/Headers/CFDictionary.h"
assert not cf_dst.exists()
cf_dst.write_bytes(cf.read_bytes())
assert digest(cf_dst)==digest(cf)
# The previous compatibility CFArray bundles incorrectly typed dictionary
# callbacks and omits CFArrayApplyFunction. Replace the intact entire public leaf.
array=evidence/"CFArray-public.h"
assert "Apple Public Source License" in array.read_text()
array_dst=cf_dst.with_name("CFArray.h")
prior_array=array_dst.read_text()
assert "CFDictionaryKeyCallBacks" in prior_array and "CFDictionaryValueCallBacks" in prior_array
assert "CFArrayApplyFunction" not in prior_array
assert "CFArrayApplyFunction" in array.read_text() and "CFDictionaryKeyCallBacks" not in array.read_text()
(out/"previous-compatibility-CFArray.h").write_text(prior_array)
# The intact CFArray public leaf requires its comparator type from CFBase.
# Two independent public pins agree on exactly the declaration block.
sources=[(evidence/n).read_text() for n in ("CFBase-array-public.h","CFBase-public.h")]
start="/* Values returned from comparison functions */"
end="typedef CFComparisonResult (*CFComparatorFunction)(const void *val1, const void *val2, void *context);"
blocks=[s[s.index(start):s.index(end)+len(end)] for s in sources]
assert blocks[0]==blocks[1]
assert all(x in blocks[0] for x in ("CF_ENUM(CFIndex, CFComparisonResult)", "kCFCompareLessThan = -1L","kCFCompareEqualTo = 0","kCFCompareGreaterThan = 1"))
cfbase=array_dst.with_name("CFBase.h")
before=cfbase.read_text()
assert "CFComparatorFunction" not in before
# Existing compatibility enum is already equivalent to the official source.
enum_start="typedef CF_ENUM(CFIndex, CFComparisonResult)"
def enum(s):
    start=s.index(enum_start)
    result=s[start:s.index("};",start)+2]
    return re.sub(r"\s+","",result)
assert enum(before)==enum(blocks[0]),(enum(before),enum(blocks[0]))
# Preserve existing proven enum; append only the exact missing typedef.
cfbase.write_text(before+"\n"+end+"\n")
(out/"public-cf-comparator-source-closure.txt").write_text(blocks[0]+"\n")
manifest.append({"name":"CFBase.h comparator only","prior_sha256":hashlib.sha256(before.encode()).hexdigest(),"public_block_sha256":hashlib.sha256(blocks[0].encode()).hexdigest(),"apple_source_sha256":digest(evidence/"CFBase-array-public.h"),"swift_source_sha256":digest(evidence/"CFBase-public.h")})
array_dst.write_bytes(array.read_bytes())
assert digest(array_dst)==digest(array)
manifest.append({"name":"CFArray.h","prior_sha256":digest(out/"previous-compatibility-CFArray.h"),"public_sha256":digest(array)})

# Compare original and current success values to the real MacTypes noErr.
mac=(evidence/"MacTypes-public.h").read_text()
old=(evidence/"SecBase.h").read_text()
newbase=(evidence/"current-SecBase.h").read_text()
def val(source,k):
    v=re.findall(r"(?m)\b"+k+r"\s*=\s*(-?\d+)",source)
    assert len(v)==1,(k,v)
    return int(v[0])
assert val(mac,"noErr")==val(old,"errSecSuccess")==val(newbase,"errSecSuccess")==0
orig=(evidence/"security_context_macos.cc").read_text()
expected={"SecCertificateCreateWithData","SecPolicyCreateSSL","SecTrustCreateWithCertificates","SecTrustSetAnchorCertificates","SecTrustSetAnchorCertificatesOnly","SecTrustGetTrustResult"}
assert {x for x in re.findall(r"\bSec\w+(?=\()",orig)}==expected
assert not re.findall(r"\berrSec\w+",orig)
assert len(re.findall(r"\bnoErr\b",orig))==4
old_import="#include <Security/SecureTransport.h>\n#include <Security/Security.h>"
new_import="#include <Security/SecCertificate.h>\n#include <Security/SecPolicy.h>\n#include <Security/SecTrust.h>"
assert orig.count(old_import)==1
patched=orig.replace(old_import,new_import,1)
patched=re.sub(r"\bnoErr\b","errSecSuccess",patched)
# Mechanical inverse proves every other engine/TLS source byte identical.
assert patched.replace(new_import,old_import,1).replace("errSecSuccess","noErr")==orig
(out/"security_context_macos.modified.cc").write_text(patched)
(out/"dart-security-direct-leaf-port.patch").write_text("".join(difflib.unified_diff(orig.splitlines(True),patched.splitlines(True),fromfile="a/runtime/bin/security_context_macos.cc",tofile="b/runtime/bin/security_context_macos.cc")))
proof=out/"public-abi-proofs"
for p in proof.glob("*.cpp"):
    s=p.read_text()
    assert old_import in s,p
    s=s.replace(old_import,"#include <CoreFoundation/CoreFoundation.h>\n"+new_import)
    if p.name=="security_context_macos.cpp":s=s.replace("#include <stdint.h>","#include <stdint.h>\nstatic_assert(errSecSuccess == 0);\nstatic_assert(errSecInvalidCertificateRef == -67690);",1)
    # Use the actual modern public availability spelling; it must still reject unguarded iOS 16 on iOS 15.
    s=s.replace("__OSX_AVAILABLE_STARTING(__MAC_10_3,__IPHONE_16_0)","API_AVAILABLE(ios(16.0))")
    if p.name=="security_context_macos.cpp":
        stale="static_assert(sizeof(SSLCipherSuite)==2 && TLS_AES_128_GCM_SHA256==0x1301);"
        assert s.count(stale)==1
        s=s.replace(stale,"\n#include <stddef.h>\n#include <CoreFoundation/CFArray.h>\n#include <CoreFoundation/CFDictionary.h>\nstatic_assert(sizeof(CFIndex)==8 && sizeof(CFRange)==16);\nstatic_assert(sizeof(CFComparisonResult)==8 && __is_same(__underlying_type(CFComparisonResult),CFIndex));\nstatic_assert(kCFCompareLessThan==-1 && kCFCompareEqualTo==0 && kCFCompareGreaterThan==1);\nusing ComparatorCB=CFComparisonResult(*)(const void*,const void*,void*);\nstatic_assert(__is_same(CFComparatorFunction,ComparatorCB));\nstatic_assert(__is_same(decltype(&CFArraySortValues),void(*)(CFMutableArrayRef,CFRange,ComparatorCB,void*)));\nstatic_assert(__is_same(decltype(&CFArrayBSearchValues),CFIndex(*)(CFArrayRef,CFRange,const void*,ComparatorCB,void*)));\nstatic_assert(sizeof(CFArrayCallBacks)==40 && alignof(CFArrayCallBacks)==8);\nstatic_assert(sizeof(CFDictionaryKeyCallBacks)==48 && alignof(CFDictionaryKeyCallBacks)==8);\nstatic_assert(sizeof(CFDictionaryValueCallBacks)==40 && alignof(CFDictionaryValueCallBacks)==8);\nusing RetainCB=const void*(*)(CFAllocatorRef,const void*);\nusing ReleaseCB=void(*)(CFAllocatorRef,const void*);\nusing DescCB=CFStringRef(*)(const void*);\nusing EqualCB=Boolean(*)(const void*,const void*);\nusing HashCB=CFHashCode(*)(const void*);\n#define CHECK_COMMON_CALLBACKS(T) \\\nstatic_assert(__is_same(decltype(T::retain),RetainCB) && offsetof(T,retain)==8); \\\nstatic_assert(__is_same(decltype(T::release),ReleaseCB) && offsetof(T,release)==16); \\\nstatic_assert(__is_same(decltype(T::copyDescription),DescCB) && offsetof(T,copyDescription)==24); \\\nstatic_assert(__is_same(decltype(T::equal),EqualCB) && offsetof(T,equal)==32); \\\nstatic_assert(__is_same(decltype(T::version),CFIndex) && offsetof(T,version)==0);\nCHECK_COMMON_CALLBACKS(CFArrayCallBacks)\nCHECK_COMMON_CALLBACKS(CFDictionaryKeyCallBacks)\nCHECK_COMMON_CALLBACKS(CFDictionaryValueCallBacks)\nstatic_assert(__is_same(decltype(CFDictionaryKeyCallBacks::hash),HashCB) && offsetof(CFDictionaryKeyCallBacks,hash)==40);\nusing ApplyCB=void(*)(const void*,void*);\nstatic_assert(__is_same(CFArrayApplierFunction,ApplyCB));\nstatic_assert(__is_same(decltype(&CFArrayApplyFunction),void(*)(CFArrayRef,CFRange,ApplyCB,void*)));\nstatic_assert(__is_same(decltype(&CFArrayCreateMutable),CFMutableArrayRef(*)(CFAllocatorRef,CFIndex,const CFArrayCallBacks*)));\nstatic_assert(__is_same(decltype(&CFArrayAppendValue),void(*)(CFMutableArrayRef,const void*)));\nstatic_assert(__is_same(decltype(&CFArrayGetCount),CFIndex(*)(CFArrayRef)));\n",1)
    p.write_text(s)
(proof/"security-direct-modern-deprecation-negative.cpp").write_text("#include <CoreFoundation/CoreFoundation.h>\n"+new_import+"\nvoid deprecated_call(SecCertificateRef c) { SecCertificateCopySerialNumber(c); }\n")
(out/"public-security-direct-leaf-port-manifest.json").write_text(json.dumps({"canonical_eligible":False,"source_profile":"intentional narrow Dart source-port only","original_source_sha256":digest(evidence/"security_context_macos.cc"),"modified_source_sha256":digest(out/"security_context_macos.modified.cc"),"source_delta":"unused broad Security/SecureTransport includes become 3 intact direct leaf imports; 4 noErr comparisons replaced with source-proven identical errSecSuccess=0; all other bytes identical", "current_security_source_commit":"db15acbe6a7f257a859ad9a3bb86097bfe0679d9","legacy_SecBase_source_commit":"efe2b07be0b32e50642a36bf5db3e23b256d4786","cf_dictionary_source_commit":"dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3","cf_dictionary_sha256":digest(cf),"cf_array_sha256":digest(array),"genuine_calls":sorted(expected),"headers":manifest},indent=2)+"\n")
