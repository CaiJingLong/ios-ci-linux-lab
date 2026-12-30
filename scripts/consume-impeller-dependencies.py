#!/usr/bin/env python3
"""Compare strict real linker diagnostics before/after consuming exact artifacts."""
import hashlib,json,pathlib,re,shutil,struct,subprocess,sys
metal,dep,tool,out=map(pathlib.Path,sys.argv[1:5])
out.mkdir(parents=True,exist_ok=True)
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def macho(p):
    b=p.read_bytes()
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    off=32;platforms=set()
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,n=struct.unpack_from("<II",b,off)
        assert n>=8 and off+n<=len(b)
        if cmd==0x32: platforms.add(struct.unpack_from("<I",b,off+8)[0])
        off+=n
    assert platforms=={2},(p,platforms)
a=json.loads((metal/"archive-manifest.json").read_text())
d=json.loads((dep/"impeller-dependency-manifest.json").read_text())
assert a["source_commit"]==d["engine_source_commit"]=="95122026668d749d712dbdb069255e7385e5029f"
assert a["compiler_sha256"]==d["compiler_sha256"]==sha(tool/"clang")
src=metal/"libimpeller_metal_native_stage.a"
assert sha(src)==a["archive_sha256"]
ar=tool/"llvm-ar"
linker=tool/"ld64.lld"
assert sha(linker)==(metal/"linker-sha256.txt").read_text().split()[0]
obj=[]
temp=out/"diagnostic-members"
temp.mkdir(exist_ok=True)
for r in a["members"]:
    name=pathlib.Path(r["path"]).name
    p=temp/name
    p.write_bytes(subprocess.check_output([str(ar),"p",str(src),name]))
    assert sha(p)==r["sha256"]
    macho(p)
    obj.append(p)
assert len(obj)==24
for r in d["objects"]:
    rel=pathlib.Path(r["path"])
    root="new-native" if r["origin"].startswith("new") else "reused-fml-native"
    old=dep/root/rel
    assert sha(old)==r["native_sha256"],old
    p=temp/rel.name
    assert not p.exists()
    shutil.copyfile(old,p)
    macho(p)
    obj.append(p)
assert len(obj)==30
expected=set(d["metal_external_symbol_matches"])
assert len(expected)==10
combined=out/"libimpeller_mixed_profile_diagnostic.a"
subprocess.run([str(ar),"rcsD",str(combined),*map(str,obj)],check=True)
members=subprocess.check_output([str(ar),"t",str(combined)],text=True).splitlines()
assert len(members)==30 and set(members)=={p.name for p in obj}
for p in obj:
    assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(combined),p.name])).hexdigest()==sha(p)
print("DIAGNOSTIC_ARCHIVE_VERIFIED_MEMBERS 30 / 30",sha(combined),flush=True)
def strict(tag,archive):
    dylib=out/(tag+".dylib")
    cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-force_load",str(archive),"-o",str(dylib)]
    q=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
    log=q.stdout+q.stderr
    (out/(tag+".log")).write_text(log)
    (out/(tag+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
    print(tag,"STRICT_LINK_EXIT",q.returncode,flush=True)
    # diagnostics derive exclusively from linker, not symbol intersections.
    undefined=set(re.findall(r"undefined symbol: (.+)",log))
    (out/(tag+".undefined.txt")).write_text("\n".join(sorted(undefined))+"\n")
    if q.returncode:
        assert undefined,(tag,log)
    else:
        assert dylib.is_file()
        # The successful strict link would be a dylib only, never runtime proof.
        b=dylib.read_bytes()
        assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",b,12)[0]==6
        off=32;platforms=set()
        for _ in range(struct.unpack_from("<I",b,16)[0]):
            cmd,n=struct.unpack_from("<II",b,off)
            if cmd==0x32: platforms.add(struct.unpack_from("<I",b,off+8)[0])
            off+=n
        assert platforms=={2}
    return q.returncode,undefined
br,before=strict("before",src)
ar,after=strict("after",combined)
resolved=before-after
new=after-before
actual=expected&resolved
result={"baseline_archive_sha256":sha(src),"mixed_profile_diagnostic_archive_sha256":sha(combined),
        "dependency_manifest_sha256":sha(dep/"impeller-dependency-manifest.json"),"linker_sha256":sha(linker),
        "before_exit":br,"after_exit":ar,"before_count":len(before),"after_count":len(after),
        "resolved":sorted(resolved),"newly_reported":sorted(new),"prior_expected_matches":sorted(expected),"actual_expected_resolved":sorted(actual),"expected_not_present_before":sorted(expected-before),"expected_still_missing_after":sorted(expected&after),"profile":"24 Metal plus 2 same-configuration new Impeller dependencies and 4 older FML compatibility-profile reused objects: diagnostic only, no unified build claim"}
(out/"link-comparison.json").write_text(json.dumps(result,indent=2)+"\n")
print("STRICT_UNDEFINED_BEFORE",len(before),"AFTER",len(after),"REMOVED",len(resolved),"NEW",len(new))
print("EXPECTED_SYMBOLS_ACTUALLY_RESOLVED",len(actual),"/",len(expected))
for sym in sorted(actual): print("RESOLVED",sym)
for sym in sorted(new): print("NEWLY_REPORTED",sym)
for sym in sorted(expected&after): print("EXPECTED_STILL_MISSING",sym)
print("AFTER_UNDEFINED_SYMBOLS")
for sym in sorted(after): print(sym)
assert br!=0,"Baseline unexpectedly linked"
# Exit status of diagnostic after-link remains faithful, not a false green.
sys.exit(ar)
