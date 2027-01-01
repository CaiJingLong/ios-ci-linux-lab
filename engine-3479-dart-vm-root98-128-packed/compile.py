#!/usr/bin/env python3
"""Compile exact retained 3.47.9 GN driver rows; no GN regeneration or link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re,tempfile,tarfile,os
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
prefix="obj/flutter/third_party/dart/runtime/vm/"
root=sorted((r for r in rows if r["scope"]=="device-object" and r["target"].startswith(prefix) and "/" not in r["target"][len(prefix):]),key=lambda r:r["target"])
assert len(root)==192
# Exactly 41 physically missing Dart targets from independently verified v7
# minus all thirteen post-v7 receipts; do not duplicate previous payloads.
GROUPS={"active":["os_thread_macos","program_visitor","random","report","roots","runtime_entry","scopes","signal_handler_macos","snapshot","so_writer","source_report","stub_code","thread_interrupter_macos","timer","token","tsan_symbolize","type_testing_stubs","unwinding_records","v8_snapshot_writer","virtual_memory","virtual_memory_compressed","virtual_memory_posix"],"guarded":["signal_handler_android","signal_handler_fuchsia","signal_handler_linux","signal_handler_win","simulator_arm","simulator_arm64","simulator_riscv","simulator_x64","thread_interrupter_android","thread_interrupter_fuchsia","thread_interrupter_linux","thread_interrupter_win","timeline_android","timeline_fuchsia","timeline_linux","unwinding_records_win","virtual_memory_fuchsia","virtual_memory_win"]}
POST_V7_DART=["obj/flutter/third_party/dart/runtime/include/dart_api.dart_api_dl.o","obj/BUILD_DIR/gen/flutter/third_party/dart/runtime/libdart_aotruntime.version.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.thread.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.zone.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.thread_stack_resource.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.raw_object.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.visitor.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.thread_pool.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.thread_registry.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.thread_interrupter.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.thread_state.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.stack_frame.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.stack_trace.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.reverse_pc_lookup_cache.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.symbols.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.resolver.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.unicode.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.unicode_data.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.token_position.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.zone_text_buffer.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.os_macos.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.timeline.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.service.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.service_event.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.service_isolate.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.raw_object_fields.o","obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.tags.o"]
group="retry-include-port"
priority=["os_thread_macos","virtual_memory_posix"]
ledger=json.loads((plan/"ordered-target-ledger.json").read_text())
expected_missing={r["target"] for r in ledger if r["status"]=="missing" and "dart/runtime" in r["target"]}-set(POST_V7_DART)
expected_group_targets={prefix+"libdart_vm_aotruntime."+v+".o" for vs in GROUPS.values() for v in vs}
assert len(expected_missing)==41 and expected_missing == expected_group_targets | {prefix+"libdart_vm_aotruntime.timeline_macos.o"}
assert len(expected_group_targets)==40 and sum(map(len,GROUPS.values()))==40
prior_rows=[]
for receipt in ("prior-active-provenance.json","prior-guarded-provenance.json"):
 prior_rows.extend(json.loads((plan/receipt).read_text()))
assert len(prior_rows)==40 and {r["target"] for r in prior_rows}==expected_group_targets
retained={r["target"] for r in prior_rows if r["status"]=="verified-native-and-raw"}
selected_retry={prefix+"libdart_vm_aotruntime."+v+".o" for v in priority}
assert len(retained)==38 and expected_group_targets-retained==selected_retry
SOURCE_PORTS={"os_thread_macos.cc":("efc84b69d8ec406316f7050bcd5bdb41a514c46a","ea81daddfb047c21a59ddb0401d8c277a42fc3de"),"virtual_memory_posix.cc":("823c44ce48aaa5c44ef6f462c9b33e479bd64211","4b7ad7c94ab3e1365c6e04f5296e558dad119608")}
selected={prefix+"libdart_vm_aotruntime."+name+".o" for name in priority}
desired={r["target"]:r for r in root if r["target"] in selected}
assert desired.keys()==selected and len(desired)==len(priority)
assert all(r["rule"]=="cxx" and not r["original_inputs"]["implicit"] and r["original_inputs"]["order_only"]==["phony/flutter/third_party/dart/third_party/perfetto/src/gn/gen_buildflags"] for r in desired.values())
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
 assert a[0] in (historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++",historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang")
 mapped=[v.replace(historical,work) for v in a]
 assert [v.replace(work,historical) for v in mapped]==a
 assert mapped[0] in (str(tools/"clang++"),str(tools/"clang"))
 assert mapped[mapped.index("-target")+1]=="arm64-apple-ios15.0"
 if mapped[0].endswith("clang++"):assert "-stdlib=libc++" in mapped and "-nostdinc++" in mapped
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
 args=actual_row(target,a);r={"target":target,"historical_driver":a,"actual_driver":args,"path_only_rebase":True,"header_ported":True,"canonical_eligible":False}
 source=(build/args[args.index("-c")+1]).resolve()
 dep_root=src/"flutter/third_party/dart"
 assert source.is_relative_to(dep_root/"runtime") and source.is_file()
 rel=source.relative_to(checkout)
 blob=subprocess.check_output(["git","-C",str(dep_root),"rev-parse","HEAD:"+str(source.relative_to(dep_root))],text=True).strip()
 actual=subprocess.check_output(["git","hash-object",str(source)],text=True).strip()
 expected_old,expected_new=SOURCE_PORTS[source.name]
 assert blob==expected_old and actual==expected_new
 historical_bytes=subprocess.check_output(["git","-C",str(dep_root),"show","HEAD:"+str(source.relative_to(dep_root))])
 r.update(source=str(rel),source_blob_sha=blob,source_sha256=hashlib.sha256(historical_bytes).hexdigest(),source_ported_blob_sha=actual,source_ported_sha256=sha(source),source_include_port=True,method_bodies_unchanged=True)
 logs=out/"logs"/(target+".json")
 logs.parent.mkdir(parents=True,exist_ok=True)
 def save():logs.write_text(json.dumps(r,indent=2)+"\n")
 def run(label,argv,cwd=build,timeout=360):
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
 r["external_definition_count"]=len([x for x in r["defined_symbols"] if x.split()])
 r["external_import_count"]=len(names)
 nm_all=subprocess.check_output([str(tools/"llvm-nm"),"--format=posix",str(native)],text=True)
 r["all_native_symbol_count"]=len([x for x in nm_all.splitlines() if x.split()])
 r["source_group_hypothesis"]=group
 r["no_external_symbols"]=r["external_definition_count"]==r["external_import_count"]==0
 if target.endswith("os_thread_macos.o"):
    assert not any("thread_self_trap" in x or "mach_reply_port" in x or "voucher" in x or "purgable" in x for x in names),names
    assert {"_pthread_create","_pthread_join","_pthread_detach","_pthread_get_stackaddr_np","_pthread_get_stacksize_np"}<=names,names
 if target.endswith("virtual_memory_posix.o"):
    assert {"_vm_map","_vm_remap","_mmap","_munmap"}<=names and "_syscall" not in names,names
 # Do not credit a known incorrect language-linkage object as a verified native provider.
 if target.endswith("fml.file_posix.o"):
    assert "_openat" in names and "__Z6openatiPKciz" not in names,names
 suspicious=[]
 for name in names:
    m=re.match(r"__Z([0-9]+)(.*)",name)
    if m and m.group(2)[:int(m.group(1))] in {"openat","open","close","gettimeofday","fstat","faccessat","mkdirat","renameat"}:suspicious.append(name)
 if suspicious:
    r["status"]="cabi-suspicious";r["suspicious_names"]=suspicious;save();return r
 # Storage-approved resumed lane: preserve both raw and native, not another
 # deliberate compile replay solely to reduce retention.  No LTO link claim.
 r["raw_retained"]=True
 r["retention_profile"]="dual-retention-original-raw-and-native"
 r["raw_lto_link_verified"]=False
 r["status"]="verified-native-and-raw"
 save();print("VERIFIED_OLDER_REAL_DART_VM_ROOT",target,r["native_sha256"],flush=True)
 return r
def safe_one(item):
 try:return one(item)
 except Exception as e:
    target=item[0];p=out/"logs"/(target+".verification-error.txt")
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(repr(e)+"\n")
    print("VERIFICATION_ERROR",target,repr(e),flush=True)
    return {"target":target,"status":"verification-error","error":repr(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(safe_one,sorted(commands.items())))
# Admission uses actual compressed paired payload sizes before shared lossless final pack.
# The current group only; all previous artifacts untouched. Preserve both kinds or neither.
budget=6_000_000
admitted=0
for r in sorted(results,key=lambda r:priority.index(r["target"].removeprefix(prefix+"libdart_vm_aotruntime.").removesuffix(".o"))):
    paths=[out/k/r["target"] for k in ("raw","native") if (out/k/r["target"]).is_file()]
    if r["status"] in ("verified-native-and-raw","verified-native-only-raw-regeneration-match"):
        with tempfile.TemporaryDirectory(prefix="provider-size-gate-") as temp:
            p=pathlib.Path(temp); archive=p/"candidate.tar"; compressed=p/"candidate.tar.zst"
            with tarfile.open(archive,"w",format=tarfile.PAX_FORMAT) as tf:
                for x in paths:
                    ti=tarfile.TarInfo(str(x.relative_to(out)));ti.size=x.stat().st_size;ti.mtime=0;ti.uid=ti.gid=0;ti.uname=ti.gname="";ti.mode=0o644
                    with x.open("rb") as data:tf.addfile(ti,data)
            subprocess.run(["zstd","-q","-19","-T2","--check","-f",str(archive),"-o",str(compressed)],check=True,timeout=240)
            n=compressed.stat().st_size
        r["actual_preflight_pair_zstd_bytes"]=n
        if admitted+n<=budget:admitted+=n;continue
        r["status"]="capacity-withheld-native-candidate";r["compressed_pair_admission_budget"]=budget;r["raw_retained"]=False
    for x in paths:
        if x.exists():x.unlink()
counts=dict(collections.Counter(r["status"] for r in results))
total=sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":True,"original_TU_changed":True,"modified_header":"runtime/platform/utils_macos.h","canonical_eligible":False,"all_previous_platform_bin_and_lib_not_recompiled":True,"target_count":len(desired),"native_only_new_objects_policy":False,"probe_group":group,"deferred_private_signpost":prefix+"libdart_vm_aotruntime.timeline_macos.o","baseline_durable_dart_missing":3,"dual_retention_requested":True,"prior_artifacts_unchanged":True,"raw_lto_link_verified":False,"priority":priority,"actual_preflight_admitted_pair_zstd_bytes":admitted,"preflight_zstd_budget":budget,"graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"gn_regenerated":False,"reused_exact_generated_perfetto_config_artifact":18380607173,"perfetto_generated_config_retained":True,"actual_system_framework_link":False,"device_runtime_verified":False,"imports_unresolved":True,"profile":"source-include-port; per-file original and include-ported blob hashes, body unchanged, prior public arithmetic header profile; native/raw retained, no canonical or linker credit"}
(out/"dart-vm-root98-128-packed-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"dart-vm-root98-128-packed-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_DART_REMAINING_REAL_BATCH",json.dumps(summary),flush=True)
assert admitted<=budget,admitted
assert counts.get("verified-native-and-raw",0)+counts.get("verified-native-only-raw-regeneration-match",0)==len(desired)
