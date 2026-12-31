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
db.executescript("PRAGMA journal_mode=OFF;PRAGMA synchronous=OFF;PRAGMA temp_store=MEMORY;")
def covered():
    return {x[0] for x in db.execute("SELECT DISTINCT m.target FROM mappings m JOIN targets t ON t.target=m.target JOIN objects o ON o.sha256=m.sha256 WHERE o.status IN('verified-native','verified-ir-not-native')")}
prior=covered();assert len(prior)==3018,len(prior)
expected={t for row in rows for t in row["expected_native"]}
assert len(expected)==sum(r['expected_new'] for r in rows) and not (expected&prior),expected&prior
assert db.execute("SELECT COUNT(*) FROM artifacts WHERE status='verified'").fetchone()[0]==123
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
prior_native={x[0] for x in db.execute("SELECT DISTINCT m.target FROM mappings m JOIN targets t ON t.target=m.target JOIN objects o ON o.sha256=m.sha256 WHERE o.status='verified-native'")}
known={x[0] for x in db.execute("SELECT sha256 FROM objects")}
original_hashes=set(known)
target_set={x[0] for x in db.execute("SELECT target FROM targets")}
source_index=collections.defaultdict(set)
for t,s in db.execute("SELECT target,source FROM targets"):
    source_index[s].add(t)
seen=collections.Counter();errors=[];current=None
new_records=[]
sha=lambda b:hashlib.sha256(b).hexdigest()
def hashfile(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def target_path(s):
    if not isinstance(s,str):return None
    s=s.replace("\\","/")
    if re.search(r"(?:^|[/!])(?:clang_[^/!]+|host[^/!]*)/obj/",s):return None
    m=re.search(r"(?:^|[/!])(obj/[^!]+?\.o)$",s)
    if m and ".." not in pathlib.PurePosixPath(m[1]).parts:
        t=m[1]
        if t in target_set:return t
        for suffix in (".native.o",".original.o",".lto.o"):
            if t.endswith(suffix):
                alt=t[:-len(suffix)]+".o"
                if alt in target_set:return alt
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
def json_records(label,v,loc,inherited=None):
    if isinstance(v,list):
        for x in v:json_records(label,x,loc,None)
    elif isinstance(v,dict):
        fields=("target","path","object","target_path","object_path","relative_path","native_path","original_path","output","gn_target","gn_object","gn_object_path","name","object_target","device_target")
        targets={t for t in (target_path(v.get(f)) for f in fields) if t}
        if not targets:
            for f in ("source","source_path","source_relative_path","original_source"):
                s=v.get(f)
                if not isinstance(s,str):continue
                matches=source_index.get(s,set())
                if len(matches)==1:targets.update(matches)
        if not targets and inherited:targets={inherited}
        if len(targets)==1:
            t=next(iter(targets))
            hs={k:x for k,x in v.items() if isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) and ("sha" in k.lower() or k.lower() in ("native","original","object","lto","hash")) and not any(z in k.lower() for z in ("source","compiler","linker","archive","manifest","fixture","header","patch","zip","script","config"))}
            for k,h in hs.items():map_hash(h,t,"manifest-"+k,label["id"],v.get("source") if isinstance(v.get("source"),str) else None)
            evidence={k:v[k] for k in ("source","command","source_sha256","kind","origin","profile","status","result") if k in v}
            if evidence:db.execute("INSERT INTO target_evidence VALUES(?,?,?,?)",(t,label["id"],loc,json.dumps(evidence,separators=(",",":"))))
            if label["policy"]=="openat-overlay" and t=="obj/flutter/fml/platform/posix/fml.file_posix.o":
                new=v.get("corrected_native_sha256",v.get("new_native_sha256"))
                old=v.get("old_native_sha256")
                if new=="87ee52c490c2ca14680560995753257c00fc79f696e0dcad7f03764a6a40636e" and old=="54717f3675e99b9590a98fd6974a0545acb2c576fa1ac295131107cead1e069b":
                    db.execute("INSERT OR REPLACE INTO overlays VALUES(?,?,?,?)",(t,new,old,label["id"]))
        for k,x in v.items():
            if isinstance(x,(dict,list)):
                kt=target_path(k)
                if k in ("hashes","payload_hashes","object_hashes","comparison","native","original") and len(targets)==1:kt=next(iter(targets))
                json_records(label,x,loc,kt)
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
    if label["policy"]=="openat-overlay":
        policy="overlay-corrected" if loc.endswith(("file_posix.native.o","file_posix.original.o")) else "historical-overlay"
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
def verify_producer_manifest(z,label):
    # Producer status alone is insufficient, especially partial workflow failure.
    manifest=json.loads(z.read(label["manifest"]))
    aid=label["id"]
    inactive_target="obj/third_party/abseil-cpp/absl/base/internal/base.unscaledcycleclock.o"
    inactive_native="f61d2b817e5631ed4916611a2e22b0dd2991c0238d4ed9590746bb6b15efa019"
    inactive_raw="84c6699fb29e90fbc92be0256f88d8148c10078718a002c71bbe5ec4ad10f523"
    proof_file=out/"expected-inactive-unscaledcycleclock-proof.json"
    if label.get("format")=="stacktrace-proof":
        assert aid==18294565498 and label["policy"]=="mapping-only" and not label["expected_native"]
        proof=json.loads(z.read("source-ir-audit.json"))
        for k,v in {"target":"obj/third_party/abseil-cpp/absl/debugging/stacktrace.stacktrace.o","retained_artifact":18292159758,"retained_native_sha256":"ab55ea008114899c886534e9ee6023e182544138c2bc599249718ae5c6f772a4","source_pin":"ff6e8ce3e932c16cebd1611c8fc42c45080a0e55","original_cc1_equal":True,"no_compile":True,"actual_original_default_unwinder_returns_zero":True,"actual_original_backtrace_import_absent":True,"source_intentionally_disabled_default_generic_unwinder":True,"ordinary_original_identity":True,"active_provider":True,"not_functional_unwind_runtime_claim":True}.items():assert proof[k]==v,(k,proof.get(k),v)
        assert manifest["target"]==proof["target"] and manifest["native_sha256"]==proof["retained_native_sha256"] and manifest["original_sha256"]==proof["retained_original_sha256"]
        assert manifest["compile_exit"]==manifest["lower_exit"]==0 and manifest["historical_current_cc1_equal"] is True
        assert sha(z.read("stacktrace-original.ll"))==proof["ir_sha256"] and sha(z.read("stacktrace-native-disassembly.txt"))==proof["native_disassembly_sha256"]
        assert "static std::atomic<bool> disable_stacktraces(true)" in z.read("stacktrace-exact-helper.inc").decode()
        (out/"original-stacktrace-fallback-proof.json").write_text(json.dumps({"proof":proof,"producer_manifest":manifest},indent=2)+"\n")
        print("VERIFIED_ORIGINAL_DISABLED_UNWIND_PROOF",aid,proof["target"],flush=True)
        return
    if label["policy"]=="mapping-only":
        assert aid==18290803589 and not label["expected_native"]
        for k,v in {"target":inactive_target,"retained_artifact":18291570790,"native_sha256":inactive_native,"original_sha256":inactive_raw,"compile_exit":0,"driver_equal":True,"canonical_current_previous_command_equal":True,"defined_external_symbols":0,"preprocessor_no_active_unscaled_implementation":True,"active_provider":False,"ordinary_original_identity":True,"source_recompiled":False}.items():assert manifest[k]==v,(k,manifest.get(k),v)
        assert manifest["macros"]["ABSL_USE_UNSCALED_CYCLECLOCK_DEFAULT"]=="0" and manifest["macros"]["TARGET_OS_IPHONE"]=="1" and manifest["macros"]["TARGET_OS_SIMULATOR"]=="0"
        proof_file.write_text(json.dumps(manifest,indent=2)+"\n")
        print("VERIFIED_EXACT_INACTIVE_SOURCE_PROOF",aid,inactive_target,flush=True)
        return
    rr=manifest if isinstance(manifest,list) else manifest["objects"]
    by_target={r["target"]:r for r in rr};assert len(by_target)==len(rr)
    verified=[]
    for t,h in label["expected_native"].items():
        r=by_target[t];assert r["native_sha256"]==h and r.get("compile_exit",r.get("exit"))==0,(aid,t,r)
        original=r["original_sha256"];assert re.fullmatch("[0-9a-f]{64}",original)
        if t==inactive_target:
            proof=json.loads(proof_file.read_text())
            assert aid==18291570790 and r["status"]=="failed" and r["defined_count"]==0 and r["historical_current_cc1_equal"] is True and original==inactive_raw and h==inactive_native and r["source_sha256"]==proof["source_sha256"]
            assert "no active external symbols" in r["error"]
        elif t=="obj/third_party/abseil-cpp/absl/debugging/stacktrace.stacktrace.o":
            proof=json.loads((out/"original-stacktrace-fallback-proof.json").read_text())
            assert aid==18292159758 and proof["producer_manifest"]==r and h=="ab55ea008114899c886534e9ee6023e182544138c2bc599249718ae5c6f772a4"
            assert r["compile_exit"]==r["lower_exit"]==0 and r["historical_current_cc1_equal"] is True
            assert r["mach_o"]=={"cpu":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"}
        elif label.get("format")=="dart-direct":
            assert "error" not in r and "native_sha256" in r
            proof=json.loads(z.read("driver-proofs/"+pathlib.Path(t).name+".json"))
            assert proof["cc1_equal"] is True and proof["effective_triple"]=="arm64-apple-ios15.0.0" and proof["original_cc1"]==proof["current_cc1"], (aid,t)
            expected_imports={"common_embedder_dart_io.socket_base_posix.o":["_recvmsg","_sendmsg"],"libdart_builtin.fdutils_macos.o":["_ioctl"],"libdart_builtin.file_macos.o":["_copyfile"],"common_embedder_dart_io.platform_macos.o":["_CFLocaleCopyCurrent","_CFLocaleGetIdentifier","_sigaction","_sigprocmask"]}[pathlib.Path(t).name]
            assert r["required_actual_unresolved_imports"]==expected_imports
        elif label.get("format")=="metal-direct":
            assert r["cc1_equal"] is True and r["compile_exit"]==0 and not r.get("error"),(aid,t)
            assert manifest["engine_source_commit"]=="95122026668d749d712dbdb069255e7385e5029f"
            proof=json.loads(z.read("driver-proofs/"+pathlib.Path(t).name+".json"))
            assert proof["cc1_equal"] is True and proof["effective_triple"]=="arm64-apple-ios15.0.0" and proof["original_cc1"]==proof["current_cc1"],(aid,t)

        elif label.get("format")=="inactive-native":
            assert r["status"]=="verified-native" and r["defined_count"]==r["undefined_count"]==0
            assert r["ordinary_original_identity"] is True and r["expected_inactive"] is True and r["active_provider"] is False
            assert r["historical_current_cc1_equal"] is True and r["preprocessor_guard_defined"] is False
            assert r["defined_external_symbols"]==r["undefined_external_symbols"]==0
            assert r["abseil_source_commit"]=="ff6e8ce3e932c16cebd1611c8fc42c45080a0e55"
            assert r["mach_o"]=={"cpu":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"}
            g=r["expected_inactive_source_guard"];m=r["device_macro_proof"]
            assert m["__APPLE__"]==m["__aarch64__"]=="1" and all(m[x] is None for x in ("__ELF__","__linux__","_WIN32",g))
            proofbase="per-target/"+t.removesuffix(".o")
            assert sha(z.read(proofbase+"/device-macros.txt"))==r["preprocessor_sha256"]
            assert json.loads(z.read(proofbase+"/driver-proof.json"))["equal"] is True
            assert not z.read(proofbase+"/defined.txt").strip() and not z.read(proofbase+"/undefined.txt").strip()
            assert not macho(z.read(r["native_path"]))[-1]
        else:
            assert r["status"]=="verified-native" and r["defined_count"]>0,(aid,t,r.get("status"))
            assert r["mach_o"]=={"cpu":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"}
            assert r.get("historical_current_cc1_equal",r.get("exact_canonical_driver_replay")) is True
        if t=="obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalSkia.o":
            assert aid==18294535723 and label["format"]=="metal-direct"
            assert r["source_sha256"]=="e5302dcb592fbc19ce7d39e0df13752c54df07bdb9c44a3deb81da10d2473274"
            assert any(x in ("-DSLIMPELLER","-DSLIMPELLER=1") for x in r["command"])
            assert "FlutterDarwinContextMetalSkia" not in z.read("skia-slimpeller-symbols.txt").decode()
            assert not macho(z.read("native/"+t))[-1]
        if t=="obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinExternalTextureMetal.o":
            assert aid==18294535723 and label["format"]=="metal-direct"
            actual={v[0] for v in macho(z.read("native/"+t))[-1] if v[1]=="undefined"}
            required={"_CVMetalTextureCacheFlush","_CVMetalTextureCacheCreateTextureFromImage","_CVMetalTextureGetTexture","_CVPixelBufferRelease","_CVBufferRelease"}
            assert required<=actual and all(x in z.read("external-video-real-imports.txt").decode() for x in required)
        # Direct raw/native payload bytes must be present, independently hashed.
        payload_name=t if label.get("format")=="metal-direct" else pathlib.Path(t).name
        np=r.get("native_path","native/"+payload_name)
        op=r.get("original_path","original/"+payload_name)
        assert sha(z.read(np))==h and sha(z.read(op))==original,(aid,t,np,op)
        if aid==18294648757:
            required={"_sysctlbyname"} if t.endswith("cpu_detect.cpu_detect.o") else {"_sysctl","_pthread_threadid_np"}
            assert r["active_provider"] is True and r["expected_inactive"] is False and r["ordinary_original_identity"] is True
            assert set(r["required_real_c_imports"])==required
            actual={v[0] for v in macho(z.read(np))[-1] if v[1]=="undefined"}
            assert required<=actual and required<=set(r["observed_undefined_C_imports"]),(t,actual,required)
            assert not any(v.startswith("__Z") and any(n in v for n in ("sysctl","pthread_threadid_np")) for v in actual)
            print("VERIFIED_ACTUAL_ABSL_FINAL_C_IMPORTS",t,sorted(required),flush=True)
        verified.append({"target":t,"native_sha256":h,"original_sha256":original,"native_path":np,"original_path":op,"source_sha256":r["source_sha256"],"inactive":t==inactive_target or label.get("format")=="inactive-native" or t=="obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalSkia.o","producer_manifest":label["manifest"]})
    (out/f"verified-producer-objects-{aid}.json").write_text(json.dumps(verified,indent=2)+"\n")
    print("VERIFIED_PER_OBJECT_PRODUCER_MANIFEST",aid,len(verified),flush=True)
def process(label):
    p=tmp/(label["name"]+".zip");aid=label["id"];head=None;run=None
    try:
        q=subprocess.run(["gh","api",f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{aid}"],capture_output=True,text=True,timeout=60)
        if q.returncode:raise ValueError("artifact metadata unavailable")
        info=json.loads(q.stdout);assert info["id"]==aid;assert not info["expired"]
        wf=info.get("workflow_run") or {};head=wf.get("head_sha");run=wf.get("id")
        digest=info.get("digest","")
        assert re.fullmatch("sha256:[0-9a-f]{64}",digest),("missing trusted GitHub digest",aid)
        if label.get("sha"):assert digest=="sha256:"+label["sha"],("manifest GitHub digest mismatch",aid)
        else:label["sha"]=digest[7:]
        qrun=subprocess.run(["gh","api",f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{run}"],capture_output=True,text=True,timeout=60)
        assert qrun.returncode==0
        provenance=json.loads(qrun.stdout)
        assert provenance["head_sha"]==head and provenance["id"]==run
        assert run==label["expected_run"] and head==label["expected_head"] and provenance.get("conclusion")==label["expected_conclusion"]
        label["producer_conclusion"]=provenance.get("conclusion")
        label["producer_path"]=provenance.get("path")
        label["expires_at"]=info.get("expires_at")
        label["size_in_bytes"]=info.get("size_in_bytes")
        label["producer_run_id"]=run
        label["producer_head_sha"]=head
        with p.open("wb") as f:
            q=subprocess.run(["gh","api",f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{aid}/zip"],stdout=f,stderr=subprocess.PIPE,timeout=240)
        if q.returncode:raise ValueError("artifact download unavailable: "+q.stderr.decode(errors="replace")[:250])
        actual=hashfile(p)
        if actual!=label["sha"]:raise ValueError("artifact SHA mismatch "+actual)
        status="verified";detail=None
        with zipfile.ZipFile(p) as z:
            verify_producer_manifest(z,label)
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
    db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?,?,?,?,?,?)",(aid,label["name"],label.get("sha"),label["role"],label["policy"],status,detail,head,run,p.stat().st_size if p.exists() else None))
    db.commit()
    p.unlink(missing_ok=True)
for label in rows:
    prev=covered()
    oldlen=len(known)
    if db.execute("SELECT 1 FROM artifacts WHERE id=?",(label["id"],)).fetchone():
        label["already_indexed"]=True
    else:process(label)
    after=covered()
    assert after-prev==set(label["expected_native"]),(label["id"],sorted(after-prev),sorted(label["expected_native"]))
    assert db.execute("SELECT status FROM artifacts WHERE id=?",(label["id"],)).fetchone()[0]=="verified",label["id"]
    for target,h in label["expected_native"].items():
        row=db.execute("SELECT o.status,o.kind,o.platform,o.minos,o.triple FROM objects o JOIN mappings m USING(sha256) JOIN occurrences a USING(sha256) WHERE m.target=? AND m.sha256=? AND a.artifact_id=?",(target,h,label["id"])).fetchone()
        assert row==("verified-native","macho-ios-arm64-min15",2,0xf0000,"arm64-apple-ios15.0"),(label["id"],target,h,row)
    if label.get("format")=="inactive-native":
        for h in label["expected_native"].values():
            assert db.execute("SELECT COUNT(*) FROM symbols WHERE sha256=?",(h,)).fetchone()[0]==0
    if label["id"]==18291570790:
        assert db.execute("SELECT COUNT(*) FROM symbols WHERE sha256=? AND direction='defined'",("f61d2b817e5631ed4916611a2e22b0dd2991c0238d4ed9590746bb6b15efa019",)).fetchone()[0]==0
        assert db.execute("SELECT COUNT(*) FROM mappings m JOIN objects o USING(sha256) WHERE m.target=? AND m.sha256=? AND o.status='verified-ir-not-native'",("obj/third_party/abseil-cpp/absl/base/internal/base.unscaledcycleclock.o","84c6699fb29e90fbc92be0256f88d8148c10078718a002c71bbe5ec4ad10f523")).fetchone()[0]>0
    new_records.append({"artifact":label["id"],"name":label["name"],"new_unique_payload_bytes_identities":len(known)-oldlen,"new_exact_target_identities":len(after-prev),"targets":sorted(after-prev)})
(out/"verified-increment-input-manifest.json").write_text(json.dumps(rows,indent=2)+"\n")
db.executescript("DROP VIEW provider_inventory;DROP TABLE dispositions;DROP TABLE canonical_runtime;")
# Create a reusable provider view without falsely claiming that raw bitcode,
# an old alternative, or excluded private-SDK prototypes are link candidates.
db.executescript("""
CREATE INDEX IF NOT EXISTS sym_by_name ON symbols(symbol,direction);
CREATE INDEX IF NOT EXISTS occ_by_sha ON occurrences(sha256);
CREATE INDEX IF NOT EXISTS map_by_sha ON mappings(sha256);
CREATE INDEX IF NOT EXISTS map_by_target ON mappings(target);
CREATE TABLE canonical_runtime AS SELECT DISTINCT m.target,m.sha256 FROM mappings m JOIN occurrences a ON a.sha256=m.sha256 WHERE a.occurrence_policy='canonical-active' AND (m.target LIKE 'obj/flutter/third_party/libcxx/%' OR m.target LIKE 'obj/flutter/third_party/libcxxabi/%');
CREATE INDEX canonical_runtime_target ON canonical_runtime(target,sha256);
CREATE TABLE dispositions AS SELECT o.sha256,
       CASE
        WHEN o.status='verified-ir-not-native' THEN 'LTO-evidence-not-native'
        WHEN o.sha256 IN ('f61d2b817e5631ed4916611a2e22b0dd2991c0238d4ed9590746bb6b15efa019','c88e2fbed0ff14fc61e301f48a804de32288a14f07be77d4ce9d5b57b70cce5c','22dca196df4aa2c2175c252c29aad634c38d0165974463f3af4b1e33cd445580','a1567d6e5a31d174972c2d082fd80bd15441811d91efe19218123b463a700e76','d5a42dc5739f01fba502cb92ed428a7786ac25b3eb0de43051bf4e85a3ffa005','e16559cd4a883618fcc36304a2ce554f543c87325cf6f510eadf07574d4adbe5','8b66796480f1b2d7a13939488786306d64fa7e503f535d0da7cff217db776da2') THEN 'verified-native-inactive-exact-source'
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
summary={"artifact_count":len(art),"increment_artifact_count":len(rows),"artifact_status":dict(collections.Counter(x[2] for x in art)),"unavailable_artifacts":[{"id":a,"label":b,"status":c,"detail":d} for a,b,c,d in art if c!="verified"],"payload_scan_errors":errors,"unique_objects_by_kind":dict(seen),"object_occurrences":db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0],"distinct_indexed_symbol_names":db.execute("SELECT COUNT(DISTINCT symbol) FROM symbols").fetchone()[0],"symbol_occurrences":db.execute("SELECT COUNT(*) FROM symbols").fetchone()[0],"native_provider_names":db.execute("SELECT COUNT(DISTINCT symbol) FROM provider_inventory WHERE direction='defined' AND disposition IN('native-mixed-profile-candidate','canonical-runtime-native','authoritative-ABI-corrected')").fetchone()[0],"baseline_device_targets":baseline,"baseline_native_target_identity":native,"baseline_verified_lto_target_identity":lto,"baseline_any_retained_valid_target_identity":either,"baseline_no_retained_valid_payload":baseline-either,"unmapped_valid_unique_objects":unmapped,"authoritative_overlays":[dict(zip(("target","corrected_sha256","old_sha256","artifact_id"),r)) for r in db.execute("SELECT * FROM overlays ORDER BY target")],"caveat":"Retained actual object bytes are indexed, not SDK/link/runtime verification. LTO symbols are evidence, not linkable native providers. Prototype or old SDK profile alternatives never imply compatibility. Current pointer authentication/system ABI remain unverified."}
summary["prior_exact_target_identity"]=len(prior)
summary["new_exact_target_identity"]=len(covered()-prior)
summary["new_unique_payload_content_identities"]=len(known-original_hashes)
summary["increment_artifact_target_delta"]=new_records
summary['expected_increment_target_identity']=sum(r['expected_new'] for r in rows)
print('EXPECTED_VS_ACTUAL_INCREMENT_DELTA',summary['expected_increment_target_identity'],len(covered()-prior),flush=True)
for rec,label in zip(new_records,rows):
    print('PER_ARTIFACT_TARGET_DELTA',rec['artifact'],rec['name'],rec['new_exact_target_identities'],'expected',label['expected_new'],flush=True)
summary["new_native_target_identity"]=native-len(prior_native)
summary["new_inactive_exact_native_identity"]=0
summary["original_disabled_default_unwind_identity"]={"target":"obj/third_party/abseil-cpp/absl/debugging/stacktrace.stacktrace.o","proof_artifact":18294565498,"producer_artifact":18292159758,"default_unwind_functional":False,"native_sha256":"ab55ea008114899c886534e9ee6023e182544138c2bc599249718ae5c6f772a4"}
summary["new_active_native_candidate_identity"]=len(expected)
summary["artifact_scan_new_objects_by_kind"]=dict(seen)
summary["unique_objects_by_kind"]=dict(db.execute("SELECT kind,COUNT(*) FROM objects GROUP BY kind"))
summary["proof_only_mapped_identity"]=db.execute("SELECT COUNT(DISTINCT m.target) FROM mappings m JOIN targets t ON t.target=m.target JOIN objects o ON o.sha256=m.sha256 JOIN dispositions d ON d.sha256=o.sha256 WHERE o.status='verified-native' AND d.disposition='historical-or-proof-only'").fetchone()[0]
summary["missing_by_source_group"]=dict(collections.Counter("/".join(s.split("/")[:3]) for s, in db.execute("SELECT source FROM targets t WHERE NOT EXISTS(SELECT 1 FROM mappings m JOIN objects o ON o.sha256=m.sha256 WHERE m.target=t.target AND o.status IN('verified-native','verified-ir-not-native'))")))
def missing_group(t):
    p=t.split("/")
    if p[:3]==["obj","flutter","third_party"]:return "/".join(p[:4])
    return "/".join(p[:4] if p[:2]==["obj","BUILD_DIR"] else p[:3])
summary["missing_by_target_group"]=dict(collections.Counter(missing_group(t) for t, in db.execute("SELECT target FROM targets t WHERE NOT EXISTS(SELECT 1 FROM mappings m JOIN objects o ON o.sha256=m.sha256 WHERE m.target=t.target AND o.status IN('verified-native','verified-ir-not-native'))")))
assert "obj/third_party/abseil-cpp" not in summary["missing_by_target_group"]
summary["missing_by_prior_evidence"]=dict(collections.Counter(st for st, in db.execute("SELECT status FROM targets t WHERE NOT EXISTS(SELECT 1 FROM mappings m JOIN objects o ON o.sha256=m.sha256 WHERE m.target=t.target AND o.status IN('verified-native','verified-ir-not-native'))")))
summary["retention_short_increment_inputs"]=json.loads((out/"prior-summary.json").read_text()).get("retention_short_increment_inputs",[])+[dict(id=r["id"],name=r["name"],sha=r["sha"],expires_at=r.get("expires_at"),size_in_bytes=r.get("size_in_bytes"),producer_run_id=r.get("producer_run_id")) for r in rows if (r.get("expires_at") or "")<"2027-02-01"]
summary["prior_index_artifact"]={"id":18294568454,"sha256":"ec07a04fe8f209a7caf493f5020698f0e6cff0d40f173c0f680eb028f675abe1"}
summary["unmapped_new_valid"]=[dict(zip(("sha256","kind","artifact","location"),x)) for x in db.execute("SELECT o.sha256,o.kind,a.artifact_id,MIN(a.location) FROM objects o JOIN occurrences a ON a.sha256=o.sha256 WHERE o.status IN('verified-native','verified-ir-not-native') AND NOT EXISTS(SELECT 1 FROM mappings m JOIN targets t ON t.target=m.target WHERE m.sha256=o.sha256) GROUP BY o.sha256") if x[0] not in original_hashes]
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("GLOBAL_BATCH_SYMBOL_INDEX_SUMMARY",json.dumps({k:v for k,v in summary.items() if k not in ("payload_scan_errors","increment_artifact_target_delta","unmapped_new_valid","missing_by_source_group","retention_short_increment_inputs")}),flush=True)
with (out/"baseline-missing-valid-payload.csv").open("w") as f:
    w=csv.writer(f);w.writerow(("target","source","historical_status"))
    w.writerows(db.execute("SELECT t.target,t.source,t.status FROM targets t WHERE NOT EXISTS(SELECT 1 FROM mappings m JOIN objects o ON o.sha256=m.sha256 WHERE m.target=t.target AND o.status IN('verified-native','verified-ir-not-native')) ORDER BY t.target"))
# Small sanity test: ordinary Dart C functions and exactly two ABI-repaired
# C names must have actual import/defined evidence, and overlay count four.
assert baseline==3067 and either==3018+len(expected) and len(covered()-prior)==len(expected) and set(covered()-prior)==expected and len(summary["authoritative_overlays"])==5
assert db.execute("SELECT COUNT(*) FROM dispositions WHERE disposition='verified-native-inactive-exact-source'").fetchone()[0]==7
assert summary['artifact_count']==123+len(rows) and summary['artifact_status']=={'verified':123+len(rows)} and not errors
assert db.execute("SELECT COUNT(*) FROM overlays f JOIN objects o ON o.sha256=f.authoritative_sha256 WHERE f.artifact_id=18242577158 AND o.status='verified-native'").fetchone()[0]==1
assert db.execute("SELECT COUNT(*) FROM provider_inventory WHERE symbol='_Dart_Initialize' AND direction='defined' AND status='verified-native'").fetchone()[0]>0
for s in ("_Dart_Initialize","_Dart_Cleanup","_open","_gettimeofday","__Z4openPKciz","__Z12gettimeofdayP7timevalPv"):
    print("INDEX_SYMBOL_SANITY",s,list(db.execute("SELECT direction,disposition,COUNT(DISTINCT sha256) FROM provider_inventory WHERE symbol=? GROUP BY direction,disposition",(s,))),flush=True)
db.close()
