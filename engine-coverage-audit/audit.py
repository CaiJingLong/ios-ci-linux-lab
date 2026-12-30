"""Read-only path and object inventory; no compiler or linker."""
import collections,concurrent.futures,csv,hashlib,io,json,os,pathlib,re,shlex,struct,subprocess,tarfile,zipfile
root=pathlib.Path.cwd()
out=root/"lab-output/engine-coverage-audit";out.mkdir(parents=True,exist_ok=False)
tmp=pathlib.Path(os.environ["RUNNER_TEMP"])/"engine-coverage-audit";tmp.mkdir()
manifest=json.loads((root/"engine-coverage-audit/input-manifest.json").read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def target_path(s):
    if not isinstance(s,str):return None
    s=s.replace("\\","/")
    m=re.search(r"(?:^|[/!])((?:host[^/!]*\/)?obj\/[^!]+?\.o)$",s)
    if m and ".." not in pathlib.PurePosixPath(m.group(1)).parts:return m.group(1)
    return None
def download(row):
    p=tmp/(row["name"]+".zip")
    subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2","--max-time","240","-H","@-",f"https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{row['id']}/zip","-o",str(p)],input=("Authorization: Bearer "+os.environ["GH_TOKEN"]+"\n").encode(),check=True)
    assert sha(p.read_bytes())==row["sha"],row
    print("VERIFIED_INPUT",row["name"],row["id"],p.stat().st_size,flush=True)
    return p
def kind(b):
    if b[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):return "llvm-bitcode-producer-target-evidence"
    if len(b)<32 or struct.unpack_from("<II",b)!=(0xfeedfacf,0x0100000c):return "not-arm64-macho-relocatable"
    if struct.unpack_from("<I",b,12)[0]!=1:return "arm64-macho-not-relocatable"
    n,sz=struct.unpack_from("<II",b,16);off=32;platform=[]
    for _ in range(n):
        cmd,size=struct.unpack_from("<II",b,off)
        if size<8 or off+size>32+sz:return "malformed-macho"
        if cmd==0x32:platform.append(struct.unpack_from("<II",b,off+8))
        off+=size
    return "macho-ios-arm64-min15" if platform==[(2,0x000f0000)] else "arm64-macho-other-platform-or-minos"
def ar_members(b):
    assert b[:8]==b"!<arch>\n"
    i=8;gnu=b""
    while i<len(b):
        h=b[i:i+60]
        assert len(h)==60 and h[58:60]==bytes([96,10])
        raw=h[:16].decode("ascii").strip();size=int(h[48:58]);start=i+60
        assert start+size<=len(b);payload=b[start:start+size]
        if raw.startswith("#1/"):
            n=int(raw[3:]);name=payload[:n].rstrip(b"\0").decode();payload=payload[n:]
        elif raw=="//":gnu=payload;name="//"
        elif raw.startswith("/") and raw[1:].isdigit():
            offset=int(raw[1:]);end=gnu.find(b"/\n",offset);assert end>=0;name=gnu[offset:end].decode()
        else:name=raw.rstrip("/")
        if name.endswith(".o"):yield name,payload
        i=start+size+(size%2)
def scan(row,p):
    label=row["name"];objects=[];records=[];texts={};jsons=[];archives=[]
    def recurse_json(x,loc):
        if isinstance(x,list):
            for item in x:recurse_json(item,loc)
        elif isinstance(x,dict):
            fields=("target","path","object","target_path","object_path","relative_path","native_path","original_path")
            paths=list(dict.fromkeys(t for t in [target_path(x.get(f)) for f in fields] if t))
            if paths:
                hs={k:v for k,v in x.items() if isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) and "sha" in k.lower() and all(z not in k.lower() for z in ("source","compiler","linker"))}
                for t in paths:
                    rec={"artifact":label,"location":loc,"target":t,"hashes":hs}
                    for f in ("command","source","source_sha256","result","kind","status","origin","profile_audit"):
                        if f in x:rec[f]=x[f]
                    records.append(rec)
            for v in x.values():
                if isinstance(v,(dict,list)):recurse_json(v,loc)
    def add_obj(name,b,container=None):
        objects.append({"artifact":label,"location":name,"target":target_path(name),"sha256":sha(b),"kind":kind(b),"size":len(b),"container":container})
    def walk(name,b,depth=0):
        if depth>3:return
        if name.endswith(".o"):add_obj(name,b)
        elif name.endswith(".a") and b[:8]==b"!<arch>\n":
            members=list(ar_members(b));archives.append({"archive":name,"count":len(members),"sha256":sha(b)})
            for m,content in members:add_obj(name+"!"+m,content,name)
        elif name.endswith((".tar.gz",".tgz",".tar")):
            with tarfile.open(fileobj=io.BytesIO(b),mode="r:*") as t:
                for item in t:
                    if item.isfile():walk(name+"!"+item.name,t.extractfile(item).read(),depth+1)
        elif name.endswith(".zip") and depth<2:
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                for item in z.infolist():
                    if not item.is_dir():walk(name+"!"+item.filename,z.read(item),depth+1)
        elif name.endswith(".json") and len(b)<15_000_000:
            try:
                v=json.loads(b);jsons.append({"name":name,"shape":list(v.keys()) if isinstance(v,dict) else ["list",len(v)] if isinstance(v,list) else str(type(v))})
                recurse_json(v,name)
            except (ValueError,UnicodeDecodeError):pass
        elif name.endswith(("ninja-commands.txt","ninja-target.txt","framework-dependencies.txt","actual-args.gn","skia-verified-objects.txt","ninja.log","ninja.exit","status.txt")) or re.search(r"ninja-dry-\d+\.log$",name):
            texts[name]=b.decode(errors="replace")
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        for item in z.infolist():
            if not item.is_dir():walk(item.filename,z.read(item))
    skia_proof=[]
    if label=="skia581":
        a=next(v for k,v in texts.items() if k.endswith("skia-verified-objects.txt"))
        skia_proof=[line.split(" ",1)[1] for line in a.splitlines() if " " in line]
        assert len(skia_proof)==581
        for obj in objects:
            if "skia-verified-native-objects/" not in obj["location"]:continue
            index,base=pathlib.Path(obj["location"]).name.split("-",1);index=int(index)
            assert index<10 and pathlib.Path(skia_proof[index]).name==base
            obj["target"]=skia_proof[index];obj["mapping"]="producer-manifest-ordinal"
    result={"name":label,"id":row["id"],"sha":row["sha"],"role":row["role"],"zip_members":names,"json_inventory":jsons,"objects":objects,"records":records,"texts":texts,"archive_members":archives,"skia_evidence_targets":skia_proof}
    print("ARTIFACT_SCAN",label,"object_occurrences",len(objects),"explicit_target_records",len(records),"archives",len(archives),"plan_files",list(texts),flush=True)
    return result
# Exact historical script establishes six explicit header-fix output mappings.
producer_script=subprocess.check_output(["curl","-fLsS","--retry","2","https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/ae482c16bf035b528b4a708220dc75f964a1a97a/scripts/linux-engine-gn-port.sh"])
assert hashlib.sha1(f"blob {len(producer_script)}\0".encode()+producer_script).hexdigest()=="9bb4fb18c5b00fc0e4bda6fc0b35a584343cf288"
script_text=producer_script.decode()
header_targets=re.search(r"header_targets=\((.*?)\n    \)",script_text,re.S).group(1).split()
assert len(header_targets)==6 and all(target_path(t)==t for t in header_targets)
(out/"header-fix-producer-targets.json").write_text(json.dumps({"producer_commit":"ae482c16bf035b528b4a708220dc75f964a1a97a","script_blob":"9bb4fb18c5b00fc0e4bda6fc0b35a584343cf288","targets":header_targets},indent=2)+"\n")
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:paths=list(pool.map(download,manifest))
results=[scan(row,p) for row,p in zip(manifest,paths)]
for r,p in zip(results,paths):
    if r["name"] not in ("plan5010_x64","plan5010_arm"):continue
    with zipfile.ZipFile(p) as z:
        assert z.read("header-fixes.exit").decode().strip()=="0"
    for obj in r["objects"]:
        if not obj["location"].startswith("header-fixes/"):continue
        name=pathlib.Path(obj["location"]).name
        matches=[t for t in header_targets if pathlib.Path(t).name==name]
        assert len(matches)==1,(name,matches)
        obj["target"]=matches[0];obj["mapping"]="exact-producer-script-explicit-target-list"
def classify(line):
    try:args=shlex.split(line)
    except ValueError:return {"category":"unparsed-action","line":line[:1000]}
    if not args:return {"category":"empty"}
    comp=any(re.search(r"(?:^|/)(?:clang(?:\+\+)?|gcc|g\+\+|cc|c\+\+)(?:-\d+)?$",a) for a in args[:15])
    if comp and "-c" in args and "-o" in args:
        source=args[args.index("-c")+1] if args.index("-c")+1<len(args) else ""
        target=args[args.index("-o")+1] if args.index("-o")+1<len(args) else ""
        # Clang accepts multiple target flags; last one wins. Historical GN
        # uses --target=arm64-apple-darwin then -target arm64-apple-ios15.0.
        triples=[]
        for i,a in enumerate(args):
            if a.startswith(("--target=","-target=")):triples.append(a.split("=",1)[1])
            elif a in ("--target","-target") and i+1<len(args):triples.append(args[i+1])
        triple=triples[-1] if triples else None
        if triple and "apple-ios" in triple and "arm64" in triple and "simulator" not in triple:cat="device-source-compile"
        elif triple and any(x in triple for x in ("linux","darwin","macos")):cat="host-source-compile"
        elif re.search(r"(?:^|/)host[^/]*/obj/",target):cat="host-source-compile"
        elif not triple and "-arch" not in args and any("/buildtools/linux-" in a and "/clang/bin/" in a for a in args[:15]) and not any("isim-" in a for a in args):cat="host-source-compile"
        else:cat="source-compile-target-unclassified"
        return {"category":cat,"target":(target_path(target) or target) if cat=="device-source-compile" else target,"source":source,"triple":triple,"command":args}
    lower=line.lower()
    if re.search(r"(?:swiftc|swift-frontend|compile_swift|swift_toolchain|\.swift\b|-emit-module)",lower):cat="swift-action"
    elif re.search(r"(?:\bmetallib\b|\bmetal\b|\bimpellerc\b|\.metal\b|shader[_-])",lower):cat="shader-action"
    elif re.search(r"(?:\bllvm-ar\b|\blibtool\b[^\n]*-static|\bar\s+rcs|ar\.py)",lower):cat="archive-action"
    elif re.search(r"(?:\bld64\b|\bld\.lld\b| -dylib\b| -shared\b|link_wrapper\.py| -Wl,)",lower) or (comp and "-o" in args):cat="link-action"
    elif re.search(r"(?:\.framework\b|\bdsymutil\b|\bstrip\b|\blipo\b|\bcodesign\b|copy_bundle|bundle_data)",lower):cat="package-framework-action"
    else:cat="other-generator-or-host-action"
    return {"category":cat,"line":line[:1000]}
def plan_summary(r):
    cmds=[(k,v) for k,v in r["texts"].items() if k.endswith("ninja-commands.txt")];dry=[]
    for k,v in r["texts"].items():
        if not re.search(r"ninja-dry-\d+\.log$",k):continue
        matches=re.findall(r"(?m)^\[(\d+)/(\d+)(?:\s[^]]*)?\]",v)
        if matches:dry.append({"path":k,"progress_lines":len(matches),"last":matches[-1],"max_total":max(int(b) for a,b in matches)})
    attempted=[]
    for k,v in r["texts"].items():
        if not k.endswith("ninja.log"):continue
        matches=re.findall(r"(?m)^\[(\d+)/(\d+)(?:\s[^]]*)?\]",v)
        failures=[line for line in v.splitlines() if "FAILED:" in line or "fatal error:" in line or "ninja: error:" in line or "error:" in line and ("clang:" in line or "ld64" in line)]
        attempted.append({"path":k,"progress_lines":len(matches),"last":matches[-1] if matches else None,"failure_diagnostic_lines":len(failures),"first_failure_lines":failures[:60]})
    if not cmds:return {"name":r["name"],"command_plan_available":False,"dry_runs":dry,"actual_attempt_diagnostics":attempted}
    k,v=min(cmds,key=lambda x:(x[0].count("!"),len(x[0])))
    parsed=[classify(line) for line in v.splitlines() if line.strip()]
    counts=collections.Counter(x["category"] for x in parsed)
    device={x["target"]:x for x in parsed if x["category"]=="device-source-compile"}
    host={x["target"]:x for x in parsed if x["category"]=="host-source-compile"}
    with (out/(r["name"]+"-all-command-classification.csv")).open("w") as f:
        w=csv.DictWriter(f,fieldnames=["category","target","source","triple","line"],extrasaction="ignore");w.writeheader();w.writerows(parsed)
    return {"name":r["name"],"path":k,"command_plan_available":True,"command_lines":len(parsed),"category_counts":dict(counts),"device_target_count":len(device),"distinct_device_source_count":len(set(x["source"] for x in device.values())),"host_target_count":len(host),"distinct_host_source_count":len(set(x["source"] for x in host.values())),"duplicate_device_command_target_occurrences":counts["device-source-compile"]-len(device),"device_targets":device,"dry_runs":dry,"actual_attempt_diagnostics":attempted}
plans=[plan_summary(r) for r in results if r["name"] in ("plan5010_x64","plan5010_arm","prior_plan_x64","older5085_x64")]
base=next(p for p in plans if p["name"]=="plan5010_x64")
for p in plans: print("PLAN_CLASSIFICATION",p["name"],p.get("category_counts"),p.get("device_target_count"),flush=True)
assert base["command_plan_available"] and base["device_target_count"]>0
for p in plans:
    print("PLAN",json.dumps({k:v for k,v in p.items() if k!="device_targets"}),flush=True)
    if p.get("command_plan_available"):(out/(p["name"]+"-device-targets.json")).write_text(json.dumps(p["device_targets"],indent=2)+"\n")
base_targets=base["device_targets"]
hash_mapping=collections.defaultdict(set);record_by_target=collections.defaultdict(list)
for r in results:
    for rec in r["records"]:
        record_by_target[rec["target"]].append(rec)
        for h in rec["hashes"].values():hash_mapping[h].add(rec["target"])
    for obj in r["objects"]:
        if obj["target"]:hash_mapping[obj["sha256"]].add(obj["target"])
coverage=collections.defaultdict(list);artifact_summary=[]
for r in results:
    mapped=set();matched=set();unmapped=0;unmatched_plan=0;native_matched=set();bitcode_matched=set();not_valid=0
    for obj in r["objects"]:
        if obj["kind"] not in ("macho-ios-arm64-min15","llvm-bitcode-producer-target-evidence"):
            not_valid+=1;continue
        target=obj["target"];method=obj.get("mapping","explicit-carried-target-path")
        candidates=hash_mapping.get(obj["sha256"],set())
        if not target and len(candidates)==1:
            target=next(iter(candidates));method="exact-object-sha-to-unique-producer-target"
        if not target:unmapped+=1;continue
        mapped.add(target)
        if target not in base_targets:unmatched_plan+=1;continue
        matched.add(target)
        if obj["kind"]=="macho-ios-arm64-min15":native_matched.add(target)
        else:bitcode_matched.add(target)
        coverage[target].append({**obj,"target":target,"mapping":method})
    proof=set(r["skia_evidence_targets"])
    info={"artifact":r["name"],"id":r["id"],"role":r["role"],"object_occurrences":len(r["objects"]),"mapped_unique_target_paths":len(mapped),"matched_baseline_unique_targets":len(matched),"matched_native_unique_targets":len(native_matched),"matched_bitcode_unique_targets":len(bitcode_matched),"unmapped_object_occurrences":unmapped,"mapped_not_in_baseline_occurrences":unmatched_plan,"non_device_or_non_relocatable_occurrences":not_valid,"verified_skia_evidence_targets":len(proof),"skia_proof_targets_in_baseline":len(proof&set(base_targets)),"matched_targets":sorted(matched),"mapped_not_in_baseline":sorted(mapped-set(base_targets))}
    artifact_summary.append(info)
    print("COVERAGE_ARTIFACT",json.dumps({k:v for k,v in info.items() if k not in ("matched_targets","mapped_not_in_baseline")}),flush=True)
def canonical(args):
    if not isinstance(args,list):return None
    output=[]
    for a in args:
        if not isinstance(a,str):return None
        a=re.sub(r"/[^\s]*?/source/engine/src","<ENGINE_SRC>",a)
        a=re.sub(r"/[^\s]*?/isim-0\.36\.0-linux-x86_64/sdk","<COMPAT_SDK>",a)
        a=re.sub(r"linux-(?:x64|arm64)/clang/bin/clang","linux-HOST/clang/bin/clang",a)
        output.append(a)
    return output
baseline=set();retained_native=set();retained_bitcode=set();rows=[]
skia_proof=set(next(r for r in results if r["name"]=="skia581")["skia_evidence_targets"])
for target,cmd in sorted(base_targets.items()):
    hits=coverage.get(target,[])
    direct=[h for h in hits if h["artifact"]=="plan5010_x64"]
    if direct:baseline.add(target)
    if any(h["kind"]=="macho-ios-arm64-min15" for h in hits):retained_native.add(target)
    if any(h["kind"]=="llvm-bitcode-producer-target-evidence" for h in hits):retained_bitcode.add(target)
    flag_matches=[]
    for rec in record_by_target.get(target,[]):
        if canonical(rec.get("command")) is not None and canonical(rec["command"])==canonical(cmd["command"]):flag_matches.append(rec["artifact"])
    if direct:status="retained-same-historical-plan-profile-not-final"
    elif hits:status="retained-target-identity-profile-revalidation"
    elif target in skia_proof:status="compiled-evidence-only-payload-not-retained"
    else:status="missing-retained-target-evidence"
    rows.append({"target":target,"source":cmd["source"],"status":status,"native_occurrences":sum(h["kind"]=="macho-ios-arm64-min15" for h in hits),"bitcode_occurrences":sum(h["kind"]=="llvm-bitcode-producer-target-evidence" for h in hits),"artifact_names":sorted(set(h["artifact"] for h in hits)),"normalized_flag_matches":sorted(set(flag_matches)),"payloads":hits})
counts=collections.Counter(r["status"] for r in rows);groups=collections.defaultdict(collections.Counter)
for r in rows:
    p=r["target"].split("/")
    group="/".join(p[:4] if len(p)>4 and p[2]=="third_party" else p[:3])
    groups[group][r["status"]]+=1
summary={"engine_revision":"95122026668d749d712dbdb069255e7385e5029f","baseline_plan":"plan5010_x64","baseline_device_targets":len(base_targets),"artifact_status_counts":dict(counts),"unique_retained_native_targets":len(retained_native),"unique_retained_bitcode_targets":len(retained_bitcode),"native_bitcode_overlap":len(retained_native&retained_bitcode),"same_historical_profile_targets":len(baseline),"groups":{k:dict(v) for k,v in sorted(groups.items())},"caveat":"Target identity and retained native bytes are evidence, not final SDK or coherent link; a planned step is not completed compilation."}
(out/"coverage-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"coverage-targets.json").write_text(json.dumps(rows,indent=2)+"\n")
with (out/"coverage-targets.csv").open("w") as f:
    keys=["target","source","status","native_occurrences","bitcode_occurrences","artifact_names","normalized_flag_matches"]
    w=csv.DictWriter(f,fieldnames=keys,extrasaction="ignore");w.writeheader();w.writerows(rows)
(out/"artifact-summary.json").write_text(json.dumps(artifact_summary,indent=2)+"\n")
(out/"artifact-inventory.json").write_text(json.dumps([{k:v for k,v in r.items() if k!="texts"} for r in results],indent=2)+"\n")
(out/"plan-summary.json").write_text(json.dumps([{k:v for k,v in p.items() if k!="device_targets"} for p in plans],indent=2)+"\n")
print("COVERAGE_SUMMARY",json.dumps(summary),flush=True)
for g in ("expat","flatbuffers","zlib","libpng"):
    candidate=[r for r in rows if "/third_party/"+g+"/" in r["target"] and r["status"]=="missing-retained-target-evidence"]
    print("NEXT_SMALL_SOURCE_GROUP",g,len(candidate),json.dumps([{"target":r["target"],"source":r["source"]} for r in candidate]),flush=True)
    (out/("next-"+g+"-targets.json")).write_text(json.dumps([base_targets[r["target"]] for r in candidate],indent=2)+"\n")
