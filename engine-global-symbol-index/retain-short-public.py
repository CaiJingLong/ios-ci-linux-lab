#!/usr/bin/env python3
"""Retain exact hash-addressed public link-input bytes, never compile or link."""
import collections, concurrent.futures, datetime, hashlib, io, json, os, pathlib, re, sqlite3, struct, subprocess, sys, tarfile, tempfile, zipfile

INDEX_ID=18248551405
INDEX_SHA="ee89458db7c1858c70191f83d53e8e38e64aad847e48408e41d8ed122bbd7451"
ENGINE="95122026668d749d712dbdb069255e7385e5029f"
REPO="CaiJingLong/ios-ci-linux-lab"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
OUT=pathlib.Path(sys.argv[1]); TMP=pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True,exist_ok=True); TMP.mkdir(parents=True,exist_ok=True)
REPORT=OUT/"report"; REPORT.mkdir()
PAYLOAD=OUT/"payload"
RAW_CAP=250*1024*1024
ZIP_INPUT_CAP=450*1024*1024
COMPRESSED_CAP=125*1024*1024
allowed_artifact={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
def sha(b): return hashlib.sha256(b).hexdigest()
def fh(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def write_json(p,x): p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def api(aid,suffix=""):
    return ["gh","api",f"repos/{REPO}/actions/artifacts/{int(aid)}{suffix}"]
def meta(aid):
    return json.loads(subprocess.check_output(api(aid),timeout=90))
def get_zip(aid,expected,p,size=None):
    assert re.fullmatch("[0-9a-f]{64}",expected)
    with p.open("wb") as f: subprocess.run(api(aid,"/zip"),stdout=f,check=True,timeout=300)
    if size is not None: assert p.stat().st_size==size,("ZIP size mismatch",aid,p.stat().st_size,size)
    assert fh(p)==expected,("ZIP hash mismatch",aid)
    return p

zi=get_zip(INDEX_ID,INDEX_SHA,TMP/"index.zip",19_111_034)
with zipfile.ZipFile(zi) as z:
    dbpath=TMP/"index.sqlite"
    dbpath.write_bytes(z.read("symbol-provider-index.sqlite"))
    link=json.loads(z.read("link-required-map.json"))
    summary=json.loads(z.read("summary.json"))
db=sqlite3.connect(f"file:{dbpath}?mode=ro",uri=True)
db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
assert len(link)==3077 and sum(bool(r["candidates"]) for r in link)==2957
art={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts ORDER BY id")}
assert len(art)==93 and all(r["status"]=="verified" for r in art.values())
candidates=collections.defaultdict(list)
excluded=collections.Counter()
for r in link:
    for c in r["candidates"]:
        # Do not copy clearly superseded historical ABI/runtime alternatives.
        # Retain both native and IR public exact candidates where not superseded.
        if c["disposition"].startswith("superseded-"):
            excluded[c["disposition"]]+=1; continue
        assert c["status"] in ("verified-native","verified-ir-not-native")
        candidates[c["sha256"]].append({"target":r["target"],"source":r["source"],"status":c["status"],
            "disposition":c["disposition"],"mapping_methods":c["mapping_methods"],
            "mapping_artifact_ids":c["mapping_artifact_ids"]})
obj={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects") if r["sha256"] in candidates}
assert set(obj)==set(candidates)

# Obtain current expiry/provenance, not stale prior summaries. No private
# resources or other repositories; token only has actions:read/contents:read.
infos={}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
    for aid,m in zip(art,ex.map(meta,art)):
        a=art[aid]; wf=m["workflow_run"]
        assert m["id"]==aid and m["digest"]=="sha256:"+a["zip_sha256"]
        assert wf["id"]==a["run_id"] and wf["head_sha"]==a["head_sha"]
        assert m["size_in_bytes"]==a["bytes"],("metadata size mismatch",aid)
        assert m["expires_at"] and not m["expired"],("expired input",aid)
        infos[aid]={**{k:m[k] for k in ("id","name","digest","size_in_bytes","expires_at","expired")},
                    "producer_run":wf["id"],"producer_head":wf["head_sha"],"label":a["label"],"policy":a["policy"]}
occ=collections.defaultdict(dict)
for r in db.execute("SELECT * FROM occurrences"):
    h,aid=r["sha256"],r["artifact_id"]
    if h in candidates and art[aid]["policy"] in allowed_artifact:
        occ[h].setdefault(aid,[]).append({"location":r["location"],"occurrence_policy":r["occurrence_policy"]})
excluded_no_public_occ=sorted(set(candidates)-set(occ))

def select(cutoff):
    near={aid for aid,i in infos.items() if i["expires_at"]<cutoff}
    # Only content with NO longer-lived public occurrence is at risk.
    need={h for h,sources in occ.items() if set(sources)<=near}
    available=collections.defaultdict(set)
    for h in need:
        for aid in occ[h]: available[aid].add(h)
    remaining=set(need); choices={}
    while remaining:
        # Greedy packing: select a single artifact for content shared by multiple
        # short-expiry artifacts, favouring verified useful bytes per ZIP byte.
        aids=[a for a in available if available[a]&remaining]
        assert aids
        aid=max(aids,key=lambda a:(sum(obj[h]["bytes"] for h in available[a]&remaining)/max(1,infos[a]["size_in_bytes"]),-infos[a]["size_in_bytes"],-a))
        hs=available[aid]&remaining
        choices[aid]=sorted(hs); remaining-=hs
    return {"cutoff":cutoff,"short_artifacts":sorted(near),"required_hashes":sorted(need),
            "source_artifacts":{str(a):hs for a,hs in choices.items()},
            "required_raw_bytes":sum(obj[h]["bytes"] for h in need),
            "download_zip_bytes":sum(infos[a]["size_in_bytes"] for a in choices)}
full=select("2027-02-01T00:00:00Z")
early=select("2027-01-15T00:00:00Z")
fits=lambda p:p["required_raw_bytes"]<=RAW_CAP and p["download_zip_bytes"]<=ZIP_INPUT_CAP
# For the first bounded preservation run, preserve the latest small explicitly
# known expiring producer groups only. The full inventory has already
# demonstrated >1GB uncompressed short-only payload, not a tiny bundle.
# Do not silently claim that all short inputs moved or that expiry was extended.
priority_ids=[18244085672,18245225317,18244873080,18244868172,18246722563,18248420142]
near=set(early["short_artifacts"])
nearneed=set(early["required_hashes"])
materialize={}
saved=set()
for aid in priority_ids:
    if aid not in near: continue
    hs={h for h in nearneed-saved if aid in occ[h]}
    if hs:
        materialize[aid]=sorted(hs);saved.update(hs)
plan={"cutoff":early["cutoff"],"short_artifacts":early["short_artifacts"],
      "required_hashes":sorted(saved),"source_artifacts":{str(a):hs for a,hs in materialize.items()},
      "required_raw_bytes":sum(obj[h]["bytes"] for h in saved),
      "download_zip_bytes":sum(infos[a]["size_in_bytes"] for a in materialize),
      "selection_strategy":"bounded named short-retention sources; all other bytes still rely on original artifacts"} 
# Estimate the minimal target-oriented next stage independently. Prefer current
# active native candidates; if no native, retain exact IR-only evidence. Treat
# longer-lived same-quality candidates as already retained. No transfer here.
needed_for_targets=set()
for r in link:
    if not r["candidates"]:continue
    allowed=[c for c in r["candidates"] if c["sha256"] in occ and not c["disposition"].startswith("superseded-")]
    best=[c for c in allowed if c["sha256"] in r["active_native_sha256"]] or [c for c in allowed if c["status"]=="verified-native"] or allowed
    if not best:continue
    if any(set(occ[c["sha256"]])-near for c in best):continue
    if any(c["sha256"] in saved for c in best):continue
    h=min((c["sha256"] for c in best),key=lambda h:(obj[h]["bytes"],h))
    needed_for_targets.add(h)
print("MINIMUM_TARGET_FOLLOWUP",json.dumps({"remaining_hashes":len(needed_for_targets),
    "remaining_raw_bytes":sum(obj[h]["bytes"] for h in needed_for_targets),
    "note":"one selected candidate per still-at-risk target, excludes the bounded bundle; not proven coherent profile"}),flush=True)
write_json(REPORT/"selection.json",{"canonical_index_id":INDEX_ID,"canonical_index_sha256":INDEX_SHA,"engine":ENGINE,
    "retention_scope":"exact link-mapped public verified object bytes; no SDK/source tree/host tools; skip clearly superseded variants",
    "all_artifact_metadata":[infos[x] for x in sorted(infos)],"excluded_superseded_mapping_count":dict(excluded),
    "hashes_without_eligible_public_occurrence":excluded_no_public_occ,"full":full,"early":early,"chosen_cutoff":plan["cutoff"],
    "remaining_target_focused_hashes":sorted(needed_for_targets),"remaining_target_focused_raw_bytes":sum(obj[h]["bytes"] for h in needed_for_targets),"chosen":plan,"caps":{"raw":RAW_CAP,"input_zip":ZIP_INPUT_CAP,"compressed":COMPRESSED_CAP}})
print("RETENTION_PLAN",json.dumps({"full":{k:v for k,v in full.items() if k not in ("required_hashes","source_artifacts")},
    "early":{k:v for k,v in early.items() if k not in ("required_hashes","source_artifacts")},
    "chosen":plan["cutoff"],"sources":{k:len(v) for k,v in plan["source_artifacts"].items()},
    "required_hashes":len(plan["required_hashes"]),"excluded_no_public_occurrence":len(excluded_no_public_occ)}),flush=True)
assert fits(plan),"Even earliest short-expiry payload exceeds bounded retention cap: see plan, no upload"
if not plan["required_hashes"]:
    write_json(REPORT/"verified.json",{"result":"nothing at risk; no duplicate written","cutoff":plan["cutoff"]})
    sys.exit(0)
directory=TMP/"retained-objects"; directory.mkdir()
stored={}
def read_exact(f,n):
    b=f.read(n); assert len(b)==n
    return b
def save_obj(aid,loc,b,want):
    h=sha(b)
    if h not in want or h in stored: return
    assert len(b)==obj[h]["bytes"]
    assert loc in [r["location"] for r in occ[h][aid]],("location mismatch",aid,loc,h)
    st=obj[h]["status"]
    if st=="verified-native":
        assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",b,12)[0]==1
        n,size=struct.unpack_from("<II",b,16); p=32; platforms=[]
        for _ in range(n):
            cmd,span=struct.unpack_from("<II",b,p)
            assert span>=8 and p+span<=32+size<=len(b)
            if cmd==0x32: platforms.append(struct.unpack_from("<II",b,p+8))
            p+=span
        assert platforms==[(2,0xf0000)]
        ext=".o"
    else:
        assert st=="verified-ir-not-native" and b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
        # Exact previously verified LLVM IR SHA, not another decode or codegen.
        ext=".bc"
    nm=h+ext
    path=directory/nm; path.write_bytes(b)
    assert fh(path)==h
    stored[h]={"file":"objects/"+nm,"sha256":h,"bytes":len(b),"kind":obj[h]["kind"],"status":st,
               "triple":obj[h]["triple"],"source_artifact":aid,"source_location":loc,
               "target_mappings":candidates[h],"source_artifact_provenance":infos[aid]}
def ar_scan(aid,loc,f,want):
    assert read_exact(f,8)==b"!<arch>\n"; gnu=b""
    while True:
        h=f.read(60)
        if not h: break
        assert len(h)==60 and h[-2:]==b"\x60\n"
        raw=h[:16].decode("ascii").strip(); size=int(h[48:58]); b=read_exact(f,size)
        if size%2: read_exact(f,1)
        if raw.startswith("#1/"):
            n=int(raw[3:]); name=b[:n].rstrip(b"\0").decode(); b=b[n:]
        elif raw=="//": gnu=b; continue
        elif raw.startswith("/") and raw[1:].isdigit():
            offset=int(raw[1:]); end=gnu.find(b"/\n",offset); assert end>=0; name=gnu[offset:end].decode()
        else: name=raw.rstrip("/")
        if name.endswith(".o"): save_obj(aid,loc+"!"+name,b,want)
def walk(aid,loc,f,size,want,depth=0):
    if depth>4:return
    low=loc.lower()
    if low.endswith(".o"):
        if size<=512_000_000: save_obj(aid,loc,read_exact(f,size),want)
    elif low.endswith(".a"):
        first=f.read(8)
        if first!=b"!<arch>\n": return
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=TMP) as s:
            s.write(first)
            while True:
                x=f.read(1024*1024)
                if not x:break
                s.write(x)
            s.seek(0); ar_scan(aid,loc,s,want)
    elif low.endswith((".tar.gz",".tgz",".tar")):
        with tarfile.open(fileobj=f,mode="r|*") as tar:
            for m in tar:
                if m.isfile():
                    with tar.extractfile(m) as x: walk(aid,loc+"!"+m.name,x,m.size,want,depth+1)
    elif low.endswith(".zip"):
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=TMP) as s:
            while True:
                x=f.read(1024*1024)
                if not x: break
                s.write(x)
            s.seek(0)
            with zipfile.ZipFile(s) as z:
                for item in z.infolist():
                    if not item.is_dir():
                        with z.open(item) as x: walk(aid,loc+"!"+item.filename,x,item.file_size,want,depth+1)

for aidstr,hs in plan["source_artifacts"].items():
    aid=int(aidstr); want=set(hs); p=TMP/f"{aid}.zip"
    get_zip(aid,infos[aid]["digest"][7:],p,infos[aid]["size_in_bytes"])
    with zipfile.ZipFile(p) as z:
        for item in z.infolist():
            if not item.is_dir():
                with z.open(item) as f: walk(aid,item.filename,f,item.file_size,want)
    assert want<=set(stored),("missing expected payloads",aid,sorted(want-set(stored))[:12])
    p.unlink()
    print("RETAINED_SOURCE",aid,len(want),sum(obj[h]["bytes"] for h in want),flush=True)
assert set(stored)==set(plan["required_hashes"])
assert sum(x["bytes"] for x in stored.values())==plan["required_raw_bytes"]
manifest={"canonical_index_id":INDEX_ID,"canonical_index_sha256":INDEX_SHA,"engine":ENGINE,"scope_cutoff":plan["cutoff"],
    "objects":[stored[h] for h in sorted(stored)],"caveat":"No recompilation or source/link compatibility claim. All content originally verified by canonical index; only selected hash-addressed object/IR bytes copied."}
mp=TMP/"retained-manifest.json"; write_json(mp,manifest)
bundle=TMP/"verified-retained-link-inputs.tar.gz"
with tarfile.open(bundle,"w:gz",compresslevel=4) as t:
    t.add(mp,arcname="retained-manifest.json")
    for h in sorted(stored): t.add(directory/pathlib.Path(stored[h]["file"]).name,arcname=stored[h]["file"])
assert bundle.stat().st_size<=COMPRESSED_CAP,"Compressed bundle exceeds cap (not uploaded)"
# An independent sequential readback from bundle; verify actual retained bytes.
seen=set()
with tarfile.open(bundle,"r:gz") as t:
    for m in t:
        assert m.isfile()
        with t.extractfile(m) as f:
            if m.name=="retained-manifest.json": assert json.load(f)==manifest;continue
            h=pathlib.Path(m.name).stem
            assert h in stored and m.name==stored[h]["file"] and h not in seen
            assert m.size==stored[h]["bytes"] and hashlib.file_digest(f,"sha256").hexdigest()==h
            seen.add(h)
assert seen==set(stored)
v={"result":"verified","cutoff":plan["cutoff"],"objects":len(stored),
   "distinct_targets":len({x["target"] for s in stored.values() for x in s["target_mappings"]}),
   "native":sum(s["status"]=="verified-native" for s in stored.values()),
   "ir":sum(s["status"]=="verified-ir-not-native" for s in stored.values()),
   "raw_bytes":plan["required_raw_bytes"],"bundle_bytes":bundle.stat().st_size,"bundle_sha256":fh(bundle),
   "source_artifacts":[infos[int(a)] for a in plan["source_artifacts"]],
   "full_cutoff_covered":set(stored)==set(full["required_hashes"]),"early_cutoff_covered":set(stored)==set(early["required_hashes"]), "selection_strategy":plan["selection_strategy"],"verified_by_bundle_readback":len(seen)}
write_json(REPORT/"verified.json",v)
PAYLOAD.mkdir()
bundle.rename(PAYLOAD/bundle.name)
write_json(PAYLOAD/"bundle-verification.json",v)
print("RETENTION_VERIFIED",json.dumps(v),flush=True)
