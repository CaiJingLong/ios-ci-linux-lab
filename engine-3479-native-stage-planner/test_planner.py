import copy
import json
import unittest

import planner as p

def enc(value):
    return json.dumps(value, sort_keys=True).encode()

def fixture():
    direct = "obj/a.o"
    a, b = "obj/libx.a", "obj/liby.a"
    ma, mb, mc = "obj/m1.o", "obj/m2.o", "obj/m3.o"
    flat = [direct, ma, mb, mc]
    graph_files = {
        "libFlutter.dylib.rsp.exact-in_newline": ("\n".join([direct, a, b])).encode(),
        "all-transitive-archive-edges.json": enc({
            a: {"rule":"alink", "link_input_archive":True,"ordered_explicit_inputs":[ma, mb]},
            b: {"rule":"alink", "link_input_archive":True,"ordered_explicit_inputs":[mc]},
        }),
        "ordered-link-object-census.json": enc([
            {"target":t,"scope":"device-object","rule":"cxx","original_inputs":{"explicit":["../../"+t+".cc"],"implicit":[],"order_only":[],"validations":[]}}
            for t in sorted(flat)
        ]),
        "link-command.txt": b"metadata fixture linker text (never executed)\n",
        "ninja-commands.txt": ("\n".join("/home/runner/work/_temp/engine-3479-pure-linux/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++ -target arm64-apple-ios15.0 -c ../../"+t+".cc -o "+t for t in flat)).encode(),
    }
    spec = {"hashes":{k:p.sha(v) for k,v in graph_files.items()},"archives":{a:2,b:1},
            "expanded_hash":p.sha(("\n".join(flat)+"\n").encode()),"count":4,"direct_count":1}
    return graph_files, spec, flat

def parse_fixture(files=None, spec=None):
    default, default_spec, flat = fixture()
    return p.parse_graph(files or default, **(spec or default_spec))

def rehash(files, spec):
    s = copy.deepcopy(spec)
    s["hashes"] = {k:p.sha(v) for k,v in files.items()}
    return s

def row(t):
    return {"target":t,"native_platform":[[2,983040]],"raw_sha256":"1"*64,
            "native_sha256":"2"*64,"raw_bytes":500,"native_bytes":448,
            "source_sha256":"3"*64,"source_blob_sha":"4"*40}

def candidate(t, aid=11, profile="original"):
    z={"artifact_id":aid,"zip_sha256":"5"*64,"zip_bytes":1234,"expires_at":None}
    return p.native_candidate(t,profile,row(t),z,"manifest.json",canonical=(profile=="original"))

def fixture_base(g):
    l = []
    z = {"artifact_id":11,"zip_sha256":"5"*64,"zip_bytes":1234,"expires_at":"2027-04-01T00:00:00Z","kind":"candidate"}
    for t,x in g["census"].items():
        base = {"target":t,"scope":x["scope"],"rule":x["rule"],"source_inputs":x["original_inputs"]}
        if t==g["flat"][0]:
            base |= {"status":"original","artifact":11,"artifact_sha256":z["zip_sha256"]}|row(t)
        else:
            base["status"]="missing"
        l.append(base)
    s={"engine":p.ENGINE,"graph_artifact_id":p.GRAPH_ARTIFACT,"counts":{"original":1,"missing":3},
       "receipts":[{"artifact_id":11,"zip_sha256":z["zip_sha256"],"manifest":"manifest.json","kind":"original"}]}
    f={"ordered-target-ledger.json":enc(l),"ledger-summary.json":enc(s),"retention-zip-ledger.json":enc([z])}
    return f,{k:p.sha(v) for k,v in f.items()}

def latest_fixture(g, *, t=None):
    t=t or g["flat"][1]
    r=row(t)|{"status":"verified-native-only-raw-regeneration-match","payload_layout":"tar.zst",
              "payload_container":"verified-payloads.tar.zst","raw_retained":False,"raw_lto_link_verified":False,
              "raw_regeneration_match":True,"raw_regenerated_sha256":"1"*64,"raw_regenerated_bytes":500,
              "deterministic_raw_regeneration_exit":0,"canonical_eligible":False,
              "retained_payload_kinds":["native"],"historical_driver":g["commands"][t],
              "actual_driver":g["commands"][t],"raw_regeneration_actual_driver":g["commands"][t],"path_only_rebase":True}
    s={"engine":p.ENGINE,"graph_artifact_id":p.GRAPH_ARTIFACT,"payload_layout":"tar.zst",
       "packed_payload_sha256":"6"*64,"inner_tar_sha256":"7"*64,"packed_payload_bytes":1000,
       "packed_members":1,"all_inner_members_roundtrip_verified":True,
       "counts":{"verified-native-only-raw-regeneration-match":1}}
    desc={"artifact_id":22,"zip_sha256":"8"*64,"zip_bytes":2000,
          "manifest":"x-provenance.json","summary":"x-summary.json",
          "profile":"source-header-port","accepted_targets":1,"expected_targets":[t]}
    return r,s,desc

def receipt(c,g,r,s,desc,*,badlock=False):
    m,b=enc([r]),enc(s)
    lock={key:desc[key] for key in ("artifact_id","zip_sha256","zip_bytes")}
    lock|={"manifest_sha256":p.sha(m),"summary_sha256":p.sha(b)}
    if badlock: lock["manifest_sha256"]="9"*64
    return p.latest_catalog_add(c,g,desc,m,b,lock)

class PlannerTests(unittest.TestCase):
    def test_exact_expansion(self):
        g=parse_fixture()
        self.assertEqual(g["flat"],["obj/a.o","obj/m1.o","obj/m2.o","obj/m3.o"])
        self.assertEqual([x["path"] for x in g["ordered"]],["obj/a.o","obj/libx.a","obj/liby.a"])
    def test_bad_hash(self):
        f,s,_=fixture(); f["link-command.txt"]+=b"tamper"
        with self.assertRaisesRegex(p.PlanError,"pinned"):p.parse_graph(f,**s)
    def test_unsafe_response_paths(self):
        for bad in ["/obj/a.o","obj/../a.o","obj//a.o","obj/a.o ","obj\\a.o"]:
            f,s,_=fixture();f["libFlutter.dylib.rsp.exact-in_newline"]=("\n".join([bad,"obj/libx.a","obj/liby.a"])).encode()
            with self.assertRaises(p.PlanError):p.parse_graph(f,**rehash(f,s))
    def test_archive_reordering(self):
        f,s,_=fixture();f["libFlutter.dylib.rsp.exact-in_newline"]=b"obj/a.o\nobj/liby.a\nobj/libx.a"
        with self.assertRaisesRegex(p.PlanError,"archive filelist order"):p.parse_graph(f,**rehash(f,s))
    def test_member_reordering(self):
        f,s,_=fixture();e=json.loads(f["all-transitive-archive-edges.json"]);e["obj/libx.a"]["ordered_explicit_inputs"].reverse();f["all-transitive-archive-edges.json"]=enc(e)
        with self.assertRaisesRegex(p.PlanError,"expanded original order"):p.parse_graph(f,**rehash(f,s))
    def test_duplicate_member(self):
        f,s,_=fixture();e=json.loads(f["all-transitive-archive-edges.json"]);e["obj/libx.a"]["ordered_explicit_inputs"]=["obj/m1.o","obj/m1.o"];f["all-transitive-archive-edges.json"]=enc(e)
        with self.assertRaises(p.PlanError):p.parse_graph(f,**rehash(f,s))
    def test_archive_basename_collision(self):
        f,s,_=fixture();e=json.loads(f["all-transitive-archive-edges.json"]);e["obj/libx.a"]["ordered_explicit_inputs"]=["obj/x/m.o","obj/y/m.o"];f["all-transitive-archive-edges.json"]=enc(e)
        with self.assertRaisesRegex(p.PlanError,"basename"):p.parse_graph(f,**rehash(f,s))
    def test_duplicate_json_keys(self):
        with self.assertRaisesRegex(p.PlanError,"duplicate JSON key"):p.json_data(b'{"x":1,"x":2}')
    def test_missing_blocks_complete(self):
        g=parse_fixture(); c={};p.add_candidate(c,candidate(g["flat"][0]),g)
        plan=p.select_plan(g,c,p.draft_selection(c,g))
        self.assertFalse(plan["metadata_plan_complete"]);self.assertFalse(plan["link_permitted"])
        self.assertEqual(len(plan["issues"]),3)
        self.assertTrue(all(not x["complete"] for x in plan["archive_reconstruction"]))
    def test_ambiguous_requires_explicit_id(self):
        g=parse_fixture(); c={};t=g["flat"][0]
        p.add_candidate(c,candidate(t),g);p.add_candidate(c,candidate(t,22,"source-header-port"),g)
        plan=p.select_plan(g,c,p.draft_selection(c,g))
        self.assertEqual(plan["issues"][0]["reason"],"ambiguous")
        key=next(iter(c[t]))
        plan=p.select_plan(g,c,[{"target":t,"candidate_id":key}])
        self.assertEqual(plan["selected_target_count"],1)
    def test_duplicate_selection_and_candidate_rejected(self):
        g=parse_fixture();c={}; t=g["flat"][0];v=candidate(t);p.add_candidate(c,v,g)
        with self.assertRaisesRegex(p.PlanError,"duplicate candidate"):p.add_candidate(c,v,g)
        row=p.draft_selection(c,g)[0]
        with self.assertRaisesRegex(p.PlanError,"duplicate explicit"):p.select_plan(g,c,[row,row])
    def test_complete_metadata_still_not_link_authorization(self):
        g=parse_fixture();c={}
        for t in g["flat"]:p.add_candidate(c,candidate(t),g)
        plan=p.select_plan(g,c,p.draft_selection(c,g))
        self.assertTrue(plan["metadata_plan_complete"]);self.assertFalse(plan["link_permitted"])
        self.assertFalse(plan["payload_admission_verified"]);self.assertFalse(plan["strict_link_verified"])
        self.assertEqual(plan["archive_reconstruction"][0]["member_order"],["obj/m1.o","obj/m2.o"])
    def test_native_hash_and_member_path_invalid(self):
        r=row("obj/a.o");r["native_sha256"]="BAD"
        z={"artifact_id":11,"zip_sha256":"5"*64,"zip_bytes":1234}
        with self.assertRaises(p.PlanError):p.native_candidate("obj/a.o","original",r,z,"p.json")
        with self.assertRaises(p.PlanError):p.native_candidate("obj/a.o","original",row("obj/a.o"),z,"p.json",native_member="../x.o")
    def test_base_exact_and_missing_set(self):
        g=parse_fixture();f,h=fixture_base(g);c=p.base_catalog(f,g,hashes=h)
        self.assertEqual(len(c),1)
    def test_base_ledger_duplicate(self):
        g=parse_fixture();f,h=fixture_base(g);l=json.loads(f["ordered-target-ledger.json"]);l.append(l[0]);f["ordered-target-ledger.json"]=enc(l);h={k:p.sha(v) for k,v in f.items()}
        with self.assertRaisesRegex(p.PlanError,"duplicate/extra base"):p.base_catalog(f,g,hashes=h)
    def test_native_only_actual_profile(self):
        g=parse_fixture();r,s,desc=latest_fixture(g);c={}
        self.assertEqual(receipt(c,g,r,s,desc),1)
        a=next(iter(c[r["target"]].values()))
        self.assertFalse(a["raw_retained"]);self.assertFalse(a["canonical_eligible"])
        self.assertTrue(a["raw_regeneration_verified"]);self.assertEqual(a["profile"],"source-header-port-native-only")
    def test_native_only_raw_mismatch(self):
        g=parse_fixture();r,s,desc=latest_fixture(g);r["raw_regenerated_sha256"]="9"*64
        with self.assertRaisesRegex(p.PlanError,"replay evidence"):receipt({},g,r,s,desc)
    def test_receipt_wrong_driver(self):
        g=parse_fixture();r,s,d=latest_fixture(g);r["historical_driver"]=["fake"]
        with self.assertRaisesRegex(p.PlanError,"graph driver mismatch"):receipt({},g,r,s,d)
    def test_receipt_hash_error(self):
        g=parse_fixture();r,s,d=latest_fixture(g)
        with self.assertRaisesRegex(p.PlanError,"metadata hash"):receipt({},g,r,s,d,badlock=True)
    def test_receipt_extra_driver_flag_fails(self):
        g=parse_fixture();r,s,d=latest_fixture(g);r['actual_driver']=r['actual_driver']+['-DFAKE'];r['raw_regeneration_actual_driver']=r['actual_driver']
        with self.assertRaisesRegex(p.PlanError,'beyond path rebase'):receipt({},g,r,s,d)
    def test_descriptor_exact_target_set(self):
        g=parse_fixture();r,s,d=latest_fixture(g);d["expected_targets"]=[g["flat"][2]]
        with self.assertRaisesRegex(p.PlanError,"accepted target identity"):receipt({},g,r,s,d)

    def test_shader_profile_separate_explicit_paths(self):
        g=parse_fixture();t=g["flat"][1]
        desc={"artifact_id":33,"zip_sha256":"a"*64,"zip_bytes":2000,"target":t,
              "native_sha256":"2"*64,"raw_sha256":"1"*64,"native_bytes":448,"raw_bytes":500}
        r=row(t)|{"schema":"older-3479-verified-generated-shader-payload-profile-v1","engine":p.ENGINE,
                  "original_graph_artifact":p.GRAPH_ARTIFACT,"status":"verified-generated-profile-native-and-raw",
                  "canonical_credit":0,"canonical_original_candidate":False,"generated_profile_distinct":True,
                  "original_driver_path_rebase_only":True,"native_path":"generated-profile-native/"+t,
                  "raw_path":"generated-profile-raw/"+t,"payload_sha256":"b"*64,
                  "native_readback_sha256":"b"*64,"raw_readback_sha256":"b"*64,"payload_bytes":24,
                  "length_value":24,"compile_exit":0,"lower_exit":0,"generated_source_sha256":"c"*64,
                  "old_source_admission_sha256":"d"*64}
        raw=enc(r);lock={k:desc[k] for k in ("artifact_id","zip_sha256","zip_bytes")}|{"manifest_sha256":p.sha(raw)}
        c={};p.shader_catalog_add(c,g,desc,raw,lock);v=next(iter(c[t].values()))
        self.assertFalse(v["canonical_eligible"]);self.assertFalse(v["physical_gpu_verified"])
        self.assertEqual(v["native_member"],r["native_path"])
        r["native_path"]="native/"+t;raw=enc(r);lock["manifest_sha256"]=p.sha(raw)
        with self.assertRaisesRegex(p.PlanError,"member path mismatch"):p.shader_catalog_add({},g,desc,raw,lock)

if __name__=="__main__":
    unittest.main()
