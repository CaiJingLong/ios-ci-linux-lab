#!/usr/bin/env python3
"""Install only missing unmodified public Apple OSS source headers. No SDK, no trust implementation."""
import pathlib,sys,re,hashlib,json
sdk,evidence,out=map(pathlib.Path,sys.argv[1:])
headers=sdk/"System/Library/Frameworks/Security.framework/Headers"
assert headers.is_dir()
oldnames=("SecureTransport.h","CipherSuite.h","SecBase.h","SecTrust.h","SecPolicy.h","SecCertificate.h")
def src(n):return (evidence/n).read_text()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert "Apple Public Source License" in src("SecureTransport.h") and "Apple Public Source License" in src("current-SecureTransport.h")
# The original Dart TU uses no direct SecureTransport APIs; older intact public
# declaration closure is used only to satisfy include. Actual trust calls must
# retain signatures and iOS availability across both pinned source releases.
proof_decls={}
checks={"SecTrust.h":["SecTrustCreateWithCertificates","SecTrustSetAnchorCertificates","SecTrustSetAnchorCertificatesOnly","SecTrustGetTrustResult"],"SecPolicy.h":["SecPolicyCreateSSL"],"SecCertificate.h":["SecCertificateCreateWithData"]}
for h,fs in checks.items():
    for f in fs:
        results=[]
        for prefix in ("","current-"):
            m=re.findall(r"(?m)^(?:OSStatus|SecPolicyRef|SecCertificateRef)\s+"+f+r"\([^;]+?;",src(prefix+h),flags=re.S)
            assert len(m)==1,(h,f,len(m))
            assert "__IPHONE_" in m[0],m[0]
            results.append(m[0])
        # Preserve exact public availability and compare normalized signature, not declaration attributes/comments.
        norm=lambda x:re.sub(r"\s+","",re.sub(r"\b(?:__nullable|__nonnull|CF_RETURNS_RETAINED)\b","",x))
        assert norm(results[0])==norm(results[1]),(f,results)
        proof_decls[f]=results
for n,v in [("kSecTrustResultProceed",1),("kSecTrustResultUnspecified",4)]:
    for prefix in ("","current-"):
        assert re.search(r"(?m)^\s*"+n+r"\s+CF_ENUM_AVAILABLE\(10_3, 2_0\) = "+str(v)+",",src(prefix+"SecTrust.h"))
# Resolve one measured macro-arity mismatch from intact Swift OSS CF source.
# Keep exact branch conditions and macro bodies, omit unrelated CF_OPTIONS/closed enum macros.
cf_source=src("CFAvailability-public.h")
attrs=re.search(r"(?m)^#if __has_attribute\(enum_extensibility\)\n(.*?)^#endif$",cf_source,re.S|re.M)
assert attrs
attr_lines=[line for line in attrs.group(0).splitlines() if not line.startswith(("#define __CF_CLOSED_ENUM_ATTRIBUTES","#define __CF_OPTIONS_ATTRIBUTES"))]
assert len(attr_lines)==5
def one(name):
    rr=re.findall(r"(?m)^#define "+re.escape(name)+r"(?=[( \t])[^\n]+",cf_source)
    assert len(rr)==1,(name,rr)
    return rr[0]
def arms(name):
    rr=re.findall(r"(?m)^#define "+re.escape(name)+r"(?=[( \t])[^\n]+",cf_source)
    assert len(rr)==2,(name,rr)
    return rr
named=arms("__CF_NAMED_ENUM");anon=arms("__CF_ANON_ENUM")
assert named[0].endswith("enum _name : _type") and anon[0].endswith("enum __CF_ENUM_ATTRIBUTES : _type")
block="\n".join(attr_lines+[one("__CF_ENUM_GET_MACRO"),one("__CF_ENUM_FIXED_IS_AVAILABLE"),"#if __CF_ENUM_FIXED_IS_AVAILABLE",named[0],anon[0],"#else",named[1],anon[1],"#endif",one("CF_ENUM")])+"\n"
base=sdk/"System/Library/Frameworks/CoreFoundation.framework/Headers/CFBase.h"
oldbase=base.read_text()
newbase,n=re.subn(r"(?m)^#define CF_ENUM\(_type, _name\)[^\n]+$",lambda _:block.rstrip(),oldbase)
assert n==1,n
base.write_text(newbase)
(out/"public-cf-enum-source-closure.txt").write_text(block)
import difflib
(out/"public-cf-enum.patch").write_text("".join(difflib.unified_diff(oldbase.splitlines(True),newbase.splitlines(True),fromfile="a/CFBase.h",tofile="b/CFBase.h")))
installed=[]
for n in oldnames:
    p=headers/n;raw=evidence/n
    if p.exists():
        installed.append({"header":n,"policy":"existing compatibility retained","actual_sha256":sha(p),"public_source_sha256":sha(raw)})
    else:
        p.write_bytes(raw.read_bytes());assert sha(p)==sha(raw)
        installed.append({"header":n,"policy":"intact public APSL declaration source","actual_sha256":sha(p),"public_source_sha256":sha(raw)})
(out/"security-public-header-manifest.json").write_text(json.dumps({"headers":installed,"public_declarations":proof_decls},indent=2)+"\n")
# The only used legacy availability attribute in the iPhone branch is the
# deprecation attribute; 10.7 Mac-only declarations in SecCertificate are
# enclosed by SEC_OS_OSX. Do not substitute Availability.h or patch its iOS macros.
availability=evidence/"AvailabilityMacros.h"
assert "Apple Public Source License" in availability.read_text()
assert re.search(r"(?m)^\s*#define DEPRECATED_ATTRIBUTE __attribute__\(\(deprecated\)\)",availability.read_text())
assert "#define SEC_DEPRECATED_ATTRIBUTE DEPRECATED_ATTRIBUTE" in src("SecBase.h")
sc=src("SecCertificate.h")
# Check the actual 10.7 uses are all in the final Mac-only declaration region.
mac=sc[sc.rindex("#if SEC_OS_OSX"):sc.rindex("#endif /* SEC_OS_OSX */")]
assert sc.count("DEPRECATED_IN_MAC_OS_X_VERSION_10_7_AND_LATER")==mac.count("DEPRECATED_IN_MAC_OS_X_VERSION_10_7_AND_LATER")>0
target_availability=sdk/"usr/include/AvailabilityMacros.h"
assert not target_availability.exists()
target_availability.write_bytes(availability.read_bytes())
assert sha(target_availability)==sha(availability)
(out/"public-carbon-availability-manifest.json").write_text(json.dumps({"source_commit":"214a9ae7ab3c0c78ddb50328ca226e6313c4c782","source_blob":"9f045d8bf5d517d48954e3c3b2b065507e8ea5de","sha256":sha(availability),"scope":"legacy deprecation attribute for iPhone Security source; Mac-only 10.7 declarations excluded"},indent=2)+"\n")
proof=out/"public-abi-proofs";proof.mkdir(exist_ok=True)
(proof/"security_context_macos.cpp").write_text(r"""#include <Security/SecureTransport.h>
#include <Security/Security.h>
#include <stdint.h>
#if !TARGET_OS_IPHONE || TARGET_OS_OSX || !SEC_OS_IPHONE || SEC_OS_OSX
#error Security_source_wrong_platform
#endif
static_assert(sizeof(void*)==8 && sizeof(OSStatus)==4 && sizeof(SecTrustResultType)==4 && sizeof(Boolean)==1);
static_assert(kSecTrustResultProceed==1 && kSecTrustResultUnspecified==4);
static_assert(sizeof(SSLCipherSuite)==2 && TLS_AES_128_GCM_SHA256==0x1301);
static_assert(sizeof(SecTrustResultType)==4);
static_assert(__is_same(__underlying_type(SecTrustResultType),uint32_t));
using CreateCert = SecCertificateRef (*)(CFAllocatorRef,CFDataRef);
using CreatePolicy = SecPolicyRef (*)(Boolean,CFStringRef);
using CreateTrust = OSStatus (*)(CFTypeRef,CFTypeRef,SecTrustRef*);
using SetAnchors = OSStatus (*)(SecTrustRef,CFArrayRef);
using SetOnly = OSStatus (*)(SecTrustRef,Boolean);
using GetResult = OSStatus (*)(SecTrustRef,SecTrustResultType*);
static_assert(__is_same(decltype(&SecCertificateCreateWithData),CreateCert));
static_assert(__is_same(decltype(&SecPolicyCreateSSL),CreatePolicy));
static_assert(__is_same(decltype(&SecTrustCreateWithCertificates),CreateTrust));
static_assert(__is_same(decltype(&SecTrustSetAnchorCertificates),SetAnchors));
static_assert(__is_same(decltype(&SecTrustSetAnchorCertificatesOnly),SetOnly));
static_assert(__is_same(decltype(&SecTrustGetTrustResult),GetResult));
""")

(proof/"security-deprecation-negative.cpp").write_text(r"""#include <Security/SecureTransport.h>
#include <Security/Security.h>
SEC_DEPRECATED_ATTRIBUTE void public_security_deprecation_fixture();
void negative() { public_security_deprecation_fixture(); }
""")
