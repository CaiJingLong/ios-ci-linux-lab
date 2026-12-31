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
installed=[]
for n in oldnames:
    p=headers/n;raw=evidence/n
    if p.exists():
        installed.append({"header":n,"policy":"existing compatibility retained","actual_sha256":sha(p),"public_source_sha256":sha(raw)})
    else:
        p.write_bytes(raw.read_bytes());assert sha(p)==sha(raw)
        installed.append({"header":n,"policy":"intact public APSL declaration source","actual_sha256":sha(p),"public_source_sha256":sha(raw)})
(out/"security-public-header-manifest.json").write_text(json.dumps({"headers":installed,"public_declarations":proof_decls},indent=2)+"\n")
proof=out/"public-abi-proofs";proof.mkdir(exist_ok=True)
(proof/"security_context_macos.cpp").write_text(r"""#include <Security/SecureTransport.h>
#include <Security/Security.h>
#include <stdint.h>
static_assert(sizeof(void*)==8 && sizeof(OSStatus)==4 && sizeof(SecTrustResultType)==4 && sizeof(Boolean)==1);
static_assert(kSecTrustResultProceed==1 && kSecTrustResultUnspecified==4);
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
