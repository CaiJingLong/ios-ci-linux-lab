#!/usr/bin/env python3
"""Exact index-only closure census; not a Mach-O link or LTO codegen."""
import collections as C,json,pathlib,posixpath,sqlite3,sys
base,ref,out=map(pathlib.Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text())
rows=load(base/"link-required-map.json")
summary=load(base/"link-graph-coverage-summary.json")
filelist=load(base/"real-solink-filelist.json")
archives=load(base/"original-link-archives.json")
assert summary["expanded_link_required"]["targets"]==3077
assert summary["expanded_link_required"]["any_exact_retained"]==3020
assert summary["expanded_link_required"]["native"]==2956
assert summary["expanded_link_required"]["ir_only"]==64
assert len(rows)==3077 and len({r["target"] for r in rows})==3077
assert [r["order"] for r in rows]==list(range(3077))
assert len(filelist["ordered_explicit_inputs"])==3005 and len(archives)==6
expanded=[]
norm=posixpath.normpath
archive_keys={norm(p):p for p in archives}
for i,x in enumerate(filelist["ordered_explicit_inputs"]):
    x=norm(x)
    if x in archive_keys:
        for j,m in enumerate(archives[archive_keys[x]]["ordered_members"]):
            expanded.append((norm(m),i,x,j))
    else:expanded.append((x,i,None,None))
assert expanded==[(r["target"],r["filelist_order"],r["archive"],r["archive_member_order"]) for r in rows]
db=sqlite3.connect((base/"symbol-provider-index.sqlite").resolve().as_uri()+"?mode=ro",uri=True)
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
db.row_factory=sqlite3.Row
selection={}; choices={}; excluded={}; missing=[]
for r in rows:
    t=r["target"]; n=r["native_sha256"]; a=r["active_native_sha256"]; ir=r["ir_sha256"]
    if len(a)==1:
        selection[t]=a[0]; choices[t]="active-native"
        if r["authoritative_overlay"]: assert a[0]==r["authoritative_overlay"]["native_sha256"]
    elif len(a)>1: excluded[t]={"reason":"ambiguous-active-native","hashes":a}
    elif r["status"]=="native-inactive-original-exact":
        assert len(n)==1; selection[t]=n[0]; choices[t]="inactive-exact"
    elif n:
        excluded[t]={"reason":"not-active/proof-only-or-unclassified","hashes":n}
    elif ir:
        excluded[t]={"reason":"ir-only","hashes":ir}
    else: missing.append(t)
assert C.Counter(choices.values())=={"active-native":2946,"inactive-exact":7},C.Counter(choices.values())
assert len(missing)==57
assert sum(v["reason"]=="ir-only" for v in excluded.values())==64
assert len(excluded)==67
targets={r["target"]:r for r in rows}
# Hash-level symbol rows, identity-level occurrence.  Identical bytes do not
# erase distinct ordered target slots.  Only choose a native singleton if
# explicitly active or proven inactive. IR variants remain potential only.
hset=set(selection.values())|{h for e in excluded.values() for h in e["hashes"]}
defs=C.defaultdict(list); refs=C.defaultdict(list)
for i in range(0,len(hset),400):
    batch=sorted(hset)[i:i+400]
    sql="SELECT sha256,symbol,direction,binding,visibility,raw_type FROM symbols WHERE sha256 IN ("+",".join("?" for _ in batch)+")"
    for h,s,d,b,v,typ in db.execute(sql,batch):
        if d=="defined":defs[h].append((s,b,v))
        elif d=="undefined":refs[h].append((s,b,v))
for t,h in selection.items():
    if choices[t]=="inactive-exact":
        assert not defs[h] and not refs[h],(t,h,len(defs[h]),len(refs[h]))
all_native=set(selection); direct={t for t in selection if targets[t]["archive"] is None}
arc={t for t in all_native if targets[t]["archive"] is not None}
def table(ts,kind):
    acc=C.defaultdict(list)
    lookup=defs if kind=="definitions" else refs
    for t in sorted(ts,key=lambda t:targets[t]["order"]):
        h=selection[t]
        for s,b,v in lookup[h]:acc[s].append((t,h,b,v))
    return acc
all_d=table(all_native,"definitions")
all_r=table(all_native,"references")
direct_d=table(direct,"definitions")
direct_r=table(direct,"references")
# Conservative archive reachability approximation from strong direct refs:
# archives are eligible only via an exact symbol name; unresolved weak refs
# do not force loading; pick the earliest original member for each demand.
# This is a model (not ld64.lld semantics, no dead-strip/LTO/export roots).
loaded=set(direct); ld={s for s in direct_d}; lr={s for s,rs in direct_r.items() if any(x[2]=="strong-reference" for x in rs)}
load_reason=[]
while True:
    nxt=None
    for s in sorted(lr-ld):
        providers=sorted({x[0] for x in all_d.get(s,[]) if x[0] in arc-loaded},key=lambda t:targets[t]["order"])
        if providers:
            ix=targets[providers[0]]["order"]
            if nxt is None or ix<nxt[0]:nxt=(ix,providers[0],s,len(providers))
    if nxt is None:break
    _,t,s,n=nxt;loaded.add(t); h=selection[t]
    ld.update(x[0] for x in defs[h]); lr.update(x[0] for x in refs[h] if x[1]=="strong-reference")
    load_reason.append({"target":t,"demand_symbol":s,"possible_archive_members":n})
lazy_d=table(loaded,"definitions"); lazy_r=table(loaded,"references")
# Exact same-revision genuine observed public Flutter import names, annotated
# mode+variant+provider/weakness; never manufacture link interfaces.
modes={}
for m in ("release","profile","debug"):
    p=ref/m/"public-import-contract.json"
    if not p.exists():continue
    data=load(p)
    assert data["engine"]=="95122026668d749d712dbdb069255e7385e5029f" and data["records"]
    modes[m]=data["records"]
assert "release" in modes
observed=C.defaultdict(list)
for m,records in modes.items():
    for variant,rec in records.items():
        for s,ents in rec["observed_imports"].items():
            for e in ents:
                observed[s].append({"mode":m,"variant":variant,"provider":e["install_name"],"weak":bool(e["weak_reference"])})
def observation(s):
    a=observed.get(s,[])
    providers={x["provider"] for x in a}
    weak={x["weak"] for x in a}
    good=len(providers)==1 and None not in providers and len(weak)==1 and next(iter(providers)).startswith(("/usr/lib/","/System/Library/Frameworks/"))
    return ("observed-unique-provider" if good else "observed-ambiguous" if a else "not-observed",a)
def possibilities(ts):
    p=C.defaultdict(list)
    for t,e in ts.items():
        for h in e["hashes"]:
            for s,b,v in defs[h]:p[s].append((t,h,b,v,e["reason"]))
    return p
pot=possibilities(excluded)
# Build possible nonselected indexed providers for unresolved names (including
# excluded mapping variants and non-link objects), preserving provenance.
natives_missing=set(all_r)-set(all_d)
any_missing=set(lazy_r)-set(lazy_d)
look=sorted(natives_missing|any_missing)
alternates=C.defaultdict(list)
for i in range(0,len(look),350):
    b=look[i:i+350]
    sql="""SELECT DISTINCT s.symbol,s.sha256,s.binding,s.visibility,o.kind,d.disposition,m.target
           FROM symbols s JOIN objects o USING(sha256) JOIN dispositions d USING(sha256)
           LEFT JOIN mappings m USING(sha256)
           WHERE s.direction='defined' AND s.symbol IN ("""+",".join("?" for _ in b)+")"
    for s,h,bind,v,k,dis,t in db.execute(sql,b):
        if t in selection and selection[t]==h:continue
        alternates[s].append((t,h,bind,v,k,dis))
def namespace(s):
    if s.startswith(("__ZN7flutter","__ZNK7flutter","__ZN4dart","__ZNK4dart","__ZN3fml","__ZNK3fml","__ZN8impeller","__ZNK8impeller","__ZN5tonic","__ZNK5tonic","_Dart_","_Flutter")):return "engine-namespace-name-hint"
    if s.startswith(("__ZN","__ZTV","__ZTI","__ZTS","__ZTh","__ZGV","__Z")):return "cxx-name-hint"
    if s.startswith(("_OBJC_","_objc_","_$s","_$S","_swift_")):return "objc-swift-name-hint"
    return "other-raw-name"
def classify(r,d):
    records=[];counts=C.Counter(); consumers=C.Counter()
    for s in sorted(set(r)-set(d)):
        rs=r[s]; strength="strong" if any(x[2]=="strong-reference" for x in rs) else "weak-only"
        obs,obs_detail=observation(s)
        poss=pot.get(s,[])
        if s in all_d:state="native-archive-provider-not-selected-by-model"
        elif any(x[-1]=="ir-only" for x in poss):state="potential-ir-only-provider"
        elif poss:state="excluded-exact-native-provider"
        elif obs=="observed-unique-provider":state="observed-unique-system-provider"
        elif obs=="observed-ambiguous":state="observed-ambiguous"
        elif alternates.get(s):state="nonselected-index-provider"
        else:state="no-index-provider-no-observed-import"
        counts[(strength,state)]+=1
        if strength=="strong" and state in ("nonselected-index-provider","no-index-provider-no-observed-import","potential-ir-only-provider","excluded-exact-native-provider"):
            consumers.update({x[0] for x in rs})
        records.append({"symbol":s,"strength":strength,"classification":state,"namespace_hint":namespace(s),"references":rs,"possible_excluded":poss,"other_native_providers_in_all":all_d.get(s,[]),"alternative_index_definitions":alternates.get(s,[]),"public_observation":obs,"observations":obs_detail})
    return records,{"unresolved_names":len(records),"counts":{a+"/"+b:c for (a,b),c in sorted(counts.items())},"top_consumers":[{"target":t,"names":n} for t,n in consumers.most_common(40)]}
def duplicates(d):
    out=[]
    for s,ds in d.items():
        strong=list(dict.fromkeys(x for x in ds if x[2]=="strong"))
        if len({x[0] for x in strong})>1:
            out.append({"symbol":s,"strong":strong,"different_payloads":len({x[1] for x in strong})>1,"other_definitions":[x for x in ds if x[2]!="strong"]})
    return sorted(out,key=lambda x:x["symbol"])
a,asum=classify(all_r,all_d);l,lsum=classify(lazy_r,lazy_d)
dupa=duplicates(all_d);dupl=duplicates(lazy_d);dupd=duplicates(direct_d)
write=lambda p,x:(out/p).write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
write("selection.json",{"ordered_selection":[{"target":r["target"],"order":r["order"],"archive":r["archive"],"sha256":selection.get(r["target"]),"disposition":choices.get(r["target"]),"excluded":excluded.get(r["target"])} for r in rows],"missing":missing})
write("whole-native-eager-unresolved.json",a)
write("archive-model-unresolved.json",l)
write("strong-duplicates.json",{"all_eager":dupa,"archive_model":dupl,"direct_only":dupd})
write("archive-model-load-reasons.json",load_reason)
# Focus on raw engine-namespace strong misses with no selected provider, and
# duplicate identities with different native bytes. Names are only hints and
# do not imply ownership by any particular missing source.
priority=[{"symbol":x["symbol"],"classification":x["classification"],"targets":sorted({y[0] for y in x["references"]})} for x in l if x["strength"]=="strong" and x["namespace_hint"]=="engine-namespace-name-hint" and x["classification"]!="observed-unique-system-provider"]
s={"canonical_counts":{"ordered_slots":len(rows),"retained":3020,"active_native":sum(v=="active-native" for v in choices.values()),"inactive_exact":sum(v=="inactive-exact" for v in choices.values()),"excluded_by_policy":dict(C.Counter(e["reason"] for e in excluded.values())),"missing":len(missing)},"selection_counts":{"direct":len(direct),"archive_native_members":len(arc),"archive_model_loaded":len(loaded-direct),"eager_native_slots":len(all_native)},"public_observed_mode_variants":{m:len(v) for m,v in modes.items()},"all_eager_native":asum,"direct_catalogue":{"undefined":len(direct_r),"defined":len(direct_d),"direct_strong_duplicate_names":len(dupd)},"archive_model":lsum,"duplicate_strong_names":{"all_eager":len(dupa),"archive_model":len(dupl),"direct":len(dupd),"direct_different_payloads":sum(x["different_payloads"] for x in dupd)},"engine_namespace_priority":priority,"caveats":["Raw indexed extern names only; no actual object bytes downloaded, no link, no LTO or dead-strip; name equality does not prove profile/ABI compatibility.","Archive model is eager direct objects and strong-name fixed point only; it omits true linker order/coalescing/export roots, weak/IR specifics, relocation/liveness, system providers and missing direct inputs. Not a linker verdict.","Observed public import is only evidence of a name/provider in same-pin Flutter outputs, not proof of SDK availability/system ABI or matching every reference.","No selected IR provider is treated native; excluded/potential providers cannot resolve a link. Namespace prefixes are only prioritization hints."]}
write("closure-summary.json",s)
log={**s,"engine_namespace_priority_count":len(priority),"engine_namespace_priority":priority[:20]}
log["archive_model"]={**lsum,"top_consumers":lsum["top_consumers"][:8]}
log["all_eager_native"]={**asum,"top_consumers":asum["top_consumers"][:8]}
print("WHOLE_SELECTED_CLOSURE",json.dumps(log,sort_keys=True),flush=True)
