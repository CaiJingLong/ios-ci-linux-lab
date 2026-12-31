#!/usr/bin/env python3
"""Audit the exact retained IR-only and native-variant inputs; no codegen/link."""
import collections, hashlib, json, os, pathlib, re, shlex, sqlite3, subprocess, sys, tarfile, zipfile

REPO="CaiJingLong/ios-ci-linux-lab"
INDEX=18290392658
INDEX_SHA="34cdb08176b4d2466dedf879842764ad5159af1c1a67d25697f49c25246eaef4"
RETAIN=18291675292
RETAIN_SHA="7591a9972eeed08a950a4703ff6d2433415549f976800c79e04a6b46481c9e05"
RETAIN_TAR_SHA="b2ccf2d6ce5a70286a4c964f6fdf194cfe16d7cdff1e1d866acdec7aeaa63f6e"
LLVM_REV="07d67299a15ce03b053736e2d31a668ee0576987"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
OUT,TMP,TOOLS=map(pathlib.Path,sys.argv[1:4]);OUT.mkdir(parents=True);TMP.mkdir(parents=True)
def write(p,o):p.write_text(json.dumps(o,indent=2,sort_keys=True)+"\n")
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def digest_text(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def get(aid,expect,p):
    base=f"repos/{REPO}/actions/artifacts/{aid}"
    m=json.loads(subprocess.check_output(["gh","api",base],timeout=60))
    assert m["id"]==aid and not m["expired"] and m["digest"]=="sha256:"+expect
    with p.open("wb") as f:subprocess.run(["gh","api",base+"/zip"],stdout=f,check=True,timeout=240)
    assert p.stat().st_size==m["size_in_bytes"] and fh(p)==expect
    return p,m
idx,im=get(INDEX,INDEX_SHA,TMP/"index.zip")
with zipfile.ZipFile(idx) as z:
    dbp=TMP/"index.sqlite";dbp.write_bytes(z.read("symbol-provider-index.sqlite"))
    link=json.loads(z.read("link-required-map.json"))
    original=json.loads(z.read("real-solink-filelist.json"))
    archives=json.loads(z.read("original-link-archives.json"))
    graph_summary=json.loads(z.read("link-graph-coverage-summary.json"))
db=sqlite3.connect(f"file:{dbp}?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
assert len(link)==3077 and len(original["ordered_explicit_inputs"])==3005
ir_only=[r for r in link if r["ir_sha256"] and not r["native_sha256"]]
variants=[r for r in link if len(r["native_sha256"])>1]
assert len(ir_only)==64 and len(variants)==18,(len(ir_only),len(variants))
want_h={h for r in ir_only for h in r["ir_sha256"]}
wanted_targets={r["target"] for r in ir_only}
targets={r["target"]:dict(r) for r in db.execute("SELECT * FROM targets")}
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
objs={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects")}
def command_features(command):
    if isinstance(command,str):
        try:w=shlex.split(command)
        except ValueError:w=command.split()
    elif isinstance(command,list) and all(isinstance(x,str) for x in command):w=command
    else:w=[]
    flags=[];defs=[];incs=[];i=0
    while i<len(w):
        x=w[i]
        if x in ("-target","--target","-arch","-isysroot","-isystem","-I","-include","-D","-U","-Xclang") and i+1<len(w):
            y=w[i+1];pair=x+" "+y;i+=2
            if x in ("-D","-U"):defs.append(pair)
            elif x in ("-I","-isystem","-include"):incs.append(pair)
            else:flags.append(pair)
            continue
        i+=1
        if x.startswith(("-D","-U")):defs.append(x)
        elif x.startswith(("-I","-isystem")):incs.append(x)
        elif (x.startswith(("--target=","-miphoneos","-mios","-mmacos","-march","-mcpu","-mabi","-mtune","-f","-std=","-O","-g","-stdlib","-nostd")) or x in ("-c","-S")):
            flags.append(x)
    return {"profile_flags":flags,"defines":defs,"include_flags":incs,"command_sha256":digest_text(command),
            "explicit_lto":[x for x in flags if x.startswith(("-flto","-fno-lto"))],
            "compiler_candidates":[x for x in w[:8] if re.search(r"(?:clang(?:\+\+)?|gcc|g\+\+)(?:$|/)",x)]}
def tinfo(r):
    t=targets[r["target"]];command=json.loads(t["command_json"])
    return {"target":r["target"],"source":t["source"],"archive":r["archive"],"archive_member_order":r["archive_member_order"],
            "original_order":r["order"],"original_command":command,"original_command_profile":command_features(command)}
def evidence(t,hs):
    out=[]
    for q in db.execute("SELECT * FROM target_evidence WHERE target=? ORDER BY artifact_id,location",(t,)):
        d=json.loads(q["details_json"])
        rec={"artifact_id":q["artifact_id"],"location":q["location"],"details":d}
        if "command" in d:rec["producer_command_profile"]=command_features(d["command"])
        out.append(rec)
    return out
def sym(h):
    return {(r["symbol"],r["direction"],r["binding"],r["visibility"]) for r in db.execute(
        "SELECT symbol,direction,binding,visibility FROM symbols WHERE sha256=?",(h,))}
def simple_symbols(h,direction):
    return sorted({x[0] for x in sym(h) if x[1]==direction})
def occinfo(h):
    out=[]
    for row in db.execute("SELECT * FROM occurrences WHERE sha256=? ORDER BY artifact_id,location",(h,)):
        a=arts[row["artifact_id"]];out.append(dict(row)|{"label":a["label"],"artifact_policy":a["policy"],
            "zip_sha256":a["zip_sha256"],"producer_run_id":a["run_id"],"producer_head_sha":a["head_sha"]})
    return out
# Use already independently verified, retained exact IR-only group, not original
# short ZIPs or a rebuilt compiler graph.
rz,rm=get(RETAIN,RETAIN_SHA,TMP/"retained.zip")
with zipfile.ZipFile(rz) as z:
    vv=json.loads(z.read("bundle-verification.json"))
    assert vv["bundle_sha256"]==RETAIN_TAR_SHA and vv["objects"]==656 and vv["ir"]==64
    p=TMP/"retained.tar.gz"
    with p.open("wb") as f,z.open("verified-retained-link-inputs.tar.gz") as q:
        while True:
            b=q.read(1024*1024)
            if not b:break
            f.write(b)
    assert fh(p)==RETAIN_TAR_SHA
retained={};bcdir=TMP/"bc";bcdir.mkdir()
with tarfile.open(p,"r:gz") as z:
    for m in z:
        assert m.isfile()
        if m.name=="retained-manifest.json":
            manifest=json.load(z.extractfile(m));continue
        h=pathlib.Path(m.name).stem
        if h not in want_h:continue
        assert m.name==f"objects/{h}.bc" and h not in retained
        q=bcdir/f"{h}.bc"
        q.write_bytes(z.extractfile(m).read());assert fh(q)==h
        retained[h]=q
assert len(retained)==64
assert all(any(h in retained for h in r["ir_sha256"]) for r in ir_only)
assert all(sum(h in retained for h in r["ir_sha256"])==1 for r in ir_only)
manifest_rows={r["sha256"]:r for r in manifest["objects"]}
assert set(retained)<=set(manifest_rows)
assert all(manifest_rows[h]["status"]=="verified-ir-not-native" for h in retained)
dis=TOOLS/"llvm-dis";assert dis.is_file(),"Pinned LLVM package lacks llvm-dis; refuse to overwrite original triple"
version=subprocess.check_output([str(dis),"--version"],text=True)
def decode_ir(h):
    path=retained[h];ll=TMP/f"{h}.ll"
    subprocess.run([str(dis),str(path),"-o",str(ll)],check=True,timeout=90)
    top={};metadata={};idrefs={};attr=collections.defaultdict(set)
    with ll.open(errors="replace") as f:
        for line in f:
            for key in ("source_filename","target datalayout","target triple"):
                if line.startswith(key+" = "):top[key]=line.strip().split(" = ",1)[1].strip('"')
            m=re.match(r"!(llvm\.ident|llvm\.module\.flags) = !\{(.+)\}",line)
            if m:idrefs[m.group(1)]=re.findall(r"!(\d+)",m.group(2))
            m=re.match(r"!(\d+) = (.*)",line)
            if m:metadata[m.group(1)]=m.group(2).strip()
            if line.startswith("attributes #"):
                for k,v in re.findall(r'"(target-cpu|target-features|tune-cpu|frame-pointer|no-trapping-math|no-infs-fp-math|no-nans-fp-math|unsafe-fp-math|stack-protector-buffer-size|denormal-fp-math|no-signed-zeros-fp-math|vscale_range)"="([^"]*)"',line):
                    attr[k].add(v)
    ll.unlink()
    return {"source_filename":top.get("source_filename"),"target_triple":top.get("target triple"),
            "data_layout":top.get("target datalayout"),"ident":[metadata[i] for i in idrefs.get("llvm.ident",[])],
            "module_flags":[metadata[i] for i in idrefs.get("llvm.module.flags",[])],
            "selected_function_attributes":{k:sorted(v) for k,v in attr.items()}}

rows=[];skcms=[]
for r in ir_only:
    h=next(h for h in r["ir_sha256"] if h in retained);observed=decode_ir(h); rec=tinfo(r)
    assert observed["target_triple"] in ("arm64-apple-ios15.0.0","arm64-apple-ios15.0","aarch64-apple-ios15.0.0"),(r["target"],observed)
    rec|={"retained_sha256":h,"retained_bytes":objs[h]["bytes"],"index_object":objs[h],"observed_ir":observed,
          "retained_manifest_provenance":manifest_rows[h],"all_ir_candidates":r["candidates"],"source_occurrences":occinfo(h),
          "producer_evidence":evidence(r["target"],r["ir_sha256"]),"defined_symbol_count":len(simple_symbols(h,"defined")),
          "undefined_symbols":simple_symbols(h,"undefined")}
    rows.append(rec)
    if r["archive"] and "skcms" in r["archive"]:
        skcms.append(rec|{"defined_symbols":simple_symbols(h,"defined")})
assert len(skcms)==2 and len({x["archive"] for x in skcms})==1
print("SKCMS_TINY_CLOSURE_INPUTS",json.dumps([{"target":x["target"],"source":x["source"],"sha":x["retained_sha256"],
    "flags":x["original_command_profile"]["explicit_lto"],"defined":x["defined_symbols"],"undefined":x["undefined_symbols"],
    "ident":x["observed_ir"]["ident"],"module_flags":x["observed_ir"]["module_flags"]} for x in skcms]),flush=True)

variant_rows=[]
for r in variants:
    rec=tinfo(r);active=r["active_native_sha256"]
    cc={c["sha256"]:c for c in r["candidates"]}
    rr=[]
    for h in r["native_sha256"]:
        q={"sha256":h,"status":objs[h]["status"],"bytes":objs[h]["bytes"],"kind":objs[h]["kind"],"disposition":cc[h]["disposition"],
            "mapping_methods":cc[h]["mapping_methods"],"mapping_artifact_ids":cc[h]["mapping_artifact_ids"],"occurrences":occinfo(h),
            "defined_count":len(simple_symbols(h,"defined")),"undefined_count":len(simple_symbols(h,"undefined"))}
        if len(active)==1:
            main=active[0]
            q["added_vs_active_symbols"]=sorted(sym(h)-sym(main))
            q["missing_vs_active_symbols"]=sorted(sym(main)-sym(h))
        rr.append(q)
    rec|={"active_candidate_sha256":active,"authoritative_overlay":r["authoritative_overlay"],"native_variants":rr,
          "producer_evidence":evidence(r["target"],r["native_sha256"]),
          "selection_limit":"Only prior explicit active/overlay/canonical disposition. Symbol-table similarity is not equivalent compiler/link ABI evidence."}
    variant_rows.append(rec)
    print("VARIANT_TARGET",json.dumps({"target":r["target"],"active":active,"overlay":r["authoritative_overlay"],
        "variants":[{"sha":q["sha256"],"disposition":q["disposition"],"bytes":q["bytes"],
      "defined":q["defined_count"],"undefined":q["undefined_count"],"added":q.get("added_vs_active_symbols",[])[:25],"missing":q.get("missing_vs_active_symbols",[])[:25]} for q in rr]}),flush=True)

def counts(xs):return dict(collections.Counter(xs))
summary={"canonical_index_artifact":INDEX,"canonical_index_sha256":INDEX_SHA,"canonical_index_producer":im["workflow_run"],
         "retained_artifact":RETAIN,"retained_sha256":RETAIN_SHA,"llvm_reader_version":version.strip(),"llvm_reader_pin":LLVM_REV,
         "original_ordered_link_inputs":len(original["ordered_explicit_inputs"]),"expanded_link_inputs":len(link),
         "actual_link_flags":original["bindings"].get("ldflags"),"actual_system_frameworks":original["bindings"].get("frameworks"),
         "ir_only":len(rows),"decoded_exact_raw_ir":len(rows),
         "ir_target_triple_counts":counts(r["observed_ir"]["target_triple"] for r in rows),
         "ir_datalayout_counts":counts(r["observed_ir"]["data_layout"] for r in rows),
         "ir_ident_counts":counts("|".join(r["observed_ir"]["ident"]) for r in rows),
         "ir_module_flag_set_counts":counts("|".join(r["observed_ir"]["module_flags"]) for r in rows),
         "original_lto_flag_counts":counts("|".join(r["original_command_profile"]["explicit_lto"]) for r in rows),
         "original_profile_group_count":len({tuple(r["original_command_profile"]["profile_flags"]) for r in rows}),
         "original_commands_with_explicit_lto":sum(bool(r["original_command_profile"]["explicit_lto"]) for r in rows),
         "producer_command_evidence_targets":sum(any("producer_command_profile" in x for x in r["producer_evidence"]) for r in rows),
         "ir_only_archive_targets":len([r for r in rows if r["archive"]]),
         "native_variant_targets":len(variant_rows),"single_explicit_active_native_choice":sum(len(r["active_candidate_sha256"])==1 for r in variant_rows),
         "authoritative_overlay_variant_targets":sum(r["authoritative_overlay"] is not None for r in variant_rows),
         "original_required_archive_census":graph_summary["archive_member_census"],
         "scope":"Raw original IR disassembled with pinned LLVM without codegen or target override. No full-link or profile-coherence claim. Exact target triple/data-layout/producer evidence is necessary, not sufficient for Apple ABI or matching profile. Native alternatives use original validated index symbol data, not arbitrary winner selection."}
write(OUT/"summary.json",summary);write(OUT/"ir-only-exact-profiles.json",rows);write(OUT/"native-variant-evidence.json",variant_rows)
write(OUT/"skcms-mini-input-candidates.json",skcms)
print("LTO_PROFILE_AUDIT_SUMMARY",json.dumps(summary),flush=True)
