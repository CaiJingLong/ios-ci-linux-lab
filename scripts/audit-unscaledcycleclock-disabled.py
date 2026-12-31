#!/usr/bin/env python3
"""Audit retained genuine inactive target from exact historical source and preprocessor, no compile."""
import hashlib,json,pathlib,re,shlex,struct,subprocess,sys
build,tools,out,prior=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:])
target="obj/third_party/abseil-cpp/absl/base/internal/base.unscaledcycleclock.o"
manifest=json.loads((prior/"manifest.json").read_text())
r=next(x for x in manifest["objects"] if x["target"]==target)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert r["compile_exit"]==0 and r["historical_current_cc1_equal"] and r["target_triple"]=="arm64-apple-ios15.0.0"
assert r["status"]=="failed" and "no active external symbols" in r["error"]
for k in ("original","native"):assert sha(prior/r[k+"_path"])==r[k+"_sha256"]
p=prior/r["native_path"];raw=p.read_bytes()
magic,cpu,sub,kind,num,sz,flags,res=struct.unpack_from("<8I",raw)
assert magic==0xfeedfacf and cpu==0x0100000c and kind==1
off=32;platform=[]
for _ in range(num):
    c,s=struct.unpack_from("<II",raw,off)
    assert s>=8 and off+s<=32+sz
    if c==0x32:platform.append(struct.unpack_from("<II",raw,off+8))
    off+=s
assert platform==[(2,0xf0000)]
assert not subprocess.check_output([str(tools/"llvm-nm"),"--defined-only","--extern-only","--format=posix",str(p)],text=True).strip()
def canonical(a):
    prefix=a[0].split("/source/engine/src/",1)[0]
    return [x.replace(prefix,"<WORK>").replace("linux-x64/clang","linux-HOST/clang").replace("linux-arm64/clang","linux-HOST/clang") for x in a]
commands=[]
for line in (out/"unscaled-ninja-commands.txt").read_text().splitlines():
    try:a=shlex.split(line)
    except ValueError:continue
    if "-c" in a and "-o" in a and a[a.index("-o")+1]==target:commands.append(a)
assert len(commands)==1, len(commands)
a=commands[0]
assert canonical(a)==canonical(r["command"]),(canonical(a),canonical(r["command"]))
src=(build/a[a.index("-c")+1]).resolve()
assert src.is_file() and sha(src)==r["source_sha256"]
cfg=src.parent/"unscaledcycleclock_config.h"
assert cfg.is_file()
source=src.read_text();condition=cfg.read_text()
assert re.search(r"#if\s+ABSL_USE_UNSCALED_CYCLECLOCK\b",source)
assert re.search(r"#if\s+defined\(__APPLE__\).*?\n#define ABSL_USE_UNSCALED_CYCLECLOCK_DEFAULT 0\b",condition,re.S)
(root:=out/"unscaled-source-evidence").mkdir()
(root/"unscaledcycleclock.cc").write_text(source)
(root/"unscaledcycleclock_config.h").write_text(condition)
# Preprocess only using same original GN command and include/defines.
# Remove output and dependency generation flags, replace -c with -E, retain
# all source/target/language/include/define flags otherwise.
base=[];i=0
while i<len(a):
    v=a[i]
    if v in ("-o","-MF","-MT","-MQ"):
        i+=2;continue
    if v in ("-MMD","-MD","-MP","-c"):i+=1;continue
    base.append(v);i+=1
q=subprocess.run(base+["-E","-dM"],cwd=build,text=True,capture_output=True,timeout=60)
assert q.returncode==0,q.stderr[-3000:]
m={line.split(None,2)[1]:line.split(None,2)[2] if len(line.split(None,2))>2 else "" for line in q.stdout.splitlines() if line.startswith("#define ")}
wanted=["__APPLE__","__aarch64__","ABSL_HAVE_UNSCALED_CYCLECLOCK_IMPLEMENTATION","ABSL_USE_UNSCALED_CYCLECLOCK_DEFAULT","ABSL_USE_UNSCALED_CYCLECLOCK","TARGET_OS_SIMULATOR","TARGET_OS_IPHONE"]
proof={k:m.get(k) for k in wanted}
assert m["__APPLE__"]==m["__aarch64__"]=="1"
assert m["ABSL_HAVE_UNSCALED_CYCLECLOCK_IMPLEMENTATION"]=="1"
assert m["ABSL_USE_UNSCALED_CYCLECLOCK_DEFAULT"]=="0"
assert m["TARGET_OS_SIMULATOR"]=="0"
assert m["ABSL_USE_UNSCALED_CYCLECLOCK"].replace(" ","") in ("0","(ABSL_HAVE_UNSCALED_CYCLECLOCK_IMPLEMENTATION&&ABSL_USE_UNSCALED_CYCLECLOCK_DEFAULT)")
q=subprocess.run(base+["-E","-P"],cwd=build,text=True,capture_output=True,timeout=60)
assert q.returncode==0,q.stderr[-3000:]
assert "UnscaledCycleClock::Now(" not in q.stdout and "UnscaledCycleClock::Frequency(" not in q.stdout
report={"target":target,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","abseil_source_commit":"ff6e8ce3e932c16cebd1611c8fc42c45080a0e55","retained_artifact":18291570790,"original_manifest_status":r["status"],"compile_exit":r["compile_exit"],"driver_equal":True,"canonical_current_previous_command_equal":True,"source_sha256":sha(src),"config_sha256":sha(cfg),"native_sha256":r["native_sha256"],"original_sha256":r["original_sha256"],"mach_o":{"cpu":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"defined_external_symbols":0,"macros":proof,"preprocessed_sha256":hashlib.sha256(q.stdout.encode()).hexdigest(),"preprocessor_no_active_unscaled_implementation":True,"source_recompiled":False,"active_provider":False,"ordinary_original_identity":True}
(out/"expected-inactive-unscaledcycleclock-proof.json").write_text(json.dumps(report,indent=2)+"\n")
print("EXPECTED_INACTIVE_ORIGINAL_TARGET",json.dumps(report),flush=True)
