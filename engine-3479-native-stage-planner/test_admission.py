import contextlib
import copy
import hashlib
import io
import json
import pathlib
import stat
import struct
import subprocess
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace
import warnings
import zipfile
import tarfile

import planner as p
import admission as a

def enc(v):
    return json.dumps(v,sort_keys=True).encode()

def macho(platform=2,minimum=0xf0000):
    # Synthetic minimal Mach-O ONLY for parser fixture, never a real engine object.
    return struct.pack("<8I",0xfeedfacf,0x0100000c,0,1,1,24,0,0)+struct.pack("<6I",0x32,24,platform,minimum,minimum,0)

def graph_fixture():
    arcs={x:1 for x in p.ARCHIVES}
    directs=["obj/direct1.o","obj/direct2.o"]
    mem=["obj/member"+str(i)+".o" for i in range(6)]
    flat=directs+mem
    edge={x:{"rule":"alink","link_input_archive":True,"ordered_explicit_inputs":[m]} for x,m in zip(arcs,mem)}
    files={"libFlutter.dylib.rsp.exact-in_newline":"\n".join(directs+list(arcs)).encode(),
           "all-transitive-archive-edges.json":enc(edge),
           "ordered-link-object-census.json":enc([{"target":t,"scope":"device-object","rule":"cxx",
                   "original_inputs":{"explicit":["../../"+t+".cc"]}} for t in sorted(flat)]),
           "link-command.txt":b"fixture only, never execute",
           "ninja-commands.txt":"\n".join("/home/runner/work/_temp/engine-3479-pure-linux/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++ -target arm64-apple-ios15.0 -c ../../"+t+".cc -o "+t for t in flat).encode()}
    return p.parse_graph(files,hashes={k:p.sha(v) for k,v in files.items()},archives=arcs,
                         expanded_hash=p.sha(("\n".join(flat)+"\n").encode()),count=8,direct_count=2)

def producer_row(t,native,raw,status="verified-native-and-raw"):
    return {"target":t,"status":status,"source_sha256":"1"*64,"source_blob_sha":"2"*40,
            "native_platform":[[2,983040]],"native_sha256":p.sha(native),"native_bytes":len(native),
            "raw_sha256":p.sha(raw),"raw_bytes":len(raw)}

def zipbytes(entries):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name,data in entries:
            z.writestr(name,data)
    return out.getvalue()

def local_artifact(directory,aid,data):
    f=directory/(str(aid)+".zip");f.write_bytes(data)
    expected={"artifact_id":aid,"zip_sha256":p.sha(data),"zip_bytes":len(data),"expires_at":None}
    meta={"id":aid,"digest":"sha256:"+expected["zip_sha256"],"size_in_bytes":len(data),"expired":False}
    (directory/(str(aid)+".meta.json")).write_bytes(enc(meta))
    return expected

def tarbytes(items,symlink=False):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.PAX_FORMAT) as t:
        for idx,(name,b) in enumerate(items):
            info=tarfile.TarInfo(name);info.size=len(b);info.mtime=0
            if symlink and idx==0:
                info.type=tarfile.SYMTYPE;info.linkname="../escape";info.size=0
                t.addfile(info)
            else:
                t.addfile(info,io.BytesIO(b))
    return out.getvalue()

def make_fixture(directory, *, fault=None):
    graph=graph_fixture()
    c={}
    targets=graph["flat"]
    raw=b"synthetic raw metadata bytes"
    selected_packed=targets[:2]
    unselected=targets[2]
    native=macho()
    # One packed artifact contains both a native-only and a dual-retained selected target
    # and a withheld/unselected row. It has full provenance and packed receipt.
    rows=[];payload=[]
    for idx,t in enumerate(selected_packed+[unselected]):
        selected=idx<2
        native_only=idx==0
        status=("verified-native-only-raw-regeneration-match" if native_only else
                "verified-native-and-raw" if selected else "cabi-suspicious")
        blob=macho(platform=1) if fault=="bad_platform" and idx==0 else native
        r=producer_row(t,blob,raw,status)
        r|={"payload_layout":"tar.zst","payload_container":"verified-payloads.tar.zst",
            "canonical_eligible":False,"path_only_rebase":True,"historical_driver":graph["commands"][t],
            "actual_driver":graph["commands"][t],"retained_payload_kinds":["native"] if native_only else ["raw","native"]}
        if native_only:
            r|={"raw_retained":False,"raw_lto_link_verified":False,"raw_regeneration_match":True,
                "raw_regenerated_sha256":r["raw_sha256"],"raw_regenerated_bytes":len(raw),
                "deterministic_raw_regeneration_exit":0,"raw_regeneration_actual_driver":r["actual_driver"]}
        if not native_only or fault=="native_only_raw_extra":payload.append(("raw/"+t,raw,r["status"]))
        payload.append(("native/"+t,blob,r["status"]))
        rows.append(r)
    memberproof=[{"path":name,"sha256":p.sha(b),"bytes":len(b),"status":status} for name,b,status in payload]
    if fault=="bad_member_hash":memberproof[0]["sha256"]="e"*64
    inputs=[(name,b) for name,b,status in payload]
    if fault=="tar_order":inputs=list(reversed(inputs))
    if fault=="tar_extra":inputs.append(("native/obj/sneaky.o",native))
    if fault=="tar_unsafe":inputs[0]=("../escape",inputs[0][1])
    tar=tarbytes(inputs,symlink=fault=="tar_symlink")
    compressed=subprocess.run(["zstd","-q","-19","-c"],input=tar,check=True,capture_output=True).stdout
    tarsha=p.sha(tar) if fault!="tar_sha" else "d"*64
    pack={"container":"verified-payloads.tar.zst","container_sha256":p.sha(compressed),
          "tar_sha256":tarsha,"all_inner_members_verified":True,"prior_artifacts_modified":False,"members":memberproof}
    summary={"engine":p.ENGINE,"graph_artifact_id":p.GRAPH_ARTIFACT,"payload_layout":"tar.zst",
             "packed_payload_sha256":p.sha(compressed),"inner_tar_sha256":tarsha,"packed_payload_bytes":len(compressed),
             "packed_members":len(memberproof),"all_inner_members_roundtrip_verified":True,
             "counts":{"verified-native-only-raw-regeneration-match":1,"verified-native-and-raw":1,"cabi-suspicious":1}}
    mr,sr=enc(rows),enc(summary)
    pa=local_artifact(directory,101,zipbytes([("packed-payload-receipt.json",enc(pack)),("verified-payloads.tar.zst",compressed),
                                               ("manifest.json",mr),("summary.json",sr)]))
    desc=pa|{"manifest":"manifest.json","summary":"summary.json","profile":"source-header-port","accepted_targets":2,
             "expected_targets":selected_packed,"expected_nonaccepted_targets":[unselected]}
    lock={k:pa[k] for k in ("artifact_id","zip_sha256","zip_bytes")}|{"manifest_sha256":p.sha(mr),"summary_sha256":p.sha(sr)}
    p.latest_catalog_add(c,graph,desc,mr,sr,lock)
    if fault=="manifest_lock":
        next(iter(c[selected_packed[0]].values()))["manifest_sha256"]="b"*64
    if fault=="summary_lock":
        next(iter(c[selected_packed[0]].values()))["summary_sha256"]="b"*64
    # Remaining direct-selected targets. One target's actual producer proof is in a separate receipt artifact.
    direct_rows=[];entries=[];separate_t=targets[-1]
    for t in targets[2:]:
        r=producer_row(t,native,raw);direct_rows.append(r)
        entries += [("raw/"+t,raw),("native/"+t,native)]
    separate=direct_rows[-1]
    normal=direct_rows[:-1]
    entries += [("manifest.json",enc(normal)),("logs/"+separate_t+".json",enc(separate))]
    entries += [("native/obj/unselected_extra.o",native),("raw/obj/unselected_extra.o",raw)]
    da=local_artifact(directory,102,zipbytes(entries))
    proof_row=copy.deepcopy(separate)
    if fault=="separate_receipt_altered":proof_row["native_sha256"]="f"*64
    ma=local_artifact(directory,103,zipbytes([("proof.json",enc([proof_row]))]))
    for r in normal:
        p.add_candidate(c,p.native_candidate(r["target"],"original",r,da,"manifest.json",canonical=True),graph)
    p.add_candidate(c,p.native_candidate(separate_t,"original",separate,da,"proof.json",
                                         canonical=True,manifest_artifact=ma),graph)
    plan=p.select_plan(graph,c,p.draft_selection(c,graph))
    return graph,c,plan

class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="admission-fixture-")
        self.base=pathlib.Path(self.tmp.name);self.art=self.base/"art";self.art.mkdir();self.scratch=self.base/"scratch";self.scratch.mkdir()
    def tearDown(self):
        self.tmp.cleanup()
    def stage(self, fault=None):
        g,c,plan=make_fixture(self.art,fault=fault)
        return g,c,plan,a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch)
    def test_complete_streamed_fixture_and_cleanup(self):
        g,c,plan,context=self.stage()
        before={x.name:p.sha(x.read_bytes()) for x in self.art.iterdir()}
        with context as (stage,m):
            self.assertTrue(m["native_payload_admission_verified"])
            self.assertEqual(m["native_objects_admitted"],8)
            self.assertEqual(m["raw_objects_materialized"],0)
            self.assertFalse(m["link_permitted"]);self.assertFalse(m["strict_link_verified"])
            self.assertEqual([x["path"] for x in m["archive_reconstruction_instructions"]],list(p.ARCHIVES))
            self.assertEqual([x["target"] for x in m["ordered_native_receipts"]],g["flat"])
            self.assertEqual({str(x.relative_to(stage)) for x in stage.rglob("*") if x.is_file()},set(g["flat"]))
            self.assertFalse(any(x["archive_created"] for x in m["archive_reconstruction_instructions"]))
        self.assertFalse(stage.exists());self.assertEqual(list(self.scratch.iterdir()),[])
        self.assertEqual(before,{x.name:p.sha(x.read_bytes()) for x in self.art.iterdir()})
    def test_unsorted_reviewed_selection_keeps_exact_link_order(self):
        g,c,plan,_=self.stage();plan=p.select_plan(g,c,list(reversed(p.draft_selection(c,g))))
        with a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch) as (_,m):
            self.assertEqual([x["target"] for x in m["ordered_native_receipts"]],g["flat"])
    def test_incomplete_plan_rejected_before_provider(self):
        g,c,plan,_=self.stage()
        bad=p.select_plan(g,c,p.draft_selection(c,g)[:-1])
        def never(*args):self.fail("provider must not be invoked")
        with self.assertRaisesRegex(a.AdmissionError,"complete reviewed"):
            with a.admission_stage(bad,g,c,never,self.scratch):pass
    def test_tampered_archive_order_rejected(self):
        g,c,plan,_=self.stage();plan["archive_reconstruction"].reverse()
        with self.assertRaisesRegex(a.AdmissionError,"differs"):
            with a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch):pass
    def test_tampered_selected_profile_rejected(self):
        g,c,plan,_=self.stage();plan=copy.deepcopy(plan);plan["ordered_entries"][0]["candidate"]["profile"]="original"
        with self.assertRaisesRegex(a.AdmissionError,"identity|differs"):
            with a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch):pass
    def assert_fault(self,fault):
        _,_,_,ctx=self.stage(fault)
        with self.assertRaises((p.PlanError,zipfile.BadZipFile,tarfile.TarError)):
            with ctx:pass
        self.assertEqual(list(self.scratch.iterdir()),[])
    def test_bad_platform(self):self.assert_fault("bad_platform")
    def test_bad_member_hash(self):self.assert_fault("bad_member_hash")
    def test_tar_order(self):self.assert_fault("tar_order")
    def test_tar_extra(self):self.assert_fault("tar_extra")
    def test_tar_unsafe(self):self.assert_fault("tar_unsafe")
    def test_tar_symlink(self):self.assert_fault("tar_symlink")
    def test_tar_sha(self):self.assert_fault("tar_sha")
    def test_manifest_lock(self):self.assert_fault("manifest_lock")
    def test_summary_lock(self):self.assert_fault("summary_lock")
    def test_native_only_raw_extra(self):self.assert_fault("native_only_raw_extra")
    def test_separate_receipt_mismatch(self):self.assert_fault("separate_receipt_altered")
    def test_ambiguous_proposal_has_no_admission(self):
        g,c,plan,_=self.stage();t=g["flat"][0];v=copy.deepcopy(next(iter(c[t].values())))
        v["artifact"]["artifact_id"]=999;v["candidate_id"]="999:"+v["native_sha256"]+":"+v["profile"]
        p.add_candidate(c,v,g);plan=p.select_plan(g,c,p.draft_selection(c,g))
        self.assertEqual(plan["issues"][0]["reason"],"ambiguous")
        with self.assertRaisesRegex(a.AdmissionError,"complete reviewed"):
            with a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch):pass
    def test_raw_member_cannot_be_selected_as_native(self):
        g,c,plan,_=self.stage();t=g["flat"][0];v=next(iter(c[t].values()));v["native_member"]="raw/"+t
        plan=p.select_plan(g,c,p.draft_selection(c,g))
        with self.assertRaisesRegex(a.AdmissionError,"noncanonical native"):
            with a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch):pass
    def test_temporary_disk_preflight(self):
        g,c,plan,_=self.stage()
        with mock.patch.object(a.shutil,"disk_usage",return_value=SimpleNamespace(free=0)):
            with self.assertRaisesRegex(a.AdmissionError,"insufficient temporary disk"):
                with a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch):pass
    def test_bad_native_header(self):
        f=self.base/"object.o";f.write_bytes(macho(minimum=0xe0000))
        with self.assertRaisesRegex(a.AdmissionError,"platform/min15"):a.verify_macho(f)
    def test_bad_outer_sha(self):
        data=zipbytes([("a.txt",b"x")]);e=local_artifact(self.art,8,data)
        e["zip_sha256"]="a"*64;meta={"id":8,"digest":"sha256:"+e["zip_sha256"],"size_in_bytes":len(data),"expired":False}
        with self.assertRaisesRegex(a.AdmissionError,"ZIP SHA mismatch"):
            with a.verified_zip(self.art/"8.zip",meta,e):pass
    def test_crc_mismatch_with_valid_outer_sha(self):
        marker=b"unique-payload-for-crc";data=bytearray(zipbytes([("a.txt",marker)]))
        idx=data.index(marker);data[idx]^=1
        e=local_artifact(self.art,9,bytes(data));meta=json.loads((self.art/"9.meta.json").read_text())
        with self.assertRaises((a.AdmissionError,zipfile.BadZipFile)):
            with a.verified_zip(self.art/"9.zip",meta,e):pass
    def test_expired_meta(self):
        e=local_artifact(self.art,10,zipbytes([("a.txt",b"x")]))
        meta=json.loads((self.art/"10.meta.json").read_text());meta["expired"]=True
        with self.assertRaisesRegex(a.AdmissionError,"expired"):
            with a.verified_zip(self.art/"10.zip",meta,e):pass
    def test_zip_duplicate(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            data=zipbytes([("a.txt",b"x"),("a.txt",b"y")])
        e=local_artifact(self.art,11,data);meta=json.loads((self.art/"11.meta.json").read_text())
        with self.assertRaisesRegex(a.AdmissionError,"duplicate"):
            with a.verified_zip(self.art/"11.zip",meta,e):pass
    def test_zip_unsafe(self):
        e=local_artifact(self.art,12,zipbytes([("../escape",b"x")]))
        meta=json.loads((self.art/"12.meta.json").read_text())
        with self.assertRaises(p.PlanError):
            with a.verified_zip(self.art/"12.zip",meta,e):pass
    def test_zip_symlink(self):
        info=zipfile.ZipInfo("link");info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w") as z:z.writestr(info,b"../escape")
        e=local_artifact(self.art,13,out.getvalue());meta=json.loads((self.art/"13.meta.json").read_text())
        with self.assertRaisesRegex(a.AdmissionError,"link/special"):
            with a.verified_zip(self.art/"13.zip",meta,e):pass
    def test_zip_ancestor_collision(self):
        e=local_artifact(self.art,14,zipbytes([("a",b"x"),("a/b",b"y")]))
        meta=json.loads((self.art/"14.meta.json").read_text())
        with self.assertRaisesRegex(a.AdmissionError,"ancestor"):
            with a.verified_zip(self.art/"14.zip",meta,e):pass

if __name__=="__main__":
    unittest.main()
