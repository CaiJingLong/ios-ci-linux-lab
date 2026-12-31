"""Compute exact differential retention plan against previous verified shard coverage."""
import collections,hashlib,io,json,os,pathlib,sqlite3,subprocess,zipfile
BASE="https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/"
ENGINE="95122026668d749d712dbdb069255e7385e5029f"
OLD=(18248551405,"ee89458db7c1858c70191f83d53e8e38e64aad847e48408e41d8ed122bbd7451")
NEW=(18295300536,"2913fa5480d02d408b36bed86c0d89fadd0857a37c0e85907af957e1accb782f")
PLAN=(18290247695,"55df9fbb45f46425d888d1aa1c1746b00d4ff2d0ea8b1cc64741a4f7b80eb34e")
SHORT=(18294315239,"42968d8a470ffc084f27ea5b1c968c9a5e22a2656cc108e8c5f4ec4c3a4cf1cd")
CUTOFF="2027-03-31T00:00:00Z"
KNOWN={18294535723,18294263178,18294498471,18294648757,18294569517}
CAP=600000000;BASELINE=578149298
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url,limit):
    return subprocess.check_output(["curl","-fsSL","--retry","2","--max-time","120","--max-filesize",str(limit),"-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url])
cache={}
def meta(aid):
    if aid not in cache:
        x=json.loads(get(BASE+str(aid),100000))
        assert x["id"]==aid and not x["expired"],aid
        cache[aid]={k:x[k] for k in ("id","name","size_in_bytes","digest","expires_at","workflow_run")}
    return cache[aid]
def getzip(aid,h,maxlen=30_000_000):
    m=meta(aid);assert m["digest"]=="sha256:"+h and m["size_in_bytes"]<=maxlen
    b=get(BASE+str(aid)+"/zip",m["size_in_bytes"]+100000)
    assert len(b)==m["size_in_bytes"] and sha(b)==h
    return zipfile.ZipFile(io.BytesIO(b))
root=pathlib.Path("engine-global-symbol-index")
prior=json.loads((root/"retention-final-20261231.json").read_text())
short_receipt=json.loads((root/"retention-short-final-20261231.json").read_text())
assert prior["totals"]["new_payload_hashes"]==4549 and short_receipt["cumulative_actual_bytes"]==BASELINE
with getzip(*PLAN) as z:oldplan=json.loads(z.read("shard-plan.json"))
oldcovered=set(oldplan["already_preserved_sha256"])
for s in oldplan["shards"]:
    hh={h for a in s["source_artifacts"] for h in a["expected_hashes"]}
    assert not oldcovered&hh
    oldcovered|=hh
assert len(oldcovered)==4549
for r in [prior["bounded"],*prior["verified_shards"]]:
    aid=r.get("id",r.get("artifact_id"))
    m=meta(aid);assert m["digest"]=="sha256:"+r["zip_sha256"] and m["size_in_bytes"]==r["zip_bytes"] and m["expires_at"]==r["expires_at"]
with getzip(*SHORT) as z:
    sb=z.read("exact-short-inputs.zip")
assert sha(sb)==short_receipt["receipt"]["bundle_sha256"]
with zipfile.ZipFile(io.BytesIO(sb)) as z:
    sm=json.loads(z.read("manifest.json"))
    shortcovered={x["sha256"] for r in sm["sources"] for x in r["members"]}
assert len(shortcovered)==411
out=pathlib.Path("canonical-diff-inventory");out.mkdir()
with getzip(*OLD) as z:
    oldlink=json.loads(z.read("link-required-map.json"))
with getzip(*NEW) as z:
    (out/"index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
    link=json.loads(z.read("link-required-map.json"))
db=sqlite3.connect(f"file:{out/'index.sqlite'}?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("SELECT COUNT(*) FROM artifacts WHERE status='verified'").fetchone()[0]==124
oldmap={r["target"]:{c["sha256"] for c in r["candidates"] if not c["disposition"].startswith("superseded-")} for r in oldlink}
oldhash=set().union(*oldmap.values())
allmap=collections.defaultdict(list);newmap=collections.defaultdict(list)
for r in link:
    for c in r["candidates"]:
        if c["disposition"].startswith("superseded-"):continue
        if c["status"] not in ("verified-native","verified-ir-not-native"):continue
        item={"target":r["target"],"source":r["source"],"disposition":c["disposition"],"status":c["status"],"mapping_artifact_ids":c["mapping_artifact_ids"]}
        allmap[c["sha256"]].append(item)
        if c["sha256"] not in oldmap.get(r["target"],set()):newmap[c["sha256"]].append(item)
longids=prior["coverage_audit"]["long_original_artifact_ids"]
for a in longids:
    m=meta(a);assert m["expires_at"]>="2027-03-30T00:00:00Z"
longcovered={r["sha256"] for r in db.execute("SELECT sha256,artifact_id FROM occurrences") if r["artifact_id"] in longids}
covered=oldcovered|shortcovered|longcovered
objs={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects")}
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
occ=collections.defaultdict(list)
for r in db.execute("SELECT * FROM occurrences"):
    if r["sha256"] in newmap:occ[r["sha256"]].append(dict(r))
wanted={};existing={};longnew={};proofids=set(KNOWN)
for h, mappings in sorted(newmap.items()):
    options=[]
    for o in occ[h]:
        aid=o["artifact_id"];a=arts[aid]
        if a["status"]!="verified" or a["policy"] not in ("candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"):continue
        m=meta(aid)
        assert m["digest"]=="sha256:"+a["zip_sha256"] and m["workflow_run"]["id"]==a["run_id"] and m["workflow_run"]["head_sha"]==a["head_sha"]
        options.append({"artifact":m,"location":o["location"],"occurrence_policy":o["occurrence_policy"]})
    assert options,(h,mappings)
    options.sort(key=lambda o:(o["artifact"]["expires_at"]<CUTOFF,"!" in o["location"],o["artifact"]["size_in_bytes"],o["artifact"]["id"],o["location"]))
    # Preserve short source provenance if a new mapping depends on an artifact
    # even when exact bytes already exist under a different target identity.
    for m in mappings:
        proofids.update(m["mapping_artifact_ids"])
    item={"sha256":h,"bytes":objs[h]["bytes"],"kind":objs[h]["kind"],"status":objs[h]["status"],"new_mappings":mappings,"chosen":options[0]}
    if h in covered:existing[h]=item
    elif options[0]["artifact"]["expires_at"]>=CUTOFF:longnew[h]=item;covered.add(h)
    elif h in oldhash:
        # May be an old alternative variant newly used by an exact target. The
        # prior retention deliberately excluded nonessential old variants;
        # preserve if a new target now relies on it.
        wanted[h]=item
    else:wanted[h]=item
proof_meta={}
for aid in sorted(proofids):
    if aid in longids:continue
    m=meta(aid)
    if m["expires_at"]<CUTOFF:proof_meta[str(aid)]=m
    print("SOURCE_META",aid,m["name"],m["size_in_bytes"],m["expires_at"],m["digest"],flush=True)
known={aid:meta(aid) for aid in sorted(KNOWN)}
assert known[18294569517]["digest"]=="sha256:104d7d9b35aae116eb823486404e972c6abcaf920d19c637671236a9e2f47c3a"
allsource=collections.defaultdict(list)
for h,r in wanted.items():allsource[r["chosen"]["artifact"]["id"]].append(h)
for aid,hs in allsource.items():
    m=meta(aid);print("WANTED_SOURCE",aid,m["name"],m["size_in_bytes"],m["expires_at"],len(hs),sum(wanted[h]["bytes"] for h in hs),flush=True)
print("NEW_DIFF",json.dumps({"prior_targets":sum(bool(v) for v in oldmap.values()),"current_targets":sum(bool(r["candidates"]) for r in link),"new_hash_mapping_count":len(newmap),"covered_hashes":len(existing),"new_long_hashes":len(longnew),"short_missing_hashes":len(wanted),"short_missing_raw_bytes":sum(x["bytes"] for x in wanted.values()),"short_source_count":len(allsource),"short_source_zip_bytes":sum(meta(a)["size_in_bytes"] for a in allsource),"short_provenance_source_count":len(proof_meta),"short_provenance_source_zip_bytes":sum(x["size_in_bytes"] for x in proof_meta.values()),"budget_remaining":CAP-BASELINE}),flush=True)
future=covered|set(wanted)
unprotected=[{"target":r["target"],"candidates":[c["sha256"] for c in r["candidates"]]} for r in link if r["candidates"] and not any(c["sha256"] in future and not c["disposition"].startswith("superseded-") for c in r["candidates"])]
assert not unprotected,unprotected[:10]
result={"engine":ENGINE,"canonical":{"id":NEW[0],"sha256":NEW[1]},"baseline":{"previous_verified_bytes":BASELINE,"covered_prior_hashes":len(oldcovered),"covered_short_hashes":len(shortcovered),"long_original_ids":longids},"cutoff":CUTOFF,"wanted":wanted,"already_covered":existing,"new_long":longnew,"short_provenance":proof_meta,"known":known,"all_metadata":cache,"future_target_count":sum(bool(r["candidates"]) for r in link),"unprotected_targets":unprotected}
(out/"difference-plan.json").write_text(json.dumps(result,indent=2)+"\n")
(out/"index.sqlite").unlink()
