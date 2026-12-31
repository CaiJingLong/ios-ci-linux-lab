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
    p.write_text(s)
(proof/"security-direct-modern-deprecation-negative.cpp").write_text("#include <CoreFoundation/CoreFoundation.h>\n"+new_import+"\nvoid deprecated_call(SecCertificateRef c) { SecCertificateCopySerialNumber(c); }\n")
(out/"public-security-direct-leaf-port-manifest.json").write_text(json.dumps({"canonical_eligible":False,"source_profile":"intentional narrow Dart source-port only","original_source_sha256":digest(evidence/"security_context_macos.cc"),"modified_source_sha256":digest(out/"security_context_macos.modified.cc"),"source_delta":"unused broad Security/SecureTransport includes become 3 intact direct leaf imports; 4 noErr comparisons replaced with source-proven identical errSecSuccess=0; all other bytes identical", "current_security_source_commit":"db15acbe6a7f257a859ad9a3bb86097bfe0679d9","legacy_SecBase_source_commit":"efe2b07be0b32e50642a36bf5db3e23b256d4786","cf_dictionary_source_commit":"dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3","cf_dictionary_sha256":digest(cf),"genuine_calls":sorted(expected),"headers":manifest},indent=2)+"\n")
