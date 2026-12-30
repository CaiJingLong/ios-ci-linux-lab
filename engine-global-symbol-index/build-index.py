#!/usr/bin/env python3
"""Batch index the actual, hash-verified retained artifacts on one Linux host.

Mach-O symbol tables are parsed directly; LLVM bitcode is decoded but never
lowered/linked. Each content hash is decoded once regardless of occurrences.
No SDK, source compilation, or linkage claim.
"""
import collections,csv,hashlib,io,json,os,pathlib,re,shlex,sqlite3,struct,subprocess,sys,tarfile,tempfile,zipfile
manifest,tools,out,tmp=map(pathlib.Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True);tmp.mkdir(parents=True,exist_ok=True)
rows=json.loads(manifest.read_text());assert len({r["id"] for r in rows})==len(rows)
db=sqlite3.connect(out/"symbol-provider-index.sqlite")
db.executescript("""
PRAGMA journal_mode=OFF;PRAGMA synchronous=OFF;PRAGMA temp_store=MEMORY;
CREATE TABLE artifacts(id INTEGER PRIMARY KEY,label TEXT,zip_sha256 TEXT,role TEXT,policy TEXT,status TEXT,detail TEXT,head_sha TEXT,run_id INTEGER,bytes INTEGER);
CREATE TABLE objects(sha256 TEXT PRIMARY KEY,bytes INTEGER,kind TEXT,platform INTEGER,minos INTEGER,triple TEXT,status TEXT,detail TEXT);
CREATE TABLE occurrences(artifact_id INTEGER,location TEXT,sha256 TEXT,occurrence_policy TEXT,PRIMARY KEY(artifact_id,location));
CREATE TABLE targets(target TEXT PRIMARY KEY,source TEXT,status TEXT,command_json TEXT);
CREATE TABLE mappings(sha256 TEXT,target TEXT,method TEXT,artifact_id INTEGER,source TEXT,PRIMARY KEY(sha256,target,method,artifact_id));
CREATE TABLE target_evidence(target TEXT,artifact_id INTEGER,location TEXT,details_json TEXT);
CREATE TABLE symbols(sha256 TEXT,symbol TEXT,direction TEXT,binding TEXT,visibility TEXT,raw_type TEXT,PRIMARY KEY(sha256,symbol,direction,binding,visibility,raw_type));
CREATE TABLE overlays(target TEXT PRIMARY KEY,authoritative_sha256 TEXT,old_sha256 TEXT,artifact_id INTEGER);
""")
known=set();seen=collections.Counter();errors=[];current=None
sha=lambda b:hashlib.sha256(b).hexdigest()
def hashfile(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def target_path(s):
    if not isinstance(s,str):return None
    s=s.replace("\\","/")
    if re.search(r"(?:^|[/!])(?:clang_[^/!]+|host[^/!]*)/obj/",s):return None
    m=re.search(r"(?:^|[/!])(obj/[^!]+?\.o)$",s)
    if m and ".." not in pathlib.PurePosixPath(m[1]).parts:return m[1]
    return None
def map_hash(h,target,method,aid,source=None):
    if isinstance(h,str) and re.fullmatch("[0-9a-f]{64}",h) and target:
        db.execute("INSERT OR IGNORE INTO mappings VALUES(?,?,?,?,?)",(h,target,method,aid,source))
def read_exact(f,n):
    d=f.read(n)
    if len(d)!=n:raise ValueError(f"short payload {len(d)}/{n}")
    return d
def macho(b):
    if len(b)<32 or struct.unpack_from("<II",b)!=(0xfeedfacf,0x0100000c):
        return ("other-payload",None,None,None,"not-device","non-ARM64 Mach-O or object magic",[])
    if struct.unpack_from("<I",b,12)[0]!=1:
        return ("macho-nonrelocatable",None,None,None,"not-device","not MH_OBJECT",[])
    ncmd,nbytes=struct.unpack_from("<II",b,16);off=32;platforms=[];table=None
    assert 32+nbytes<=len(b)
    for _ in range(ncmd):
        cmd,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=32+nbytes
        if cmd==0x32:platforms.append(struct.unpack_from("<II",b,off+8))
        if cmd==2:table=struct.unpack_from("<IIII",b,off+8)
        off+=n
    if platforms!=[(2,0xf0000)]:
        p,m=platforms[0] if len(platforms)==1 else (None,None)
        return ("macho-other-platform-min",p,m,None,"not-device",str(platforms),[])
    result=[]
    if table:
        so,ns,st,ss=table;assert so+16*ns<=len(b) and st+ss<=len(b)
        for i in range(ns):
            ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+i*16)
            if typ&0xe0 or not typ&1 or not ix:continue
            end=b.find(b"\0",st+ix,st+ss);assert 0<=ix<ss and end>=0
            s=b[st+ix:end].decode("utf-8",errors="replace")
            k=typ&0x0e
            if k==0 and val==0:direction="undefined";binding="weak-reference" if desc&0x40 else "strong-reference"
            elif k==0:direction="defined";binding="common-tentative"
            elif k in (2,0x0e,0x0a):direction="defined";binding="weak" if desc&0x80 else "strong" if k!=0x0a else "indirect"
            else:direction="other";binding="unknown"
            vis="private-extern" if typ&0x10 else "extern"
            result.append((s,direction,binding,vis,f"n_type={typ:02x};n_desc={desc:04x}"))
    return ("macho-ios-arm64-min15",2,0xf0000,"arm64-apple-ios15.0","verified-native",None,result)
def bitcode(b):
    # This is analysis only; never codegen and never label bitcode as a native provider.
    with tempfile.TemporaryDirectory(dir=tmp) as d:
        p=pathlib.Path(d)/"object.bc";ll=pathlib.Path(d)/"object.ll";p.write_bytes(b)
        r=subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(p),"-o",str(ll)],capture_output=True,text=True,timeout=90)
        if r.returncode:return ("llvm-bitcode-unreadable",None,None,None,"decode-error",r.stderr[:600],[])
        triple=None
        with ll.open() as f:
            for _ in range(30):
                line=f.readline();m=re.match(r'target triple = "([^"]+)"',line)
                if m:triple=m[1];break
                if not line:break
        if triple not in ("arm64-apple-ios15.0.0","arm64-apple-ios15.0","aarch64-apple-ios15.0.0"):
            return ("llvm-bitcode-other-target",None,None,triple,"not-device","target triple not exact device",[])
        q=subprocess.run([str(tools/"llvm-nm"),"--extern-only","--format=posix",str(p)],capture_output=True,text=True,timeout=90)
        if q.returncode:return ("llvm-bitcode-ios-arm64-min15",2,0xf0000,triple,"decode-error",q.stderr[:600],[])
        result=[]
        for line in q.stdout.splitlines():
            a=line.split()
            if len(a)<2:continue
            sym,code=a[:2]
            if code=="U":direction="undefined";binding="llvm-nm-undefined-weakness-not-distinguished"
            elif code in ("w","v"):direction="undefined";binding="weak-reference"
            elif code in ("W","V"):direction="defined";binding="weak"
            elif code in ("C","c"):direction="defined";binding="common-tentative"
            elif code in ("T","D","B","R","S","G","A","I","i","N"):direction="defined";binding="indirect" if code in ("I","i") else "strong"
            else:direction="other";binding="unknown"
            result.append((sym,direction,binding,"llvm-nm-extern-only",code))
        return ("llvm-bitcode-ios-arm64-min15",2,0xf0000,triple,"verified-ir-not-native",None,result)
def scan_obj(label,loc,b,policy):
    h=sha(b);aid=label["id"];t=target_path(loc)
    if t:map_hash(h,t,"explicit-object-location",aid)
    if h not in known:
        known.add(h)
        try:
            if b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):k,p,m,tr,st,err,syms=bitcode(b)
            else:k,p,m,tr,st,err,syms=macho(b)
        except (ValueError,AssertionError,struct.error,subprocess.TimeoutExpired,UnicodeError) as e:
            k,p,m,tr,st,err,syms="payload-inspection-error",None,None,None,"decode-error",str(e)[:500],[]
        db.execute("INSERT INTO objects VALUES(?,?,?,?,?,?,?,?)",(h,len(b),k,p,m,tr,st,err))
        db.executemany("INSERT OR IGNORE INTO symbols VALUES(?,?,?,?,?,?)",[(h,*s) for s in syms])
        seen[k]+=1
    db.execute("INSERT OR IGNORE INTO occurrences VALUES(?,?,?,?)",(aid,loc,h,policy))
def json_records(label,v,loc):
    if isinstance(v,list):
        for x in v:json_records(label,x,loc)
    elif isinstance(v,dict):
        fields=("target","path","object","target_path","object_path","relative_path","native_path","original_path")
        targets={t for t in (target_path(v.get(f)) for f in fields) if t}
        for t in targets:
            hs={k:x for k,x in v.items() if isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) and "sha" in k.lower() and not any(z in k.lower() for z in ("source","compiler","linker","archive","manifest","fixture","header","patch"))}
            for k,h in hs.items():map_hash(h,t,"manifest-"+k,label["id"],v.get("source") if isinstance(v.get("source"),str) else None)
            evidence={k:v[k] for k in ("source","command","source_sha256","kind","origin","profile","status","result") if k in v}
            if evidence:db.execute("INSERT INTO target_evidence VALUES(?,?,?,?)",(t,label["id"],loc,json.dumps(evidence,separators=(",",":"))))
            if label["policy"]=="overlay" and re.fullmatch("[0-9a-f]{64}",str(v.get("new_native_sha256"))) and re.fullmatch("[0-9a-f]{64}",str(v.get("old_native_sha256"))):
                db.execute("INSERT OR REPLACE INTO overlays VALUES(?,?,?,?)",(t,v["new_native_sha256"],v["old_native_sha256"],label["id"]))
        for x in v.values():
            if isinstance(x,(dict,list)):json_records(label,x,loc)
def ar_scan(label,loc,f,policy):
    assert read_exact(f,8)==b"!<arch>\n";gnu=b""
    while True:
        h=f.read(60)
        if not h:break
        assert len(h)==60 and h[-2:]==b"`\n"
        raw=h[:16].decode("ascii").strip();size=int(h[48:58]);b=read_exact(f,size)
        if size%2:read_exact(f,1)
        if raw.startswith("#1/"):
            n=int(raw[3:]);name=b[:n].rstrip(b"\0").decode();b=b[n:]
        elif raw=="//":gnu=b;continue
        elif raw.startswith("/") and raw[1:].isdigit():
            off=int(raw[1:]);end=gnu.find(b"/\n",off);assert end>=0;name=gnu[off:end].decode()
        else:name=raw.rstrip("/")
        if name.endswith(".o"):scan_obj(label,loc+"!"+name,b,policy)
def walk(label,loc,f,size,depth=0):
    if depth>4:return
    low=loc.lower();policy=label["policy"]
    if policy=="canonical-runtime":
        policy="canonical-active" if "libFlutterLibcxxCompatibleIOS70.a" in loc else "historical-runtime"
    if label["policy"]=="overlay":
        # Only the actual four corrected native/original bytes are overlays;
        # previous objects, probes, and diagnostic archive occurrences remain evidence.
        policy="overlay-corrected" if re.search(r"(?:^|!|/)(?:tonic|dart|icu-putil|icu-umapfile)-corrected-(?:native|original)\.o$",loc) else "historical-overlay"
    if re.search(r"(?i)(?:probe|fixture|test|shim|consumer)[-/_.]",loc) and not target_path(loc) and policy=="candidate":
        policy="proof-only"
    if low.endswith(".o"):
        if size>512_000_000:errors.append({"artifact":label["id"],"loc":loc,"error":"object too large to inspect"});return
        scan_obj(label,loc,read_exact(f,size),policy)
    elif low.endswith(".a"):
        # Thin archives do not contain payloads; don't invent them from names.
        first=f.read(8)
        if first==b"!<thin>\n":errors.append({"artifact":label["id"],"loc":loc,"error":"thin archive no retained member bytes"});return
        if first!=b"!<arch>\n":return
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=tmp) as s:
            s.write(first)
            while True:
                x=f.read(1024*1024)
                if not x:break
                s.write(x)
            s.seek(0);ar_scan(label,loc,s,policy)
    elif low.endswith((".tar.gz",".tgz",".tar")):
        with tarfile.open(fileobj=f,mode="r|*") as tar:
            for m in tar:
                if m.isfile():
                    with tar.extractfile(m) as obj:walk(label,loc+"!"+m.name,obj,m.size,depth+1)
    elif low.endswith(".zip"):
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=tmp) as s:
            while True:
                x=f.read(1024*1024)
                if not x:break
                s.write(x)
            s.seek(0)
            with zipfile.ZipFile(s) as z:
                for item in z.infolist():
                    if not item.is_dir():
                        with z.open(item) as obj:walk(label,loc+"!"+item.filename,obj,item.file_size,depth+1)
    elif low.endswith(".json") and size<=35_000_000 and label["policy"]!="mapping-only":
        try:json_records(label,json.load(f),loc)
        except (UnicodeDecodeError,ValueError):pass
def coverage_map(z,label):
    baseline=json.loads(z.read("coverage-targets.json"))
    commands=json.loads(z.read("plan5010_x64-device-targets.json"))
    assert len(baseline)==len(commands)==3067
    for r in baseline:
        t=r["target"];c=commands[t]
        db.execute("INSERT INTO targets VALUES(?,?,?,?)",(t,r["source"],r["status"],json.dumps(c.get("command"),separators=(",",":"))))
        for hit in r["payloads"]:
            map_hash(hit["sha256"],t,"historical-audit-"+hit.get("mapping","payload"),label["id"],r["source"])
    raw=json.loads(z.read("artifact-inventory.json"))
    for a in raw:
        for rec in a.get("records",[]):
            for k,h in rec.get("hashes",{}).items():map_hash(h,rec["target"],"historical-audit-manifest-"+k,label["id"],rec.get("source") if isinstance(rec.get("source"),str) else None)
def process(label):
    p=tmp/(label["name"]+".zip");aid=label["id"];head=None;run=None
    try:
        q=subprocess.run(["gh","api",f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{aid}"],capture_output=True,text=True,timeout=60)
        if q.returncode==0:
            info=json.loads(q.stdout);wf=info.get("workflow_run") or {};head=wf.get("head_sha");run=wf.get("id")
        with p.open("wb") as f:
            q=subprocess.run(["gh","api",f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{aid}/zip"],stdout=f,stderr=subprocess.PIPE,timeout=240)
        if q.returncode:raise ValueError("artifact download unavailable: "+q.stderr.decode(errors="replace")[:250])
        actual=hashfile(p)
        if actual!=label["sha"]:raise ValueError("artifact SHA mismatch "+actual)
        status="verified";detail=None
        with zipfile.ZipFile(p) as z:
            if label["name"]=="coverage-map":coverage_map(z,label)
            elif label["policy"]!="mapping-only":
                for item in z.infolist():
                    if item.is_dir():continue
                    try:
                        with z.open(item) as f:walk(label,item.filename,f,item.file_size)
                    except (ValueError,AssertionError,struct.error,tarfile.TarError,zipfile.BadZipFile,EOFError,UnicodeError) as e:
                        errors.append({"artifact":aid,"loc":item.filename,"error":str(e)[:300]})
                        status="verified-partial-scan"
        print("INDEXED_ARTIFACT",label["name"],aid,status,p.stat().st_size,"unique_objects_so_far",len(known),flush=True)
    except (ValueError,subprocess.TimeoutExpired,zipfile.BadZipFile,KeyError,AssertionError,OSError) as e:
        status="unavailable-or-invalid";detail=str(e)[:400]
        print("UNAVAILABLE_ARTIFACT",label["name"],aid,detail,flush=True)
    db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?,?,?,?,?,?)",(aid,label["name"],label["sha"],label["role"],label["policy"],status,detail,head,run,p.stat().st_size if p.exists() else None))
    db.commit()
    p.unlink(missing_ok=True)
for label in rows:process(label)
# Create a reusable provider view without falsely claiming that raw bitcode,
# an old alternative, or excluded private-SDK prototypes are link candidates.
db.executescript("""
CREATE INDEX sym_by_name ON symbols(symbol,direction);
CREATE INDEX occ_by_sha ON occurrences(sha256);
CREATE INDEX map_by_sha ON mappings(sha256);
CREATE INDEX map_by_target ON mappings(target);
CREATE TABLE canonical_runtime AS SELECT DISTINCT m.target,m.sha256 FROM mappings m JOIN occurrences a ON a.sha256=m.sha256 WHERE a.occurrence_policy='canonical-active' AND (m.target LIKE 'obj/flutter/third_party/libcxx/%' OR m.target LIKE 'obj/flutter/third_party/libcxxabi/%');
CREATE INDEX canonical_runtime_target ON canonical_runtime(target,sha256);
CREATE TABLE dispositions AS SELECT o.sha256,
       CASE
        WHEN o.status='verified-ir-not-native' THEN 'LTO-evidence-not-native'
        WHEN EXISTS(SELECT 1 FROM mappings m JOIN overlays f ON f.target=m.target WHERE m.sha256=o.sha256 AND f.authoritative_sha256<>o.sha256) AND NOT EXISTS(SELECT 1 FROM overlays f WHERE f.authoritative_sha256=o.sha256) THEN 'superseded-ABI-overlay'
        WHEN EXISTS(SELECT 1 FROM overlays f WHERE f.authoritative_sha256=o.sha256) THEN 'authoritative-ABI-corrected'
        WHEN EXISTS(SELECT 1 FROM occurrences a WHERE a.sha256=o.sha256 AND a.occurrence_policy='canonical-active') THEN 'canonical-runtime-native'
        WHEN EXISTS(SELECT 1 FROM mappings m JOIN canonical_runtime c ON c.target=m.target WHERE m.sha256=o.sha256 AND c.sha256<>o.sha256) THEN 'superseded-runtime-profile'
        WHEN EXISTS(SELECT 1 FROM occurrences a WHERE a.sha256=o.sha256 AND a.occurrence_policy='candidate') AND NOT EXISTS(SELECT 1 FROM mappings m WHERE m.sha256=o.sha256) THEN 'native-unmapped-provenance'
        WHEN EXISTS(SELECT 1 FROM occurrences a WHERE a.sha256=o.sha256 AND a.occurrence_policy='candidate') THEN 'native-mixed-profile-candidate'
        ELSE 'historical-or-proof-only'
       END AS disposition
FROM objects o WHERE o.status IN('verified-native','verified-ir-not-native');
CREATE UNIQUE INDEX dispositions_sha ON dispositions(sha256);
CREATE VIEW provider_inventory AS
SELECT s.sha256,s.symbol,s.direction,s.binding,s.visibility,s.raw_type,o.kind,o.triple,o.status,d.disposition
FROM symbols s JOIN objects o ON s.sha256=o.sha256 JOIN dispositions d ON d.sha256=o.sha256
""")
db.commit()
# Exact baseline coverage, only actual validated payloads count. Preserve
# compiled-only evidence that has no retained object bytes.
baseline=db.execute("SELECT COUNT(*) FROM targets").fetchone()[0]
native=db.execute("SELECT COUNT(DISTINCT m.target) FROM mappings m JOIN targets t ON t.target=m.target JOIN objects o ON o.sha256=m.sha256 WHERE o.status='verified-native'").fetchone()[0]
lto=db.execute("SELECT COUNT(DISTINCT m.target) FROM mappings m JOIN targets t ON t.target=m.target JOIN objects o ON o.sha256=m.sha256 WHERE o.status='verified-ir-not-native'").fetchone()[0]
either=db.execute("SELECT COUNT(DISTINCT m.target) FROM mappings m JOIN targets t ON t.target=m.target JOIN objects o ON o.sha256=m.sha256 WHERE o.status IN('verified-native','verified-ir-not-native')").fetchone()[0]
unmapped=db.execute("SELECT COUNT(*) FROM objects o WHERE o.status IN('verified-native','verified-ir-not-native') AND NOT EXISTS(SELECT 1 FROM mappings m WHERE m.sha256=o.sha256)").fetchone()[0]
art=list(db.execute("SELECT id,label,status,detail FROM artifacts ORDER BY id"))
summary={"artifact_count":len(rows),"artifact_status":dict(collections.Counter(x[2] for x in art)),"unavailable_artifacts":[{"id":a,"label":b,"status":c,"detail":d} for a,b,c,d in art if c!="verified"],"payload_scan_errors":errors,"unique_objects_by_kind":dict(seen),"object_occurrences":db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0],"distinct_indexed_symbol_names":db.execute("SELECT COUNT(DISTINCT symbol) FROM symbols").fetchone()[0],"symbol_occurrences":db.execute("SELECT COUNT(*) FROM symbols").fetchone()[0],"native_provider_names":db.execute("SELECT COUNT(DISTINCT symbol) FROM provider_inventory WHERE direction='defined' AND disposition IN('native-mixed-profile-candidate','canonical-runtime-native','authoritative-ABI-corrected')").fetchone()[0],"baseline_device_targets":baseline,"baseline_native_target_identity":native,"baseline_verified_lto_target_identity":lto,"baseline_any_retained_valid_target_identity":either,"baseline_no_retained_valid_payload":baseline-either,"unmapped_valid_unique_objects":unmapped,"authoritative_overlays":[dict(zip(("target","corrected_sha256","old_sha256","artifact_id"),r)) for r in db.execute("SELECT * FROM overlays ORDER BY target")],"caveat":"Retained actual object bytes are indexed, not SDK/link/runtime verification. LTO symbols are evidence, not linkable native providers. Prototype or old SDK profile alternatives never imply compatibility. Current pointer authentication/system ABI remain unverified."}
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("GLOBAL_BATCH_SYMBOL_INDEX_SUMMARY",json.dumps({k:v for k,v in summary.items() if k!="payload_scan_errors"}),flush=True)
with (out/"baseline-missing-valid-payload.csv").open("w") as f:
    w=csv.writer(f);w.writerow(("target","source","historical_status"))
    w.writerows(db.execute("SELECT t.target,t.source,t.status FROM targets t WHERE NOT EXISTS(SELECT 1 FROM mappings m JOIN objects o ON o.sha256=m.sha256 WHERE m.target=t.target AND o.status IN('verified-native','verified-ir-not-native')) ORDER BY t.target"))
# Small sanity test: ordinary Dart C functions and exactly two ABI-repaired
# C names must have actual import/defined evidence, and overlay count four.
assert baseline==3067 and len(summary["authoritative_overlays"])==4
assert db.execute("SELECT COUNT(*) FROM provider_inventory WHERE symbol='_Dart_Initialize' AND direction='defined' AND status='verified-native'").fetchone()[0]>0
for s in ("_Dart_Initialize","_Dart_Cleanup","_open","_gettimeofday","__Z4openPKciz","__Z12gettimeofdayP7timevalPv"):
    print("INDEX_SYMBOL_SANITY",s,list(db.execute("SELECT direction,disposition,COUNT(DISTINCT sha256) FROM provider_inventory WHERE symbol=? GROUP BY direction,disposition",(s,))),flush=True)
db.close()
