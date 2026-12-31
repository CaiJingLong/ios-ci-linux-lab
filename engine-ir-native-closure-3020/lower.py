#!/usr/bin/env python3
"""Lower the exact 64 retained bitcode-only inputs independently, as diagnostic native candidates.
This is deliberately not original whole-program LTO or a complete framework link."""
import collections as C,concurrent.futures as CF,hashlib,json,pathlib,re,sqlite3,struct,subprocess,sys,tarfile,zipfile
tmp,out,tools=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
write=lambda p,x:p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
load=lambda p:json.loads(p.read_text())
with zipfile.ZipFile(tmp/"index.zip") as z:
    (tmp/"index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
    link=json.loads(z.read("link-required-map.json"))
assert len(link)==3077
bytarget={r["target"]:r for r in link};assert len(bytarget)==3077
iro=[r for r in link if r["ir_sha256"] and not r["native_sha256"]];assert len(iro)==64
with zipfile.ZipFile(tmp/"profiles.zip") as z:
    profiles=json.loads(z.read("ir-only-exact-profiles.json"));p_summary=json.loads(z.read("summary.json"))
assert p_summary["decoded_exact_raw_ir"]==64 and p_summary["decoded_raw_layout_matches"]==64
assert p_summary["llvm_reader_pin"]=="07d67299a15ce03b053736e2d31a668ee0576987"
profiles={r["target"]:r for r in profiles};assert set(profiles)=={r["target"] for r in iro}
wanted={}
for t,p in profiles.items():
    h=p["retained_sha256"];assert h in bytarget[t]["ir_sha256"]
    assert p["observed_ir"]["raw_bitstream"]["target_triple"]=="arm64-apple-ios15.0.0"
    assert p["observed_ir"]["raw_bitstream"]["data_layout"]=="e-m:o-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-n32:64-S128-Fn32"
    assert p["observed_ir"]["raw_bitstream"]["identification_producer"]=="LLVM24.0.0git"
    assert p["original_command_profile"]["explicit_lto"]==["-flto"]
    wanted[h]=t
assert len(wanted)==64
with zipfile.ZipFile(tmp/"retained.zip") as z:
    v=json.loads(z.read("bundle-verification.json"));assert v["ir"]==64 and v["objects"]==656
    with (tmp/"retained.tar.gz").open("wb") as f,z.open("verified-retained-link-inputs.tar.gz") as r:
        while b:=r.read(1<<20): f.write(b)
with (tmp/"retained.tar.gz").open("rb") as f: assert hashlib.file_digest(f,"sha256").hexdigest()=="b2ccf2d6ce5a70286a4c964f6fdf194cfe16d7cdff1e1d866acdec7aeaa63f6e"
bc=tmp/"bc";bc.mkdir();retained={}
with tarfile.open(tmp/"retained.tar.gz","r:gz") as tf:
    for m in tf:
        assert m.isfile()
        if m.name=="retained-manifest.json": manifest=json.load(tf.extractfile(m));continue
        h=pathlib.Path(m.name).stem
        if h not in wanted:continue
        assert m.name==f"objects/{h}.bc" and h not in retained
        b=tf.extractfile(m).read();assert sha(b)==h
        p=bc/f"{h}.bc";p.write_bytes(b);retained[h]=p
assert set(retained)==set(wanted)
mrows={r["sha256"]:r for r in manifest["objects"]}
assert all(mrows[h]["status"]=="verified-ir-not-native" for h in retained)
db=sqlite3.connect((tmp/"index.sqlite").resolve().as_uri()+"?mode=ro",uri=True)
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
def macho(path):
    b=path.read_bytes()
    assert len(b)>32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    ncmd,nbytes=struct.unpack_from("<II",b,16);off=32;platforms=[];table=None
    for _ in range(ncmd):
        cmd,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=32+nbytes<=len(b)
        if cmd==0x32:platforms.append(struct.unpack_from("<II",b,off+8))
        if cmd==2:table=struct.unpack_from("<IIII",b,off+8)
        off+=n
    assert platforms==[(2,0xf0000)],platforms
    assert table is not None
    so,ns,st,ss=table;assert so+16*ns<=len(b) and st+ss<=len(b)
    defs={};refs={}
    for i in range(ns):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+i*16)
        if typ&0xe0 or not typ&1 or not ix:continue
        end=b.find(b"\0",st+ix,st+ss);assert 0<=ix<ss and end>=0
        s=b[st+ix:end].decode("utf-8"); k=typ&0x0e
        bind="weak-reference" if desc&0x40 else "strong-reference"
        if k==0 and val==0:refs[s]=bind
        elif k==0:defs[s]="common-tentative"
        elif k in (2,0x0e,0x0a):defs[s]="weak" if desc&0x80 else "strong" if k!=0x0a else "indirect"
    return defs,refs,platforms
def indexed(h):
    d={};r={}
    for s,dr,b in db.execute("SELECT symbol,direction,binding FROM symbols WHERE sha256=?",(h,)):
        if dr=="defined":d[s]=b
        elif dr=="undefined":r[s]=b
    return d,r
ir_symbols={h:indexed(h) for h in retained}
version=subprocess.check_output([str(tools/"clang"),"--version"],text=True)
assert "07d67299a15ce03b053736e2d31a668ee0576987" in version
native_dir=tmp/"native";native_dir.mkdir()
proofs=out/"logs";proofs.mkdir()
def lower(t):
    p=profiles[t];h=p["retained_sha256"];flags=p["original_command_profile"]["profile_flags"]
    opt=[x for x in flags if re.fullmatch(r"-O(?:[0-3szg]|fast)",x)]
    assert opt,(t,flags)
    # Per-module backend lowering only. The input already carries exact
    # function target-cpu/features and module flags; keep original optimization
    # level and explicit application-extension / architecture flags that belong
    # to codegen. No unrelated source preprocessing flags and no SDK.
    cpu=[x for x in flags if x.startswith(("-mcpu=","-march=","-mtune=","-mabi="))]
    extra=[x for x in flags if x in ("-fapplication-extension","-fPIC","-fpic","-fPIE","-fpie","-fno-omit-frame-pointer","-fomit-frame-pointer","-fno-optimize-sibling-calls")]
    cmd=[str(tools/"clang"),"-target","arm64-apple-ios15.0.0","-Werror=override-module","-c","-x","ir",opt[-1],*cpu,*extra,"-fno-lto",str(retained[h]),"-o",str(native_dir/h)+".o"]
    dest=native_dir/(h+".o")
    driver=subprocess.run(cmd+["-###"],capture_output=True,text=True,timeout=30)
    assert driver.returncode==0 and '"arm64-apple-ios15.0.0"' in driver.stderr and '"-emit-obj"' in driver.stderr and '"-emit-llvm-bc"' not in driver.stderr,(t,driver.stderr)
    (proofs/(h+".driver.txt")).write_text(driver.stderr)
    run=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    (proofs/(h+".compile.log")).write_text(run.stdout+run.stderr)
    rec={"target":t,"ir_sha256":h,"original_command_profile":p["original_command_profile"],"lowering_command":cmd,
         "codegen_exit":run.returncode,"scope":"Per-module lowering of exact retained original raw bitcode with pinned clang; no original whole-program LTO/codegen equivalence."}
    if run.returncode!=0:return rec
    assert dest.is_file()
    d,r,platforms=macho(dest);id_,ir_=ir_symbols[h]
    rec.update({"native_sha256":sha(dest.read_bytes()),"native_bytes":dest.stat().st_size,"platform":platforms,
                "native_definitions":d,"native_references":r,"ir_definitions":len(id_),"ir_undefined":len(ir_),
                "missing_ir_definitions":sorted(set(id_)-set(d)),"added_native_definitions":sorted(set(d)-set(id_)),
                "new_native_references":sorted(set(r)-set(ir_)),"missing_ir_references":sorted(set(ir_)-set(r))})
    return rec
with CF.ThreadPoolExecutor(max_workers=4) as ex:
    futures={ex.submit(lower,t):t for t in sorted(profiles)}
    results={}
    for f in CF.as_completed(futures):
        t=futures[f]
        try:r=f.result()
        except (AssertionError,subprocess.TimeoutExpired) as e:r={"target":t,"ir_sha256":profiles[t]["retained_sha256"],"failure":str(e)[:2000]}
        results[t]=r
        print("LOWERING",t,"native",r.get("native_sha256"),"exit",r.get("codegen_exit"),"error",r.get("failure"),flush=True)
passed={t:r for t,r in results.items() if r.get("native_sha256")}
# Re-measure raw indexed native closure, then add only actual lowered candidates.
selection={}
for r in link:
    a=r["active_native_sha256"]
    if len(a)==1:selection[r["target"]]=a[0]
    elif r["status"]=="native-inactive-original-exact":selection[r["target"]]=r["native_sha256"][0]
assert len(selection)==2953
D={};R={}
for t,h in selection.items():D[t],R[t]=indexed(h)
def census(ds,rs):
    d=set().union(*(set(x) for x in ds.values()))
    r=set().union(*(set(x) for x in rs.values()))
    unresolved=r-d
    strong={s for s in unresolved if any(x.get(s)=="strong-reference" for x in rs.values())}
    defs=C.defaultdict(set)
    for t,syms in ds.items():
        for s,b in syms.items():
            if b=="strong":defs[s].add(t)
    dup={s:sorted(t) for s,t in defs.items() if len(t)>1}
    return unresolved,strong,dup
before,b_str,b_dup=census(D,R)
assert len(before)==894 and len(b_str)==894 and not b_dup,(len(before),len(b_str),len(b_dup))
# Read exact prior closure artifact and 143 potential names; report actual.
with zipfile.ZipFile(tmp/"closure.zip") as z:
    eager=json.loads(z.read("whole-native-eager-unresolved.json"))
potential={x["symbol"] for x in eager if x["classification"]=="potential-ir-only-provider"};assert len(potential)==143 and {x["symbol"] for x in eager}==before
for t,r in passed.items():D[t]=r["native_definitions"];R[t]=r["native_references"]
after,a_str,a_dup=census(D,R)
resolved=before-after;introduced=after-before
summary={"ir_input_identities":64,"native_lowering_succeeded":len(passed),"lowering_failed":64-len(passed),
 "native_only_selection_before":len(selection),"mixed_candidate_selection_after":len(D),"canonical_retained_target_count_unchanged":3020,
 "whole_native_raw_unresolved_before":len(before),"whole_mixed_raw_unresolved_after":len(after),
 "actual_old_names_resolved":len(resolved),"actual_new_names_introduced":len(introduced),
 "old_potential_ir_names":143,"actual_old_potential_names_resolved":len(potential&resolved),"old_potential_remaining":len(potential&after),
 "strong_duplicate_names_after":len(a_dup),"ir_to_native_missing_definition_target_count":sum(bool(r["missing_ir_definitions"]) for r in passed.values()),
 "native_bytes":sum(r["native_bytes"] for r in passed.values()),"failure_targets":[t for t in results if t not in passed],
 "caveat":"Raw name-level census of actual independent per-module lowering candidates, including all native archives eagerly. Not actual LTO/full linker/ABI coherence, runtime or framework. Does not change original exact target count. Missing original LLVM bitcode stays retained."}
write(out/"lowering-results.json",results)
write(out/"closure-delta.json",{"resolved":sorted(resolved),"introduced":sorted(introduced),"potential_resolved":sorted(potential&resolved),"potential_remaining":sorted(potential&after),"strong_duplicates":a_dup})
# Retain actual verified native objects only, never raw inputs or duplicate bytes.
# Archive the new payload once by actual SHA and publish its mapping.
bundle=tmp/"lowered-native.tar.gz"; seen=set()
with tarfile.open(bundle,"w:gz",compresslevel=5) as tf:
    for t,r in passed.items():
        nh=r["native_sha256"]
        if nh in seen:continue
        seen.add(nh);tf.add(native_dir/(r["ir_sha256"]+".o"),arcname="objects/"+nh+".o")
summary["unique_native_payloads"]=len(seen);summary["compressed_native_payload_bytes"]=bundle.stat().st_size
# Budget safety: existing retention total ~579.3MB. Keep this new payload
# under 17MB, else publish only evidence and request targeted retention.
if bundle.stat().st_size<=17_000_000:
    bundle.rename(out/bundle.name);summary["native_payload_retained"]=True;summary["native_payload_sha256"]=sha((out/bundle.name).read_bytes())
else:summary["native_payload_retained"]=False
write(out/"summary.json",summary)
print("IR_NATIVE_CLOSURE_DELTA",json.dumps(summary,sort_keys=True),flush=True)
assert len(passed)>0
