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
receipt=load(pathlib.Path("engine-strict-partial-link-3021-batched-profile/retention-inputs.json"))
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
# Apply only independently verified exact C ABI replacements.
cabi=fetch(18322647255,"6d1d7a5fdbac44c368a9b7e8b3eb092b95ec050b539f88114015993b007acf23",378818,52946946614,"6e1e39f4f585499f1c458a69deb72b367beb550e")
expected_overlay={
"libdart_builtin.fdutils_macos.o":("14f207045fc8939ac46751623407bf2570735cfbd2f2df1a9a20211f6154a3e1","5d4fd263e6bcea03dc6146703492eea65f8c82f660c0d746c329dc2b1ec523d8","550653a9edcf8c0da7fd69ebfdacdcd5de302aff2764ff197b625e8a6ff079f7",17),
"libdart_builtin.file_macos.o":("d669ce27a2da3dc93df6f1a1e247a1ca4efa3b5dbd4298c3a7807ccd955470cb","0317686e0dd14a009c97ee49774fa75286dda398cc288f629ee3c88cb5ae9ca7","2cdc79e72fabf130d36a6a84273166bf74db17272ce430068bfa490906ddbb63",67)}
overlay_ir={}
with zipfile.ZipFile(cabi) as z:
    overlay=json.loads(z.read("cabi-open-fcntl-overlay-manifest.json"))
    assert set(overlay["fixture_imports"])=={"_open","_fcntl"} and len(overlay["records"])==2
    for r in overlay["records"]:
        t=r["target"];n=pathlib.Path(t).name
        old,new,ir,count=expected_overlay[n]
        assert native[t]==old==r["old_native_sha256"] and r["new_native_sha256"]==new and r["new_original_sha256"]==ir and r["defined_symbols_unchanged"]==count
        assert t not in rawir
        save(new,z.read("native/"+n),18322647255,"native/"+n,"native")
        save(ir,z.read("original/"+n),18322647255,"original/"+n,"ir")
        native[t]=new;overlay_ir[t]=ir
write(OUT/"exact-cabi-overlay.json",overlay)
write(OUT/"selected-inputs.json",{"target_order":[{"target":r["target"],"archive":r["archive"],"native_sha256":native.get(r["target"]),"raw_ir_sha256":overlay_ir.get(r["target"],rawir.get(r["target"]))} for r in rows],"missing":missing,"excluded":excluded,"payload_provenance":provenance,
"non_lto_lost_ir_definitions":[{"target":t,"missing":v["missing_ir_definitions"]} for t,v in lr.items() if v["missing_ir_definitions"]]})
# Genuine current-profile scene provider and distinct optional Logger consumer
# port variants. Their originals remain canonically missing. No object is
# fabricated or mapped into the exact-index retention; these are profile-only.
def verified_port_variant(artifact,digest,run,target,expected_native,status,required_names):
    zpath=fetch(artifact,digest,run=run)
    assert any(r["target"]==target for r in missing) and target not in native
    with zipfile.ZipFile(zpath) as z:
        m=json.loads(z.read("manifest.json"));assert m["canonical_credit"]==0
        rr=[r for r in m["objects"] if r["target"]==target]
        assert len(rr)==1
        r=rr[0];assert r["status"]==status and r["native_sha256"]==expected_native
        n=r["native_sha256"];o=r["original_sha256"]
        assert r["mach_o"]["platform"]==2 and r["mach_o"]["minimum"]=="15.0.0"
        save(n,z.read(r["native_path"]),artifact,r["native_path"],"native")
        payload=z.read(r["original_path"]);kind="ir" if payload[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b") else "native"
        save(o,payload,artifact,r["original_path"],kind)
        nm=TOOLS/"llvm-nm"
        defs=subprocess.check_output([str(nm),"--defined-only","--format=posix",str(stored[n])],text=True)
        assert all(x in defs for x in required_names)
        return {"target":target,"native":n,"raw":o,"kind":kind,"evidence":r,"artifact":artifact}
scene_t="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSceneLifeCycle.o"
scene=verified_port_variant(18322523562,"da3fa06fabbc9252ecb1703196237607e9735857358893efc7f2fec75bc09c3e",52948977333,scene_t,"c2d1eb7226afc54b42e60ef3acd7e0934233cb1b4ca11d080788ef7109bd4688","verified-scene-port-profile-native",["_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate","_OBJC_METACLASS_$_FlutterPluginSceneLifeCycleDelegate","_OBJC_CLASS_$_FlutterEnginePluginSceneLifeCycleDelegate"])
category_t="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.UIViewController+FlutterScreenAndSceneIfLoaded.o"
texture_t="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextureRegistryRelay.o"
category=verified_port_variant(18322893893,"75a68ab2cd998b270104425376963da13a1b969fd9ef2040a69ed189ff20aa92",52949132258,category_t,"c1b7c6710330411fd6decf544372466a655ff22442bb0bc1c42482187038da56","verified-logger-consumer-port-profile-native",["flutterWindowSceneIfViewLoaded","flutterScreenIfViewLoaded"])
texture=verified_port_variant(18323183120,"d0d806396eb9961f7d10a95ec726351bd7220efecf844c4c1ff171e1d98a3299",52949339596,texture_t,"9cbb03c42e7cdb0db2d6e3d1e6feb2614f917d85029ec0d8fc9dfe5a0d96b4d8","verified-logger-consumer-port-profile-native",["_OBJC_CLASS_$_FlutterTextureRegistryRelay","_OBJC_METACLASS_$_FlutterTextureRegistryRelay"])
logger_t="obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Logger.o"
logger_h="ceb4301180ebe7a7dac5942b4cc98f511487b1bad4293ecc8ff16c4770cfdf6c"
assert any(r["target"]==logger_t for r in missing) and logger_t not in native
logger_zip=fetch(18220471653,"1fc07e2aa8ca01ece0d56328d9e512eb0c26e16920ee6e3b1d96b6108bc3f3e6",run=52701001464,head="050aad7ec824d651765811b060d136661cd24a49")
with zipfile.ZipFile(logger_zip) as z:
    assert z.read("generated-header-abi.o")==z.read("port-header-abi.o")
    assert z.read("fatal.exit").strip()==b"134"
    assert len(re.findall(rb"(?m)^PASS:",z.read("compatibility-tests.log")))==13
    assert "_OBJC_CLASS_$_FlutterLogger" in z.read("FlutterLogger.o.symbols.txt").decode()
    save(logger_h,z.read("FlutterLogger.o"),18220471653,"FlutterLogger.o","native")
scene_add={scene_t:scene["native"]};scene_raw={scene_t:scene["raw"]}
extended_add={**scene_add,category_t:category["native"],texture_t:texture["native"],logger_t:logger_h}
write(OUT/"profile-only-variant-inputs.json",{"scene":scene,"category":category,"texture":texture,"logger":{"target":logger_t,"native_sha256":logger_h,"artifact":18220471653,"original_device_swift_target_replacement_not_canonical":True},"canonical_missing_unchanged":57,"scene_profile_remaining_without_original_or_port":56,"extended_profile_remaining_without_original_or_port":53})
# Latest canonical index: verify exactly one newly retained original Thread,
# never count the same compact-archive Thread twice. Old baseline bytes
# remain exact and rehydrated once; original ordered graph identity unchanged.
newidx=fetch(18324770207,"8a3f6b9cce12a750b210054990af3624bf76f8fb2d2358af594aa3e6d7cb5593",19663308,52950733544,"38600afd4a9830c600ceab6bda12ead6a92fc542")
with zipfile.ZipFile(newidx) as z:newrows=json.loads(z.read("link-required-map.json"))
assert len(newrows)==len(rows)==3077
thread_t="obj/flutter/third_party/dart/runtime/bin/libdart_builtin.thread_macos.o"
thread_h="8cc7f33291b22a4249912ddcbbd20107680e0699fbf66f4fe18f95b51bbf8c43"
for original,updated in zip(rows,newrows):
    assert original["target"]==updated["target"] and original["order"]==updated["order"] and original["archive"]==updated["archive"]
    if original["target"]==thread_t:
        assert not original["native_sha256"] and not original["ir_sha256"] and updated["active_native_sha256"]==[thread_h]
    else:
        for k in ("active_native_sha256","native_sha256","ir_sha256"):
            assert original[k]==updated[k],(original["target"],k)
assert sum(bool(r["native_sha256"] or r["ir_sha256"]) for r in newrows)==3021
# Compact Dart archive uses exact retained original Thread plus two true
# modified-source ports; native/raw bytes separately independently verified
# via exact prior artifact. Thread remains canonical only once.
dart_zip=fetch(18323307863,"6921b2e16e7fc429c2e4018a4463e5b29093ed11c5e054a93429953266cc13e3",288820,52951094275,"e3fbc85db3acf759a26ec929a3aa2683e8142422")
dart_expected={
"common_embedder_dart_io.process_macos.o":("b250ea0125113dae2a4f4728c363db8b3d8c28107b6296bacad26353855d753a","17131990394a3b8b2fd069f9b73aaf03b539502065148654f50dd5eac2f2e2a7",False),
"common_embedder_dart_io.security_context_macos.o":("13fd0a47b3bee63866e207dffa67005201dc8e8c99007c2c49f6ec49d70a04d5","18882f8e2a31f834b332cc7e5a54f26bca442d891c5497457891857e7fa8fba4",False),
"libdart_builtin.thread_macos.o":(thread_h,"79b616823b158c430c1e5852a56b89b5e451243fe2d843dfbcebf453177e2a90",True)}
batch_variants=[]
batch_add=dict(extended_add);batch_raw={**scene_raw,category_t:category["raw"],texture_t:texture["raw"]}
def add_variant(t,n,raw=None):
    assert t not in batch_add and t not in native and any(r["target"]==t for r in missing)
    batch_add[t]=n
    if raw is not None:batch_raw[t]=raw
with zipfile.ZipFile(dart_zip) as z:
    dart=json.loads(z.read("manifest.json"))
    assert dart["canonical_index_id"]==18324770207 and dart["new_canonical_credit"]==0 and dart["exact_original_targets"]==1 and dart["source_port_targets"]==2
    assert sha(z.read(dart["archive_path"]))==dart["archive_sha256"]=="3461ddcb382e9cdee1e94bde2a3f3e5d565b25df2bb7bcd13ca58d837557aad6"
    assert len(dart["objects"])==3
    for r in dart["objects"]:
        t=r["target"];name=pathlib.Path(t).name
        n,o,exact=dart_expected[name]
        assert (r["native_sha256"],r["original_sha256"])==(n,o) and r["canonical_credit"]==int(exact) and r["source_modified"]== (not exact)
        assert r["status"]==("exact-original-native" if exact else "modified-source-port-native")
        save(n,z.read(r["native_path"]),18323307863,r["native_path"],"native")
        save(o,z.read(r["original_path"]),18323307863,r["original_path"],"ir")
        add_variant(t,n,o)
        batch_variants.append({"target":t,"native":n,"raw":o,"canonical_original":exact,"artifact":18323307863,"evidence":r})
# Genuine source-port current consumers with original target IDs; modified
# under explicitly verified profiles only, no original identity count.
baseios="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source."
life=verified_port_variant(18324695766,"7f9d9d338203398b19a200961806488250a5d70af8616256b3bcd176e40cc905",52950826598,baseios+"FlutterPluginAppLifeCycleDelegate.o","9b2949bfcc3e648e38633eed0a3aa2e1580fe23f85d8754a8057830cea8748ca","verified-app-lifecycle-port-profile-native",["_OBJC_CLASS_$_FlutterPluginAppLifeCycleDelegate","_OBJC_METACLASS_$_FlutterPluginAppLifeCycleDelegate"])
view=verified_port_variant(18324865968,"708dd3167d88dc19303bdb2ac5432966761c81d9168ddf3fc7d4b6d93f034c92",52951457166,baseios+"FlutterViewController.o","c519f151886d6035de3469d9aef5b13e4a8c211a823b2a2017dc89c2aee63cbd","verified-viewcontroller-consumer-port-profile-native",["_OBJC_CLASS_$_FlutterViewController","_OBJC_METACLASS_$_FlutterViewController"])
appdelegate=verified_port_variant(18324340866,"a7798ba25b6ef1b15b89b31ed5ecbaf5dabb7bac89b10c7a0d54917d1589745c",52950099478,baseios+"FlutterAppDelegate.o","3af6ebdf79fc9bb647c840cae0ab0768f0b14aed95ea0086b45077c59b7da51f","verified-launch-consumer-port-profile-native",["_OBJC_CLASS_$_FlutterAppDelegate","_OBJC_METACLASS_$_FlutterAppDelegate"])
keyboardmanager=verified_port_variant(18324791480,"2da430f70c411fbe3720cc872119655a9f284ceb1a2d9b6ef8fe08bf6ed77c65",52951756865,baseios+"FlutterKeyboardManager.o","6a2ecf6885c48b864f4d8354381299acb5e1441580ea8391130b70ef7c7ce1ee","verified-port-profile-native",["_OBJC_CLASS_$_FlutterKeyboardManager","_OBJC_METACLASS_$_FlutterKeyboardManager"])
embedderkey=verified_port_variant(18324791480,"2da430f70c411fbe3720cc872119655a9f284ceb1a2d9b6ef8fe08bf6ed77c65",52951756865,baseios+"FlutterEmbedderKeyResponder.o","3b0ed253529812f303b3bf9748f411d78042a1f63d636459ed0f29ed52576521","verified-port-profile-native",["_OBJC_CLASS_$_FlutterEmbedderKeyResponder","_OBJC_METACLASS_$_FlutterEmbedderKeyResponder"])
for r in (life,view,appdelegate,keyboardmanager,embedderkey):
    add_variant(r["target"],r["native"],r["raw"])
    batch_variants.append(r)
# Real native Objective-C implementation of exact public source-port bridges,
# not an original Swift object or guessed provider. Validate actual class.
swiftbase="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/"
def simple_bridge(artifact,digest,sname,member,native_sha,class_name):
    target=swiftbase+sname+".o"
    zpath=fetch(artifact,digest)
    with zipfile.ZipFile(zpath) as z:save(native_sha,z.read(member),artifact,member,"native")
    defs=subprocess.check_output([str(TOOLS/"llvm-nm"),"--defined-only","--format=posix",str(stored[native_sha])],text=True)
    assert "_OBJC_CLASS_$_"+class_name in defs and "_OBJC_METACLASS_$_"+class_name in defs
    add_variant(target,native_sha)
    batch_variants.append({"target":target,"native":native_sha,"artifact":artifact,"member":member,"genuine_actual_class":class_name,"original_swift_device_object":False})
simple_bridge(18324865968,"708dd3167d88dc19303bdb2ac5432966761c81d9168ddf3fc7d4b6d93f034c92","AccessibilityFeatures","FlutterAccessibilityFeatures.o","0fcda5a8434f1ca93f215bd4416c4ae62ab1d24da91f9d7f6854ff18eb8365a4","FlutterAccessibilityFeatures")
simple_bridge(18217613834,"13be6b391a89e0145ff2442105b9e3ba55c008168009c24276fec37f4fe3ac48","DisplayLinkManager","FlutterDisplayLinkManager.o","dde16dc4b0779d0bfd04f3af43fd82452ee438ba04d646f07dcd674be62721fe","FlutterDisplayLinkManager")
simple_bridge(18225266887,"e823ee5dc39fb816e15d87218cc728764adcb79f37a0cdd5b1623dc9a43c8b08","SplashScreenManager","FlutterSplashScreenManager.o","e635df5e38eac4b48c00b3b5ede530fe1f73eeea2fe0acc3275b2b35569dfa0d","FlutterSplashScreenManager")
simple_bridge(18321808100,"ef4ff26f79874931cfdef1c86a74940aee3d9ed01288de9b86462c4a9832b239","UIPressProxy","FlutterUIPressProxy.o","87db32a1ea34e52d0a9312ffcdd4b37d5eb76eff6abf559b4dc484d124ffebaf","FlutterUIPressProxy")
simple_bridge(18324340866,"a7798ba25b6ef1b15b89b31ed5ecbaf5dabb7bac89b10c7a0d54917d1589745c","LaunchEngine","FlutterLaunchEngine.o","f2688cb6adb85c0f173fac167e7eee415b63baf91e5b4534b318a3eeac4dbecc","FlutterLaunchEngine")
# Verified VSync+current consumer pair; its exact retained FMLTaskRunner
# and FlutterTracing providers must already exist and never be duplicated.
vsync=verified_port_variant(18321752101,"558598cae44851b52168a533832ff3c873186deb1260af86cf986cc6acc975fc",52945843625,baseios+"vsync_waiter_ios.o","30a3007e4ded5c64abb56dc1a3e62b21f927eaf91b658dcc9e680f3a0b894492","verified-port-profile-native",["VsyncWaiterIOS"])
add_variant(vsync["target"],vsync["native"],vsync["raw"]);batch_variants.append(vsync)
simple_bridge(18321461422,"456fe21698e11e3bad4d11f55ffe6c404989af3d7eebeb1b59041733733203c9","VSyncClient","FlutterVSyncClient.o","7fc4e44bdb630ec8e3fa2b92ce77b03e74ce3523d74a3548c87eab53309aa0d0","FlutterVSyncClient")
for suffix,cls in [("flutter_engine_bindings.FlutterFMLTaskRunner.o","_OBJC_CLASS_$_FlutterFMLTaskRunner"),("flutter_engine_bindings.FlutterTracing.o","_OBJC_CLASS_$_FlutterTracing")]:
    targets=[t for t in native if t.endswith("/"+suffix)];assert len(targets)==1,(suffix,targets)
    assert db.execute("SELECT count(*) FROM symbols WHERE sha256=? AND symbol=? AND direction='defined'",(native[targets[0]],cls)).fetchone()[0]>0,(suffix,cls)
simple_bridge(18325351561,"3e43695098d5ed6179dadad889d871bba9fe02f5330fd2caba49639eb02adf6e","KeyboardInsetManager","FlutterKeyboardInsetManager.o","2e71a1740c6026e8afefe12f01e2f4c5e5d552a66ac2ba40047e08f3749bf3bf","FlutterKeyboardInsetManager")
spring=[{"target":t,"sha256":h} for t,h in native.items() if t.endswith("spring_animation.spring_animation.o") and db.execute("SELECT count(*) FROM symbols WHERE sha256=? AND symbol='_OBJC_CLASS_$_SpringAnimation' AND direction='defined'",(h,)).fetchone()[0]>0]
write(OUT/"spring-animation-selected-canonical-provider.json",spring)
# If SpringAnimation is absent the real class reference remains unresolved.

write(OUT/"batch-variant-inputs.json",{"canonical_index":18324770207,"canonical_thread_only_added":thread_t,"canonical_missing":56,"new_variants":batch_variants,"previous_profile_variants":[scene_t,category_t,texture_t,logger_t],"selected_target_count":len(native)+len(batch_add),"selected_remaining_without_original_or_port":57-len(batch_add)})
# Expand observed metadata candidate names ONLY from actual compiled object
# undefined symbol table, not from predicted names or arbitrary SDK exports.
batch_imports=set()
for t,h in batch_add.items():
    raw=subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only","--undefined-only","--format=posix",str(stored[h])],text=True)
    batch_imports|={l.split()[0] for l in raw.splitlines() if l.split()}
write(OUT/"actual-batch-undefined-names.json",sorted(batch_imports))
# Reconstruct two distinct partial profiles from the genuine exact order.
ar=TOOLS/"llvm-ar";ld=TOOLS/"ld64.lld"
version=subprocess.check_output([str(ld),"--version"],text=True);print("PINNED_LINKER",version.strip(),flush=True)
def layout(name,use_raw,additional=None,additional_raw=None):
    additional=additional or {};additional_raw=additional_raw or {}
    assert not set(additional)&set(native)
    chosen={**native,**additional}
    root=ROOT/name;root.mkdir()
    for t,h in chosen.items():
        if use_raw and t in rawir:h=rawir[t]
        if use_raw and t in overlay_ir:h=overlay_ir[t]
        if use_raw and t in additional_raw:h=additional_raw[t]
        p=root/t;assert not p.exists() and ".." not in pathlib.PurePosixPath(t).parts and not t.startswith("/")
        p.parent.mkdir(parents=True,exist_ok=True);os.link(stored[h],p)
    for a,key in archive_keys.items():
        members=[norm(x) for x in archives[key]["ordered_members"]]
        assert all(t in chosen for t in members),a
        p=root/a;p.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run([str(ar),"--format=darwin","rcsD",str(p),*[str(root/m) for m in members]],check=True,timeout=90)
        got=subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()
        assert got==[pathlib.Path(m).name for m in members],(a,got,members)
    files=[str(root/norm(x)) for x in fl["ordered_explicit_inputs"] if norm(x) in archive_keys or norm(x) in chosen]
    assert len(files)==2945+len(additional),len(files) # 3005 slots minus 57 missing/3 excluded, archives all present
    rf=root/"ordered-filelist.txt";rf.write_text("\n".join(files)+"\n")
    return root,rf
nroot,nfile=layout("native-batched-source-profile",False,batch_add)
lroot,lfile=layout("raw-ir-batched-source-profile",True,batch_add,batch_raw)
# Authoritative public exact metadata only, not any SDK/system binaries.
closure=fetch(18320198957,"140190cd5c5cf8eec3773b585a0d84fdf1bb89293c825e7ed57a4f14171d8bd4",970008,52945070215,"23f6f4e732ddabc7feebf18eeb48508730accb17")
with zipfile.ZipFile(closure) as z: prior=json.loads(z.read("whole-native-eager-unresolved.json"))
want=({x["symbol"] for x in prior}-set(delta["resolved"]))|set(delta["introduced"])
assert len(want)==758
want|={"_open","_fcntl"}|batch_imports
obs=C.defaultdict(list)
for mode,aid,dg in [("release",18290682046,"eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21"),("profile",18291132841,"037467e67e04cea312f1cb31072c0d36c290dbc2aeac72abb50fa18c38c2a3aa"),("debug",18290673832,"899e96b832be8e39e7111f6672d98286a19759920742379a61343510e65808b9")]:
    p=fetch(aid,dg)
    with zipfile.ZipFile(p) as z:
        contents=z.read("public-import-contract.json")
        if mode=="release":assert sha(contents)=="6305a07bbba66fc02ee17e880820989fccdb625ae728ab4124017dfcaf18bd4b"
        data=json.loads(contents)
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
# Confirm all six previously newly exposed system symbols are genuine
# exact same-pin strong observed release imports, both variants and both
# nlist+chained-fixups. Current added set broadens the query only for actual
# native import names, preserving the previous source-backed distinctions.
six={
"_OBJC_CLASS_$_NSMutableSet":("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",11),
"_OBJC_CLASS_$_NSPointerArray":("/System/Library/Frameworks/Foundation.framework/Foundation",10),
"_OBJC_CLASS_$_NSUserActivity":("/System/Library/Frameworks/Foundation.framework/Foundation",10),
"_OBJC_CLASS_$_NSLock":("/System/Library/Frameworks/Foundation.framework/Foundation",10),
"_OBJC_CLASS_$_UIViewController":("/System/Library/Frameworks/UIKit.framework/UIKit",9),
"_dispatch_once":("/usr/lib/libSystem.B.dylib",1)}
for n,(path,ordinal) in six.items():
    rr=[r for r in obs[n] if r["mode"]=="release"]
    assert len({r["variant"] for r in rr})==2
    assert all(not r["observation"]["weak_reference"] and r["library"]["install_name"]==path and r["library"]["ordinal"]==ordinal and r["library"]["load_command"]=="0xc" for r in rr)
    assert all({r["observation"]["source"] for r in rr if r["variant"]==v}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"} for v in {r["variant"] for r in rr})
    assert any(k[0]==path and n in syms for k,syms in groups.items()),(n,path,rejected.get(n))
write(OUT/"six-exact-same-pin-system-provider-evidence.json",{n:obs[n] for n in six})
# Strictly observed same-pin contracts for both corrected C names.
system_key=("/usr/lib/libSystem.B.dylib",88866816,65536)
assert {"_open","_fcntl"}<=set(groups[system_key])
# Distinguish public-source-backed seven names from current binary observations.
system_evidence=fetch(18321547912,"dc8330a97f8ae4619a5b3ccf9cb06f6e8a4b86a7d27eca0d149017dd822b14b2")
with zipfile.ZipFile(system_evidence) as z: source_proof=json.loads(z.read("system-import-provenance.json"))
names7={"_isdigit_l","_isxdigit_l","_tolower","_toupper","_sigaddset","_sigemptyset","_sigfillset"}
assert set(source_proof["source_backed_libSystem_symbols"])==names7
assert not source_proof["current_device_binary_providers_verified"] and not source_proof["apple_sdk_used"]
assert set(source_proof["prior_ctype_actual_bound_contract"])=={"_isdigit_l","_isxdigit_l","_tolower","_toupper"}
assert set(source_proof["prior_ctype_actual_bound_contract"].values())=={system_key[0]}
assert set(source_proof["signal_declaration_only_probe"]["imports"])=={"_sigaddset","_sigemptyset","_sigfillset"}
assert len(source_proof["signal_public_source_chain"])>=10
assert not names7.intersection(set().union(*(set(v) for v in groups.values())))
previous=fetch(18320869461,"38cf4f53c857407d73739ee058c27d94e15f9b894760857219a62e6b67750587",387879,52946153917,"213c72cc24a7205e2bed2badff08ee7fb70b9516")
assert source_proof["strict_actual_artifact"]==18320869461
with zipfile.ZipFile(previous) as z:
    old_logs={name:set(re.findall(r"undefined symbol: (.+)",z.read(name).decode())) for name in ("native-observed-interfaces.log","raw-ir-observed-interfaces.log")}
assert all(v==set(source_proof["exact_strict_logs"][k]) for k,v in old_logs.items())
assert all(len(v)==12 for v in old_logs.values())
write(OUT/"source-backed-system-evidence.json",source_proof)
ver=lambda v:f"{v>>16}.{(v>>8)&255}.{v&255}"
def render_interfaces(label,syms_by_provider):
    interfaces=ROOT/label;interfaces.mkdir()
    paths=[];man=[]
    for i,((path,current,compat),syms) in enumerate(sorted(syms_by_provider.items())):
        p=interfaces/f"contract-{i}.tbd";p.write_text("--- !tapi-tbd\n"+"tbd-version: 4\ntargets: [ arm64-ios ]\n"+"install-name: "+json.dumps(path)+"\ncurrent-version: "+ver(current)+"\ncompatibility-version: "+ver(compat)+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(s) for s in sorted(syms))+ " ]\n...\n")
        paths.append(p);man.append({"install_name":path,"current_version":current,"compatibility_version":compat,"symbols":syms,"interface_sha256":fh(p)})
    return paths,man
tbds,provider_manifest=render_interfaces("observed-contracts",groups)
source_groups={k:dict(v) for k,v in groups.items()}
for n in names7:
    source_groups[system_key][n]=[{"source_backed_only":True,"artifact":18321547912,"symbol":n,"not_current_binary_provider":True}]
# Two additional real public Darwin C API source-backed candidates in
# modified Dart ports. Exact pinned implementation/prototype/build inputs,
# previously verified LibSystem reexport chain, no current binary export claim.
# If an exact same-pin observed provider exists it takes priority.
darwin_source_names={"_execvp","_usleep"}
def verify_source_file(repo,pin,path,blob):
    data=subprocess.check_output(["curl","-fLsS","--retry","2","--max-time","60",f"https://raw.githubusercontent.com/{repo}/{pin}/{path}"],timeout=90)
    assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==blob
    return data.decode()
libc_pin="71bbe350ab79eef58113991d817ccc6165061a64"
srcpins={"gen/FreeBSD/exec.c":"f4cdf57f318d66e79383fdd1862685d9accf7c88","gen/FreeBSD/usleep.c":"47525d33e707a0e4f638ce0f4c63eaf69c666054","include/unistd.h":"c5b71680b8824d8bfc6dc9f6b14aebcc1d9c9693","Libc.xcodeproj/project.pbxproj":"605df4949bd5e140617480f55ef35f22ad09de0f","xcodescripts/libc.xcconfig":"0e8cff8c957b035b585a965a05a998b8daa5525a","xcodescripts/alias.list":"c162edc4ef355614a234c96a6a1e006b834e67ec"}
srcs={p:verify_source_file("apple-oss-distributions/Libc",libc_pin,p,h) for p,h in srcpins.items()}
assert re.search(r"(?m)^execvp\(const char \*name, char \* const \*argv\)\s*\n\{",srcs["gen/FreeBSD/exec.c"])
assert re.search(r"(?m)^usleep\(useconds_t useconds\)\s*\n\{",srcs["gen/FreeBSD/usleep.c"])
assert re.search(r"(?m)^int\s+execvp\(",srcs["include/unistd.h"])
assert re.search(r"(?m)^int\s+usleep\(useconds_t\) __DARWIN_ALIAS_C\(usleep\);",srcs["include/unistd.h"])
pbx=srcs["Libc.xcodeproj/project.pbxproj"]
assert re.search(r"C9257ECF138E1B5000B3107C /\* FreeBSD \*/ = \{[^}]*?C9257ECC138E1B5000B3107C /\* Sources \*/",pbx,re.S)
phase=re.search(r"C9257ECC138E1B5000B3107C /\* Sources \*/ = \{(.*?)\n\s*\};",pbx,re.S);assert phase
assert "C9257F1C138E1C8200B3107C /* exec.c in Sources */" in phase.group(1)
assert "C9257F56138E1C8200B3107C /* usleep.c in Sources */" in phase.group(1)
assert re.search(r"SUPPORTED_PLATFORMS\s*=.*\biphoneos\b",srcs["xcodescripts/libc.xcconfig"])
assert re.search(r"BUILD_ARCHIVES\s*=.*\bFreeBSD\b",srcs["xcodescripts/libc.xcconfig"])
assert "LIBSYSTEM_C_LDFLAGS = -all_load" in srcs["xcodescripts/libc.xcconfig"]
assert not re.search(r"\b(?:execvp|usleep)\b",srcs["xcodescripts/alias.list"])
cdefs_pin="e7776783b89a353188416a9a346c6cdb4928faad";cdefs_blob="84d5aecf9a5e7651c52c44928df1f9c145776bc7"
cdefs=verify_source_file("apple-oss-distributions/xnu",cdefs_pin,"bsd/sys/cdefs.h",cdefs_blob)
part=cdefs[cdefs.index("#ifdef PLATFORM_iPhoneOS"):cdefs.index("#endif /* PLATFORM_iPhoneOS */")]
assert re.search(r"__DARWIN_ONLY_UNIX_CONFORMANCE\s+1",part)
assert re.search(r'#\s*define __DARWIN_ALIAS_C\(sym\)\s+__asm\("_" __STRING\(sym\) __DARWIN_SUF_NON_CANCELABLE __DARWIN_SUF_UNIX03\)',cdefs)
assert re.search(r"(?m)^#\s*define __DARWIN_NON_CANCELABLE\s+0$",cdefs)
# Prior signal source chain already verifies required system_c and reexport.
assert "Libsystem/requiredlibs" in source_proof["signal_public_source_chain"] and "Libsystem/xcodescripts/linker_arguments.sh" in source_proof["signal_public_source_chain"]
# Explicit candidate-only interface, separate from exact binary observations.
new_source_only=darwin_source_names-set().union(*(set(v) for v in groups.values()))
for n in new_source_only:
    source_groups[system_key][n]=[{"source_backed_only":True,"symbol":n,"public_libc_pin":libc_pin,"source_blobs":srcpins,"system_reexport_chain_artifact":18321547912,"not_current_binary_provider":True}]
write(OUT/"dart-extra-source-backed-system-evidence.json",{"candidate_names":sorted(darwin_source_names),"source_backed_only_names":sorted(new_source_only),"public_libc_pin":libc_pin,"source_blobs":srcpins,"xnu_ordinary_iphoneos_cdefs":{"pin":cdefs_pin,"blob":cdefs_blob},"prior_libSystem_reexport_chain_artifact":18321547912,"current_binary_export_proven":False})
source_tbds,source_manifest=render_interfaces("source-backed-plus-observed-contracts",source_groups)
# Independent older public iOS binary observed both CoreFoundation providers.
# The same-pin Flutter CoreFoundation library version is observed, but the
# two individual symbols at this version are not: report distinct evidence.
independent=fetch(18322672848,"973bcaec37ce6ca07d940dec0110219695671db7ef816fefc599344f5f1bc64b")
with zipfile.ZipFile(independent) as z: cf_proof=json.loads(z.read("observed-corefoundation-provider.json"))
assert cf_proof["evidence_scope"]["independent_public_project_version_not_flutter_pin"]
assert not cf_proof["evidence_scope"]["exact_flutter_ios15_sdk_provider_observed"]
assert not cf_proof["evidence_scope"]["system_dylib_or_sdk_copied"]
assert cf_proof["official_swiftpm_distribution"]["published_archive_sha256"]=="0ef9e1219d89094283b1cd94cc2cb8935e92699a22e8049d0e6ffa41b74c7317"
binary=cf_proof["binary"]
assert binary["sha256"]=="8d8e6aecfd44e98b1a3f22582ded95bcd74d5f03e5778f401ad4e02ac9e3cc6b" and binary["platform"]==2 and binary["minimum_ios"]=="12.0" and binary["sdk_version"]=="16.4" and binary["two_level_namespace"]
cf_key=("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",275316736,9830400)
cf_names={"_NSInternalInconsistencyException","_OBJC_CLASS_$_NSException"}
assert set(binary["actual_imports"])==cf_names
assert binary["separate_foundation_load"]["ordinal"]==17
assert cf_key in groups and len(groups[cf_key])>=96
for n,r in binary["actual_imports"].items():
    assert r["external_undefined"] and not r["weak"] and r["ordinal"]==20
    assert r["library"]=={"ordinal":20,"name":cf_key[0],"load_command":"0xc","current":129171456,"compatibility":9830400}
    assert n not in set().union(*(set(v) for v in source_groups.values()))
third_groups={k:dict(v) for k,v in source_groups.items()}
for n in cf_names:
    third_groups[cf_key][n]=[{"independent_public_binary_provider_only":True,"artifact":18322672848,"symbol":n,"older_current_version":129171456,"same_pin_library_observed_current_version":275316736,"not_same_pin_symbol_provider":True}]
third_tbds,third_manifest=render_interfaces("independent-provider-plus-source-backed-and-observed",third_groups)
write(OUT/"independent-corefoundation-evidence.json",cf_proof)
write(OUT/"independent-provider-link-interfaces.json",{"providers":third_manifest,"independent_provider_symbols":sorted(cf_names),"scope":"Independent iOS12 SDK16.4 public project imports, exact same Flutter pin CoreFoundation library version separately observed; no proof of two symbols in exact pin device binaries, no Apple SDK/current device/runtime verification."})
last=fetch(18323340211,"cc56697467733320bc409fd33a8461c41768306cc48846012103db845405d6ff",434291,52947808605,"c0fe502d070b90312be1ec2aa908e39ab4c135bd")
with zipfile.ZipFile(last) as z:
    previous3={name:set(z.read(name+".undefined.txt").decode().splitlines()) for name in ("native-corrected-source-backed","raw-ir-corrected-source-backed")}
assert all(v==cf_names|{"_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate"} for v in previous3.values())
write(OUT/"observed-interfaces.json",{"providers":provider_manifest,"rejected":rejected,"unobserved_names":sorted(want-set(obs)),"scope":"Link-interface diagnostics from observed same-pin public Flutter import metadata only."})
write(OUT/"source-backed-plus-observed-interfaces.json",{"providers":source_manifest,"added_source_backed_only":sorted(names7|new_source_only),"scope":"Link-interface diagnostic, previous seven plus additional explicitly source-backed C names only; no current Apple SDK or device binary proof. Foundation documentation alone is not admitted; no implementations."})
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
scene_prior=fetch(18322532947,"675fcb401ca1f8f07c47546fd190e302b4a976df2e9bf616807886f23dc13ba3",494090,52948195700,"824d2d59322ee81d755b24da77cd1baa59705689")
with zipfile.ZipFile(scene_prior) as z:
    prior1={n:set(z.read(n+".undefined.txt").decode().splitlines()) for n in ("native-independent-corefoundation","raw-ir-independent-corefoundation")}
assert all(v=={"_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate"} for v in prior1.values())
previous_batch=fetch(18324465241,"77ac9e8f1ea381abe9b39e07223e110c0df194321f4c569375b40b7186fd6c1a",502778,52949899884,"52a51ed3cd58b12093dab2f5df297ec89b5b9fa3")
with zipfile.ZipFile(previous_batch) as z:prior8=set(z.read("native-scene-plus-logger-profile.undefined.txt").decode().splitlines())
assert len(prior8)==8 and set(six)<=prior8 and {"_OBJC_CLASS_$_FlutterPluginAppLifeCycleDelegate","_OBJC_CLASS_$_FlutterViewController"}<=prior8
reports=[]
for label,rf,interfaces0 in [
    ("native-batched-source-profile",nfile,third_tbds),("raw-ir-batched-source-profile",lfile,third_tbds)]:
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
    if dest.exists():
        b=dest.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==6
        cmd_count=struct.unpack_from("<I",b,16)[0];off=32;plats=[]
        for _ in range(cmd_count):
            cmd_id,span=struct.unpack_from("<II",b,off);assert span>=8 and off+span<=len(b)
            if cmd_id==0x32:plats.append(struct.unpack_from("<II",b,off+8))
            off+=span
        assert plats==[(2,0xf0000)]
        rec["partial_binary_sha256"]=fh(dest);rec["diagnostic_non_installable_unvalidated"]=True
        rec["partial_binary_platform"]=2;rec["partial_binary_minimum"]="15.0.0";rec["partial_binary_retained"]=False
        (OUT/(label+".partial-load-commands.txt")).write_text(subprocess.check_output([str(TOOLS/"llvm-objdump"),"--macho","--private-headers",str(dest)],text=True))
        dest.unlink()
    rec["before_prior_8"]=sorted(prior8);rec["resolved_vs_prior_8"]=sorted(prior8-names);rec["introduced_vs_prior_8"]=sorted(names-prior8);rec["before_prior_1"]=sorted(prior1["native-independent-corefoundation"]);rec["resolved_vs_prior_1"]=sorted(prior1["native-independent-corefoundation"]-names);rec["introduced_vs_prior_1"]=sorted(names-prior1["native-independent-corefoundation"]);rec["profile_object_slots"]=3017+len(batch_add);rec["profile_remains_without_original_or_port"]=57-len(batch_add);rec["canonical_missing"]=56;rec["before_prior_3"]=sorted(previous3["native-corrected-source-backed"]);rec["resolved_vs_prior_3"]=sorted(previous3["native-corrected-source-backed"]-names);rec["introduced_vs_prior_3"]=sorted(names-previous3["native-corrected-source-backed"]);rec["before_original_12"]=sorted(old_logs["native-observed-interfaces.log"]);rec["resolved_vs_previous"]=sorted(old_logs["native-observed-interfaces.log"]-names);rec["introduced_vs_previous"]=sorted(names-old_logs["native-observed-interfaces.log"]);reports.append(rec);print("STRICT_PARTIAL_PROFILE",json.dumps(rec),flush=True)
summary={"canonical_original_targets_retained":3021,"actual_partial_selected_slots":3018,"canonical_selected_ordered_link_entries":2946,"batched_ordered_link_entries":2945+len(batch_add),"missing":56,"proof_excluded":3,"archive_count":6,"archive_member_count":78,"non_lto_native_variants":64,"lowered_modules_missing_some_ir_definitions":13,"observed_link_interface_names":sum(len(x["symbols"]) for x in provider_manifest),"observed_link_interface_provider_count":len(provider_manifest),"source_backed_only_names":sorted(names7|new_source_only),"corrected_original_raw_ir_variants":len(overlay_ir),"same_pin_open_fcntl_confirmed":True,"new_six_exact_same_pin_confirmed":sorted(six),"batched_profile_slots":3017+len(batch_add),"modified_profile_count":len(batch_add)-1,"independent_provider_only_cf_names":sorted(cf_names),"artifact_read_bytes":downloaded,"original_unexported_list_used":exp.exists(),"reports":reports,
"scope":"Strict real ld64.lld partial original-order diagnostics only. Missing/proof targets intentionally omitted. Native lowering separate from original IR LTO; observed interfaces are not SDK or runtime. No partial binary uploaded."}
write(OUT/"strict-partial-summary.json",summary)
write(OUT/"verified-artifact-inputs.json",inputs)
print("STRICT_PARTIAL_SUMMARY",json.dumps(summary),flush=True)
assert any(r["undefined_diagnostic_names"] or r["duplicate_diagnostic_names"] or r["output_binary_created"] for r in reports),"No substantive strict link diagnostic obtained"
