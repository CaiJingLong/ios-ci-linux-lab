#!/usr/bin/env python3
"""Reuse exact verified native stage; no compilation, Apple SDK, or provider bodies."""
import hashlib, json, os, pathlib, shutil, subprocess, tarfile, tempfile
import admission as a
import planner as p
import strict_native as s
import strict_execute as e

CAP=1_000_000_000
MAX_TAR=2_000_000_000
def require(ok,msg):s.require(ok,msg)
class HashWriter:
    def __init__(self,stream):self.stream=stream;self.sha=hashlib.sha256();self.bytes=0
    def write(self,data):
        n=self.stream.write(data);require(n==len(data),"short compressed stream input write")
        self.sha.update(data);self.bytes+=n;require(self.bytes<=MAX_TAR,"snapshot tar cap exceeded")
        return n
    def flush(self):self.stream.flush()
class HashReader:
    def __init__(self,stream):self.stream=stream;self.hash=hashlib.sha256();self.bytes=0
    def read(self,n=-1):
        b=self.stream.read(n);self.hash.update(b);self.bytes+=len(b);return b

def expected_rows(stage,g,admitted,archive,support,diag):
    s.verify_admitted_stage(stage,g,admitted,with_archives=True)
    native={r["target"]:r for r in admitted["ordered_native_receipts"]}
    arcs={r["path"]:r for r in archive["archives"]}
    require(len(arcs)==6 and list(arcs)==list(p.ARCHIVES),"snapshot original archive order")
    paths=[];rows=[]
    def add(name,path,h,n,kind):
        name=p.path(name)
        require(name not in paths,"snapshot duplicate member")
        require(s.file_hash(path)==(p.digest(h),p.positive(n,"snapshot bytes")),"snapshot source hash/size changed "+name)
        paths.append(name);rows.append(({"path":name,"sha256":h,"bytes":n,"kind":kind},pathlib.Path(path)))
    # Native stage retains original exact target paths; archives separate from
    # slot counting but live at exact original RSP archive paths.
    for t in g["flat"]:
        r=native[t];add("stage/"+t,s.checked_local(stage,t),r["native_sha256"],r["native_bytes"],"native-slot")
    for t in p.ARCHIVES:
        r=arcs[t];add("stage/"+t,s.checked_local(stage,t),r["archive_sha256"],r["archive_bytes"],"original-archive")
    support_records={r["identity"]:r for r in admitted["alternate_support_receipt"]}
    require(set(support_records)=={t for t,_ in support} and len(support)==4,"snapshot exact support identities")
    for t,f in support:
        r=support_records[t];add("support/"+f.name,f,r["sha256"],r["bytes"],"explicit-support")
    diag=pathlib.Path(diag)
    for name in ("metadata-selection.json","actual-native-admission.json","archive-receipt.json","original.rsp","production-without-compute-test.rsp"):
        f=s.checked_local(diag,name);h,n=s.file_hash(f);add("proof/"+name,f,h,n,"admission-proof")
    require(len(rows)==3070+6+4+5,"snapshot exact member count")
    return rows

def create_snapshot(stage,g,admitted,toolchain,support,diag,output):
    output=pathlib.Path(output)
    require(not output.exists() and not output.is_symlink(),"snapshot destination already exists")
    require(shutil.which("zstd") is not None,"snapshot zstd unavailable")
    require(shutil.disk_usage(output.parent).free>=CAP+128*1024*1024,"insufficient disk for optional snapshot")
    diag=pathlib.Path(diag)
    archive=p.json_data(s.checked_local(diag,"archive-receipt.json").read_bytes())
    s.verify_archive_receipt(stage,g,admitted,archive,ar=s.checked_tool(toolchain,"llvm-ar"))
    ordered=expected_rows(stage,g,admitted,archive,support,diag)
    records=[r for r,_ in ordered]
    with tempfile.TemporaryDirectory(prefix="old3479-snapshot-",dir=output.parent) as td:
        tmp=pathlib.Path(td);compressed=tmp/"old3479-verified-stage.tar.zst"
        with compressed.open("xb") as out:
            proc=subprocess.Popen(["zstd","-q","-T2","-6","-c"],stdin=subprocess.PIPE,stdout=out,stderr=subprocess.DEVNULL)
            try:
                writer=HashWriter(proc.stdin)
                with tarfile.open(fileobj=writer,mode="w|",format=tarfile.PAX_FORMAT) as tf:
                    for row,source in ordered:
                        ti=tarfile.TarInfo(row["path"]);ti.size=row["bytes"];ti.mode=0o644;ti.uid=ti.gid=ti.mtime=0
                        with source.open("rb") as f:
                            rd=HashReader(f);tf.addfile(ti,rd)
                            require(rd.bytes==row["bytes"] and rd.hash.hexdigest()==row["sha256"] and not f.read(1),"snapshot source readback mismatch")
                writer.flush();proc.stdin.close()
                require(proc.wait(timeout=300)==0,"snapshot compression failed")
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                if not proc.stdin.closed:proc.stdin.close()
        h,n=s.file_hash(compressed)
        require(n<=CAP-5_000_000,"compressed snapshot exceeds approved incremental cap")
        proc=subprocess.Popen(["zstd","-q","-d","-c",str(compressed)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            rd=a.HashingReader(proc.stdout,MAX_TAR);count=0
            with tarfile.open(fileobj=rd,mode="r|") as tf:
                for member in tf:
                    require(count<len(records),"snapshot extra member")
                    row=records[count]
                    require(member.name==row["path"] and member.isfile() and not member.issym() and not member.islnk()
                            and not getattr(member,"sparse",None) and member.size==row["bytes"],"snapshot actual member identity/type/size mismatch")
                    with tf.extractfile(member) as f:hh,nn=a.hash_copy(f,expected_bytes=row["bytes"],cap=row["bytes"])
                    require(hh==row["sha256"],"snapshot actual member SHA mismatch");count+=1
            while rd.read(a.CHUNK):pass
            require(proc.wait(timeout=300)==0 and count==len(records) and rd.size==writer.bytes and rd.hash.hexdigest()==writer.sha.hexdigest(),
                    "snapshot actual tar full byte/hash/member count mismatch")
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            proc.stdout.close()
        receipt={"schema":"old3479-verified-native-stage-snapshot-v1","engine":p.ENGINE,"graph_artifact_id":p.GRAPH_ARTIFACT,
                 "original_rsp_sha256":g["rsp_sha256"],"expanded_order_sha256":g["expanded_sha256"],
                 "native_slot_count":3070,"archive_count":6,"support_count":4,"proof_file_count":5,
                 "container_name":compressed.name,"container_bytes":n,"container_sha256":h,"inner_tar_bytes":writer.bytes,
                 "inner_tar_sha256":writer.sha.hexdigest(),"member_count":len(records),"members":records,
                 "all_members_actual_readback_verified":True,"archive_readbacks_reverified":True,
                 "no_raw_lto_materialized":True,"canonical_credit_added":0,"framework_created":False,
                 "apple_sdk_used":False,"system_provider_bodies_included":False,"prior_artifacts_modified":False}
        receipt_path=tmp/"snapshot-receipt.json";e.write_json(receipt_path,receipt)
        require(n+receipt_path.stat().st_size<=CAP,"snapshot + receipt exceeds cap")
        output.mkdir()
        try:
            os.link(compressed,output/compressed.name);os.link(receipt_path,output/receipt_path.name)
        except BaseException:
            for f in output.iterdir():f.unlink()
            output.rmdir();raise
    return {k:v for k,v in receipt.items() if k!="members"}
