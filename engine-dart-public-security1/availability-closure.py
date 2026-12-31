#!/usr/bin/env python3
"""Install public generated availability headers and exact public CF declarations; no system implementation."""
import pathlib,sys,re,hashlib,json,difflib
sdk,evidence,generated,out=map(pathlib.Path,sys.argv[1:])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=[]
for name in ("Availability.h","AvailabilityInternal.h","AvailabilityInternalLegacy.h","AvailabilityMacros.h","AvailabilityVersions.h","os/availability.h"):
    source=generated/name; dest=sdk/"usr/include"/name
    assert source.is_file() and "@@AVAILABILITY_" not in source.read_text(),name
    if dest.exists():
        prior=digest(dest); (out/("previous-"+name.replace("/","-"))).write_bytes(dest.read_bytes())
    else: prior=None
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(source.read_bytes())
    assert digest(dest)==digest(source)
    manifest.append({"path":name,"generated_sha256":digest(source),"previous_compatibility_sha256":prior})
assert "__OSX_AVAILABLE_STARTING" in (generated/"Availability.h").read_text()
assert "DEPRECATED_ATTRIBUTE" in (generated/"AvailabilityMacros.h").read_text()
cfsource=(evidence/"CFBase-public.h").read_text()
cfa=(evidence/"CFAvailability-public.h").read_text()
mactypes=(evidence/"MacTypes-public.h").read_text()
type_line=re.findall(r"(?m)^\s*typedef SInt32\s+OSStatus;",cfsource)
assert len(type_line)==1 and len(re.findall(r"(?m)^\s*typedef SInt32\s+OSStatus;",mactypes))==1
bridge_start=cfsource.index("#if __has_attribute(objc_bridge) && __has_feature(objc_bridge_id) && __has_feature(objc_bridge_id_on_typedefs)")
bridge_end=cfsource.index("#endif",bridge_start)+len("#endif")
bridge=cfsource[bridge_start:bridge_end]
assert "#define CF_BRIDGED_TYPE(T)" in bridge and "__attribute__((objc_bridge(T)))" in bridge
a=cfa.index("// The arguments to these availability macros")
b=cfa.index('// "Soft" deprecation.',a)
availability=cfa[a:b]
assert "enum availability macros".lower() in availability.lower() and "__attribute__((availability(ios,introduced=_ios)))" in availability
base=sdk/"System/Library/Frameworks/CoreFoundation.framework/Headers/CFBase.h"
old=base.read_text()
assert "CF_BRIDGED_TYPE" not in old and "typedef signed int SInt32;" in old and "OSStatus;" not in old
assert "#define CF_ENUM_AVAILABLE" not in old
# Copy source blocks with upstream conditionals intact. The actual target
# will select the real Apple availability and Clang iPhone branch.
new=old.replace("#pragma once","#pragma once\n#include <TargetConditionals.h>\n#include <Availability.h>\n#include <os/availability.h>\n"+bridge+"\n"+availability,1)
new=new.replace("typedef signed int SInt32;","typedef signed int SInt32;\n"+type_line[0].strip(),1)
base.write_text(new)
(out/"public-cf-availability-bridge.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/CFBase.h",tofile="b/CFBase.h")))
(out/"public-availability-closure-manifest.json").write_text(json.dumps({"source_commit":"149b1777f3e8c2133042d8e188f72e3adf6a7110","cfbase_source_sha256":digest(evidence/"CFBase-public.h"),"cfavailability_source_sha256":digest(evidence/"CFAvailability-public.h"),"mactypes_source_sha256":digest(evidence/"MacTypes-public.h"),"headers":manifest},indent=2)+"\n")
proof=out/"public-abi-proofs"
p=proof/"security_context_macos.cpp"
s=p.read_text()
assert "#include <stdint.h>" in s
s=s.replace("#include <stdint.h>","#include <stdint.h>\nvoid public_security_future_fixture() __OSX_AVAILABLE_STARTING(__MAC_10_3,__IPHONE_16_0);\nvoid availability_control(){ if (__builtin_available(iOS 16.0, *)) public_security_future_fixture(); }",1)
p.write_text(s)
(proof/"security-availability-negative.cpp").write_text("""#include <Security/SecureTransport.h>
#include <Security/Security.h>
void public_security_future_fixture() __OSX_AVAILABLE_STARTING(__MAC_10_3,__IPHONE_16_0);
void negative(){ public_security_future_fixture(); }
""")
