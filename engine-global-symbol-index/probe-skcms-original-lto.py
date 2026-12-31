#!/usr/bin/env python3
"""Tiny strict LTO probe on original two-member skcms IR archive; source-free."""
import hashlib,json,os,pathlib,re,shlex,struct,subprocess,sys,tarfile,zipfile
REPO="CaiJingLong/ios-ci-linux-lab"
INDEX_ID=18290392658;INDEX_SHA="34cdb08176b4d2466dedf879842764ad5159af1c1a67d25697f49c25246eaef4"
AUDIT_ID=18291992687;AUDIT_SHA="b81c05e52efcf041de2708fd3541686e3773df870a375694afdd2fd0a7ec3043"
RETAIN_ID=18291675292;RETAIN_SHA="7591a9972eeed08a950a4703ff6d2433415549f976800c79e04a6b46481c9e05"
TAR_SHA="b2ccf2d6ce5a70286a4c964f6fdf194cfe16d7cdff1e1d866acdec7aeaa63f6e"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
OUT,TMP,TOOLS=map(pathlib.Path,sys.argv[1:4]);OUT.mkdir(parents=True);TMP.mkdir(parents=True)
def write(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def sha(b):return hashlib.sha256(b).hexdigest()
def get(aid,h):
    base=f"repos/{REPO}/actions/artifacts/{aid}"
    m=json.loads(subprocess.check_output(["gh","api",base],timeout=60));assert m["id"]==aid and not m["expired"] and m["digest"]=="sha256:"+h
    p=TMP/f"{aid}.zip"
    with p.open("wb") as f:subprocess.run(["gh","api",base+"/zip"],stdout=f,check=True,timeout=180)
    assert p.stat().st_size==m["size_in_bytes"] and fh(p)==h
    return p
# Keep the prior first strict link result visible; no new source compilation.
with zipfile.ZipFile(get(18291766945,"a9de8d56f3055e42d8a194c0246c48d84ccb46350fc47fac467356c7d8d7d203")) as z:
    for nm0 in ("matrix.nm.txt","matrix.link.log","matrix.map"):
        if nm0 in z.namelist():
            data=z.read(nm0).decode(errors="replace")
            (OUT/f"prior-{nm0}").write_text(data)
            print("PRIOR_STRICT_LINK_DIAGNOSTIC",nm0,data[:2500],flush=True)
with zipfile.ZipFile(get(AUDIT_ID,AUDIT_SHA)) as z:
    audit=json.loads(z.read("summary.json")); recs=json.loads(z.read("skcms-mini-input-candidates.json"))
assert audit["canonical_index_artifact"]==INDEX_ID and audit["canonical_index_sha256"]==INDEX_SHA
assert len(recs)==2 and all(r["original_command_profile"]["explicit_lto"]==["-flto"] and r["observed_ir"]["target_triple"]=="arm64-apple-ios15.0.0" for r in recs)
assert all(r["observed_ir"]["decoded_matches_raw_data_layout"] for r in recs)
assert len({r["observed_ir"]["data_layout"] for r in recs})==1
with zipfile.ZipFile(get(INDEX_ID,INDEX_SHA)) as z:
    archives=json.loads(z.read("original-link-archives.json"));filelist=json.loads(z.read("real-solink-filelist.json"))
arc_key=next(k for k in archives if k.endswith("/libskcms.a"))
assert archives[arc_key]["query_order_matches"] is True
ordered=archives[arc_key]["ordered_members"]
assert len(ordered)==2 and set(ordered)=={r["target"] for r in recs}
rows={r["target"]:r for r in recs};recs=[rows[t] for t in ordered]
assert recs[0]["retained_sha256"]=="b85bd01d146c46b1e94b8f9dfaf5afa759a015066004d7dd2261d9dae67c9b24"
assert recs[1]["retained_sha256"]=="8efca9080d824fef6ca1ad0d5dcdd9c6ad7e10b677287c49c1f7ce7ef757379e"
want={r["retained_sha256"]:r for r in recs}
with zipfile.ZipFile(get(RETAIN_ID,RETAIN_SHA)) as z:
    bundle=TMP/"retained.tar.gz"
    with bundle.open("wb") as f,z.open("verified-retained-link-inputs.tar.gz") as q:
        while True:
            b=q.read(1024*1024)
            if not b:break
            f.write(b)
    assert fh(bundle)==TAR_SHA
inputs={}
with tarfile.open(bundle,"r:gz") as z:
    for m in z:
        assert m.isfile()
        h=pathlib.Path(m.name).stem
        if h not in want:continue
        assert m.name==f"objects/{h}.bc"
        p=TMP/pathlib.Path(want[h]["target"]).name
        p.write_bytes(z.extractfile(m).read());assert fh(p)==h and len(p.read_bytes())==want[h]["retained_bytes"]
        inputs[want[h]["target"]]=p
assert len(inputs)==2
paths=[inputs[t] for t in ordered]
ar=TOOLS/"llvm-ar";nm=TOOLS/"llvm-nm";clang=TOOLS/"clang++";ld=TOOLS/"ld64.lld";objdump=TOOLS/"llvm-objdump"
for x in (ar,nm,clang,ld,objdump):assert x.is_file(),x
versions={str(x.name):subprocess.check_output([str(x),"--version"],text=True).splitlines()[0] for x in (ar,nm,clang,ld,objdump)}
lib=TMP/"libskcms.a";subprocess.run([str(ar),"--format=darwin","rcs",str(lib),*map(str,paths)],check=True)
members=subprocess.check_output([str(ar),"t",str(lib)],text=True).splitlines()
assert members==[p.name for p in paths]
for p,r in zip(paths,recs):
    b=subprocess.check_output([str(ar),"p",str(lib),p.name]);assert sha(b)==r["retained_sha256"]
write(OUT/"exact-input-manifest.json",{"canonical_index":INDEX_ID,"canonical_index_sha256":INDEX_SHA,"audit_artifact":AUDIT_ID,
    "original_archive_key":arc_key,"ordered_members":[{"target":r["target"],"source":r["source"],"sha":r["retained_sha256"],
        "original_command":r["original_command"],"original_profile":r["original_command_profile"],"observed_ir":r["observed_ir"]} for r in recs],
    "rebuilt_archive_sha256":fh(lib),"rebuilt_archive_bytes":lib.stat().st_size,"ar_members":members,"versions":versions,
    "original_link_flags":filelist["bindings"]["ldflags"],"caveat":"Same verified IR archive members/order, new archive container/index; not original archive byte-for-byte proof."})
print("SKCMS_ORIGINAL_PROFILES",json.dumps([{"source":r["source"],"target":r["target"],"command":r["original_command"],"profile":r["original_command_profile"]["profile_flags"],"sha":r["retained_sha256"]} for r in recs]),flush=True)
def inspect_macho(p):
    b=p.read_bytes();assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    typ=struct.unpack_from("<I",b,12)[0];assert typ==6
    n,sz=struct.unpack_from("<II",b,16);off=32;platform=[];loads=[]
    for _ in range(n):
        cmd,span=struct.unpack_from("<II",b,off);assert span>=8 and off+span<=32+sz<=len(b)
        if cmd==0x32:platform.append(struct.unpack_from("<III",b,off+8))
        if cmd in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
            loc=struct.unpack_from("<I",b,off+8)[0];end=b.find(b"\0",off+loc,off+span);loads.append(b[off+loc:end].decode())
        off+=span
    assert len(platform)==1 and platform[0][0]==2 and platform[0][1]==0xf0000
    assert not loads,("Unexpected system dependency",loads)
    return {"arch":"ARM64","filetype":"MH_DYLIB","platform":platform,"loaded_dylibs":loads,"sha256":fh(p),"bytes":p.stat().st_size}
results=[]
# Matrix concat is actual upstream portable 3x3 multiplication (skcms.cc:L2006).
# Transform is actual two-member consumer and calls memcmp on gamut matrices
# (skcms.cc:L3032); strict link should expose real libc imports if not resolved.
for key,sym in [("matrix","_skcms_Matrix3x3_concat"),("transform","_skcms_Transform")]:
    out=OUT/f"skcms-{key}-lto-probe.dylib"
    mapfile=OUT/f"{key}.map"
    args=[str(clang),"-target","arm64-apple-ios15.0.0","-fuse-ld=lld","-flto","-nostdlib","-nostdlib++",
        "-fapplication-extension","-dynamiclib","-Wl,-dead_strip",f"-Wl,-install_name,@rpath/libskcms-{key}-probe.dylib",
        f"-Wl,-u,{sym}",f"-Wl,-exported_symbol,{sym}","-Wl,-why_load",f"-Wl,-map,{mapfile}",str(lib),"-o",str(out)]
    d=subprocess.run([args[0],"-###",*args[1:]],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=45)
    (OUT/f"{key}.driver.txt").write_text(d.stdout)
    assert d.returncode==0 and "ld64.lld" in d.stdout,("wrong Darwin linker",d.stdout[-1000:])
    assert '"-lSystem"' not in d.stdout and '"-framework"' not in d.stdout and '"-undefined"' not in d.stdout,"Unexpected implicit link providers or masking"
    r=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    (OUT/f"{key}.link.log").write_text(r.stdout)
    res={"probe":key,"export":sym,"exit":r.returncode,"driver_command":args,"link_log":r.stdout,
         "where_original_function":f"https://github.com/google/skia/blob/0e5d8d1be81b22f5529a41cf4810dd89b63527ba/modules/skcms/skcms.cc#L{'2006-L2015' if key=='matrix' else '2739-L2754'}"}
    if r.returncode==0:
        res["output"]=inspect_macho(out)
        und=subprocess.check_output([str(nm),"-u",str(out)],text=True)
        defs=subprocess.check_output([str(nm),"--extern-only","--defined-only",str(out)],text=True)
        all_defs=subprocess.check_output([str(nm),"--defined-only",str(out)],text=True)
        (OUT/f"{key}.nm.txt").write_text("undefined:\n"+und+"\nexternally defined:\n"+defs+"\nall defined:\n"+all_defs)
        disassembly=subprocess.check_output([str(objdump),"--macho","-d",str(out)],text=True)
        (OUT/f"{key}.disassembly.txt").write_text(disassembly)
        res["undefined_after_strict_link"]=und.splitlines()
        res["exported_defined_symbol_listing"]=defs.strip()
        res["rooted_symbol_in_all_defined"]=any(l.split() and l.split()[-1]==sym for l in all_defs.splitlines())
        res["rooted_symbol_in_disassembly"]=sym in disassembly
        res["externally_exported"]=any(l.split() and l.split()[-1]==sym for l in defs.splitlines())
        res["verified_clean_rooted_code"]=not und.strip() and res["rooted_symbol_in_all_defined"] and res["rooted_symbol_in_disassembly"]
        res["visibility_note"]="Original skcms compile uses -fvisibility=hidden. Private rooted code is an LTO test, not a newly exported/public API."
        (OUT/f"{key}.headers.txt").write_text(subprocess.check_output([str(objdump),"--macho","--private-headers",str(out)],text=True))
    else:
        if out.exists():out.unlink()
        res["undefined_after_strict_link"]=re.findall(r"undefined symbol: (\S+)",r.stdout)
    print("SKCMS_STRICT_LTO_PROBE",json.dumps(res),flush=True)
    results.append(res)
# Matrix must genuinely link if the pinned LTO profile is usable for this
# portable closure; Transform success/failure is evidence, not masked.
assert results[0]["exit"]==0 and results[0].get("verified_clean_rooted_code"),"Strict isolated matrix LTO/code evidence failed; inspect exact log"
write(OUT/"summary.json",{"exact_archive_members":members,"versions":versions,"original_link_flags":filelist["bindings"]["ldflags"],
    "tested_link_differences":"no SDK or framework/system library, no full engine inputs, narrow genuine symbol export with real dead-strip; no code generated from source, no undefined relaxation",
    "results":results,"scope":"True source-free LTO of exact original IR members on Linux only. No full Skia/Flutter engine link or iPhone runtime claim."})
