#!/usr/bin/env python3
"""Use intact pinned public umbrella; audit known wrong compatibility status, not an identical duplicate."""
import pathlib,sys,re,hashlib,json
sdk,evidence,out=map(pathlib.Path,sys.argv[1:])
headers=sdk/"System/Library/Frameworks/Security.framework/Headers"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def values(s): return {n:int(v) for n,v in re.findall(r"\b(errSec\w+)\s*=\s*(-?\d+)",s)}
prior=headers/"Security.h"
old=prior.read_text()
old_values=values(old); public_values=values((evidence/"SecBase.h").read_text()); modern_values=values((evidence/"current-SecBase.h").read_text())
assert len(old_values)==26 and set(old_values)<=set(public_values) and set(old_values)<=set(modern_values)
mismatch={n:[v,public_values[n],modern_values[n]] for n,v in old_values.items() if v!=public_values[n] or public_values[n]!=modern_values[n]}
assert mismatch=={"errSecInvalidCertificateRef":[-67723,-67690,-67690]},mismatch
assert public_values["errSecEventNotificationCallbackNotFound"]==modern_values["errSecEventNotificationCallbackNotFound"]==-67723
source=(evidence/"security_context_macos.cc").read_text()
assert not re.findall(r"\berrSec\w+",source)
expected_calls={"SecCertificateCreateWithData","SecPolicyCreateSSL","SecTrustCreateWithCertificates","SecTrustSetAnchorCertificates","SecTrustSetAnchorCertificatesOnly","SecTrustGetTrustResult"}
assert expected_calls<={x for x in re.findall(r"\bSec\w+(?=\()",source)}
# The complete iPhone umbrella's unconditional and iPhone-only leaf header
# includes are retained exactly. The source's own Mac-only guards are intact.
all_names=("Security.h","SecIdentity.h","SecAccessControl.h","SecItem.h","SecKey.h","SecRandom.h","SecImportExport.h","SecSharedCredential.h")
umbrella=(evidence/"Security.h").read_text()
prefix=umbrella[:umbrella.index("#if SEC_OS_OSX_INCLUDES")]
assert set(re.findall(r"#include <Security/([^>]+)>",prefix))=={"SecBase.h","SecCertificate.h","SecIdentity.h","SecAccessControl.h","SecItem.h","SecKey.h","SecPolicy.h","SecRandom.h","SecImportExport.h","SecTrust.h","SecSharedCredential.h"}
(out/"original-compatibility-Security.h").write_text(old)
manifest=[]
for n in all_names:
    src=evidence/n; dst=headers/n
    assert "Apple Public Source License" in src.read_text()
    oldsha=digest(dst) if dst.exists() else None
    dst.write_bytes(src.read_bytes())
    assert digest(dst)==digest(src)
    manifest.append({"name":n,"old_compatibility_sha256":oldsha,"public_sha256":digest(dst)})
proof=out/"public-abi-proofs"
p=proof/"security_context_macos.cpp"
s=p.read_text()
assert "#include <stdint.h>" in s
extra="\n".join(f"static_assert({n} == {public_values[n]});" for n in sorted(old_values))
extra+="\nstatic_assert(errSecEventNotificationCallbackNotFound == -67723);"
s=s.replace("#include <stdint.h>","#include <stdint.h>\n"+extra,1)
p.write_text(s)
(proof/"security-legacy-wrong-value-negative.cpp").write_text('''#include <Security/Security.h>
static_assert(errSecInvalidCertificateRef == -67723, "previous compatibility value must fail");
''')
(out/"canonical-public-security-umbrella.json").write_text(json.dumps({"source_commit":"efe2b07be0b32e50642a36bf5db3e23b256d4786","current_public_value_commit":"db15acbe6a7f257a859ad9a3bb86097bfe0679d9","exact_dart_source_sha256":digest(evidence/"security_context_macos.cc"),"status_values_checked":len(old_values),"semantic_correction":mismatch,"dart_errsec_uses":[],"dart_security_calls":sorted(expected_calls),"headers":manifest},indent=2)+"\n")
