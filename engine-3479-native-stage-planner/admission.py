#!/usr/bin/env python3
"""Runner-local, streaming native object admission. No network, archive creation or linker."""
import argparse
import collections
import contextlib
import hashlib
import json
import os
import pathlib
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import zipfile

import planner as p

CHUNK = 1024 * 1024
MAX_METADATA = 64 * 1024 * 1024
MAX_MEMBER = 512 * 1024 * 1024
MAX_EXPANDED = 2 * 1024 * 1024 * 1024
MAX_MEMBERS = 20000

class AdmissionError(p.PlanError):
    pass

def require(ok, message):
    if not ok:
        raise AdmissionError(message)

def verify_plan(plan, graph, catalog):
    """Rebuild the entire planner output from explicit identities, never trust a ready flag alone."""
    require(isinstance(plan, dict) and plan.get("metadata_plan_complete") is True, "complete reviewed metadata plan required")
    require(plan.get("link_permitted") is False and plan.get("payload_admission_verified") is False
            and plan.get("strict_link_verified") is False and plan.get("raw_lto_link_verified") is False,
            "upstream plan falsely claims admission/link")
    choices = []
    for entry in plan["ordered_entries"]:
        rows = [entry] if entry["kind"] == "object" else entry["members"]
        for row in rows:
            candidate = row["candidate"]
            require(isinstance(candidate, dict), "missing candidate in complete plan")
            require(candidate["candidate_id"] == f"{candidate['artifact']['artifact_id']}:{candidate['native_sha256']}:{candidate['profile']}",
                    "candidate identity not bound to selected profile/hash")
            choices.append({"target":candidate["target"],"candidate_id":candidate["candidate_id"]})
    expected = p.select_plan(graph, catalog, choices)
    # Artifact scheduling order is not linker order; a reviewed selection file may be unsorted.
    # Normalize only this nonsemantic list, never original direct/member order.
    lhs=dict(expected); rhs=dict(plan)
    lhs["artifacts"]=sorted(expected["artifacts"],key=lambda z:z["artifact_id"])
    rhs["artifacts"]=sorted(plan["artifacts"],key=lambda z:z["artifact_id"])
    require(lhs == rhs, "plan differs from exact graph/explicit selection/catalog")
    require(expected["metadata_plan_complete"] is True and not expected["issues"], "incomplete plan")
    selected={t:catalog[t][key] for t,key in ((r["target"],r["candidate_id"]) for r in choices)}
    for t,c in selected.items():
        prefix="generated-profile-native/" if c["profile"]=="generated-shader-profile" else "native/"
        require(c["native_member"]==prefix+t,"raw or noncanonical native member path cannot be selected")
        require(type(c["raw_retained"]) is bool and (c["raw_retained"] is False)==(c["profile"]=="source-header-port-native-only"),
                "native-only retention profile inconsistent")
    return selected

def hash_copy(source, destination=None, expected_bytes=None, cap=MAX_MEMBER):
    h = hashlib.sha256()
    size = 0
    while True:
        buf = source.read(CHUNK)
        if not buf:
            break
        size += len(buf)
        require(size <= cap, "stream exceeded byte limit")
        h.update(buf)
        if destination is not None:
            destination.write(buf)
    if expected_bytes is not None:
        require(size == expected_bytes, "actual byte length mismatch")
    return h.hexdigest(), size

def read_small(z, name):
    name = p.path(name)
    try:
        info = z.getinfo(name)
    except KeyError as ex:
        raise AdmissionError("missing metadata member: " + name) from ex
    require(not info.is_dir() and info.file_size <= MAX_METADATA, "metadata member oversized/not a file")
    with z.open(info) as f:
        data = f.read(MAX_METADATA+1)
    require(len(data) == info.file_size and len(data) <= MAX_METADATA, "metadata size mismatch")
    return data

def zip_members(z):
    members = z.infolist()
    require(len(members) <= MAX_MEMBERS, "too many ZIP entries")
    seen, files, total = set(), set(), 0
    for info in members:
        name = info.filename
        isdir = info.is_dir()
        checked = p.path(name[:-1] if isdir else name)
        require(checked not in seen, "duplicate/colliding ZIP member: " + checked)
        seen.add(checked)
        mode = (info.external_attr >> 16) & 0xFFFF
        kind = stat.S_IFMT(mode)
        require(kind in (0, stat.S_IFDIR if isdir else stat.S_IFREG),
                "ZIP link/special type rejected: " + checked)
        require(not (info.flag_bits & 1), "encrypted ZIP entry rejected")
        require(0 <= info.file_size <= MAX_MEMBER, "ZIP member exceeds limit")
        if isdir:
            require(info.file_size == 0, "directory with data")
        else:
            files.add(checked)
        total += info.file_size
        require(total <= MAX_EXPANDED, "ZIP total expanded size exceeds limit")
    for name in seen:
        parts = name.split("/")
        require(not any("/".join(parts[:i]) in files for i in range(1,len(parts))),
                "ZIP file/directory ancestor collision")
    return files

def validate_meta(meta, expected):
    require(meta.get("id") == expected["artifact_id"] and meta.get("expired") is False,
            "artifact identity unavailable/expired")
    require(meta.get("digest") == "sha256:" + expected["zip_sha256"]
            and meta.get("size_in_bytes") == expected["zip_bytes"], "artifact metadata digest/size mismatch")
    if expected.get("expires_at") is not None:
        require(meta.get("expires_at") == expected["expires_at"], "artifact expiry differs from planned receipt")

class LocalArtifactProvider:
    """Offline provider. Later runner may implement the same context manager for one downloaded temp ZIP."""
    def __init__(self, directory):
        self.directory = pathlib.Path(directory).resolve(strict=True)
    @contextlib.contextmanager
    def __call__(self, expected):
        aid = str(p.positive(expected["artifact_id"], "artifact id"))
        files = [self.directory/(aid+".zip"), self.directory/(aid+".meta.json")]
        for f in files:
            require(f.is_file() and not f.is_symlink() and f.resolve(strict=True).is_relative_to(self.directory),
                    "missing/unsafe local artifact file")
        require(files[1].stat().st_size <= MAX_METADATA, "oversized artifact metadata")
        yield files[0], p.json_data(files[1].read_bytes())

@contextlib.contextmanager
def verified_zip(path, meta, expected):
    validate_meta(meta, expected)
    path = pathlib.Path(path)
    require(path.is_file() and not path.is_symlink(), "not a regular artifact path")
    with path.open("rb") as f:
        start = os.fstat(f.fileno())
        require(stat.S_ISREG(start.st_mode) and start.st_size == expected["zip_bytes"], "ZIP physical size mismatch")
        h,n = hash_copy(f, expected_bytes=expected["zip_bytes"], cap=expected["zip_bytes"])
        require(h == expected["zip_sha256"], "ZIP SHA mismatch")
        f.seek(0)
        with zipfile.ZipFile(f, "r") as z:
            names = zip_members(z)
            # Full CRC read, deliberately no raw materialization.
            require(z.testzip() is None, "ZIP CRC mismatch")
            yield z,names
        end = os.fstat(f.fileno())
        require((start.st_dev,start.st_ino,start.st_size,start.st_mtime_ns) ==
                (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns), "artifact changed during admission")

def expected_status(c):
    if c["profile"] == "source-header-port-native-only":
        return "verified-native-only-raw-regeneration-match"
    if c["profile"] == "source-dependency-port":
        return "verified-modified-dependency-native-and-raw"
    if c["profile"] == "generated-shader-profile":
        return "verified-generated-profile-native-and-raw"
    if c["profile"] == "original-generated" and c["source_schema"] == "compact":
        return "verified-generated-version-native-and-raw"
    return "verified-native-and-raw"

def compare_row(row, c):
    require(row.get("target") == c["target"] and row.get("status") == expected_status(c),
            "selected target/status differs from producer receipt")
    for k in ("native_sha256","native_bytes","raw_sha256","raw_bytes"):
        require(row.get(k) == c[k], "producer receipt object mismatch: " + k)
    for k in ("source_sha256","source_blob_sha","source_ported_sha256","dependency_patch_sha256",
              "abi_equivalence_proof_sha256","generated_header_sha256","generated_source_sha256","old_source_admission_sha256"):
        if k in c:
            require(row.get(k) == c[k], "producer receipt provenance mismatch: " + k)
    if "native_platform" in row:
        require(p.platform(row["native_platform"]) == c["native_platform"], "producer native platform differs")
    else:
        require(c["source_schema"] == "v7", "producer native platform evidence missing")
        # Older normalized ledger binds this row; actual Mach-O is always checked independently.
    if not c["canonical_eligible"] and c["profile"] != "generated-shader-profile":
        require(row.get("canonical_eligible") is False, "modified profile producer claimed canonical eligibility")
    if c["profile"] == "generated-shader-profile":
        require(row.get("canonical_credit") == 0 and row.get("canonical_original_candidate") is False
                and row.get("native_path") == c["native_member"] and row.get("raw_path") == c["raw_member"]
                and row.get("physical_gpu_verified") is False, "shader alternate producer identity mismatch")
    if c["profile"] == "source-header-port-native-only":
        require(c["raw_retained"] is False and row.get("raw_retained") is False
                and row.get("raw_regeneration_match") is True
                and row.get("raw_regenerated_sha256") == c["raw_sha256"]
                and row.get("raw_regenerated_bytes") == c["raw_bytes"]
                and row.get("raw_lto_link_verified") is False
                and row.get("deterministic_raw_regeneration_exit") == 0
                and row.get("raw_regeneration_actual_driver") == row.get("actual_driver")
                and row.get("retained_payload_kinds") == ["native"], "native-only raw replay evidence differs")
    if c["source_schema"] == "compact":
        for k in ("historical_driver","actual_driver"):
            driver = row.get(k)
            require(isinstance(driver,list) and p.sha(json.dumps(driver,separators=(",",":")).encode()) ==
                    c[k+"_sha256"], "actual driver receipt differs: " + k)
    if c["payload_layout"] == "tar.zst":
        require(row.get("payload_container") == c["payload_container"] and row.get("payload_layout") == "tar.zst",
                "packed producer layout mismatch")

def verify_manifest(z, candidate, cache):
    member=candidate["manifest"]
    if member not in cache:
        raw=read_small(z,member)
        data=p.json_data(raw)
        if isinstance(data,dict):
            rows=[data]
        else:
            require(isinstance(data,list),"unexpected producer manifest shape")
            rows=data
        indexed={}
        for row in rows:
            require(isinstance(row,dict) and "target" in row,"invalid producer provenance row")
            t=p.path(row["target"],target=True)
            require(t not in indexed,"duplicate actual producer receipt target")
            indexed[t]=row
        cache[member]=(raw,isinstance(data,dict),indexed)
    raw,is_dict,indexed=cache[member]
    if candidate.get("manifest_sha256") is not None:
        require(p.sha(raw) == candidate["manifest_sha256"], "receipt-lock manifest SHA mismatch")
    if candidate.get("summary_sha256") is not None:
        sm=candidate["summary_member"]
        # Separate cache key avoids merging a manifest and a summary identity.
        key=("summary",sm)
        if key not in cache:cache[key]=read_small(z,sm)
        require(p.sha(cache[key]) == candidate["summary_sha256"], "receipt-lock summary SHA mismatch")
    require(is_dict==(candidate["source_schema"]=="generated-shader-profile"),"unexpected actual producer manifest shape")
    require(candidate["target"] in indexed,"missing actual producer receipt row")
    compare_row(indexed[candidate["target"]],candidate)

def verify_macho(file):
    with file.open("rb") as f:
        header=f.read(32)
        require(len(header)==32, "truncated Mach-O header")
        magic,cpu,sub,filetype,ncmds,sizeofcmds,flags,reserved=struct.unpack("<8I",header)
        require(magic==0xfeedfacf and cpu==0x0100000c and filetype==1, "native object not ARM64 MH_OBJECT")
        size=file.stat().st_size
        require(0<ncmds<=4096 and sizeofcmds<=size-32 and sizeofcmds<=MAX_METADATA,
                "invalid Mach-O load command extent")
        off=0; builds=[]
        for _ in range(ncmds):
            head=f.read(8)
            require(len(head)==8, "truncated Mach-O load command")
            cmd,n=struct.unpack("<II",head)
            require(n>=8 and n%8==0 and off+n<=sizeofcmds, "malformed Mach-O load command")
            rest=f.read(n-8)
            require(len(rest)==n-8, "truncated Mach-O load command body")
            if cmd==0x32:
                require(n>=24, "short LC_BUILD_VERSION")
                plat,minos,sdk,ntools=struct.unpack_from("<4I",rest)
                require(n==24+8*ntools,"malformed LC_BUILD_VERSION tools")
                builds.append((plat,minos))
            off+=n
        require(off==sizeofcmds and builds==[(2,0xf0000)], "native object not exact iPhoneOS platform/min15")
    return {"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":983040}

def native_destination(stage, c):
    target=p.path(c["target"],target=True)
    dst=stage/target
    dst.parent.mkdir(parents=True,exist_ok=True)
    require(dst.parent.resolve().is_relative_to(stage.resolve()),"native staging path escaped")
    require(not dst.exists(),"duplicate staged target")
    return dst

def admit_native(source, stage, c):
    dst=native_destination(stage,c)
    with dst.open("xb") as out:
        h,n=hash_copy(source,out,expected_bytes=c["native_bytes"])
    require(h==c["native_sha256"],"selected native SHA mismatch")
    macho=verify_macho(dst)
    return {"target":c["target"],"candidate_id":c["candidate_id"],"native_sha256":h,"native_bytes":n,
            "profile":c["profile"],"macho":macho,"raw_credited":False}

class HashingReader:
    """Read decompressed stream exactly once, including trailing tar padding."""
    def __init__(self, stream, cap):
        self.stream=stream;self.cap=cap;self.size=0;self.hash=hashlib.sha256()
    def read(self,n=-1):
        if n<0: n=CHUNK
        data=self.stream.read(n)
        self.size+=len(data)
        require(self.size<=self.cap,"inner tar expanded bytes exceed limit")
        self.hash.update(data)
        return data

def packed_admit(z,names,candidates,stage,scratch):
    require(candidates,"no packed selection")
    first=candidates[0];pack=first["packed"];container=first["payload_container"]
    require(all(c["payload_layout"]=="tar.zst" and c["packed"]==pack and c["payload_container"]==container
                for c in candidates),"conflicting packed plans for same artifact")
    require(not any(n.startswith(("raw/","native/")) for n in names),"packed ZIP also has ambiguous direct payloads")
    r=p.json_data(read_small(z,"packed-payload-receipt.json"))
    require(r["container"]==container and r["container_sha256"]==pack["container_sha256"]
            and r["tar_sha256"]==pack["tar_sha256"] and r["all_inner_members_verified"] is True
            and r["prior_artifacts_modified"] is False,"packed receipt identity mismatch")
    # Packed member receipts must also bind to actual producer provenance rows,
    # including unselected/raw members. Do not rely on the container receipt alone.
    require(all(c["manifest_artifact"]["artifact_id"]==c["artifact"]["artifact_id"]
                and c["manifest"]==first["manifest"] for c in candidates),
            "packed artifact requires one co-located producer manifest")
    provenance=p.json_data(read_small(z,first["manifest"]))
    require(isinstance(provenance,list),"packed producer manifest not an array")
    rows={}
    for row in provenance:
        target=p.path(row["target"],target=True)
        require(target not in rows,"duplicate packed producer provenance target")
        rows[target]=row
    members=r["members"]
    require(isinstance(members,list) and len(members)==pack["packed_members"]<=MAX_MEMBERS,"packed receipt member count mismatch")
    member_map={}
    for m in members:
        name=p.path(m["path"])
        require(name.startswith(("raw/","native/")),"unexpected packed member prefix")
        p.path(name.split("/",1)[1],target=True)
        require(name not in member_map,"duplicate packed receipt path")
        p.digest(m["sha256"]);p.positive(m["bytes"],"packed member bytes")
        kind,target=name.split("/",1)
        require(target in rows and kind in rows[target].get("retained_payload_kinds",[])
                and rows[target].get(kind+"_sha256")==m["sha256"]
                and rows[target].get(kind+"_bytes")==m["bytes"]
                and rows[target].get("status")==m["status"], "packed member and producer provenance differ")
        require(m["bytes"]<=MAX_MEMBER,"packed member exceeds cap")
        member_map[name]=m
    selected={c["native_member"]:c for c in candidates}
    require(len(selected)==len(candidates),"ambiguous selected packed member path")
    for name,c in selected.items():
        require(name in member_map and member_map[name]["sha256"]==c["native_sha256"]
                and member_map[name]["bytes"]==c["native_bytes"] and member_map[name]["status"]==expected_status(c),
                "selected member not in verified packed receipt")
        raw_name="raw/"+c["target"]
        if c["raw_retained"]:
            require(raw_name in member_map and member_map[raw_name]["sha256"]==c["raw_sha256"]
                    and member_map[raw_name]["bytes"]==c["raw_bytes"],"dual-retained raw receipt missing")
        else:
            require(raw_name not in member_map,"native-only profile unexpectedly retains raw")
    with tempfile.TemporaryDirectory(prefix="packed-",dir=scratch) as td:
        compressed=pathlib.Path(td)/"payload.tar.zst"
        with z.open(container) as source, compressed.open("xb") as out:
            h,n=hash_copy(source,out,expected_bytes=pack["packed_payload_bytes"])
        require(h==pack["container_sha256"],"packed zstd SHA mismatch")
        require(shutil.which("zstd") is not None,"zstd unavailable")
        proc=subprocess.Popen(["zstd","-q","-d","-c",str(compressed)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        got=[];seen=set();admitted={}
        try:
            reader=HashingReader(proc.stdout,MAX_EXPANDED)
            with tarfile.open(fileobj=reader,mode="r|") as tar:
                for info in tar:
                    name=p.path(info.name)
                    require(info.isfile() and not info.issym() and not info.islnk() and not getattr(info,"sparse",None),
                            "inner tar link/special/sparse member rejected")
                    require(len(got)<len(members) and name==members[len(got)]["path"] and name not in seen,
                            "inner tar member order/identity mismatch")
                    proof=member_map[name]
                    require(info.size==proof["bytes"],"inner tar member size mismatch")
                    with tar.extractfile(info) as source:
                        if name in selected:
                            ev=admit_native(source,stage,selected[name])
                            require(ev["native_sha256"]==proof["sha256"],"selected native packed SHA mismatch")
                            admitted[selected[name]["target"]]=ev
                        else:
                            # Check actual bytes but never materialize or credit raw/unselected objects.
                            h,n=hash_copy(source,expected_bytes=info.size)
                            require(h==proof["sha256"],"unselected inner member SHA mismatch")
                    got.append(name);seen.add(name)
            while reader.read(CHUNK): pass
            rc=proc.wait(timeout=120)
            require(rc==0 and reader.hash.hexdigest()==pack["tar_sha256"],"decompressed tar SHA/decode mismatch")
            require(got==[m["path"] for m in members] and len(admitted)==len(candidates),"incomplete packed selection")
        finally:
            if proc.poll() is None:
                proc.kill();proc.wait()
            proc.stdout.close()
    return admitted

@contextlib.contextmanager
def admission_stage(plan,graph,catalog,provider,temporary_parent):
    """Yield private native-only temp stage and manifest ONLY after all selected rows verify.
    A failure removes the entire private stage. Source ZIPs are never changed.
    """
    selected=verify_plan(plan,graph,catalog)
    artifacts={z["artifact_id"]:z for z in plan["artifacts"]}
    by_payload=collections.defaultdict(list);by_manifest=collections.defaultdict(list)
    for c in selected.values():
        by_payload[c["artifact"]["artifact_id"]].append(c)
        by_manifest[c["manifest_artifact"]["artifact_id"]].append(c)
    require(set(artifacts)==set(by_payload)|set(by_manifest),"artifact list differs from selected requests")
    parent=pathlib.Path(temporary_parent)
    require(parent.is_dir() and not parent.is_symlink(),"unsafe temporary stage parent")
    # Conservative temporary-disk lower bound: native object set + at most one local ZIP
    # and one compressed nested container, plus metadata/filesystem reserve. No raw tar files written.
    disk_need=sum(c["native_bytes"] for c in selected.values())+max(z["zip_bytes"] for z in artifacts.values())+max((c["packed"]["packed_payload_bytes"] if c["packed"] else 0 for c in selected.values()))+16*1024*1024
    disk_free=shutil.disk_usage(parent).free
    require(disk_free>=disk_need,"insufficient temporary disk for selected native stage")
    with tempfile.TemporaryDirectory(prefix="old3479-native-stage-",dir=parent) as tmp:
        root=pathlib.Path(tmp);stage=root/"objects";stage.mkdir();scratch=root/"scratch";scratch.mkdir()
        verified_manifests=set();admitted={};verified_artifacts=[]
        for aid in sorted(artifacts):
            expected=artifacts[aid]
            with provider(expected) as supplied:
                file,meta=supplied
                with verified_zip(file,meta,expected) as (z,names):
                    metadata_cache={}
                    for c in by_manifest.get(aid,[]):
                        verify_manifest(z,c,metadata_cache)
                        require(c["target"] not in verified_manifests,"duplicate manifest admission")
                        verified_manifests.add(c["target"])
                    candidates=by_payload.get(aid,[])
                    if candidates:
                        require(len({c["payload_layout"] for c in candidates})==1,"mixed layouts within artifact")
                        if candidates[0]["payload_layout"]=="tar.zst":
                            new=packed_admit(z,names,candidates,stage,scratch)
                        else:
                            new={}
                            for c in candidates:
                                # Separate compact receipt for the prior cap-only red producer.
                                if c["manifest_artifact"]["artifact_id"]!=aid:
                                    row=p.json_data(read_small(z,"logs/"+c["target"]+".json"))
                                    compare_row(row,c)
                                member=c["native_member"]
                                require(member in names,"selected native member absent")
                                raw_member=c.get("raw_member","raw/"+c["target"])
                                if c["raw_retained"]:
                                    require(raw_member in names and z.getinfo(raw_member).file_size==c["raw_bytes"],
                                            "dual-retained raw member receipt missing")
                                else:
                                    require(raw_member not in names,"unexpected raw member in native-only ZIP")
                                with z.open(member) as source:
                                    new[c["target"]]=admit_native(source,stage,c)
                        require(not set(new)&set(admitted),"duplicate native target admission")
                        admitted.update(new)
            verified_artifacts.append(aid)
        require(set(admitted)==set(selected)==verified_manifests,"incomplete artifact/manifest/native admission")
        actual_files={str(x.relative_to(stage)) for x in stage.rglob("*") if x.is_file()}
        require(actual_files==set(selected),"staging contains raw, extra or missing files")
        # Explicit archive instructions only. No archive bytes or linker invocation.
        archive_instructions=[]
        for a in plan["archive_reconstruction"]:
            require(a["complete"] is True,"incomplete original archive")
            members=[{"target":x["target"],"basename":pathlib.PurePosixPath(x["target"]).name,
                      "native_sha256":admitted[x["target"]]["native_sha256"],
                      "native_bytes":admitted[x["target"]]["native_bytes"]} for x in a["members"]]
            require([x["target"] for x in members]==a["member_order"],"archive member order mismatch")
            archive_instructions.append({"path":a["path"],"members":members,
                                         "reconstruct_exact_order_only":True,"archive_created":False})
        manifest={"engine":p.ENGINE,"graph_artifact_id":p.GRAPH_ARTIFACT,
                  "native_payload_admission_verified":True,"native_objects_admitted":len(admitted),
                  "native_bytes_admitted":sum(x["native_bytes"] for x in admitted.values()),
                  "temporary_disk_preflight_lower_bound_bytes":disk_need,"temporary_disk_free_at_start_bytes":disk_free,
                  "raw_objects_materialized":0,"raw_lto_link_verified":False,
                  "original_rsp_sha256":graph["rsp_sha256"],"expanded_order_sha256":graph["expanded_sha256"],
                  "verified_artifact_ids":verified_artifacts,"verified_manifest_targets":len(verified_manifests),
                  "ordered_native_receipts":[admitted[t] for t in graph["flat"]],
                  "archive_reconstruction_instructions":archive_instructions,
                  "archive_created":False,"link_permitted":False,"strict_link_verified":False,
                  "stage_lifetime":"private temporary directory; removed on context exit",
                  "prior_artifacts_modified":False}
        yield stage,manifest

def load_catalog(args):
    graph=p.parse_graph(p.read_named(args.graph_dir,p.GRAPH_HASHES))
    catalog=p.base_catalog(p.read_named(args.v7_dir,p.BASE_HASHES),graph)
    if args.receipt_dir is not None:
        for d in p.json_data(pathlib.Path(p.__file__).with_name("known_receipts.json").read_bytes()):
            directory=args.receipt_dir/str(d["artifact_id"])
            files=p.read_named(directory,[d["manifest"],d["summary"],"receipt-lock.json"])
            p.latest_catalog_add(catalog,graph,d,files[d["manifest"]],files[d["summary"]],
                                 p.json_data(files["receipt-lock.json"]))
    if args.shader_receipt_dir is not None:
        for d in p.json_data(pathlib.Path(p.__file__).with_name("shader_receipts.json").read_bytes()):
            directory=args.shader_receipt_dir/str(d["artifact_id"])
            files=p.read_named(directory,["manifest.json","receipt-lock.json"])
            p.shader_catalog_add(catalog,graph,d,files["manifest.json"],p.json_data(files["receipt-lock.json"]))
    return graph,catalog

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("graph-dir","v7-dir","plan","artifact-dir","temporary-parent","output"):
        ap.add_argument("--"+key,type=pathlib.Path,required=True)
    ap.add_argument("--receipt-dir",type=pathlib.Path)
    ap.add_argument("--shader-receipt-dir",type=pathlib.Path)
    args=ap.parse_args(argv)
    require(not args.output.exists(),"output must not already exist")
    g,c=load_catalog(args);plan=p.json_data(args.plan.read_bytes())
    with admission_stage(plan,g,c,LocalArtifactProvider(args.artifact_dir),args.temporary_parent) as (stage,manifest):
        # Dry-run receipt only; no persistent object directory or archive.
        with args.output.open("x",encoding="utf-8") as out:
            json.dump(manifest,out,indent=2);out.write("\n")
    return 0

if __name__=="__main__":
    try:sys.exit(main())
    except (p.PlanError,KeyError,TypeError,ValueError,OSError,zipfile.BadZipFile,tarfile.TarError,subprocess.SubprocessError) as exc:
        print("FAIL-CLOSED:",exc,file=sys.stderr);sys.exit(1)
