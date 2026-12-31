#!/usr/bin/env python3
"""Strict original-order partial Engine link diagnostic, no SDK or fake source object.
Native-only profile and retained raw IR LTO profile are distinct; neither is full Engine."""
import collections as C,hashlib,io,json,os,pathlib,posixpath,re,sqlite3,struct,subprocess,sys,tarfile,tempfile,zipfile
ROOT,OUT,TOOLS=map(pathlib.Path,sys.argv[1:]); ROOT.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
REPO="CaiJingLong/ios-ci-linux-lab";assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
sha=lambda b:hashlib.sha256(b).hexdigest()
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
write=lambda p,x:p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
load=lambda p:json.loads(p.read_text())
downloaded=0;inputs={}
def fetch(id,digest,expected_size=None,run=None,head=None):
    global downloaded
    assert re.fullmatch("[0-9a-f]{64}",digest)
    if id in inputs:
        assert inputs[id]["digest"]=="sha256:"+digest
        return ROOT/f"{id}.zip"
    api=f"repos/{REPO}/actions/artifacts/{id}"
    m=json.loads(subprocess.check_output(["gh","api",api],timeout=60))
    assert m["id"]==id and not m["expired"] and m["digest"]=="sha256:"+digest
    if expected_size is not None:assert m["size_in_bytes"]==expected_size
    if run is not None:assert m["workflow_run"]["id"]==run
    if head is not None:assert m["workflow_run"]["head_sha"]==head
    assert downloaded+m["size_in_bytes"]<=600_000_000,(downloaded,id,m["size_in_bytes"])
    p=ROOT/f"{id}.zip"
    with p.open("wb") as f:subprocess.run(["gh","api",api+"/zip"],stdout=f,check=True,timeout=240)
    assert p.stat().st_size==m["size_in_bytes"] and fh(p)==digest
    downloaded+=m["size_in_bytes"];inputs[id]=m
    print("VERIFIED_READ_ONLY_INPUT",id,m["size_in_bytes"],"total",downloaded,flush=True)
    return p
index=fetch(18295300536,"2913fa5480d02d408b36bed86c0d89fadd0857a37c0e85907af957e1accb782f",19651469,52880784419,"bde83e4c33dcdfd26c239a2a9c34faa13909e82c")
with zipfile.ZipFile(index) as z:
    (ROOT/"index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
    rows=json.loads(z.read("link-required-map.json"));fl=json.loads(z.read("real-solink-filelist.json"));archives=json.loads(z.read("original-link-archives.json"))
assert len(rows)==3077 and len(fl["ordered_explicit_inputs"])==3005 and len(archives)==6
norm=posixpath.normpath; archive_keys={norm(p):p for p in archives}
expanded=[]
for i,x in enumerate(fl["ordered_explicit_inputs"]):
    x=norm(x)
    if x in archive_keys:
        for j,m in enumerate(archives[archive_keys[x]]["ordered_members"]):expanded.append((norm(m),i,x,j))
    else:expanded.append((x,i,None,None))
assert expanded==[(r["target"],r["filelist_order"],r["archive"],r["archive_member_order"]) for r in rows]
db=sqlite3.connect((ROOT/"index.sqlite").resolve().as_uri()+"?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
obj={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects")}
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
lower=fetch(18320513967,"1c7ace9ff8c559be32c0feb041100722d45105e97853998301358b228fbc7990",3854318,52945485386,"8b9cab2aaa776df4bebac2ea2cfb0abe531a0f7b")
with zipfile.ZipFile(lower) as z:
    lr=json.loads(z.read("lowering-results.json"));ls=json.loads(z.read("summary.json"));delta=json.loads(z.read("closure-delta.json"))
    bundle=z.read("lowered-native.tar.gz")
assert sha(bundle)==ls["native_payload_sha256"]=="4e1c76d699188a652a80b2f4b506a351da99b692de2dbe15e4005ee4c1fb362a"
assert ls["native_lowering_succeeded"]==64 and ls["actual_old_potential_names_resolved"]==143 and ls["ir_to_native_missing_definition_target_count"]==13
native={};rawir={};missing=[];excluded=[]
for r in rows:
    t=r["target"];a=r["active_native_sha256"]
    if len(a)==1:native[t]=a[0]
    elif r["status"]=="native-inactive-original-exact":native[t]=r["native_sha256"][0]
    elif not r["native_sha256"] and r["ir_sha256"]:
        assert lr[t]["ir_sha256"] in r["ir_sha256"]
        native[t]=lr[t]["native_sha256"];rawir[t]=lr[t]["ir_sha256"]
    elif r["native_sha256"]:excluded.append({"target":t,"status":r["status"],"candidate_hashes":r["native_sha256"]})
    else:missing.append({"target":t,"status":r["status"],"source":r["source"]})
assert len(native)==3017 and len(rawir)==64 and len(missing)==57 and len(excluded)==3
original_native={h for t,h in native.items() if t not in rawir}
original_want=original_native|set(rawir.values())
lower_want={native[t] for t in rawir};assert len(lower_want)==64
blob=ROOT/"objects";blob.mkdir()
stored={};provenance={}
def native_macho(b):
    assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
    n,size=struct.unpack_from("<II",b,16);p=32;platforms=[]
    for _ in range(n):
        cmd,span=struct.unpack_from("<II",b,p);assert span>=8 and p+span<=32+size<=len(b)
        if cmd==0x32:platforms.append(struct.unpack_from("<II",b,p+8))
        p+=span
    assert platforms==[(2,0xf0000)]
def save(h,b,aid,loc,kind):
    assert sha(b)==h
    if kind=="native":native_macho(b)
    else:assert b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
    if h in stored:return
    p=blob/(h+(".o" if kind=="native" else ".bc"));p.write_bytes(b);assert fh(p)==h
    stored[h]=p;provenance[h]={"artifact":aid,"location":loc,"kind":kind,"bytes":len(b)}
with tarfile.open(fileobj=io.BytesIO(bundle),mode="r:gz") as tf:
    for m in tf:
        h=pathlib.Path(m.name).stem;assert m.isfile() and m.name==f"objects/{h}.o" and h in lower_want
        save(h,tf.extractfile(m).read(),18320513967,m.name,"native")
assert lower_want<=set(stored)
# Existing independent retention receipt: essential shards only; optional IR
# shards intentionally not downloaded. Includes all 64 exact raw IRs.
receipt=load(pathlib.Path("engine-strict-partial-link-3020/retention-inputs.json"))
for s in receipt:
    aid=s["id"];p=fetch(aid,s["zip_sha256"],s["zip_bytes"],s.get("run"),s.get("head"))
    with zipfile.ZipFile(p) as z:
        v=json.loads(z.read("bundle-verification.json"));assert v["bundle_sha256"]==s["bundle_sha256"]
        with z.open("verified-retained-link-inputs.tar.gz") as src,tempfile.NamedTemporaryFile(dir=ROOT) as f:
            while b:=src.read(1<<20):f.write(b)
            f.flush(); tar=pathlib.Path(f.name);assert fh(tar)==s["bundle_sha256"]
            with tarfile.open(tar,"r:gz") as tf:
                for m in tf:
                    assert m.isfile()
                    if m.name=="retained-manifest.json":
                        mf=json.load(tf.extractfile(m));assert mf["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
                        continue
                    h=pathlib.Path(m.name).stem
                    if h not in original_want or h in stored:continue
                    assert m.name==f"objects/{h}"+(".o" if obj[h]["status"]=="verified-native" else ".bc")
                    b=tf.extractfile(m).read();assert len(b)==obj[h]["bytes"]
                    save(h,b,aid,m.name,"native" if obj[h]["status"]=="verified-native" else "ir")
    p.unlink()
    print("REHYDRATE_ESSENTIAL",aid,"original_remaining",len(original_want-set(stored)),flush=True)
assert set(rawir.values())<=set(stored)
# Exact source occurrence fallback for remaining native objects, chosen
# deterministically by verified artifact size and real hash coverage; this
# does not execute or retain any unrelated artifact contents.
remaining=original_want-set(stored)
oc=C.defaultdict(dict)
allowed={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
for row in db.execute("SELECT * FROM occurrences"):
    h,aid,loc=row["sha256"],row["artifact_id"],row["location"]
    a=arts[aid]
    if h in remaining and a["status"]=="verified" and a["policy"] in allowed and a["bytes"] and a["zip_sha256"]:
        oc[aid].setdefault(h,[]).append(loc)
def read_exact(f,n):
    b=f.read(n);assert len(b)==n;return b
def scan(aid,loc,f,size,want,depth=0):
    if depth>4:return
    low=loc.lower()
    if low.endswith(".o"):
        if size>512_000_000:return
        b=read_exact(f,size); h=sha(b)
        if h in want and h not in stored:
            assert loc in oc[aid][h] and len(b)==obj[h]["bytes"]
            save(h,b,aid,loc,"native" if obj[h]["status"]=="verified-native" else "ir")
    elif low.endswith(".a"):
        if read_exact(f,8)!=b"!<arch>\n":return
        gnu=b""
        while h:=f.read(60):
            assert len(h)==60 and h[-2:]==b"\x60\n"
            raw=h[:16].decode("ascii").strip();n=int(h[48:58]);b=read_exact(f,n)
            if n%2: read_exact(f,1)
            if raw.startswith("#1/"):
                l=int(raw[3:]);name=b[:l].rstrip(b"\0").decode();b=b[l:]
            elif raw=="//":gnu=b;continue
            elif raw.startswith("/") and raw[1:].isdigit():
                off=int(raw[1:]);end=gnu.find(b"/\n",off);assert end>=0;name=gnu[off:end].decode()
            else:name=raw.rstrip("/")
            if name.endswith(".o"):scan(aid,loc+"!"+name,io.BytesIO(b),len(b),want,depth+1)
    elif low.endswith((".tar.gz",".tgz",".tar")):
        with tarfile.open(fileobj=f,mode="r|*") as tf:
            for m in tf:
                if m.isfile() and m.name.lower().endswith((".o",".a",".tar.gz",".tgz",".tar",".zip")):
                    with tf.extractfile(m) as q:scan(aid,loc+"!"+m.name,q,m.size,want,depth+1)
    elif low.endswith(".zip"):
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=ROOT) as q:
            while b:=f.read(1<<20):q.write(b)
            q.seek(0)
            with zipfile.ZipFile(q) as z:
                for m in z.infolist():
                    if not m.is_dir() and m.filename.lower().endswith((".o",".a",".tar.gz",".tgz",".tar",".zip")):
                        with z.open(m) as rr:scan(aid,loc+"!"+m.filename,rr,m.file_size,want,depth+1)
while remaining:
    options=[(arts[aid]["bytes"]/len(set(hs)&remaining),arts[aid]["bytes"],aid) for aid,hs in oc.items() if set(hs)&remaining]
    assert options,("missing exact occurrence",len(remaining),sorted(remaining)[:15])
    _,_,aid=min(options); a=arts[aid];want=set(oc[aid])&remaining
    p=fetch(aid,a["zip_sha256"],a["bytes"],a["run_id"],a["head_sha"])
    roots={loc.split("!",1)[0] for h in want for loc in oc[aid][h]}
    with zipfile.ZipFile(p) as z:
        for n in sorted(roots):
            m=z.getinfo(n)
            with z.open(m) as f:scan(aid,n,f,m.file_size,want)
    assert want<=set(stored),("verified occurrence extraction failed",aid,sorted(want-set(stored))[:10])
    remaining-=want;p.unlink()
    print("REHYDRATE_EXACT_OCCURRENCES",aid,len(want),"remaining",len(remaining),flush=True)
assert original_want|lower_want<=set(stored)
write(OUT/"selected-inputs.json",{"target_order":[{"target":r["target"],"archive":r["archive"],"native_sha256":native.get(r["target"]),"raw_ir_sha256":rawir.get(r["target"])} for r in rows],"missing":missing,"excluded":excluded,"payload_provenance":provenance,
"non_lto_lost_ir_definitions":[{"target":t,"missing":v["missing_ir_definitions"]} for t,v in lr.items() if v["missing_ir_definitions"]]})
# Reconstruct two distinct partial profiles from the genuine exact order.
ar=TOOLS/"llvm-ar";ld=TOOLS/"ld64.lld"
version=subprocess.check_output([str(ld),"--version"],text=True);print("PINNED_LINKER",version.strip(),flush=True)
def layout(name,use_raw):
    root=ROOT/name;root.mkdir()
    for t,h in native.items():
        if use_raw and t in rawir:h=rawir[t]
        p=root/t;assert not p.exists() and ".." not in pathlib.PurePosixPath(t).parts and not t.startswith("/")
        p.parent.mkdir(parents=True,exist_ok=True);os.link(stored[h],p)
    for a,key in archive_keys.items():
        members=[norm(x) for x in archives[key]["ordered_members"]]
        assert all(t in native for t in members),a
        p=root/a;p.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run([str(ar),"--format=darwin","rcsD",str(p),*[str(root/m) for m in members]],check=True,timeout=90)
        got=subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()
        assert got==[pathlib.Path(m).name for m in members],(a,got,members)
    files=[str(root/norm(x)) for x in fl["ordered_explicit_inputs"] if norm(x) in archive_keys or norm(x) in native]
    assert len(files)==2945,len(files) # 3005 slots minus 57 missing/3 excluded, archives all present
    rf=root/"ordered-filelist.txt";rf.write_text("\n".join(files)+"\n")
    return root,rf
nroot,nfile=layout("native-profile",False)
lroot,lfile=layout("raw-ir-profile",True)
# Authoritative public exact metadata only, not any SDK/system binaries.
closure=fetch(18320198957,"140190cd5c5cf8eec3773b585a0d84fdf1bb89293c825e7ed57a4f14171d8bd4",970008,52945070215,"23f6f4e732ddabc7feebf18eeb48508730accb17")
with zipfile.ZipFile(closure) as z: prior=json.loads(z.read("whole-native-eager-unresolved.json"))
want=({x["symbol"] for x in prior}-set(delta["resolved"]))|set(delta["introduced"])
assert len(want)==758
obs=C.defaultdict(list)
for mode,aid,dg in [("release",18290682046,"eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21"),("profile",18291132841,"037467e67e04cea312f1cb31072c0d36c290dbc2aeac72abb50fa18c38c2a3aa"),("debug",18290673832,"899e96b832be8e39e7111f6672d98286a19759920742379a61343510e65808b9")]:
    p=fetch(aid,dg)
    with zipfile.ZipFile(p) as z: data=json.loads(z.read("public-import-contract.json"))
    assert data["engine"]=="95122026668d749d712dbdb069255e7385e5029f" and len(data["records"])==2
    for variant,r in data["records"].items():
        assert all(x["platform"]==2 and x["minimum"]==0xf0000 for x in r["platform"])
        for s in want:
            for e in r["observed_imports"].get(s,[]):
                libs=[l for l in r["load_dylibs"] if l["install_name"]==e["install_name"] and l["ordinal"]==e["ordinal"]]
                obs[s].append({"mode":mode,"variant":variant,"binary":r["binary_sha256"],"observation":e,"library":libs[0] if len(libs)==1 else None})
groups={};rejected={}
for s,rr in obs.items():
    # A symbol is admitted only if every observation is strongly imported
    # from one ordinary actual dylib with an identical version contract,
    # and it occurred in both normal and extension-safe variants of at least one mode.
    if any(x["observation"]["weak_reference"] or not x["library"] or x["library"]["load_command"]!="0xc" for x in rr):rejected[s]="weak or not ordinary dylib";continue
    contracts={(x["library"]["install_name"],x["library"]["current_version"],x["library"]["compatibility_version"]) for x in rr}
    if len(contracts)!=1:rejected[s]="provider/version ambiguity";continue
    if not any(len({x["variant"] for x in rr if x["mode"]==m})==2 for m in ("release","profile","debug")):rejected[s]="not in both true variants of any mode";continue
    install,current,compat=next(iter(contracts))
    if not install.startswith(("/usr/lib/","/System/Library/Frameworks/")):rejected[s]="not system install path";continue
    q=groups.setdefault((install,current,compat),{})
    q[s]=rr
interfaces=ROOT/"interfaces";interfaces.mkdir();tbds=[];provider_manifest=[]
ver=lambda v:f"{v>>16}.{(v>>8)&255}.{v&255}"
for i,((path,current,compat),syms) in enumerate(sorted(groups.items())):
    p=interfaces/f"observed-{i}.tbd";p.write_text("--- !tapi-tbd\n"+"tbd-version: 4\ntargets: [ arm64-ios ]\n"+"install-name: "+json.dumps(path)+"\ncurrent-version: "+ver(current)+"\ncompatibility-version: "+ver(compat)+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(s) for s in sorted(syms))+" ]\n...\n")
    tbds.append(p);provider_manifest.append({"install_name":path,"current_version":current,"compatibility_version":compat,"symbols":syms,"interface_sha256":fh(p)})
write(OUT/"observed-interfaces.json",{"providers":provider_manifest,"rejected":rejected,"unobserved_names":sorted(want-set(obs)),"scope":"Link-interface diagnostics only from observed same-pin public Flutter import metadata; no system SDK, actual implementations or fabricated symbol declarations."})
# Original source-pinned unexported list, optional if not available. Never
# substitute guessed names. The original command graph itself is verified.
exp=ROOT/"new-delete.exp"
url="https://llvm.googlesource.com/llvm-project/libcxxabi/+/a4dda1589d37a7e4b4f7a81ebad01b1083f2e726/lib/new-delete.exp?format=TEXT"
q=subprocess.run(["curl","-fLsS","--retry","2","--max-time","30",url],capture_output=True)
import base64
if q.returncode==0:
    try:
        data=base64.b64decode(q.stdout,validate=False)
        if not data or b"\0" in data or b"<html" in data.lower():raise ValueError("not textual export list")
        exp.write_bytes(data)
    except ValueError:pass
actual_exp={"source":url,"available":exp.exists(),"sha256":fh(exp) if exp.exists() else None}
write(OUT/"original-link-flags.json",{"original_flags":fl["bindings"],"unexported_symbols_list":actual_exp,"note":"No unverified external SDK system frameworks passed; observed variants use only verified link-interface declarations."})
reports=[]
for label,rf,interfaces0 in [
    ("native-no-system",nfile,[]),("native-observed-interfaces",nfile,tbds),("raw-ir-observed-interfaces",lfile,tbds)]:
    dest=ROOT/(label+".dylib");mapfile=OUT/(label+".map")
    cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-application_extension","-install_name","@rpath/Flutter.framework/Flutter","-dead_strip","-undefined","error","--error-limit=0","-why_load","-filelist",str(rf),"-map",str(mapfile),*map(str,interfaces0),"-o",str(dest)]
    if exp.exists():cmd[1:1]=["-unexported_symbols_list",str(exp)]
    write(OUT/(label+".command.json"),cmd)
    try:
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=240);txt=q.stdout+q.stderr;rc=q.returncode
    except subprocess.TimeoutExpired as e:
        txt=(e.stdout or b"").decode(errors="replace")+(e.stderr or b"").decode(errors="replace");rc=124
    # Keep diagnostic evidence only; never upload partial linked binary.
    (OUT/(label+".log")).write_text(txt)
    names=set(re.findall(r"undefined symbol: (.+)",txt));dups=set(re.findall(r"duplicate symbol: (.+)",txt))
    # LLD may strip Mach-O underscore/demangle; report exact diagnostic strings,
    # do not compare as raw symbol identity.
    other=[l for l in txt.splitlines() if "error:" in l and "undefined symbol:" not in l and "duplicate symbol:" not in l]
    loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",txt)))
    (OUT/(label+".undefined.txt")).write_text("\n".join(sorted(names))+"\n")
    rec={"profile":label,"exit":rc,"undefined_diagnostic_names":len(names),"duplicate_diagnostic_names":len(dups),"other_errors":other[:30],"why_load_members":len(loaded),"map_present":mapfile.exists(),"output_binary_created":dest.exists(),"full_engine":False,"actual_sdk":False}
    if dest.exists():rec["partial_binary_sha256"]=fh(dest);dest.unlink()
    reports.append(rec);print("STRICT_PARTIAL_PROFILE",json.dumps(rec),flush=True)
summary={"canonical_original_targets_retained":3020,"actual_partial_selected_slots":3017,"ordered_link_entries":2945,"missing":57,"proof_excluded":3,"archive_count":6,"archive_member_count":78,"non_lto_native_variants":64,"lowered_modules_missing_some_ir_definitions":13,"observed_link_interface_names":sum(len(x["symbols"]) for x in provider_manifest),"observed_link_interface_provider_count":len(provider_manifest),"artifact_read_bytes":downloaded,"original_unexported_list_used":exp.exists(),"reports":reports,
"scope":"Strict real ld64.lld partial original-order diagnostics only. Missing/proof targets intentionally omitted. Native lowering separate from original IR LTO; observed interfaces are not SDK or runtime. No partial binary uploaded."}
write(OUT/"strict-partial-summary.json",summary)
write(OUT/"verified-artifact-inputs.json",inputs)
print("STRICT_PARTIAL_SUMMARY",json.dumps(summary),flush=True)
assert any(r["undefined_diagnostic_names"] or r["duplicate_diagnostic_names"] or r["output_binary_created"] for r in reports),"No substantive strict link diagnostic obtained"
