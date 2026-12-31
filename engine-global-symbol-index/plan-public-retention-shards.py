#!/usr/bin/env python3
"""Plan deterministic artifact-only retention shards; no object downloads."""
import collections, hashlib, json, os, pathlib, sqlite3, subprocess, sys, zipfile

INDEX_ID=18248551405
INDEX_SHA="ee89458db7c1858c70191f83d53e8e38e64aad847e48408e41d8ed122bbd7451"
REPORT_ID=18290766079
REPORT_SHA="0124a4ff5c3572b0a777a03b148777e8da30eed18ecb032a52a94db7b538b871"
ENGINE="95122026668d749d712dbdb069255e7385e5029f"
REPO="CaiJingLong/ios-ci-linux-lab"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
OUT=pathlib.Path(sys.argv[1]); TMP=pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True);TMP.mkdir(parents=True)
allowed_artifact={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
RAW_SHARD_CAP=180*1024*1024
DOWNLOAD_SHARD_CAP=400*1024*1024
OUTPUT_CAP=125*1024*1024
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,o): p.write_text(json.dumps(o,sort_keys=True,indent=2)+"\n")
def get(aid,digest):
    p=TMP/f"{aid}.zip"
    with p.open("wb") as f:subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}/zip"],stdout=f,check=True,timeout=180)
    assert fh(p)==digest
    return p
with zipfile.ZipFile(get(INDEX_ID,INDEX_SHA)) as z:
    dbpath=TMP/"index.sqlite";dbpath.write_bytes(z.read("symbol-provider-index.sqlite"))
    link=json.loads(z.read("link-required-map.json"))
with zipfile.ZipFile(get(REPORT_ID,REPORT_SHA)) as z:
    report=json.loads(z.read("selection.json")); verified=json.loads(z.read("verified.json"))
assert report["canonical_index_sha256"]==INDEX_SHA and report["engine"]==ENGINE
assert verified["result"]=="verified" and verified["verified_by_bundle_readback"]==162
saved=set(report["chosen"]["required_hashes"])
assert len(saved)==verified["objects"]==162
ratio=verified["bundle_bytes"]/verified["raw_bytes"]
db=sqlite3.connect(f"file:{dbpath}?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
assert len(link)==3077 and sum(bool(x["candidates"]) for x in link)==2957
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
info={r["id"]:r for r in report["all_artifact_metadata"]}
assert len(arts)==len(info)==93
for aid,a in arts.items():
    m=info[aid]
    assert m["digest"]=="sha256:"+a["zip_sha256"] and m["producer_run"]==a["run_id"] and m["producer_head"]==a["head_sha"] and m["size_in_bytes"]==a["bytes"]
all_hashes={c["sha256"] for r in link for c in r["candidates"] if not c["disposition"].startswith("superseded-")}
obj={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects") if r["sha256"] in all_hashes}
occ=collections.defaultdict(set)
for r in db.execute("SELECT * FROM occurrences"):
    if r["sha256"] in all_hashes and arts[r["artifact_id"]]["policy"] in allowed_artifact:occ[r["sha256"]].add(r["artifact_id"])
assert set(occ)==all_hashes
targets=collections.defaultdict(set)
for r in link:
    for c in r["candidates"]:
        if c["sha256"] in occ:targets[c["sha256"]].add(r["target"])
planned=set(saved);shards=[];phase_summary=[]
def selection(cutoff,mode):
    qualifying={aid for aid,m in info.items() if m["expires_at"]<cutoff}
    hs=set()
    for r in link:
        valid=[c for c in r["candidates"] if c["sha256"] in occ]
        if not valid:continue
        if mode=="preferred":
            best=[c for c in valid if c["sha256"] in r["active_native_sha256"]] or [c for c in valid if c["status"]=="verified-native"] or valid
        else:
            # Preserve one raw IR representation in addition to native when
            # available for a real future LTO attempt, not duplicate all variants.
            if not any(c["status"]=="verified-native" for c in valid):continue
            best=[c for c in valid if c["status"]=="verified-ir-not-native"]
            if not best:continue
        if any(c["sha256"] in planned for c in best):continue
        if any(occ[c["sha256"]]-qualifying for c in best):continue
        hs.add(min((c["sha256"] for c in best),key=lambda h:(obj[h]["bytes"],h)))
    return hs
def pack(hashes,phase,cutoff):
    remaining=set(hashes); available=collections.defaultdict(set); selected={}
    for h in remaining:
        for aid in occ[h]:
            assert info[aid]["expires_at"]<cutoff,("unexpected later occurrence of at-risk SHA",h,aid)
            available[aid].add(h)
    while remaining:
        choices=[aid for aid,hs in available.items() if hs&remaining]
        # Deterministically favour useful bytes / source ZIP, then smaller ZIP, then ID.
        aid=max(choices,key=lambda a:(sum(obj[h]["bytes"] for h in available[a]&remaining)/max(1,info[a]["size_in_bytes"]),-info[a]["size_in_bytes"],-a))
        selected[aid]=sorted(available[aid]&remaining);remaining-=set(selected[aid])
    chunks=[]
    for aid in sorted(selected,key=lambda a:(info[a]["expires_at"],a)):
        chunk=[];raw=0
        for h in selected[aid]:
            size=obj[h]["bytes"];assert size<=RAW_SHARD_CAP
            if chunk and raw+size>RAW_SHARD_CAP:
                chunks.append((aid,chunk,raw));chunk=[];raw=0
            chunk.append(h);raw+=size
        if chunk:chunks.append((aid,chunk,raw))
    phase_shards=[]; current={};raw=0;down=0
    def emit():
        nonlocal current,raw,down
        if not current:return
        hs={h for lst in current.values() for h in lst}
        deadlines=sorted(info[a]["expires_at"] for a in current)
        sid=f"{phase}-{len(phase_shards)+1:02d}"
        row={"id":sid,"phase":phase,"cutoff":cutoff,"before_earliest_source_expiry_utc":deadlines[0],
             "source_artifacts":[{"metadata":info[a],"expected_hashes":current[a],"raw_bytes":sum(obj[h]["bytes"] for h in current[a])} for a in sorted(current)],
             "payload_hashes":len(hs),"distinct_targets":len({t for h in hs for t in targets[h]}),
             "native":sum(obj[h]["status"]=="verified-native" for h in hs),
             "ir":sum(obj[h]["status"]=="verified-ir-not-native" for h in hs),
             "raw_bytes":raw,"source_zip_download_bytes":down,
             "estimated_bundle_bytes_at_observed_ratio":round(raw*ratio),
             "estimated_bundle_bytes_at_1_3x_ratio":round(raw*ratio*1.3),
             "actual_compressed_upload_hard_cap":OUTPUT_CAP}
        phase_shards.append(row); current={};raw=0;down=0
    for aid,hs,sz in chunks:
        inc=0 if aid in current else info[aid]["size_in_bytes"]
        if current and (raw+sz>RAW_SHARD_CAP or down+inc>DOWNLOAD_SHARD_CAP):
            emit();inc=info[aid]["size_in_bytes"]
        assert sz<=RAW_SHARD_CAP and inc<=DOWNLOAD_SHARD_CAP,("single source ZIP too large",aid)
        current.setdefault(aid,[]).extend(hs);raw+=sz;down+=inc
    emit()
    assert sum(s["payload_hashes"] for s in phase_shards)==len(hashes)
    return phase_shards
# Essential first, then optional one-IR LTO evidence. Within each phase sort by
# actual source deadlines. The Jan stage must execute before the Feb stage.
for phase,cutoff,mode in [
    ("jan15-essential","2027-01-15T00:00:00Z","preferred"),
    ("feb01-essential","2027-02-01T00:00:00Z","preferred"),
    ("jan15-additional-ir","2027-01-15T00:00:00Z","ir"),
    ("feb01-additional-ir","2027-02-01T00:00:00Z","ir")]:
    hs=selection(cutoff,mode)
    assert not hs&planned
    if phase=="jan15-essential":
        assert hs==set(report["remaining_target_focused_hashes"]),("prior target-oriented plan mismatch",len(hs))
    batch=pack(hs,phase,cutoff); shards+=batch;planned.update(hs)
    phase_summary.append({"phase":phase,"hashes":len(hs),"raw_bytes":sum(obj[h]["bytes"] for h in hs),
                          "shards":len(batch),"estimated_bundle_bytes":sum(s["estimated_bundle_bytes_at_observed_ratio"] for s in batch),
                          "source_download_bytes":sum(s["source_zip_download_bytes"] for s in batch),
                          "earliest_source_deadline":min((s["before_earliest_source_expiry_utc"] for s in batch),default=None)})
optional=set(report["full"]["required_hashes"])-planned
all_sources_expiry=collections.Counter(m["expires_at"][:10] for m in info.values())
summary={"baseline_retained_artifact":18290656432,"baseline_retained_hashes":len(saved),"baseline_bundle_bytes":verified["bundle_bytes"],
         "observed_bundle_bytes_raw_ratio":ratio,"phases":phase_summary,
         "additional_nonessential_byte_variants":len(optional),"additional_nonessential_raw_bytes":sum(obj[h]["bytes"] for h in optional),
         "total_index_input_expiry_date_counts":dict(all_sources_expiry),
         "shards":[{k:v for k,v in s.items() if k!="source_artifacts"}|{"source_ids":[r["metadata"]["id"] for r in s["source_artifacts"]]} for s in shards],
         "warning":"Estimates only; final output cap and current metadata/hash revalidation required. No shards copied here. Essential = one current preferred native (else IR) per retained target at risk, not all variants; no ABI/link proof."}
write(OUT/"summary.json",summary)
write(OUT/"shard-plan.json",{"canonical_index":{"id":INDEX_ID,"sha":INDEX_SHA},"selection_report":{"id":REPORT_ID,"sha":REPORT_SHA},
    "engine":ENGINE,"already_preserved_sha256":sorted(saved),"summary":summary,"shards":shards,"nonessential_variant_hashes":sorted(optional)})
print("SHARD_PLAN_SUMMARY",json.dumps(summary),flush=True)
