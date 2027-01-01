#!/usr/bin/env python3
import hashlib,json,pathlib,subprocess,struct,sys,zipfile,re
work,out,tools,sdk=map(pathlib.Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
z=zipfile.ZipFile(work/"old-graph.zip")
assert z.read("clang-archive-sha.txt").decode().split()[0]=="2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09"
strict=zipfile.ZipFile(work/"old-strict.zip")
driver=strict.read("driver-actual.txt").decode()
assert "80743bd43fd5b38fedc503308e7a652e23d3ec93" in driver and '"-lSystem"' in driver and "libclang_rt" not in driver
assert 'undefined symbol: ___isPlatformVersionAtLeast' in strict.read("production-without-compute-test.stderr").decode()
(out/"old-driver-actual.txt").write_text(driver)
(out/"old-initial-compiler-rt-evidence.json").write_bytes(strict.read("actual-compiler-rt-evidence.json"))
wrapper=work/"old-flutter-availability-wrapper.o"
assert sha(wrapper)=="0d310e870b7fac689e43de58401745a60e3a3435f6c36a5c000cca0fb7b5f9a2"
admitted=json.loads(strict.read("actual-native-admission.json"))
r=next(r for r in admitted["ordered_native_receipts"] if r["target"]=="obj/flutter/shell/platform/darwin/common/availability_version_check.availability_version_check.o")
assert r["native_sha256"]==sha(wrapper)
wz=zipfile.ZipFile(work/"old-wrapper.zip")
manifest=json.loads(wz.read("darwin-retry-native-provenance.json"))
p=next(p for p in manifest if p["target"]==r["target"])
assert p["source_blob_sha"]=="1564bec4335f0e93421633c52f518a1bb1ab04fc"
assert p["native_sha256"]==r["native_sha256"]
nm=subprocess.check_output([str(tools/"llvm-nm"),"-m",str(wrapper)],text=True)
assert any(line.endswith(" __availability_version_check") and "(undefined)" not in line for line in nm.splitlines())
(out/"old-actual-wrapper-receipt.json").write_text(json.dumps({"receipt":r,"defined":p["defined_symbols"],"actual_nm":nm,"source_pin":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_git_blob":p["source_blob_sha"]},indent=2)+"\n")
# Actual dependency proof from both same-pin public Flutter release variants.
stock=json.loads(zipfile.ZipFile(work/"old-stock.zip").read("public-import-contract.json"))
assert stock["engine"]=="89c39edfdfae2949f6806e4a315c0c08522238b7" and stock["release"]=="3.47.9"
m=json.loads((out/"manifest.json").read_text()); observed={}
for n,kind in m["undefined"].items():
 if kind=="weak-reference":
  assert n=="__availability_version_check"
  continue
 for v,row in stock["records"].items():
  obs=row["observed_imports"][n]
  assert len(obs)==2 and {x["source"] for x in obs}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
  assert all(x["ordinal"]==1 and not x["weak_reference"] and x["install_name"]=="/usr/lib/libSystem.B.dylib" for x in obs)
  observed.setdefault(n,{})[v]=obs
assert len(observed)==13
(out/"old-compiler-rt-stock-import-observations.json").write_text(json.dumps(observed,indent=2)+"\n")
# Actual old compiler-generated @available-equivalent calls with exact target ABI.
src=out/"availability-call.c"
src.write_text("int old_ios18_eligible(void) { if (__builtin_available(iOS 18.0,*)) return 1; return 0; }\nint old_ios17_4_eligible(void) { if (__builtin_available(iOS 17.4.2,*)) return 1; return 0; }\n")
args=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-Werror=unguarded-availability-new","-O2"]
obj=out/"availability-call.o";ir=out/"availability-call.ll"
subprocess.run(args+["-c",str(src),"-o",str(obj)],check=True)
subprocess.run(args+["-S","-emit-llvm",str(src),"-o",str(ir)],check=True)
t=ir.read_text()
assert 'target triple = "arm64-apple-ios15.0.0"' in t
for v in ("2, i32 18, i32 0, i32 0","2, i32 17, i32 4, i32 2"):assert re.search(r"call i32 @__isPlatformVersionAtLeast\(i32 "+re.escape(v)+r"\)",t),t
nm=subprocess.check_output([str(tools/"llvm-nm"),"-m",str(obj)],text=True)
assert "(undefined) external ___isPlatformVersionAtLeast" in nm
(out/"availability-call.symbols.txt").write_text(nm)
b=obj.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
pos=32;versions=[]
for _ in range(struct.unpack_from("<I",b,16)[0]):
 c,z=struct.unpack_from("<II",b,pos)
 if c==0x32:versions.append(struct.unpack_from("<II",b,pos+8))
 pos+=z
assert versions==[(2,0xf0000)]
assert m["native_sha256"]=="ed7de6759a6870c357e7717a135609d9ac5da3962a47de7c9f3d57f232e4e72d"
assert m["archive_sha256"]=="a4fc1d4364cf3810d5db1cfd187ba3b4600d356ae2210dbdccfad72506e75084"
# Same native/archived bytes were independently produced in local Clang23
# preflight; equality to previous Clang20 evidence is an observation, not reuse.
m.update(old_graph_artifact=18380045030,old_strict_diagnostic_artifact=18416255279,old_wrapper_artifact=18412949213,old_wrapper_native_sha256=sha(wrapper),old_stock_observation_artifact=18379498573,old_system_actual_observed_strong_references=len(observed),old_weak_reference_satisfied_by_actual_flutter_wrapper=True,old_consumer_native_sha256=sha(obj),old_consumer_native_bytes=obj.stat().st_size,old_consumer_ir_sha256=sha(ir),old_consumer_exact_platform_version_call_arguments=True,first_old_exact_compiler_native_preflight_sha_match=True,previous_current_native_bytes_equal_but_never_used_as_build_input=True)
(out/"manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n")
print("OLDER_PINNED_COMPILER_RT_GENUINE_PROVIDER_AND_CONSUMER_ABI",json.dumps(m),flush=True)
