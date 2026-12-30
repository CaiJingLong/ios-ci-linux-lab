#!/usr/bin/env python3
"""Exact two independent strict failures, one reusable symbol-index batch query."""
import collections,hashlib,json,pathlib,sqlite3,sys,zipfile
base,out=map(pathlib.Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base/"index.zip") as z:
    (out/"symbol-provider-index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
    summary=json.loads(z.read("summary.json"));assert not summary["payload_scan_errors"]
db=sqlite3.connect("file:"+str((out/"symbol-provider-index.sqlite").resolve())+"?mode=ro",uri=True);db.row_factory=sqlite3.Row
with zipfile.ZipFile(base/"system.zip") as z:
    sysmeta={r["symbol"]:r for r in json.loads(z.read("symbol-inventory.json"))}
categories={}
allowed={"authoritative-ABI-corrected","canonical-runtime-native","native-mixed-profile-candidate"}
for label,filename,expected in (
 ("fml-closure244","transitive-batch.undefined.txt",244),
 ("unwind-independent252","with-unwind-level1.undefined.txt",252)):
    with zipfile.ZipFile(base/(label+".zip")) as z:symbols=z.read(filename).decode().splitlines()
    assert len(symbols)==len(set(symbols))==expected
    (out/(label+".undefined.txt")).write_text("\n".join(symbols)+"\n")
    # One exact batch SQL selection per independent unresolved set. Group
    # by object SHA; multiple archive occurrences never inflate counts.
    entries=collections.defaultdict(dict)
    for r in db.execute("SELECT * FROM provider_inventory WHERE direction='defined' AND symbol IN ("+",".join("?"*len(symbols))+")",symbols):
        h=r["sha256"];s=r["symbol"]
        p=entries[s].setdefault(h,{"sha256":h,"kind":r["kind"],"disposition":r["disposition"],"binding":set()})
        p["binding"].add(r["binding"])
    counts=collections.Counter();prior_family=collections.Counter();allrows=[]
    for s in symbols:
        providers=list(entries[s].values())
        for p in providers:
            h=p["sha256"];p["binding"]=sorted(p["binding"])
            p["targets"]=[dict(r) for r in db.execute("SELECT DISTINCT m.target,COALESCE(t.source,m.source) source,m.method FROM mappings m LEFT JOIN targets t ON t.target=m.target WHERE m.sha256=?",(h,))]
            p["locations"]=[dict(r) for r in db.execute("SELECT a.id,a.label,a.zip_sha256,a.role,o.location,o.occurrence_policy FROM occurrences o JOIN artifacts a ON o.artifact_id=a.id WHERE o.sha256=?",(h,))]
        ds={p["disposition"] for p in providers}
        if ds&allowed:cat="native-mixed-or-active-provider"
        elif "native-unmapped-provenance" in ds:cat="native-unmapped-needs-verification"
        elif "LTO-evidence-not-native" in ds:cat="LTO-only-or-historical"
        elif providers:cat="historical-prototype-only"
        else:cat="no-actual-defined-provider"
        counts[cat]+=1
        earlier=sysmeta.get(s)
        if earlier:prior_family[earlier["category"]]+=1
        allrows.append({"symbol":s,"category":cat,"providers":providers,"prior_system_declaration_evidence":earlier})
    info={"independent_scope":label,"actual_unresolved_count":expected,"category_counts":dict(counts),"has_any_native_candidate":sorted(r["symbol"] for r in allrows if r["category"]=="native-mixed-or-active-provider"),"historical_prototype_only":sorted(r["symbol"] for r in allrows if r["category"]=="historical-prototype-only"),"no_actual_provider":sorted(r["symbol"] for r in allrows if r["category"]=="no-actual-defined-provider"),"prior_system_category_matches":dict(prior_family),"exact_symbols_with_prior_header_reference_only":sum(bool((r["prior_system_declaration_evidence"] or {}).get("header_name_matches")) and not r["providers"] for r in allrows)}
    categories[label]=info
    (out/(label+"-provider-details.json")).write_text(json.dumps(allrows,indent=2)+"\n")
    print("BATCH_QUERY",label,"COUNT",expected,"CLASSIFICATION",dict(counts),"PRIOR_SYSTEM_FAMILIES",dict(prior_family),flush=True)
    for r in allrows:
        if r["providers"]:
            print("BATCH_PROVIDER",label,r["symbol"],r["category"],[{"disposition":p["disposition"],"targets":sorted({t["target"] for t in p["targets"]}),"artifact_ids":sorted({l["id"] for l in p["locations"]})} for p in r["providers"]],flush=True)
ui=[dict(r) for r in db.execute("SELECT target,source,status FROM targets WHERE source LIKE '%/ui_dart_state.cc' OR source LIKE '%/ui_dart_state.mm'")]
assert len(ui)==1,ui
categories["next_source_evidence"]={"UIDartState::Current":{"actual_defined_provider":False,"baseline_target":ui[0],"boundary":"actual UI source group pending separate lane; no retained object from index"},"system_unwind":"All eight FML244 unresolved _Unwind names only hit a private-interface proof prototype, not a genuine system GN provider; actual iPhoneOS system runtime is still required.","fml":"Unwind252 independent analysis has seven FML native/LTO candidates already consumed by the separate latest FML244 diagnostic; no count merging or repeated compile."}
(out/"query-summary.json").write_text(json.dumps(categories,indent=2)+"\n")
print("NEXT_SOURCE_TARGET",ui,flush=True)
assert categories["fml-closure244"]["category_counts"]=={"historical-prototype-only":8,"no-actual-defined-provider":236}
assert categories["unwind-independent252"]["category_counts"]=={"native-mixed-or-active-provider":7,"no-actual-defined-provider":245}
# Original SQLite DB already persists in exact index artifact. Do not duplicate.
db.close();(out/"symbol-provider-index.sqlite").unlink()
