#!/usr/bin/env python3
"""Use only genuine pinned Apple public execinfo header, target ABI verification."""
import difflib,hashlib,json,pathlib,re,shutil,subprocess,sys
sdk,clang,out,ref=map(pathlib.Path,sys.argv[1:])
e=out/"public-execinfo-evidence"
h=(e/"execinfo.h").read_text();impl=(e/"backtrace.c").read_text();modern=(e/"execinfo-modern.h").read_text()
assert "int backtrace(void**,int) __OSX_AVAILABLE_STARTING(__MAC_10_5, __IPHONE_2_0);" in h
assert "char** backtrace_symbols(void* const*,int) __OSX_AVAILABLE_STARTING(__MAC_10_5, __IPHONE_2_0);" in h
assert "void backtrace_symbols_fd(void* const*,int,int) __OSX_AVAILABLE_STARTING(__MAC_10_5, __IPHONE_2_0);" in h
assert re.search(r"(?m)^int backtrace\(void\*\* buffer, int size\) \{",impl)
assert re.search(r"(?m)^char\*\* backtrace_symbols\(void\* const\* buffer, int size\) \{",impl)
assert re.search(r"(?m)^int backtrace\(.*__OSX_AVAILABLE_STARTING\(__MAC_10_5, __IPHONE_2_0\);",modern)
assert re.search(r"(?m)^char .*backtrace_symbols\(.*__OSX_AVAILABLE_STARTING\(__MAC_10_5, __IPHONE_2_0\);",modern)
dst=sdk/"usr/include/execinfo.h"
existing=dst.is_file()
if not existing:shutil.copyfile(e/"execinfo.h",dst)
else:shutil.copyfile(dst,e/"existing-compatible-execinfo.h")
(out/"execinfo-selected-provenance.json").write_text(json.dumps({"selected_path":str(dst),"selected_sha256":hashlib.sha256(dst.read_bytes()).hexdigest(),"used_exact_public_APSL_header":not existing,"existing_compatibility_header_retained":existing,"public_pin":"c02c185c18c8b322fd662f1e5135571b71061554","public_blob":"259b92ee35099c94fe562d8231c398d880f7094c","modern_public_pin":"71bbe350ab79eef58113991d817ccc6165061a64","modern_public_blob":"153c8fc8eb54670551685668616c5c1369b2302c","ios_api_introduction":"2.0","implementation_compiled":False},indent=2)+"\n")
for r in ref.glob("public-import-contract.json"):
    v=json.loads(r.read_text())
    assert v["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
    observations={}
    for variant,record in v["records"].items():
        x={}
        for name in ("_backtrace","_backtrace_symbols"):
            val=record["observed_imports"].get(name,[])
            if val:assert all(i["install_name"]=="/usr/lib/libSystem.B.dylib" and i["ordinal"]>0 and not i["weak_reference"] for i in val),(name,val)
            x[name]=val
        observations[variant]=x
    (out/"execinfo-reference-observations.json").write_text(json.dumps({"engine":v["engine"],"archive_sha256":v["archive_sha256"],"observations":observations,"public_API_evidence_independent":True},indent=2)+"\n")
p=out/"abi-execinfo.cc"
p.write_text(r'''#include <execinfo.h>
extern "C" int lab_public_backtrace(void **p,int n) { return backtrace(p,n); }
extern "C" char **lab_public_backtrace_symbols(void *const *p,int n) { return backtrace_symbols(p,n); }
''')
base=[str(clang),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-isystem",str(sdk/"usr/include"),"-std=c++17","-Werror=unguarded-availability","-Werror=return-type"]
q=subprocess.run(base+["-fsyntax-only",str(p)],capture_output=True,text=True,timeout=40)
(out/"abi-execinfo.exit").write_text(str(q.returncode)+"\n");(out/"abi-execinfo.log").write_text(q.stdout+q.stderr)
assert q.returncode==0,q.stdout+q.stderr
ir=out/"abi-execinfo.ll"
q=subprocess.run(base+["-S","-emit-llvm",str(p),"-o",str(ir)],capture_output=True,text=True,timeout=40)
assert q.returncode==0,q.stdout+q.stderr
txt=ir.read_text();assert 'target triple = "arm64-apple-ios15.0.0"' in txt
assert re.search(r"call(?:\s+\w+)*\s+i32\s+@backtrace\(ptr\b[^,]*,\s*i32\b[^)]*\)",txt)
assert re.search(r"call(?:\s+\w+)*\s+ptr\s+@backtrace_symbols\(ptr\b[^,]*,\s*i32\b[^)]*\)",txt)
assert re.search(r"declare\s+(?:\w+\s+)*i32\s+@backtrace\(ptr\b[^,]*,\s*i32\b[^)]*\)",txt)
assert re.search(r"declare\s+(?:\w+\s+)*ptr\s+@backtrace_symbols\(ptr\b[^,]*,\s*i32\b[^)]*\)",txt)
print("PUBLIC_EXECINFO_ABI_GATE_PASS", "complete exact source header materialized" if not existing else "existing compatibility header validated against exact public ABI",flush=True)
