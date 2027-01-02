#!/usr/bin/env python3
"""Actual prior corrected GN argv, genuine pinned source, no graph regeneration."""
import pathlib,sys,json,shlex,subprocess,hashlib,struct,shutil,re
P=pathlib.Path;build,out,plan,tools=map(P,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hexb(x):return hashlib.sha256(x).hexdigest()
summary=json.loads((plan/"product-graph-delta.json").read_text())
assert summary["product"]["unique_link_object_members"]==3031 and summary["product_profile"]["dart_runtime_product"]==282
assert sha(plan/"product-graph-delta.json")=="7794073d1afb98d016ebd03323c67dc1920034e4851085ace1617d3dcf3b33c6"
assert summary["product"]["rsp_sha256"]=="485333d6c92dab20f86cacdba9265aaecf1ce907b184324356415424385173e1"
assert summary["reuse_policy"].startswith("No reuse admitted")
defs={"class_table":"8b6210f57d501008fd9ceb5c914543e49bfe3b851001ea7a035aef1433c06c9f","dart":"6b8ae972159fc30e5575efa1cb6b46936d6c6eaf278b78892773b4be6efc3ff5"}
receipts=[]
def save():(out/"product-object-receipts.json").write_text(json.dumps(receipts,indent=2,sort_keys=True)+"\n")
def errrun(label,argv,timeout=240):
 q=subprocess.run(list(map(str,argv)),cwd=build,capture_output=True,timeout=timeout)
 (out/(label+".log")).write_bytes(q.stdout+q.stderr)
 print("ACTUAL",label,q.returncode,(q.stdout+q.stderr).decode(errors="replace")[-2000:],flush=True)
 return q
def macho(p):
 b=p.read_bytes();h=struct.unpack_from("<8I",b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==1;off=32;vers=[]
 for i in range(h[4]):
  cmd,sz=struct.unpack_from("<II",b,off);assert sz>=8 and off+sz<=32+h[5]
  if cmd==0x32:vers.append(struct.unpack_from("<III",b,off+8))
  off+=sz
 assert off==32+h[5] and len(vers)==1 and vers[0][:2]==(2,0xf0000)
 return {"cpu":"ARM64","platform":vers[0][0],"minimum":vers[0][1],"sdk":vers[0][2],"type":"MH_OBJECT"}
for n,digest in defs.items():
 f=plan/(n+".product-command.txt");assert sha(f)==digest
 args=shlex.split(f.read_text());t=f"obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.{n}.o"
 assert args[0]==str(tools/"clang++") and args[args.index("-o")+1]==t and args[args.index("-c")+1].endswith("/"+n+".cc")
 assert "-DPRODUCT" in args and "-DDART_PRECOMPILED_RUNTIME" in args and "-DSUPPORT_PERFETTO" not in args and "-DDART_SHARED_LIB" not in args
 source=(build/args[args.index("-c")+1]).resolve();expected=(plan/(n+".source.sha256")).read_text().split()[0]
 assert sha(source)==expected
 raw=build/t;assert not raw.exists();raw.parent.mkdir(parents=True,exist_ok=True)
 r={"target":t,"exact_command_sha256":digest,"exact_argv":args,"source_sha256":expected,"profile":"corrected PRODUCT actual GN argv, prior public header/byteorder-source profile, no VM object reuse","status":"pending"};receipts.append(r);save();shutil.copyfile(f,out/(n+".actual-argv.txt"))
 q=errrun(n+".driver",args+["-###"],30)
 if q.returncode: r["status"]="driver-failed";save();continue
 driver=q.stderr.decode();assert "arm64-apple-ios15.0.0" in driver and "-D" in driver and "PRODUCT" in driver
 q=errrun(n+".build",args)
 if q.returncode or not raw.is_file():r["status"]="compile-failed";save();continue
 retained=out/(n+".product.bc");shutil.copyfile(raw,retained);r.update(raw_sha256=sha(retained),raw_bytes=retained.stat().st_size)
 assert retained.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
 ir=out/(n+".product.ll")
 q=errrun(n+".ir",[tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",retained,"-o",ir])
 if q.returncode or not ir.is_file():r["status"]="raw-ir-attestation-failed";save();continue
 assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text()
 r["ir_sha256"]=sha(ir)
 if n=="dart":
  q=errrun("dart.features",[sys.executable,P(__file__).parent.parent/"engine-3479-product-graph/verify_features.py",ir,out/"dart.features.json"])
  if q.returncode:r["status"]="features-proof-failed";save();continue
  r["features_proof"]=json.loads((out/"dart.features.json").read_text())
 native=out/(n+".product.native.o")
 lower=[tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",retained,"-o",native]
 q=errrun(n+".native",lower)
 if q.returncode:r["status"]="ir-only";save();continue
 r["native_platform"]=macho(native);r["native_sha256"]=sha(native);r["native_bytes"]=native.stat().st_size
 nm=subprocess.check_output([str(tools/"llvm-nm"),str(native)],text=True);(out/(n+".native.symbols.txt")).write_text(nm)
 if n=="class_table":
  # Record actual old four-column definition evidence, never infer from size.
  hits=[l for l in nm.splitlines() if "CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEEE" in l]
  six=[l for l in nm.splitlines() if "CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEhPKcEE" in l]
  assert not six and "AllocationProfilePrintJSON" not in nm
  r["four_column_actual_symbols"]=hits;r["six_column_actual_symbols"]=six
 r["status"]="verified-product-object";save()
 # Keep actual proof excerpts plus hashes; raw bitcode/native retained,
 # but do not publish huge textual IR.
 ir.unlink()
print("PRODUCT_OBJECT_RESULTS",json.dumps(receipts),flush=True)
assert len(receipts)==2 and all(r["status"]=="verified-product-object" for r in receipts)
(out/"status.txt").write_text("TWO_REAL_PRODUCT_OBJECTS_VERIFIED_NO_LINK\n")
