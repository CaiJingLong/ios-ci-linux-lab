#!/usr/bin/env python3
"""Materialize one approved exact retention shard with SHA/metadata/readback checks.
No compiler, SDK, source checkout, code execution from artifacts, merge or release."""
import collections, hashlib, json, os, pathlib, re, sqlite3, struct, subprocess, sys, tarfile, tempfile, time, zipfile

INDEX_ID=18248551405
INDEX_SHA="ee89458db7c1858c70191f83d53e8e38e64aad847e48408e41d8ed122bbd7451"
PLAN_ID=18290247695
PLAN_SHA="55df9fbb45f46425d888d1aa1c1746b00d4ff2d0ea8b1cc64741a4f7b80eb34e"
BOUNDED_ID=18290656432
BOUNDED_SHA="d48159f7c74ca912bf63e8c0af21cd074a77c1271b92b8b72abed6f8b17090b1"
ENGINE="95122026668d749d712dbdb069255e7385e5029f"
REPO="CaiJingLong/ios-ci-linux-lab"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
CMD=sys.argv[1]; BASE=pathlib.Path(sys.argv[2]); BASE.mkdir(parents=True,exist_ok=True)
CAP=int(os.environ.get("RETENTION_TOTAL_CAP","350000000"))
assert 0<CAP<=600000000
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def api(aid,suffix=""):return ["gh","api",f"repos/{REPO}/actions/artifacts/{int(aid)}{suffix}"]
def gh_with_visibility_retry(args,stdout=None,new=False):
    # Newly created artifacts may not be visible to the REST read replica at
    # the instant upload returns. Bounded same-resource retry on HTTP 404 only.
    delays=(0,2,4,8,12) if new else (0,)
    for delay in delays:
        if delay:time.sleep(delay)
        if stdout is not None:stdout.seek(0);stdout.truncate()
        q=subprocess.run(args,stdout=subprocess.PIPE if stdout is None else stdout,stderr=subprocess.PIPE,timeout=300,check=False)
        if q.returncode==0:return q.stdout
        if not new or b"HTTP 404" not in q.stderr or delay==delays[-1]:
            raise RuntimeError("GitHub exact artifact read failed: "+q.stderr.decode(errors="replace")[:300])
        print("NEW_ARTIFACT_VISIBILITY_RETRY",args[-1],delay,flush=True)
def meta(aid,new=False):return json.loads(gh_with_visibility_retry(api(aid),new=new))
def get_zip(aid,expected,p,size=None,new=False):
    assert re.fullmatch("[0-9a-f]{64}",expected)
    if not p.exists():
        with p.open("w+b") as f:gh_with_visibility_retry(api(aid,"/zip"),stdout=f,new=new)
    if size is not None:assert p.stat().st_size==size,("ZIP size mismatch",aid,p.stat().st_size,size)
    assert fh(p)==expected,("ZIP digest mismatch",aid)
    return p
def checked_meta(aid,expected,*,planned=None,new=False):
    m=meta(aid,new=new);wf=m["workflow_run"]
    assert m["id"]==aid and m["digest"]=="sha256:"+expected and not m["expired"]
    if planned:
        assert m["size_in_bytes"]==planned["size_in_bytes"] and m["expires_at"]==planned["expires_at"]
        assert wf["id"]==planned["producer_run"] and wf["head_sha"]==planned["producer_head"]
    return m
def validate_bundle(zpath,expected_hashes,expected_summary=None,expected_shard=None):
    with zipfile.ZipFile(zpath) as z:
        # Only the exact two files emitted by our prior writer.
        assert sorted(z.namelist())==["bundle-verification.json","verified-retained-link-inputs.tar.gz"]
        v=json.loads(z.read("bundle-verification.json"))
        if expected_summary is not None:assert v==expected_summary
        with tempfile.NamedTemporaryFile(dir=BASE,suffix=".tar.gz") as f:
            with z.open("verified-retained-link-inputs.tar.gz") as infl:
                while True:
                    b=infl.read(1024*1024)
                    if not b:break
                    f.write(b)
            f.flush(); p=pathlib.Path(f.name)
            assert p.stat().st_size==v["bundle_bytes"] and fh(p)==v["bundle_sha256"]
            seen=set();manifest=None
            with tarfile.open(p,"r:gz") as t:
                for m in t:
                    assert m.isfile()
                    with t.extractfile(m) as src:
                        if m.name=="retained-manifest.json":
                            assert manifest is None
                            manifest=json.load(src);continue
                        h=pathlib.Path(m.name).stem
                        assert re.fullmatch("[0-9a-f]{64}",h) and h not in seen and h in expected_hashes
                        assert m.name in [f"objects/{h}.o",f"objects/{h}.bc"]
                        assert hashlib.file_digest(src,"sha256").hexdigest()==h
                        seen.add(h)
            assert manifest is not None and manifest["canonical_index_id"]==INDEX_ID and manifest["canonical_index_sha256"]==INDEX_SHA and manifest["engine"]==ENGINE
            if expected_shard is not None:assert manifest["shard_id"]==expected_shard and v["shard_id"]==expected_shard
            assert seen==set(expected_hashes)=={r["sha256"] for r in manifest["objects"]}
            assert len(seen)==v["objects"]==v["verified_by_bundle_readback"]
            return v,manifest

def load_plan():
    path=BASE/"shard-plan.json"
    assert path.exists();return json.loads(path.read_text())
def shard_h(s):return {h for a in s["source_artifacts"] for h in a["expected_hashes"]}
def load_state():return json.loads((BASE/"state.json").read_text())
def save_state(s):write(BASE/"state.json",s)
if CMD=="init":
    assert not (BASE/"state.json").exists(),"Use fresh runner state"
    with zipfile.ZipFile(get_zip(PLAN_ID,PLAN_SHA,BASE/"plan.zip",194474)) as z:
        plan=json.loads(z.read("shard-plan.json"));write(BASE/"shard-plan.json",plan)
    assert plan["canonical_index"]=={"id":INDEX_ID,"sha":INDEX_SHA} and plan["engine"]==ENGINE
    allshards={s["id"]:s for s in plan["shards"]}
    covered=set(plan["already_preserved_sha256"])
    assert len(covered)==162
    for s in allshards.values():
        hh=shard_h(s)
        assert len(hh)==s["payload_hashes"] and not covered&hh
        covered|=hh
    covered=set(plan["already_preserved_sha256"])
    m=checked_meta(BOUNDED_ID,BOUNDED_SHA)
    b=get_zip(BOUNDED_ID,BOUNDED_SHA,BASE/"bounded.zip",m["size_in_bytes"])
    v,_=validate_bundle(b,covered)
    assert v["bundle_sha256"]=="5b4f70caa56982b652378478f9ba922769a2d95ae058039a3456d9bffe5d44cf"
    b.unlink()
    with zipfile.ZipFile(get_zip(INDEX_ID,INDEX_SHA,BASE/"index.zip",19111034)) as z:
        (BASE/"index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
        (BASE/"link.json").write_bytes(z.read("link-required-map.json"))
    prior=[];charge=0
    if len(sys.argv)>3:
        prior=json.loads(pathlib.Path(sys.argv[3]).read_text())
        for r in prior:
            sid=r["shard_id"];s=allshards[sid];hs=shard_h(s)
            assert not hs&covered,("duplicate prior shard",sid)
            m=checked_meta(r["artifact_id"],r["zip_sha256"])
            assert m["size_in_bytes"]==r["zip_bytes"] and m["expires_at"]==r["expires_at"]
            assert m["workflow_run"]["id"]==r["run_id"]
            p=get_zip(r["artifact_id"],r["zip_sha256"],BASE/f"prior-{sid}.zip",r["zip_bytes"])
            v,_=validate_bundle(p,hs,expected_shard=sid)
            assert v["bundle_sha256"]==r["bundle_sha256"]
            p.unlink();covered|=hs;charge+=r["zip_bytes"]
    assert charge<CAP
    save_state({"covered":sorted(covered),"charged_zip_bytes":charge,"verified_shards":prior})
    print("RETENTION_INIT",json.dumps({"prior_bounded":162,"prior_shards":len(prior),"already_covered":len(covered),"charged_zip_bytes":charge,"cap":CAP}),flush=True)
    sys.exit(0)

if CMD=="audit":
    plan=load_plan();state=load_state();covered=set(state["covered"])
    essential={h for s in plan["shards"] if s["phase"].endswith("-essential") for h in shard_h(s)}
    optional={h for s in plan["shards"] if s["phase"].endswith("-additional-ir") for h in shard_h(s)}
    assert essential<=covered,("unverified essential shard contents",len(essential-covered))
    # Revalidate the four long-lived source records, then combine their known
    # prior byte occurrences with all independently reread new bundles.
    rid=18290766079;rsha="0124a4ff5c3572b0a777a03b148777e8da30eed18ecb032a52a94db7b538b871"
    with zipfile.ZipFile(get_zip(rid,rsha,BASE/"selection-report.zip",534889)) as z:
        report=json.loads(z.read("selection.json"))
    infos={a["id"]:a for a in report["all_artifact_metadata"]}
    longids={aid for aid,m in infos.items() if m["expires_at"]>="2027-02-01T00:00:00Z"}
    assert len(longids)==4
    for aid in sorted(longids):checked_meta(aid,infos[aid]["digest"][7:],planned=infos[aid])
    db=sqlite3.connect(f"file:{BASE/'index.sqlite'}?mode=ro",uri=True);db.row_factory=sqlite3.Row
    allowed={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
    longpublic={aid for aid in longids if infos[aid]["policy"] in allowed}
    hlong={r["sha256"] for r in db.execute("SELECT * FROM occurrences") if r["artifact_id"] in longpublic}
    avail=covered|hlong
    link=json.loads((BASE/"link.json").read_text())
    n=ir=anycount=active=0;lost=[]
    for r in link:
        c=[x for x in r["candidates"] if x["sha256"] in avail and not x["disposition"].startswith("superseded-")]
        nv=any(x["status"]=="verified-native" for x in c); iv=any(x["status"]=="verified-ir-not-native" for x in c)
        n+=nv;ir+=iv;anycount+=(nv or iv);active+=any(x["sha256"] in r["active_native_sha256"] for x in c)
        if r["candidates"] and not c:lost.append(r["target"])
    assert not lost and n==2893 and anycount==2957,(n,anycount,lost[:10])
    still=set(report["full"]["required_hashes"])-covered
    summary={"result":"all original retained link target identities protected through original March deadlines or new verified bundles",
        "canonical_index_id":INDEX_ID,"engine":ENGINE,"new_unique_payloads_verified":len(covered),
        "essential_hashes_verified":len(essential),"optional_ir_hashes_verified":len(optional&covered),"optional_ir_hashes_total":len(optional),
        "native_target_identity":n,"ir_target_identity":ir,"active_native_target_identity":active,"any_target_identity":anycount,
        "missing_original_link_targets":3077-anycount,"long_original_artifact_ids":sorted(longids),
        "remaining_short_variant_hashes":len(still),
        "new_shards_cumulative_zip_bytes":state["charged_zip_bytes"],
        "caveat":"Retention only, no new compiler, ABI or framework link result. Long original artifacts not duplicated; will require later retention before March expiry."}
    out=pathlib.Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
    write(out/"retention-coverage-audit.json",summary)
    write(out/"verified-shards.json",state["verified_shards"])
    print("RETENTION_COVERAGE_AUDIT",json.dumps(summary),flush=True)
    sys.exit(0)

SID=sys.argv[3]; plan=load_plan(); s=next(x for x in plan["shards"] if x["id"]==SID)
state=load_state();covered=set(state["covered"]);wantall=shard_h(s)
assert len(wantall)==s["payload_hashes"] and not wantall&covered
OUT=pathlib.Path(sys.argv[4]); assert not OUT.exists() if CMD=="materialize" else OUT.is_dir()
if CMD=="verify-upload":
    aid=int(os.environ["UPLOADED_ARTIFACT_ID"])
    dg=os.environ["UPLOADED_ARTIFACT_DIGEST"].removeprefix("sha256:")
    m=checked_meta(aid,dg,new=True);wf=m["workflow_run"]
    assert wf["id"]==int(os.environ["GITHUB_RUN_ID"]) and wf["head_sha"]==os.environ["GITHUB_SHA"]
    assert m["name"]==f"engine-retained-{SID}"
    v=json.loads((OUT/"bundle-verification.json").read_text())
    p=get_zip(aid,dg,BASE/f"uploaded-{SID}.zip",m["size_in_bytes"],new=True)
    v2,_=validate_bundle(p,wantall,expected_summary=v,expected_shard=SID)
    p.unlink()
    charge=state["charged_zip_bytes"]+m["size_in_bytes"]
    assert charge<=CAP,("actual ZIP cap exceeded",charge,CAP)
    rec={"shard_id":SID,"artifact_id":aid,"run_id":wf["id"],"producer_head":wf["head_sha"],
        "zip_sha256":dg,"zip_bytes":m["size_in_bytes"],"expires_at":m["expires_at"],
        "bundle_sha256":v["bundle_sha256"],"bundle_bytes":v["bundle_bytes"],"objects":v["objects"],"native":v["native"],"ir":v["ir"],
        "distinct_targets":v["distinct_targets"],"raw_bytes":v["raw_bytes"]}
    state["verified_shards"].append(rec);state["covered"]=sorted(covered|wantall);state["charged_zip_bytes"]=charge;save_state(state)
    print("ACTUAL_SHARD_VERIFIED",json.dumps(rec|{"cumulative_charged_zip_bytes":charge,"cap":CAP,"covered_hashes":len(state["covered"])}),flush=True)
    sys.exit(0)
assert CMD=="materialize"
assert s["raw_bytes"]<=180*1024*1024 and s["source_zip_download_bytes"]<=400*1024*1024
link=json.loads((BASE/"link.json").read_text())
db=sqlite3.connect(f"file:{BASE/'index.sqlite'}?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
candidates=collections.defaultdict(list)
for r in link:
    for c in r["candidates"]:
        h=c["sha256"]
        if h in wantall and not c["disposition"].startswith("superseded-"):
            candidates[h].append({"target":r["target"],"source":r["source"],"status":c["status"],"disposition":c["disposition"],"mapping_methods":c["mapping_methods"],"mapping_artifact_ids":c["mapping_artifact_ids"]})
obj={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects") if r["sha256"] in wantall}
assert set(candidates)==set(obj)==wantall
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
allowed={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
for a in s["source_artifacts"]:
    i=a["metadata"];aid=i["id"]
    assert arts[aid]["policy"] in allowed and arts[aid]["status"]=="verified"
    assert i["digest"]=="sha256:"+arts[aid]["zip_sha256"] and i["producer_run"]==arts[aid]["run_id"] and i["producer_head"]==arts[aid]["head_sha"]
occ=collections.defaultdict(dict)
for r in db.execute("SELECT * FROM occurrences"):
    if r["sha256"] in wantall:occ[r["sha256"]].setdefault(r["artifact_id"],[]).append(r["location"])

work=BASE/f"work-{SID}";work.mkdir()
directory=work/"objects";directory.mkdir()
stored={};infos={}
def read_exact(f,n):
    b=f.read(n);assert len(b)==n
    return b
def save_obj(aid,loc,b,want):
    h=sha(b)
    if h not in want or h in stored:return
    assert len(b)==obj[h]["bytes"]
    assert loc in occ[h][aid],("location mismatch",aid,loc,h)
    st=obj[h]["status"]
    if st=="verified-native":
        assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",b,12)[0]==1
        n,size=struct.unpack_from("<II",b,16);p=32;platforms=[]
        for _ in range(n):
            cmd,span=struct.unpack_from("<II",b,p);assert span>=8 and p+span<=32+size<=len(b)
            if cmd==0x32:platforms.append(struct.unpack_from("<II",b,p+8))
            p+=span
        assert platforms==[(2,0xf0000)]
        ext=".o"
    else:
        assert st=="verified-ir-not-native" and b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
        ext=".bc" # exact previously decoded true target IR, not native
    nm=h+ext;path=directory/nm;path.write_bytes(b);assert fh(path)==h
    stored[h]={"file":"objects/"+nm,"sha256":h,"bytes":len(b),"kind":obj[h]["kind"],"status":st,
               "triple":obj[h]["triple"],"source_artifact":aid,"source_location":loc,
               "target_mappings":candidates[h],"source_artifact_provenance":infos[aid]}
def ar_scan(aid,loc,f,want):
    assert read_exact(f,8)==b"!<arch>\n";gnu=b""
    while True:
        h=f.read(60)
        if not h:break
        assert len(h)==60 and h[-2:]==b"\x60\n"
        raw=h[:16].decode("ascii").strip();size=int(h[48:58]);b=read_exact(f,size)
        if size%2:read_exact(f,1)
        if raw.startswith("#1/"):
            n=int(raw[3:]);name=b[:n].rstrip(b"\0").decode();b=b[n:]
        elif raw=="//":gnu=b;continue
        elif raw.startswith("/") and raw[1:].isdigit():
            offset=int(raw[1:]);end=gnu.find(b"/\n",offset);assert end>=0;name=gnu[offset:end].decode()
        else:name=raw.rstrip("/")
        if name.endswith(".o"):save_obj(aid,loc+"!"+name,b,want)
def walk(aid,loc,f,size,want,depth=0):
    if depth>4:return
    low=loc.lower()
    if low.endswith(".o"):
        if size<=512_000_000:save_obj(aid,loc,read_exact(f,size),want)
    elif low.endswith(".a"):
        first=f.read(8)
        if first!=b"!<arch>\n":return
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=BASE) as f2:
            f2.write(first)
            while True:
                x=f.read(1024*1024)
                if not x:break
                f2.write(x)
            f2.seek(0);ar_scan(aid,loc,f2,want)
    elif low.endswith((".tar.gz",".tgz",".tar")):
        with tarfile.open(fileobj=f,mode="r|*") as t:
            for m in t:
                if m.isfile():
                    with t.extractfile(m) as x:walk(aid,loc+"!"+m.name,x,m.size,want,depth+1)
    elif low.endswith(".zip"):
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=BASE) as f2:
            while True:
                x=f.read(1024*1024)
                if not x:break
                f2.write(x)
            f2.seek(0)
            with zipfile.ZipFile(f2) as z:
                for item in z.infolist():
                    if not item.is_dir():
                        with z.open(item) as x:walk(aid,loc+"!"+item.filename,x,item.file_size,want,depth+1)
for a in s["source_artifacts"]:
    i=a["metadata"];aid=i["id"];want=set(a["expected_hashes"])
    assert not set(stored)&want and want<=wantall
    infos[aid]=i
    m=checked_meta(aid,i["digest"][7:],planned=i)
    p=get_zip(aid,i["digest"][7:],BASE/f"source-{aid}.zip",i["size_in_bytes"])
    with zipfile.ZipFile(p) as z:
        for item in z.infolist():
            if not item.is_dir():
                with z.open(item) as f:walk(aid,item.filename,f,item.file_size,want)
    assert want<=set(stored),("missing source payloads",aid,sorted(want-set(stored))[:10])
    # Retain source ZIP in runner-local cache only if a later shard uses it.
    print("SHARD_SOURCE",SID,aid,len(want),flush=True)
assert set(stored)==wantall
assert sum(x["bytes"] for x in stored.values())==s["raw_bytes"]
manifest={"canonical_index_id":INDEX_ID,"canonical_index_sha256":INDEX_SHA,"engine":ENGINE,
          "shard_plan_id":PLAN_ID,"shard_plan_sha256":PLAN_SHA,"shard_id":SID,"scope_cutoff":s["cutoff"],
          "objects":[stored[h] for h in sorted(stored)],"caveat":"No recompilation or source/link compatibility claim. Exact byte preservation only."}
mp=work/"retained-manifest.json";write(mp,manifest)
bundle=work/"verified-retained-link-inputs.tar.gz"
with tarfile.open(bundle,"w:gz",compresslevel=4) as t:
    t.add(mp,arcname="retained-manifest.json")
    for h in sorted(stored):t.add(directory/pathlib.Path(stored[h]["file"]).name,arcname=stored[h]["file"])
assert bundle.stat().st_size<=s["actual_compressed_upload_hard_cap"],("shard cap",bundle.stat().st_size)
seen=set()
with tarfile.open(bundle,"r:gz") as t:
    for m in t:
        assert m.isfile()
        with t.extractfile(m) as f:
            if m.name=="retained-manifest.json":assert json.load(f)==manifest;continue
            h=pathlib.Path(m.name).stem;assert h in stored and m.name==stored[h]["file"] and h not in seen
            assert m.size==stored[h]["bytes"] and hashlib.file_digest(f,"sha256").hexdigest()==h
            seen.add(h)
assert seen==wantall
v={"result":"verified","shard_id":SID,"cutoff":s["cutoff"],"objects":len(stored),
    "distinct_targets":len({x["target"] for row in stored.values() for x in row["target_mappings"]}),
    "native":sum(row["status"]=="verified-native" for row in stored.values()),"ir":sum(row["status"]=="verified-ir-not-native" for row in stored.values()),
    "raw_bytes":s["raw_bytes"],"bundle_bytes":bundle.stat().st_size,"bundle_sha256":fh(bundle),
    "source_artifacts":[infos[aid] for aid in sorted(infos)],"verified_by_bundle_readback":len(seen)}
# Conservative ZIP envelope: upload-artifact compression-level 0 plus JSON and
# two file headers. The next step independently reads actual published ZIP.
summary_bytes=len(json.dumps(v,indent=2,sort_keys=True).encode())+1
projected=state["charged_zip_bytes"]+bundle.stat().st_size+summary_bytes+65536
assert projected<=CAP,("total budget would be exceeded, no upload",projected,CAP)
OUT.mkdir(parents=True);bundle.rename(OUT/bundle.name);write(OUT/"bundle-verification.json",v)
print("SHARD_MATERIALIZED",json.dumps(v|{"projected_with_reserve":projected,"cap":CAP}),flush=True)
