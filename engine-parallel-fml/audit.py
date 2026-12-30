"""Read-only batch provenance scan; never builds a source object or system library."""
import collections,concurrent.futures,gzip,hashlib,io,json,os,pathlib,re,shlex,struct,subprocess,tarfile,zipfile
root=pathlib.Path.cwd();temp=pathlib.Path(os.environ["RUNNER_TEMP"]);out=root/"lab-output/parallel-fml";out.mkdir(parents=True)
inputs=json.loads((root/"engine-parallel-fml/inputs.json").read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def download(row):
    p=temp/("fml-"+row["name"]+".zip")
    subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2","--max-time","240","-H","@-",f"https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{row['id']}/zip","-o",str(p)],input=("Authorization: Bearer "+os.environ["GH_TOKEN"]+"\n").encode(),check=True)
    assert sha(p.read_bytes())==row["sha"],row
    print("VERIFIED_EXACT_ARTIFACT",row["name"],row["id"],p.stat().st_size,flush=True)
    return p
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:paths=list(pool.map(download,inputs))
byname={r["name"]:p for r,p in zip(inputs,paths)}
with zipfile.ZipFile(byname["integration249"]) as z:
    final=z.read("runtime-tonic-dart-libcxx.undefined.txt").decode().splitlines()
    report=json.loads(z.read("runtime-integration-audit.json"))
    assert len(final)==249 and len(set(final))==249
    loaded=z.read("runtime-tonic-dart-libcxx.why-load.txt").decode().splitlines()
    assert len(loaded)==359
    assert report["stages"][-1]["unresolved_count"]==249 and report["stages"][-1]["loaded_count"]==359
    dartpaths=json.loads(z.read("dart-member-paths.json"))
keys=("LogMessage","TaskQueueId","TraceSetTimelineEventHandler","TraceSetTimelineMicrosSource","TimePoint")
wanted=sorted(s for s in final if any(k in s for k in keys))
assert len(wanted)==7,wanted
print("EXACT_FML_UNRESOLVED",json.dumps(wanted),flush=True)
(out/"exact-final249-fml7.json").write_text(json.dumps({"symbols":wanted,"loaded_members":loaded,"source_report":report["stages"][-1]},indent=2)+"\n")
# Historical exact target identity provenance from full coverage report.
with zipfile.ZipFile(byname["coverage"]) as z:
    coverage=json.loads(z.read("coverage-targets.json"))
cov_by_sha=collections.defaultdict(list)
for r in coverage:
    for x in r.get("payloads",[]):
        h=x.get("sha256")
        if h:cov_by_sha[h].append({"target":r["target"],"source":r["source"],"status":r["status"],"normalized_flag_matches":r["normalized_flag_matches"],"artifact":x.get("artifact"),"location":x.get("location")})
# Actual pinned source definitions and exact historical GN compilation commands.
sources={"logging.cc":["LogMessage::LogMessage","LogMessage::~LogMessage","bool ShouldCreateLogMessage("],"message_loop_task_queues.cc":["TaskQueueId::kUnmerged ="],"trace_event.cc":["void TraceSetTimelineEventHandler(","void TraceSetTimelineMicrosSource("],"time/time_point.cc":["void TimePoint::SetClockSource("]}
src=temp/"flutter"/"engine/src/flutter/fml"
source_evidence={}
for fn,patterns in sources.items():
    p=src/fn;b=p.read_bytes();s=b.decode().splitlines()
    matches=[{"line":i+1,"text":line} for i,line in enumerate(s) if any(x in line for x in patterns)]
    assert all(any(x in line for line in s) for x in patterns)
    source_evidence[fn]={"sha256":sha(b),"lines":matches,"original_gn_commands":[]}
with zipfile.ZipFile(byname["plan5010_x64"]) as z:
    for line in z.read("ninja-commands.txt").decode().splitlines():
        try:a=shlex.split(line)
        except ValueError:continue
        if "-c" not in a or "-o" not in a:continue
        source=a[a.index("-c")+1];target=a[a.index("-o")+1]
        for fn,val in source_evidence.items():
            if source.endswith("/flutter/fml/"+fn) and target.startswith("obj/flutter/fml/"):
                triples=[v.split("=",1)[1] for v in a if v.startswith("--target=")]+[a[i+1] for i,v in enumerate(a) if v=="-target"]
                if triples and triples[-1]=="arm64-apple-ios15.0":
                    val["original_gn_commands"].append({"target":target,"command":a})
assert all(v["original_gn_commands"] for v in source_evidence.values())
(out/"actual-provider-source-commands.json").write_text(json.dumps(source_evidence,indent=2)+"\n")
print("ORIGINAL_SOURCE_PROVIDER_TARGETS",json.dumps({k:[v["target"] for v in x["original_gn_commands"]] for k,x in source_evidence.items()}),flush=True)
def ar_members(b):
    assert b[:8]==b"!<arch>\n";i=8;gnu=b""
    while i<len(b):
        h=b[i:i+60];assert len(h)==60 and h[58:60]==bytes([96,10])
        raw=h[:16].decode("ascii").strip();size=int(h[48:58]);start=i+60;assert start+size<=len(b)
        payload=b[start:start+size]
        if raw.startswith("#1/"):
            n=int(raw[3:]);name=payload[:n].rstrip(b"\0").decode();payload=payload[n:]
        elif raw=="//":gnu=payload;name="//"
        elif raw.startswith("/") and raw[1:].isdigit():
            offset=int(raw[1:]);end=gnu.find(b"/\n",offset);assert end>=0;name=gnu[offset:end].decode()
        else:name=raw.rstrip("/")
        if name.endswith(".o"):yield name,payload
        i=start+size+(size%2)
index={};payload_hits=collections.defaultdict(list);perartifact=collections.defaultdict(collections.Counter)
nm=temp/"clang/bin/llvm-nm"
def native_defs(b):
    if len(b)<32 or struct.unpack_from("<II",b)!=(0xfeedfacf,0x0100000c) or struct.unpack_from("<I",b,12)[0]!=1:return None
    n,sz=struct.unpack_from("<II",b,16);off=32;versions=[];tables=[]
    for _ in range(n):
        c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        if c==2:tables.append(struct.unpack_from("<IIII",b,off+8))
        off+=s
    if versions!=[(2,0xf0000)]:return None
    if not tables:return {}
    assert len(tables)==1
    symoff,nsyms,stroff,strsize=tables[0];assert symoff+nsyms*16<=len(b) and stroff+strsize<=len(b)
    definitions={}
    for i in range(nsyms):
        strx,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+i*16)
        if typ&0xe0 or not typ&1 or (typ&0xe) not in (2,0xe):continue
        start=stroff+strx;end=b.find(b"\0",start,stroff+strsize);assert end>=start
        name=b[start:end].decode(errors="strict")
        definitions[name]={"n_type":typ,"n_desc":desc,"weak":bool(desc&0x80),"private_external":bool(typ&0x10)}
    return definitions
scratch=temp/"fml-scan-one.bc"
def scan_obj(artifact,location,b):
    h=sha(b)
    if h not in index:
        d=native_defs(b)
        if d is not None:kind="native-arm64-iphoneos15"
        elif b[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):
            kind="raw-llvm-bitcode"
            scratch.write_bytes(b)
            q=subprocess.run([str(nm),"--defined-only","--extern-only","--format=posix",str(scratch)],capture_output=True,text=True)
            assert q.returncode==0,(location,q.stderr)
            d={l.split()[0]:{"nm_type":l.split()[1]} for l in q.stdout.splitlines() if len(l.split())>=2}
        else:kind="other";d={}
        # Preserve full unique definitions per object, raw vs native explicit.
        index[h]={"kind":kind,"size":len(b),"definitions":d}
    rec=index[h];perartifact[artifact][rec["kind"]]+=1
    relevant={k:v for k,v in rec["definitions"].items() if k in wanted}
    payload_hits[h].append({"artifact":artifact,"location":location})
def walk(artifact,name,b,depth=0):
    if depth>5:return
    if name.endswith(".o"):scan_obj(artifact,name,b)
    elif name.endswith(".a") and b[:8]==b"!<arch>\n":
        for member,payload in ar_members(b):scan_obj(artifact,name+"!"+member,payload)
    elif name.endswith((".tar.gz",".tgz",".tar")):
        with tarfile.open(fileobj=io.BytesIO(b),mode="r:*") as t:
            for f in t:
                if f.isfile() and f.name.endswith((".o",".a",".tar.gz",".tgz",".zip")):walk(artifact,name+"!"+f.name,t.extractfile(f).read(),depth+1)
    elif name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for f in z.infolist():
                if not f.is_dir() and f.filename.endswith((".o",".a",".tar.gz",".tgz",".zip")):walk(artifact,name+"!"+f.filename,z.read(f),depth+1)
for row,p in zip(inputs,paths):
    with zipfile.ZipFile(p) as z:
        for f in z.infolist():
            if not f.is_dir() and f.filename.endswith((".o",".a",".tar.gz",".tgz",".zip")):walk(row["name"],f.filename,z.read(f))
    print("BATCH_INDEXED",row["name"],dict(perartifact[row["name"]]),flush=True)
# Determine exact final input object loaded status by archive and basename,
# with Dart ordinal basename mapped through final report's genuine member manifest.
loaded_by_archive=collections.defaultdict(set)
for m in loaded:
    a,name=m.split("(",1);loaded_by_archive[pathlib.Path(a).name].add(name[:-1])
loaded_dart={dartpaths[m]["sha256"] for m in loaded_by_archive["libDart534Historical.a"] if m in dartpaths}
expected_loaded_archive={"flutter_runtime18":"libFlutterRuntime18.a","tonic22":"libFlutterTonicDeviceStage.a","runtime_active70":"libFlutterLibcxxCompatibleIOS70.a"}
loaded_hashes=set(loaded_dart)
for h,occ in payload_hits.items():
    for x in occ:
        if x["artifact"] in expected_loaded_archive and pathlib.Path(x["location"].split("!")[-1]).name in loaded_by_archive[expected_loaded_archive[x["artifact"]]]:loaded_hashes.add(h)
candidates=[]
for h,r in index.items():
    for symbol in wanted:
        if symbol in r["definitions"]:
            candidates.append({"symbol":symbol,"sha256":h,"kind":r["kind"],"definition":r["definitions"][symbol],"occurrences":payload_hits[h],"coverage_provenance":cov_by_sha.get(h,[]),"loaded_final249":h in loaded_hashes})
result={"exact_symbols":wanted,"all_unique_object_payloads":len(index),"all_candidate_definitions":candidates,"all_relevant_artifacts":inputs,"actual_planned_provider_source":source_evidence,"native_payload_count":sum(x["kind"]=="native-arm64-iphoneos15" for x in index.values()),"bitcode_payload_count":sum(x["kind"]=="raw-llvm-bitcode" for x in index.values()),"candidate_counts":{s:{"native":sum(x["symbol"]==s and x["kind"]=="native-arm64-iphoneos15" for x in candidates),"raw_bitcode":sum(x["symbol"]==s and x["kind"]=="raw-llvm-bitcode" for x in candidates),"loaded_exact":sum(x["symbol"]==s and x["loaded_final249"] for x in candidates)} for s in wanted},"note":"Historical FML profile may differ from current runtime. Object symbol availability alone does not prove coherent or final system link."}
(out/"batch-provider-report.json").write_text(json.dumps(result,indent=2)+"\n")
(out/"scanned-artifact-counts.json").write_text(json.dumps({k:dict(v) for k,v in perartifact.items()},indent=2)+"\n")
with gzip.open(out/"all-definitions-index.json.gz","wt") as f:json.dump({h:{**x,"occurrences":payload_hits[h]} for h,x in index.items()},f,separators=(",",":"))
print("FML_BATCH_RESULT",json.dumps({k:v for k,v in result.items() if k in ("all_unique_object_payloads","native_payload_count","bitcode_payload_count","candidate_counts")}),flush=True)
for c in candidates:
    print("FML_PROVIDER",c["symbol"],c["kind"],c["sha256"],json.dumps(c["occurrences"][:4]),json.dumps(c["coverage_provenance"][:2]),"already_loaded",c["loaded_final249"],flush=True)
