#!/usr/bin/env python3
"""Compile exact retained 3.47.9 GN driver rows; no GN regeneration or link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re
import zipfile
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:6])
lane="darwin-final";ledger=pathlib.Path(sys.argv[6])
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
# Exact families from the independent ordered-target v7 receipt. The post-v7
# retained targets are assets/expat/wuffs/dart only, so none intersect these prefixes.
assert ledger.stat().st_size==1734705 and hashlib.sha256(ledger.read_bytes()).hexdigest()=="2f3e512823409da928ea129e5203d1f43afe49598abdb0dbfd2e5ca823318a5a"
with zipfile.ZipFile(ledger) as z:
 assert z.testzip() is None
 old=json.loads(z.read("ordered-target-ledger.json")); summary=json.loads(z.read("ledger-summary.json"))
 assert len(old)==3070 and len({x["target"] for x in old})==3070 and summary["counts"]["missing"]==375
missing={x["target"] for x in old if x["status"]=="missing"}
prefixes=("obj/flutter/shell/platform/darwin/",)
desired={r["target"]:r for r in rows if r["scope"]=="device-object" and r["target"].startswith(prefixes) and r["rule"] in ("cxx","objcxx") and r["target"] in missing}
assert len(desired)==65 and collections.Counter(r["rule"] for r in desired.values())=={"objcxx":63,"cxx":2}
import os
prior=pathlib.Path(os.environ["RUNNER_TEMP"])/"prior-darwin65.zip"
assert prior.stat().st_size==1930848 and hashlib.sha256(prior.read_bytes()).hexdigest()=="fbd3def5eabdb906f83f50317d181569a2e3826df538050ebd24f5c66ee8f907"
with zipfile.ZipFile(prior) as z:
 previous=json.loads(z.read("darwin-native-provenance.json"))
 assert len(previous)==65 and {r["target"] for r in previous}==set(desired)
 failed={r["target"] for r in previous if r["status"]!="verified-native-and-raw"}
 assert len(failed)==41
 desired={k:v for k,v in desired.items() if k in failed}
 assert len(desired)==41
prev=pathlib.Path(os.environ["RUNNER_TEMP"])/"prior-darwin-retry41.zip"
assert prev.stat().st_size==9026604 and hashlib.sha256(prev.read_bytes()).hexdigest()=="67f42b7d955098cf914e8230753c5babf478d8534c90b0ca26363e8aa924abf1"
with zipfile.ZipFile(prev) as z:
 previous=json.loads(z.read("darwin-retry-native-provenance.json"))
 assert len(previous)==41 and {r["target"] for r in previous}==set(desired)
 failed={r["target"] for r in previous if r["status"]!="verified-native-and-raw"}
 assert len(failed)==19
 independent={x for x in failed if x.endswith((".rendering_api_selection.o",".FlutterPlatformViews.o",".FlutterMetalLayer.o",".vsync_waiter_ios.o"))}
 assert len(independent)==4
 chosen=failed-independent
 assert len(chosen)==15
 # Exact latest receipts disjointly cover nine plus one renderer plus two display-dependent targets.
 swift=pathlib.Path(os.environ["RUNNER_TEMP"])/"prior-darwin-swift15.zip"
 tail=pathlib.Path(os.environ["RUNNER_TEMP"])/"prior-darwin-tail2.zip"
 assert swift.stat().st_size==846262 and hashlib.sha256(swift.read_bytes()).hexdigest()=="797eb95a93586fab24fe9a0f244d12ff3241d81e9cd0f209d97da7122758bdf8"
 assert tail.stat().st_size==481651 and hashlib.sha256(tail.read_bytes()).hexdigest()=="7164c03873b5ce991f537a055b6a16550a07aeda0a44d282aca3543378a3e495"
 with zipfile.ZipFile(swift) as z:
  latest=json.loads(z.read("darwin-swift-consumers-native-provenance.json"))
  assert {r["target"] for r in latest}==chosen
  native={r["target"] for r in latest if r["status"]=="verified-native-and-raw"}
  assert len(native)==6
 with zipfile.ZipFile(tail) as z:
  latest=json.loads(z.read("darwin-public-tail-native-provenance.json"))
  assert len(latest)==2 and {r["target"] for r in latest}<=independent
  more={r["target"] for r in latest if r["status"]=="verified-native-and-raw"}
  assert len(more)==1 and native.isdisjoint(more)
 desired={k:v for k,v in desired.items() if k in failed and k not in native|more}
 assert len(desired)==12
 recent=pathlib.Path(os.environ["RUNNER_TEMP"])/"prior-darwin-ready10.zip"
 assert recent.stat().st_size==676341 and hashlib.sha256(recent.read_bytes()).hexdigest()=="12e890cb09884b5965bdd882de1942bc043ffd8caf232f98fdf7f5c16d4d9f25"
 with zipfile.ZipFile(recent) as z:
  latest=json.loads(z.read("darwin-final-ready-native-provenance.json"))
  assert len(latest)==10 and {r["target"] for r in latest}<=set(desired)
  accepted={r["target"] for r in latest if r["status"]=="verified-native-and-raw"}
  assert len(accepted)==1 and all(x.endswith(".FlutterTextInputPlugin.o") for x in accepted)
 desired={k:v for k,v in desired.items() if k not in accepted}
 assert len(desired)==11
assert all(not r["original_inputs"]["implicit"] and not r["original_inputs"]["validations"] for r in desired.values())
commands={}
for line in (plan/"ninja-commands.txt").read_text().splitlines():
 try:a=shlex.split(line)
 except ValueError:continue
 if "-c" not in a or "-o" not in a:continue
 target=a[a.index("-o")+1]
 if target not in desired:continue
 assert target not in commands or commands[target]==a
 commands[target]=a
assert commands.keys()==desired.keys()
historical="/home/runner/work/_temp/engine-3479-pure-linux"
work=str(src.parents[2])
assert (src.parents[2]/"source/engine/src")==src
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def actual_row(target,a):
 compiler="clang" if desired[target]["rule"]=="cc" else "clang++"
 assert a[0]==historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/"+compiler
 mapped=[v.replace(historical,work) for v in a]
 assert [v.replace(work,historical) for v in mapped]==a
 assert mapped[0]==str(tools/compiler)
 assert mapped[mapped.index("-target")+1]=="arm64-apple-ios15.0"
 assert "-nostdinc++" in mapped and compiler=="clang++"
 assert (target=="obj/flutter/shell/version/version.version.o" or "-DFLUTTER_RUNTIME_MODE=3" in mapped) and not any(x.startswith("-DEMBED_TEST_FONT_DATA") for x in mapped)
 return mapped
def native_meta(p):
 b=p.read_bytes()
 assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
 off=32;platforms=[]
 for _ in range(struct.unpack_from("<I",b,16)[0]):
    c,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
    if c==0x32:platforms.append(struct.unpack_from("<II",b,off+8))
    off+=n
 assert platforms==[(2,0xf0000)],platforms
 return platforms
def one(item):
 target,a=item
 args=actual_row(target,a);r={"target":target,"historical_driver":a,"actual_driver":args,"path_only_rebase":True}
 source=(build/args[args.index("-c")+1]).resolve()
 assert source.is_file() and source.suffix=={"cc":".c","cxx":".cc","objcxx":".mm"}[desired[target]["rule"]]
 assert source==(build/desired[target]["original_inputs"]["explicit"][0]).resolve()
 assert source.is_relative_to(src/"flutter/shell")
 rel=source.relative_to(checkout)
 blob=subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD:"+str(rel)],text=True).strip()
 actual=subprocess.check_output(["git","hash-object",str(source)],text=True).strip()
 ports=json.loads((out/"explicit-source-port-receipt.json").read_text())
 match=next((v for v in ports if v["source"]==str(rel)),None)
 if match:
    assert blob==match["original_git_blob"] and actual==match["actual_git_blob"] and blob!=actual
    r["source_port_modified"]=True;r["source_port_receipt"]=match;r["actual_source_blob_sha"]=actual
 else:
    assert blob==actual
    r["source_port_modified"]=False
 r.update(source=str(rel),source_blob_sha=blob,source_sha256=sha(source),canonical_eligible=False,dependency_header_modified=True,modified_dependency="runtime/platform/utils_macos.h",original_dependency_header_git_blob="cae3427e69d5fd135a91ad02b6cb17dc26ffe311",modified_dependency_header_git_blob=(out/"modified-dependency-blob.txt").read_text().strip(),dependency_patch_sha256=sha(out/"exact-byteorder-header-port.patch"),abi_equivalence_proof_sha256=sha(out/"public-byteorder-evidence/public-byteorder-proof.ll"))
 logs=out/"logs"/(target+".json")
 logs.parent.mkdir(parents=True,exist_ok=True)
 def save():logs.write_text(json.dumps(r,indent=2)+"\n")
 def run(label,argv,cwd=build,timeout=180):
    try:q=subprocess.run(argv,cwd=cwd,text=True,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired as e:
        data=(e.stderr or b"").decode(errors="replace") if isinstance(e.stderr,bytes) else (e.stderr or "")
        r[label+"_exit"]=124;r[label+"_log"]=data+"\nTIMEOUT";return 124,""
    data=q.stdout+q.stderr;r[label+"_exit"]=q.returncode;r[label+"_log"]=data
    return q.returncode,data
 rc,driver=run("cc1-proof",args+["-###"],timeout=30)
 if rc:r["status"]="driver-failed";save();return r
 cc=[shlex.split(l) for l in driver.splitlines() if '"-cc1"' in l]
 assert len(cc)==1 and cc[0][cc[0].index("-triple")+1]=="arm64-apple-ios15.0.0",cc
 r["effective_cc1"]=cc[0]
 raw=build/target;raw.parent.mkdir(parents=True,exist_ok=True)
 rc,_=run("compile",args)
 if rc or not raw.is_file():
    r["status"]="source-compile-failed";save();print("FAILED_SOURCE",target,flush=True);return r
 retained=out/"raw"/target;retained.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(raw,retained)
 r["raw_sha256"]=sha(retained);r["raw_bytes"]=retained.stat().st_size
 native=out/"native"/target;native.parent.mkdir(parents=True,exist_ok=True)
 if raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    ir=raw.with_suffix(".ll")
    rc,_=run("ir-attestation",[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ir)])
    if rc or not ir.is_file() or 'target triple = "arm64-apple-ios15.0.0"' not in ir.read_text():
      r["status"]="raw-target-check-failed";retained.unlink();save();return r
    ir.unlink();r["raw_kind"]="llvm-bitcode-ios-arm64-min15"
    lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(retained),"-o",str(native)]
    r["native_lower_command"]=lower
    rc,_=run("native-lower",lower)
    if rc:r["status"]="verified-ir-only";save();print("VERIFIED_IR_ONLY",target,flush=True);return r
 else:
    native_meta(retained);r["raw_kind"]="macho-ios-arm64-min15";shutil.copyfile(retained,native)
 r["native_platform"]=native_meta(native);r["native_sha256"]=sha(native);r["native_bytes"]=native.stat().st_size
 for name,flag in (("defined","--defined-only"),("undefined","--undefined-only")):
    data=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(native)],text=True)
    r[name+"_symbols"]=data.splitlines()
 names={x.split()[0] for x in r["undefined_symbols"] if x.split()}
 # Do not credit a known incorrect language-linkage object as a verified native provider.
 if target.endswith("fml.file_posix.o"):
    assert "_openat" in names and "__Z6openatiPKciz" not in names,names
 suspicious=[]
 for name in names:
    m=re.match(r"__Z([0-9]+)(.*)",name)
    if m and m.group(2)[:int(m.group(1))] in {"openat","open","close","gettimeofday","fstat","faccessat","mkdirat","renameat"}:suspicious.append(name)
 if suspicious:
    r["status"]="cabi-suspicious";r["suspicious_names"]=suspicious;save();return r
 r["status"]="verified-native-and-raw"
 save();print("VERIFIED_OLDER_DARWIN_MODIFIED_DEP_NATIVE",target,r["native_sha256"],flush=True)
 return r
def safe_one(item):
 try:return one(item)
 except Exception as e:
    target=item[0];p=out/"logs"/(target+".verification-error.txt")
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(repr(e)+"\n")
    print("VERIFICATION_ERROR",target,repr(e),flush=True)
    return {"target":target,"status":"verification-error","error":repr(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(safe_one,sorted(commands.items())))
counts=dict(collections.Counter(r["status"] for r in results))
# Failed or unverified targets remain recorded, but no ambiguous payload enters retention.
for r in results:
    if r["status"]!="verified-native-and-raw":
        for kind in ("raw","native"):
            path=out/kind/r["target"]
            if path.exists():path.unlink()
total=sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))
# Emit summary even if a high-volume group exceeds its planned uncompressed threshold.
planned_payload_cap=550_000_000
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":True,"original_source_tu_unchanged":False,"explicit_source_port_receipt":json.loads((out/"explicit-source-port-receipt.json").read_text()),"canonical_unchanged_coverage":False,"modified_dependency_header_only":False,"partial_swift_port_consumer_headers":True,"lane":lane,"modified_dependency_header_git_blob":(out/"modified-dependency-blob.txt").read_text().strip(),"dependency_patch_sha256":sha(out/"exact-byteorder-header-port.patch"),"abi_equivalence_proof_sha256":sha(out/"public-byteorder-evidence/public-byteorder-proof.ll"),"target_count":len(desired),"original_groups":list(prefixes),"v7_ledger_artifact_id":18382870873,"no_apple_mtlb_embed_fabricated":True,"generated_input_receipt":json.loads((out/"generated-inputs.json").read_text()),"retained_embed_header_receipt":json.loads((out/"previous-shader-headers.json").read_text()),"verified_partial_swift_header_receipt":json.loads((out/"previous-swift-header-ports.json").read_text()),"actual_old_press_launch_receipt":json.loads((out/"old-press-launch-compatibility-receipt.json").read_text()),"actual_old_additional_swift_receipt":json.loads((out/"actual-old-tail-swift-receipt.json").read_text()),"public_objc_declaration_receipt":json.loads((out/"objc-public-declaration-provenance.json").read_text()),"metal_public_patch_sha256":sha(out/"metal-public-headers.patch"),"graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"planned_payload_cap":planned_payload_cap,"payload_cap_exceeded":total>planned_payload_cap,"gn_regenerated":False,"actual_system_framework_link":False,"device_runtime_verified":False,"imports_unresolved":True,"profile":"actual historical source TUs and explicitly identified narrow source ports, exact original drivers and prior source-backed Dart dependency header port with real six-function equivalence; conservative modified public system and partial actual Swift source-port interface profile, no SDK/system link/runtime"}

# Keep only exact individually attested payloads; no redundant re-archive of the
# original direct link objects in this high-volume stage.
verified={r["target"]:r for r in results if r.get("status")=="verified-native-and-raw"}
order=[r["target"] for r in rows if r["target"] in verified]
assert len(order)==len(verified) and len(set(order))==len(verified)
for t in order:
    r=verified[t]
    assert sha(out/"raw"/t)==r["raw_sha256"] and sha(out/"native"/t)==r["native_sha256"]
summary.update({"verified_original_order":order,"individual_payload_readback_count":len(order),"duplicate_retention_archive_created":False})
(out/"darwin-last-native-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"darwin-last-native-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_DARWIN_NATIVE_REAL_BATCH",json.dumps(summary),flush=True)
assert total<=planned_payload_cap,total
assert counts.get("verified-native-and-raw",0)==len(desired)
