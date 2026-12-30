import concurrent.futures, hashlib, json, pathlib, re, shlex, shutil, struct, subprocess, sys
build, tools, out, renderer=map(pathlib.Path,sys.argv[1:5])
build=build.resolve();out=out.resolve();tools=tools.resolve()
src=build.parent.parent/"flutter/third_party"
clang=tools/"clang"; nm=tools/"llvm-nm"; ar=tools/"llvm-ar"; linker=tools/"ld64.lld"
expected=set((renderer/"after.undefined.txt").read_text().splitlines())
assert len(expected)==159
(out/"prior-159.undefined.txt").write_text("\n".join(sorted(expected))+"\n")
demangled=subprocess.check_output([str(tools/"llvm-cxxfilt")],input="\n".join(s[1:] for s in sorted(expected))+"\n",text=True)
(out/"prior-159-demangled.txt").write_text(demangled)
all_targets=(out/"runtime-device-targets.txt").read_text().splitlines()
prior_runtime=pathlib.Path(__import__("os").environ["RUNNER_TEMP"])/"prior-runtime"
prior_retry=pathlib.Path(__import__("os").environ["RUNNER_TEMP"])/"prior-retry"
prior_records=json.loads((prior_runtime/"runtime-object-manifest.json").read_text())
retry_records=json.loads((prior_retry/"runtime-object-manifest.json").read_text())
old_good=[r for r in prior_records if "native_sha256" in r]
retry_good=[r for r in retry_records if "native_sha256" in r]
targets=[r["target"] for r in retry_records if "native_sha256" not in r]
assert len(old_good)==49 and len(retry_good)==19 and len(targets)==3
assert set(all_targets)=={r["target"] for r in prior_records}
assert {r["target"] for r in retry_records}=={r["target"] for r in prior_records if "native_sha256" not in r}
for records,base in [(old_good,prior_runtime),(retry_good,prior_retry)]:
    for r in records:
        name=pathlib.Path(r["target"]).name
        for kind,key in [("native","native_sha256"),("original","original_sha256")]:
            p=base/kind/name
            assert hashlib.sha256(p.read_bytes()).hexdigest()==r[key],p
bad_imports=[]; global_mangled={}
for records,base in [(old_good,prior_runtime),(retry_good,prior_retry)]:
    for r in records:
        name=pathlib.Path(r["target"]).name
        symbols=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(base/"native"/name)],text=True)
        for line in symbols.splitlines():
            if not line.strip(): continue
            symbol=line.split()[0]
            if re.match(r"__Z(4open|6openat|5fcntl|5ioctl)",symbol):
                bad_imports.append((name,symbol))
            if re.match(r"__Z[0-9]+[a-z_]",symbol):
                global_mangled.setdefault(name,[]).append(symbol)
(out/"prior-68-global-mangled-imports.json").write_text(json.dumps(global_mangled,indent=2)+"\n")
assert not bad_imports,bad_imports
print("RUNTIME_REUSE_68_NO_MANGLED_FCNTL_IMPORTS",flush=True)
print("RUNTIME_REUSE_68_VERIFIED_NO_REBUILD",flush=True)
(out/"prior-68-reused.json").write_text(json.dumps(old_good+retry_good,indent=2)+"\n")
def get_command(t):
    dest=(build/t).resolve()
    assert dest.is_relative_to(build/"obj/flutter/third_party")
    lines=subprocess.check_output(["ninja","-C",str(build),"-t","commands",t],text=True).splitlines()
    cmds=[]
    for line in lines:
        args=shlex.split(line)
        if not args or "-o" not in args or "-c" not in args: continue
        if pathlib.Path(args[0]).absolute() not in (tools/"clang",tools/"clang++"): continue
        if (build/args[args.index("-o")+1]).resolve()!=dest: continue
        source=(build/args[args.index("-c")+1]).resolve()
        assert any(source.is_relative_to(src/x/"src") for x in ("libcxx","libcxxabi")),source
        assert "-target" in args and args[args.index("-target")+1]=="arm64-apple-ios15.0"
        assert "-nostdinc++" in args
        cmds.append((args,source))
    assert len(cmds)==1,(t,len(cmds))
    return cmds[0]
def digest(p): return hashlib.file_digest(p.open("rb"),"sha256").hexdigest()
def verify(p):
    b=p.read_bytes()
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c),p
    assert struct.unpack_from("<I",b,12)[0]==1,p
    n,sz=struct.unpack_from("<II",b,16); off=32; versions=[]
    for _ in range(n):
        c,z=struct.unpack_from("<II",b,off)
        assert z>=8 and off+z<=32+sz
        if c==0x32: versions.append(struct.unpack_from("<II",b,off+8))
        off+=z
    assert versions==[(2,0xf0000)],(p,versions)
def compile(t):
    try:
        args,source=get_command(t)
        dest=build/t;dest.parent.mkdir(parents=True,exist_ok=True)
        result=subprocess.run(args,cwd=build,capture_output=True,text=True,timeout=180)
        record={"target":t,"source":str(source.relative_to(src)),"source_sha256":digest(source),"command":args,"exit":result.returncode}
        diag=out/"diagnostics"/(dest.name+".log");diag.parent.mkdir(parents=True,exist_ok=True);diag.write_text(result.stdout+result.stderr)
        if result.returncode: return record
        native=out/"native"/dest.name; native.parent.mkdir(exist_ok=True)
        # Preserve the exact GN LTO input, then lower explicitly to target machine code.
        original=out/"original"/dest.name; original.parent.mkdir(exist_ok=True)
        shutil.copyfile(dest,original)
        magic=dest.read_bytes()[:4]
        if magic in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):
            ll=native.with_suffix(".ll")
            subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(dest),"-o",str(ll)],check=True,capture_output=True)
            assert 'target triple = "arm64-apple-ios15.0.0"' in ll.read_text()
            ll.unlink()
            subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(dest),"-o",str(native)],check=True,capture_output=True)
        else: shutil.copyfile(dest,native)
        verify(native)
        imports=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(native)],text=True)
        assert not re.search(r"(?m)^__Z(4open|6openat|5fcntl|5ioctl)",imports),imports
        (out/"diagnostics"/(dest.name+".undefined.txt")).write_text(imports)
        defined=subprocess.check_output([str(nm),"--defined-only","--extern-only","--format=posix",str(native)],text=True)
        syms={line.split()[0] for line in defined.splitlines() if line.strip()}
        record.update(native_sha256=digest(native),original_sha256=digest(original),exact_prior_matches=sorted(syms&expected),definition_count=len(syms))
        return record
    except Exception as e:
        return {"target":t,"error":repr(e)}
# Meaningful priorities: actual renderer unresolved strings/thread/condition
# variable/exception surfaces first; still attempt every real source set TU once.
priorities=("condition_variable","mutex","memory.","string.","stdexcept","exception","new.","new_handler","system_error","error_category","chrono","thread","functional","vector")
targets.sort(key=lambda t:(next((i for i,n in enumerate(priorities) if n in t),len(priorities)),t))
records=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for record in pool.map(compile,targets):
        records.append(record)
        print("LIBCXX_TARGET",record["target"],"native" if "native_sha256" in record else "BLOCKED",record.get("exact_prior_matches",[]),flush=True)
        (out/"runtime-object-manifest.json").write_text(json.dumps(records,indent=2)+"\n")
success=[r for r in records if "native_sha256" in r]
assert success,"no new genuine native runtime objects"
objects=[out/"native"/pathlib.Path(r["target"]).name for r in success]
assert len(set(p.name for p in objects))==len(objects)
archive=out/"libFlutterLibcxxFilesystemRetry.a"
subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,objects)],check=True)
assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in objects]
for r,p in zip(success,objects):
    assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
matches=sorted({s for r in success for s in r["exact_prior_matches"]})
print("LIBCXX_RUNTIME_NATIVE_VERIFIED",len(success),"/",len(targets),"EXACT_PRIOR_MATCHES",len(matches),"ARCHIVE",digest(archive),flush=True)
for sym in matches: print("EXACT_PRIOR_MATCH",sym,flush=True)

prior=renderer/"libimpeller_renderer_complete_mixed_diagnostic.a"
prior_manifest=json.loads((renderer/"strict-comparison.json").read_text())
assert digest(prior)==prior_manifest["mixed_profile_archive_sha256"]
def strict(name, archives):
    argv=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0"]
    for f in archives: argv+=["-force_load",str(f)]
    argv+=["-o",str(out/(name+".dylib"))]
    r=subprocess.run(argv,text=True,capture_output=True,timeout=120)
    log=r.stdout+r.stderr
    (out/(name+".log")).write_text(log)
    (out/(name+".command.json")).write_text(json.dumps(argv,indent=2)+"\n")
    symbols=set(re.findall(r"undefined symbol: (.+)",log))
    (out/(name+".undefined.txt")).write_text("\n".join(sorted(symbols))+"\n")
    return r.returncode,symbols
old_archive=prior_runtime/"libFlutterLibcxxRuntimeSubset.a"
old_summary=json.loads((prior_runtime/"runtime-strict-comparison.json").read_text())
assert digest(old_archive)==old_summary["archive_sha256"]
retry_archive=prior_retry/"libFlutterLibcxxRuntimeRetry.a"
retry_summary=json.loads((prior_retry/"runtime-strict-comparison.json").read_text())
assert digest(retry_archive)==retry_summary["archive_sha256"]
old_expected=set((prior_retry/"after.undefined.txt").read_text().splitlines())
assert len(old_expected)==225
before_rc,before=strict("before",[prior,old_archive,retry_archive])
assert before_rc!=0 and before==old_expected
after_rc,after=strict("after",[prior,old_archive,retry_archive,archive])
# A strict error may reveal duplicates, not just unresolveds. Retain every log.
summary={"reused_native":len(old_good)+len(retry_good),"new_native_success":len(success),"total_retry_targets":len(targets),"archive_sha256":digest(archive),"prior_count":len(before),"after_count":len(after),"before_exit":before_rc,"after_exit":after_rc,"exact_prior_matches":matches,"removed":sorted(before-after),"new":sorted(after-before)}
(out/"runtime-strict-comparison.json").write_text(json.dumps(summary,indent=2)+"\n")
print("RUNTIME_STRICT_LINK",json.dumps(summary),flush=True)
