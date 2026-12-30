import hashlib,json,pathlib,re,struct,subprocess,sys,shutil
inp,source,tools,out=map(pathlib.Path,sys.argv[1:])
archive=inp/"libFlutterLibpngNative.a"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
records=json.loads((inp/"native-object-manifest.json").read_text())
assert len(records)==19==len({r["target"] for r in records})
ar,nm,linker=map(lambda x:tools/x,("llvm-ar","llvm-nm","ld64.lld"))
members=[pathlib.Path(r["target"]).name for r in records]
assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==members
for r,name in zip(records,members):
    p=inp/"native"/name
    assert sha(p)==r["native_sha256"]==hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),name])).hexdigest()
    b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    n,sz=struct.unpack_from("<II",b,16);off=32;versions=[]
    for i in range(n):
        c,z=struct.unpack_from("<II",b,off);assert z>=8 and off+z<=32+sz
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        off+=z
    assert versions==[(2,0xf0000)]
    proof=json.loads((inp/"driver-proofs"/(name+".json")).read_text())
    assert proof["cc1_equal"] and proof["effective_triple"]=="arm64-apple-ios15.0.0"
    assert sha(source/r["source"])==r["source_sha256"]
defined=subprocess.check_output([str(nm),"--extern-only","--defined-only","--format=posix",str(archive)],text=True)
(out/"archive-defined-symbols.txt").write_text(defined)
sysnames={line.split()[0] for line in defined.splitlines() if len(line.split())>=2}
names=("png_create_read_struct","png_read_info","png_read_image","png_create_write_struct","png_write_info","png_destroy_read_struct")
mappings={}
for n in names:
    hits=sorted(s for s in sysnames if s.endswith(n))
    assert len(hits)==1,(n,hits)
    mappings[n]=hits[0]
print("ACTUAL_PNG_NATIVE_API_NAMES",json.dumps(mappings),flush=True)
prefixes={v[:-len(k)] for k,v in mappings.items()};assert len(prefixes)==1,prefixes
prefix=next(iter(prefixes));assert prefix.startswith("_")
# Authenticate prefix evidence against real pinned source and actual historical
# command defines; a suffix match alone is never sufficient.
lines=[]
for f in source.rglob("*"):
    if not f.is_file() or ".git" in f.parts or f.suffix not in (".h",".in",".gn",".gni",".c"):continue
    s=f.read_text(errors="replace")
    for i,line in enumerate(s.splitlines(),1):
        if any(re.search(r"\b"+re.escape(n)+r"\b",line) and re.search(r"#\s*define\s+",line) for n in names) or "PNG_PREFIX" in line or "PNG_SYMBOL_PREFIX" in line:
            lines.append(f"{f.relative_to(source)}:{i}:{line}")
defs=sorted({a for r in records for a in r["command"] if "PREFIX" in a or "prefix" in a or "png" in a and a.startswith("-D")})
(out/"source-api-prefix-evidence.txt").write_text("\n".join(lines)+"\n")
(out/"command-prefix-flags.txt").write_text("\n".join(defs)+"\n")
print("PNG_PREFIX_SOURCE_EVIDENCE",json.dumps([x for x in lines if any(n in x for n in names)][:25]),flush=True)
print("PNG_PREFIX_COMMAND_FLAGS",json.dumps(defs),flush=True)
prefix_verified={}
for n,sym in mappings.items():
    prefix_verified[n]=sym=="_"+n
    if sym!="_"+n:
        target=sym[1:]
        prefix_verified[n]=any(re.search(r"#\s*define\s+"+re.escape(n)+r"\s+"+re.escape(target)+r"\b",l) for l in lines) or any(re.search(r"^-DPNG_(?:SYMBOL_)?PREFIX="+re.escape(prefix[1:])+r"$",a) for a in defs)
cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-force_load",str(archive),"-o",str(out/"isolated-system-runtime-probe.dylib")]
r=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
log=r.stdout+r.stderr;(out/"strict-link.log").write_text(log)
symbols=sorted(set(re.findall(r"undefined symbol: (.+)",log)))
assert r.returncode==0 or symbols,log
(out/"strict-link.undefined.txt").write_text("\n".join(symbols)+"\n")
import platform
zlib=inp.parent/"zlib"/"libFlutterZlibDeviceStage.a"
assert sha(zlib)=={"x86_64":"ee7b501af5b74f96a5cb0be3058bf0094553b2a36d9234b625ebb7078923c11f","aarch64":"b2bd68a008f6e4a527ecdc2a08b75b2c8f228e144483523f4aec16a78b7177fd"}[platform.machine()]
zcmd=cmd[:-2]+[str(zlib),"-o",str(out/"png-zlib-diagnostic.dylib")]
zr=subprocess.run(zcmd,text=True,capture_output=True,timeout=120)
zlog=zr.stdout+zr.stderr;(out/"strict-with-zlib.log").write_text(zlog)
zsymbols=sorted(set(re.findall(r"undefined symbol: (.+)",zlog)))
assert zr.returncode==0 or zsymbols,zlog
(out/"strict-with-zlib.undefined.txt").write_text("\n".join(zsymbols)+"\n")
summary={"zlib_diagnostic_only":True,"strict_with_zlib_exit":zr.returncode,"strict_with_zlib_undefined_count":len(zsymbols),"strict_with_zlib_undefined":zsymbols,"resolved_with_zlib":sorted(set(symbols)-set(zsymbols)),"native_reused":19,"source_recompiled":0,"archive_sha256":sha(archive),"api_names":mappings,"api_prefix_source_verified":prefix_verified,"strict_exit":r.returncode,"undefined_count":len(symbols),"undefined":symbols}
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
shutil.copyfile(archive,out/archive.name)
shutil.copyfile(inp/"native-object-manifest.json",out/"native-object-manifest.json")
print("PNG_RETAINED_AUDIT_RESULT",json.dumps(summary),flush=True)
assert all(prefix_verified.values()),prefix_verified
