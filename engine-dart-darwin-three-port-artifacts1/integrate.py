#!/usr/bin/env python3
"""No build or full hydration; verify and package 3 exact artifact identities."""
import pathlib,sys,hashlib,zipfile,json,struct,subprocess,sqlite3,collections as C,re
work,out,tools=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:])
out.mkdir(exist_ok=True,parents=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def member(z,n):
    matches=[x for x in z.namelist() if x==n or x.endswith("/"+n)]
    assert len(matches)==1,(n,matches)
    return z.read(matches[0])
def jmember(z,n):return json.loads(member(z,n))
def mach(data):
    assert struct.unpack_from("<II",data)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",data,12)[0]==1
    n,sz=struct.unpack_from("<II",data,16);off=32;versions=[];symtab=None
    for _ in range(n):
        c,z=struct.unpack_from("<II",data,off);assert z>=8 and off+z<=32+sz
        if c==0x32:versions.append(struct.unpack_from("<II",data,off+8))
        if c==2:symtab=struct.unpack_from("<IIII",data,off+8)
        off+=z
    assert versions==[(2,0xf0000)] and symtab
    so,ns,st,ss=symtab
    assert so+16*ns<=len(data) and st+ss<=len(data)
    defs={};refs={}
    for i in range(ns):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",data,so+i*16)
        if typ&0xe0 or not typ&1:continue
        assert ix<ss
        name=data[st+ix:data.index(b"\0",st+ix,st+ss)].decode("utf-8")
        if not name:continue
        t=typ&0x0e
        if t==0 and val==0:refs[name]="weak-reference" if desc&0x40 else "strong-reference"
        else:defs[name]="weak-definition" if desc&0x80 else "strong-definition"
    return {"platform":2,"minimum":"15.0.0","cpu":"arm64","filetype":"MH_OBJECT"},defs,refs
def nm(p,kind):
    args=[str(tools/"llvm-nm"),"--format=posix","--extern-only","--"+kind+"-only",str(p)]
    s=subprocess.check_output(args,text=True)
    return s,{l.split()[0] for l in s.splitlines() if len(l.split())>=2}
def link_required(row):
    a=row["active_native_sha256"]
    if len(a)==1:return a[0]
    if row["status"]=="native-inactive-original-exact":
        assert len(row["native_sha256"])==1
        return row["native_sha256"][0]
    return None
base="obj/flutter/third_party/dart/runtime/bin/"
specs=[
 ("process","common_embedder_dart_io.process_macos.o","runtime/bin/process_macos.cc",False,"modified-ir-or-object","modified_ir_or_object_sha256","b250ea0125113dae2a4f4728c363db8b3d8c28107b6296bacad26353855d753a","70ad29597549426659fbde333cfc02e3b6dd7c39d9b95388b90e7a77eb238bb2"),
 ("security","common_embedder_dart_io.security_context_macos.o","runtime/bin/security_context_macos.cc",False,"modified-ir-or-original-output","modified_ir_or_object_sha256","13fd0a47b3bee63866e207dffa67005201dc8e8c99007c2c49f6ec49d70a04d5","a042a3ee859b82f543f09241fde07aa1da2e2c733262aa223a26ba7107fad70c"),
 ("thread","libdart_builtin.thread_macos.o","runtime/bin/thread_macos.cc",True,"original","original_sha256","8cc7f33291b22a4249912ddcbbd20107680e0699fbf66f4fe18f95b51bbf8c43","c7d0fe10cb169180cf25b6597ebe8d545f9dc44bb1b824862cbb11b00d0b0e7c")]
for d in ("native","raw","evidence","diagnostics"): (out/d).mkdir(exist_ok=True)
with zipfile.ZipFile(work/"index.zip") as z:
    rows=jmember(z,"link-required-map.json")
    assert len(rows)==3077 and len({r["target"] for r in rows})==3077
    (work/"index.sqlite").write_bytes(member(z,"symbol-provider-index.sqlite"))
target_map={r["target"]:r for r in rows}
records=[];native_paths=[];all_def=C.defaultdict(list);all_ref=C.defaultdict(list)
for label,name,source,exact,rawdir,rawkey,want_native,want_archive in sorted(specs,key=lambda x:target_map[base+x[1]]["order"]):
    target=base+name;assert target in target_map
    row=target_map[target]
    assert row["active_native_sha256"]==([want_native] if exact else []),(target,row)
    with zipfile.ZipFile(work/(label+".zip")) as z:
        recs=jmember(z,"native-object-manifest.json")
        assert len(recs)==1
        rec=recs[0];assert rec["target"]==target and rec["source"]==source and rec["exit"]==0
        assert bool(rec.get("source_modified",False))!=exact
        assert rec.get("canonical_eligible",exact)==exact
        sm=jmember(z,"summary.json")
        assert sm["partial_archive_sha256"]==want_archive
        assert sm.get("native_targets_verified" if exact else "modified_port_native_targets_verified")==1
        native=member(z,"native/"+name);raw=member(z,rawdir+"/"+name)
        assert sha(native)==rec["native_sha256"]==want_native and sha(raw)==rec[rawkey]
        info,defs,refs=mach(native)
        npath=out/"native"/name;npath.write_bytes(native);native_paths.append(npath)
        rawpath=out/"raw"/name;rawpath.write_bytes(raw)
        dlog,nd=nm(npath,"defined");ulog,nu=nm(npath,"undefined")
        assert nd==set(defs) and nu==set(refs),(label,nd^set(defs),nu^set(refs))
        (out/"diagnostics"/(label+"-defined.txt")).write_text(dlog)
        (out/"diagnostics"/(label+"-undefined.txt")).write_text(ulog)
        required=set(rec["required_actual_unresolved_imports"])
        assert required<=set(refs)
        for s,b in defs.items():all_def[s].append({"target":target,"binding":b})
        for s,b in refs.items():all_ref[s].append({"target":target,"binding":b})
        proof=jmember(z,"driver-proofs/"+name+".json")
        assert proof["cc1_equal"] and proof["effective_triple"]=="arm64-apple-ios15.0.0" and proof["original_cc1"]==proof["current_cc1"],label
        dump(out/"evidence"/(label+"-driver-proof.json"),proof)
        dump(out/"evidence"/(label+"-prior-native-manifest.json"),rec)
        version=member(z,"source-revision.txt").decode()
        assert "95122026668d749d712dbdb069255e7385e5029f" in version and "a1c36d80a694895d4174b7229251261d7d524d2d" in version
        if raw[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):
            kind="LLVM-bitcode"; raw_validation="hash-verified; prior pinned-Clang triple check"
            dis=subprocess.run([str(tools/"llvm-dis"),str(rawpath),"-o","-"],capture_output=True,text=True)
            if dis.returncode==0:
                assert re.search(r'(?m)^target triple = "arm64-apple-ios15\.0\.0"',dis.stdout)
                raw_validation="independently decoded target triple by LLVM20 plus prior pinned-Clang check"
            else:(out/"diagnostics"/(label+"-llvm20-disassemble.log")).write_text(dis.stderr)
        else:
            mach(raw);kind="native-Mach-O";raw_validation="independent Mach-O header check"
        if exact:
            source_original=rec["source_sha256"]
            assert source_original=="e6f14ca16dd2106acff9445db8c3c41e752fe3e4635be546705c74c22cef8752"
            profile="exact original Dart source with validated public compatibility headers"
        else:
            if label=="process":
                sman=jmember(z,"process-source-port-manifest.json")
                source_original=sman["original_sha256"];modified=sman["modified_sha256"]
                assert source_original=="76b1a2fe7abb5e52e35aba7a68c7e8d43ca4f7bcd14044feba02b781ae02edf3"
                patch=member(z,"process-ios-include-guard.patch")
                source_bytes=member(z,"process_macos.modified.cc")
                assert not set(refs)&{"_posix_spawn","_posix_spawnp","_kqueue","_kevent","_poll","_waitpid","_kill"}
                active=jmember(z,"actual-active-process-path.json")
                assert active["ios"] and active["macos"] and not active["watch"] and active["start"]=="EPERM" and not active["wait"] and not active["kill"] and active["child_spawn_class_absent"]
                dump(out/"evidence"/"process-active-path.json",active)
            else:
                sman=jmember(z,"public-security-direct-leaf-port-manifest.json")
                source_original=sman["original_source_sha256"];modified=sman["modified_source_sha256"]
                patch=member(z,"dart-security-direct-leaf-port.patch")
                source_bytes=member(z,"security_context_macos.modified.cc")
            assert not sman["canonical_eligible"] and sha(source_bytes)==modified==rec["source_sha256"]
            prior=member(z,source.rsplit("/",1)[-1]);assert sha(prior)==source_original
            profile=sman["source_delta"]
            dump(out/"evidence"/(label+"-source-port.json"),sman)
            (out/"evidence"/(label+"-source.patch")).write_bytes(patch)
        records.append({"target":target,"status":"exact-original-native" if exact else "modified-source-port-native","canonical_credit":int(exact),"source_modified":not exact,"source":source,"source_sha256":rec["source_sha256"],"source_original_sha256":source_original,"source_profile":profile,"native_path":str(npath.relative_to(out)),"native_sha256":sha(native),"original_path":str(rawpath.relative_to(out)),"original_sha256":sha(raw),"original_path_field_meaning":"RAW compiler output, not a claim of original source identity","raw_kind":kind,"raw_validation":raw_validation,"mach_o":info,"observed_undefined":sorted(refs),"observed_defined":sorted(defs),"required_actual_unresolved_imports":sorted(required),"original_order":row["order"],"original_archive":row["archive"],"original_archive_member_order":row["archive_member_order"]})
archive=out/"libDartDarwinCompactActual.a"
subprocess.run([str(tools/"llvm-ar"),"--format=darwin","rcsD",str(archive),*map(str,native_paths)],check=True)
assert subprocess.check_output([str(tools/"llvm-ar"),"t",str(archive)],text=True).splitlines()==[p.name for p in native_paths]
for p in native_paths:assert sha(subprocess.check_output([str(tools/"llvm-ar"),"p",str(archive),p.name]))==digest(p)
# Classify actual unresolved names. Index rows are evidence of retained
# candidate provider bytes only, not proof of selected actual link resolution.
residual=sorted(set(all_ref)-set(all_def))
selected={r["target"]:link_required(r) for r in rows}
db=sqlite3.connect((work/"index.sqlite").as_uri()+"?mode=ro",uri=True)
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
provider=C.defaultdict(list)
for i in range(0,len(residual),300):
    b=residual[i:i+300]
    sql="SELECT DISTINCT s.symbol,s.sha256,s.binding,s.visibility,o.kind,m.target FROM symbols s JOIN objects o USING(sha256) LEFT JOIN mappings m USING(sha256) WHERE s.direction='defined' AND s.symbol IN ("+",".join("?" for _ in b)+")"
    for symbol,h,bind,visibility,kind,t in db.execute(sql,b):
        provider[symbol].append({"target":t,"sha256":h,"binding":bind,"visibility":visibility,"kind":kind,"selected_exact_native":bool(t and selected.get(t)==h)})
with zipfile.ZipFile(work/"release.zip") as z:
    release=jmember(z,"public-import-contract.json")
    assert release["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
obs=C.defaultdict(list)
for variant,rec in release["records"].items():
    for symbol,entries in rec["observed_imports"].items():
        if symbol in residual:
            for e in entries:obs[symbol].append({"variant":variant,"install_name":e["install_name"],"weak_reference":bool(e["weak_reference"])})
counts=C.Counter()
resolution=[]
for symbol in residual:
    candidates=provider[symbol];contracts=obs[symbol]
    if any(p["selected_exact_native"] for p in candidates):category="selected-canonical-native-candidate"
    elif candidates:category="nonselected-index-candidate"
    elif contracts:category="observed-real-release-system-import"
    else:category="unclassified-no-index-or-release-observation"
    counts[category]+=1
    resolution.append({"symbol":symbol,"consumers":all_ref[symbol],"category":category,"indexed_provider_candidates":candidates,"public_release_observations":contracts})
dump(out/"unresolved-provider-map.json",resolution)
dump(out/"local-symbol-intersections.json",{"definitions":all_def,"references":all_ref,"intra_bundle_resolved_name_candidates":sorted(set(all_ref)&set(all_def)),"strong_duplicate_names":[s for s,v in all_def.items() if sum(x["binding"]=="strong-definition" for x in v)>1]})
# Genuine strict 3-object linker diagnostic, no Apple libraries or synthetic
# providers. Actual undefined symbols expected, never dynamic_lookup.
cmd=[str(tools/"ld64.lld"),"-dylib","-arch","arm64","-platform_version","ios","15.0","15.0","-undefined","error","-o",str(work/"strict-diagnostic.dylib"),*map(str,native_paths)]
lnk=subprocess.run(cmd,capture_output=True,text=True)
(out/"diagnostics"/"strict-three-object-link.log").write_text(lnk.stdout+lnk.stderr)
assert lnk.returncode!=0 and "undefined symbol" in lnk.stderr,(lnk.returncode,lnk.stderr)
assert not (work/"strict-diagnostic.dylib").exists()
manifest={"engine":"95122026668d749d712dbdb069255e7385e5029f","dart":"a1c36d80a694895d4174b7229251261d7d524d2d","objects":records,"archive_path":archive.name,"archive_sha256":digest(archive),"archive_readback_verified":True,"source_port_targets":2,"exact_original_targets":1,"canonical_index_mutated":False,"new_canonical_credit":0,"target_count_claim":"One exact Thread identity already included in 3021 base; other two are modified-source variants and not canonical credit","strict_diagnostic":{"returncode":lnk.returncode,"status":"expected unresolved genuine dependencies","actual_link_command":cmd,"no_product":True},"unresolved_names":len(residual),"unresolved_categories":dict(counts),"local_symbol_intersections":len(set(all_ref)&set(all_def)),"canonical_index_id":18324770207,"public_release_observation_artifact":18290682046,"limitations":["No provider object binaries hydrated outside these three targets; index candidates are not actual linked providers.", "No SDK or fabricated system symbols, no full engine link.", "Raw path field is exact compiler bytes; modified source variants are never represented as original source.", "LLVM20 may not decode newer LLVM24 IR; prior exact pinned compiler verified the triple."]}
dump(out/"manifest.json",manifest)
print("DART_DARWIN_COMPACT",json.dumps({k:manifest[k] for k in ("archive_sha256","source_port_targets","exact_original_targets","unresolved_names","unresolved_categories","local_symbol_intersections")}),flush=True)
for r in records:print("DART_DARWIN_OBJECT",r["target"],r["status"],r["native_sha256"],r["original_sha256"],r["raw_kind"],r["raw_validation"],len(r["observed_undefined"]),flush=True)
