import copy
import io
import json
import pathlib
import stat
import tempfile
import unittest
import zipfile

import planner as p
import admission as a
import strict_native as s
import test_admission as fixture

def enc(v):
    return json.dumps(v,sort_keys=True).encode()

class StrictPreparationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="strict-preparation-fixture-")
        self.root=pathlib.Path(self.tmp.name)
        self.art=self.root/"art";self.art.mkdir()
        self.scratch=self.root/"scratch";self.scratch.mkdir()
    def tearDown(self):
        self.tmp.cleanup()

    def stage(self):
        g,c,plan=fixture.make_fixture(self.art)
        return g,a.admission_stage(plan,g,c,a.LocalArtifactProvider(self.art),self.scratch)

    def test_all_six_archive_command_templates_exact(self):
        g,ctx=self.stage()
        with ctx as (stage,m):
            r=s.reconstruction_plan(stage,g,m)
            self.assertEqual(r["archive_count"],6)
            self.assertEqual([x["path"] for x in r["archive_order"]],list(p.ARCHIVES))
            for row,entry in zip(r["archive_order"],[x for x in g["ordered"] if x["kind"]=="archive"]):
                self.assertEqual([m["target"] for m in row["members"]],entry["members"])
                self.assertEqual(row["ar_argv_template"][:3],["llvm-ar","rcD","<private-fresh-archive>"])
                self.assertEqual(row["ranlib_argv_template"],["llvm-ranlib","-D","<private-fresh-archive>"])
                self.assertEqual(row["ar_argv_template"][3:],entry["members"])
                self.assertEqual(row["listing_expected"],[pathlib.PurePosixPath(t).name for t in entry["members"]])
            self.assertFalse(r["archive_created"]);self.assertFalse(r["link_permitted"])
            self.assertFalse(any(x.suffix==".a" for x in stage.rglob("*")))
    def test_tampered_admission_order_refused(self):
        g,ctx=self.stage()
        with ctx as(stage,m):
            m=copy.deepcopy(m);m["archive_reconstruction_instructions"].reverse()
            with self.assertRaisesRegex(s.PreparationError,"instruction order"):s.reconstruction_plan(stage,g,m)
    def test_tampered_native_file_refused(self):
        g,ctx=self.stage()
        with ctx as(stage,m):
            (stage/g["flat"][0]).write_bytes(b"x")
            with self.assertRaisesRegex(s.PreparationError,"SHA/size changed"):s.reconstruction_plan(stage,g,m)
    def test_extra_archive_refused_before_preparation(self):
        g,ctx=self.stage()
        with ctx as(stage,m):
            dest=stage/list(p.ARCHIVES)[0];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b"!<arch>\n")
            with self.assertRaisesRegex(s.PreparationError,"unexpected file"):s.reconstruction_plan(stage,g,m)
    def test_exact_response_reconstruction(self):
        g=fixture.graph_fixture();raw=s.response_bytes(g)
        self.assertEqual(p.sha(raw),g["rsp_sha256"])
        self.assertEqual(raw.decode().splitlines(),[x["path"] for x in g["ordered"]])
    def test_response_order_tamper(self):
        g=fixture.graph_fixture();g["ordered"]=list(reversed(g["ordered"]))
        with self.assertRaisesRegex(s.PreparationError,"response bytes"):s.response_bytes(g)
    def test_member_readback_hash_size(self):
        m={"target":"obj/a.o","native_sha256":"a"*64,"native_bytes":12}
        s.verify_member_receipt("a"*64,12,m)
        with self.assertRaisesRegex(s.PreparationError,"readback member"):s.verify_member_receipt("b"*64,12,m)
        with self.assertRaisesRegex(s.PreparationError,"readback member"):s.verify_member_receipt("a"*64,13,m)
    def test_listing_malformed_order_or_extra(self):
        self.assertEqual(s.verify_archive_listing(b"a.o\nb.o\n",["a.o","b.o"]),["a.o","b.o"])
        with self.assertRaisesRegex(s.PreparationError,"order/list"):s.verify_archive_listing(b"b.o\na.o\n",["a.o","b.o"])
        with self.assertRaisesRegex(s.PreparationError,"order/list"):s.verify_archive_listing(b"a.o\nb.o\nextra.o\n",["a.o","b.o"])
    def test_archive_execution_never_accepts_fixture(self):
        g=fixture.graph_fixture()
        with self.assertRaisesRegex(s.PreparationError,"not authorized"):
            s.reconstruct_archives(self.root,g,{}, {},authorized=False)
        with self.assertRaisesRegex(s.PreparationError,"not the exact old production graph"):
            s.reconstruct_archives(self.root,g,{}, {},authorized=True)
    def test_preview_rejects_nonproduction_graph(self):
        g=fixture.graph_fixture()
        with self.assertRaisesRegex(s.PreparationError,"not the exact old production graph"):
            s.assemble_strict_native_preview(self.root,g,{},{},{},self.root,self.root,{},self.root)
    def test_strict_argv_preview_only(self):
        cmd=s.strict_argv_template("/fixture/ld64.lld","/fixture/old.rsp","/fixture/new-delete.exp",
                                   ["/fixture/libSystem.tbd","/fixture/UIKit.tbd"],
                                   "/fixture/out.dylib","/fixture/map")
        self.assertEqual(cmd[0],"/fixture/ld64.lld")
        self.assertEqual(cmd[cmd.index("-undefined")+1],"error")
        self.assertEqual(cmd[cmd.index("-install_name")+1],"@rpath/Flutter.framework/Flutter")
        self.assertEqual(cmd[cmd.index("-platform_version")+1:cmd.index("-platform_version")+4],["ios","15.0","15.0"])
        self.assertEqual(cmd[-2:],["/fixture/libSystem.tbd","/fixture/UIKit.tbd"])
        for bad in ("-all_load","-r","-flat_namespace","-U","-flto","-object_path_lto","-framework"):
            self.assertNotIn(bad,cmd)
    def test_strict_paths_cannot_collide(self):
        with self.assertRaisesRegex(s.PreparationError,"collide"):
            s.strict_argv_template("/a/ld","/a/rsp","/a/export",["/a/out"],"/a/out","/a/map")
    def test_missing_provider_command_refuses(self):
        with self.assertRaisesRegex(s.PreparationError,"missing"):
            s.strict_argv_template("/a/ld","/a/rsp","/a/export",[],"/a/out","/a/map")
    def test_exact_public_export_list_bytes(self):
        file=self.root/"new-delete.exp"
        file.write_bytes("# Symbols for all variants of global operator new and delete\n__Znwm\n__ZnwmRKSt9nothrow_t\n__ZnwmSt11align_val_t\n__ZnwmSt11align_val_tRKSt9nothrow_t\n__ZdaPv\n__ZdaPvm\n__ZdaPvmSt11align_val_t\n__ZdaPvRKSt9nothrow_t\n__ZdaPvSt11align_val_t\n__ZdaPvSt11align_val_tRKSt9nothrow_t\n__ZdlPv\n__ZdlPvm\n__ZdlPvmSt11align_val_t\n__ZdlPvRKSt9nothrow_t\n__ZdlPvSt11align_val_t\n__ZdlPvSt11align_val_tRKSt9nothrow_t\n__Znam\n__ZnamRKSt9nothrow_t\n__ZnamSt11align_val_t\n__ZnamSt11align_val_tRKSt9nothrow_t\n".encode("utf-8"))
        result=s.verify_export_list(file)
        self.assertEqual(result["bytes"],479)
        self.assertEqual(result["git_blob"],s.EXPORT_LIST_BLOB)
    def test_export_list_wrong_bytes(self):
        file=self.root/"new-delete.exp";file.write_bytes(b"not the exact public list")
        with self.assertRaisesRegex(s.PreparationError,"unexported|new-delete"):s.verify_export_list(file)

    def tool_fixture(self,*,unsafe=False):
        root=self.root/"tools";(root/"bin").mkdir(parents=True)
        bins={"clang":b"fixture clang executable bytes (never executed)",
              "llvm-ar":b"fixture llvm-ar executable bytes (never executed)",
              "lld":b"fixture lld executable bytes (never executed)"}
        aliases={"llvm-ranlib":"llvm-ar","ld64.lld":"../escape" if unsafe else "lld"}
        path=self.root/"fixture.zip"
        with zipfile.ZipFile(path,"w") as z:
            for name,b in bins.items():
                f=root/"bin"/name;f.write_bytes(b);f.chmod(0o755)
                inf=zipfile.ZipInfo("bin/"+name);inf.create_system=3;inf.external_attr=(stat.S_IFREG|0o755)<<16
                z.writestr(inf,b)
            for name,target in aliases.items():
                (root/"bin"/name).symlink_to(target)
                inf=zipfile.ZipInfo("bin/"+name);inf.create_system=3;inf.external_attr=(stat.S_IFLNK|0o777)<<16
                z.writestr(inf,target.encode())
        return path,root,p.sha(path.read_bytes()),p.sha(bins["clang"])
    def test_toolchain_fixture_verifies_alias_bytes_not_production(self):
        z,root,h,ch=self.tool_fixture()
        t=s.verify_toolchain(z,root,expected_zip=h,expected_clang=ch)
        self.assertFalse(t["production_pin_verified"])
        self.assertEqual(t["tools"]["llvm-ar"]["sha256"],t["tools"]["llvm-ranlib"]["sha256"])
        self.assertNotEqual(t["tools"]["llvm-ar"]["alias"],t["tools"]["llvm-ranlib"]["alias"])
        with self.assertRaisesRegex(s.PreparationError,"actual pinned"):s.checked_tool(t,"llvm-ar")
    def test_toolchain_wrong_zip_sha(self):
        z,root,h,ch=self.tool_fixture()
        with self.assertRaisesRegex(s.PreparationError,"ZIP SHA"):s.verify_toolchain(z,root,expected_zip="0"*64,expected_clang=ch)
    def test_toolchain_modified_executable(self):
        z,root,h,ch=self.tool_fixture();(root/"bin/llvm-ar").write_bytes(b"changed")
        with self.assertRaisesRegex(s.PreparationError,"bytes/execute"):s.verify_toolchain(z,root,expected_zip=h,expected_clang=ch)
    def test_toolchain_unsafe_symlink(self):
        z,root,h,ch=self.tool_fixture(unsafe=True)
        with self.assertRaises(p.PlanError):s.verify_toolchain(z,root,expected_zip=h,expected_clang=ch)

    def provider_fixture(self,*,driver_order_bad=False,override=False):
        root=self.root/"providers";root.mkdir()
        mode="observed-interface-diagnostic";implicit=["libSystem","compiler-rt"]
        argv=["/fixture/ld64.lld","-dylib","-arch","arm64","-ldl","-lpthread"]
        for f in s.FRAMEWORKS:argv += ["-framework",f]
        argv += ["-lSystem","/fixture/libclang_rt.ios.a"]
        if driver_order_bad:argv.insert(1,argv.pop())
        if override:argv+=["-undefined","dynamic_lookup"]
        d={"schema":"older-3479-pinned-clang-driver-preview-v1","engine":p.ENGINE,
           "graph_link_command_sha256":p.GRAPH_HASHES["link-command.txt"],"clang_sha256":s.CLANG_BIN,
           "actual_driver_exit":0,"raw_driver_output_sha256":"1"*64,"ld64_argv":argv,
           "implicit_provider_order":implicit}
        raw=enc(d);(root/"driver.json").write_bytes(raw)
        descriptor={"mode":mode,"original_link_command_sha256":p.GRAPH_HASHES["link-command.txt"],
                    "implicit_provider_order":implicit,"implicit_driver_evidence":{"file":"driver.json","sha256":p.sha(raw),
                    "bytes":len(raw),"clang_sha256":s.CLANG_BIN},"providers":[]}
        for i,name in enumerate(list(s.ORIGINAL_PROVIDER_ORDER)+implicit):
            fname="provider-"+str(i)+".fixture";ename="evidence-"+str(i)+".json"
            data=("Synthetic fixture only, never an Apple provider: "+name).encode();(root/fname).write_bytes(data)
            er={"schema":"verified-provider-evidence-v1","logical_name":name,"provider_sha256":p.sha(data),
                "kind":mode,"source_evidence_verified":True,"not_stock_flutter_engine":True,
                "source_identity":"synthetic unit test only; never real runtime evidence"}
            e=enc(er);(root/ename).write_bytes(e)
            descriptor["providers"].append({"logical_name":name,"kind":mode,"file":fname,"sha256":p.sha(data),
                                           "bytes":len(data),"evidence_file":ename,"evidence_sha256":p.sha(e),"evidence_bytes":len(e)})
        return root,descriptor
    def test_provider_order_and_evidence_shape_fixture_only(self):
        root,d=self.provider_fixture();r=s.verify_provider_inputs(root,d)
        self.assertEqual([x["logical_name"] for x in r["providers"]],list(s.ORIGINAL_PROVIDER_ORDER)+["libSystem","compiler-rt"])
        self.assertFalse(r["runtime_verified"])
    def test_provider_missing_refused(self):
        root,d=self.provider_fixture();d["providers"].pop()
        with self.assertRaisesRegex(s.PreparationError,"missing, duplicate or reordered"):s.verify_provider_inputs(root,d)
    def test_provider_reordered_refused(self):
        root,d=self.provider_fixture();d["providers"][0],d["providers"][1]=d["providers"][1],d["providers"][0]
        with self.assertRaisesRegex(s.PreparationError,"reordered"):s.verify_provider_inputs(root,d)
    def test_provider_changed_file_refused(self):
        root,d=self.provider_fixture();(root/d["providers"][0]["file"]).write_bytes(b"changed")
        with self.assertRaisesRegex(s.PreparationError,"hash/size mismatch"):s.verify_provider_inputs(root,d)
    def test_provider_evidence_hash_refused(self):
        root,d=self.provider_fixture();d["providers"][0]["evidence_sha256"]="a"*64
        with self.assertRaisesRegex(s.PreparationError,"evidence file mismatch"):s.verify_provider_inputs(root,d)
    def test_provider_evidence_false_even_with_correct_hash(self):
        root,d=self.provider_fixture();r=d["providers"][0];f=root/r["evidence_file"]
        j=json.loads(f.read_bytes());j["source_evidence_verified"]=False;data=enc(j);f.write_bytes(data)
        r["evidence_sha256"]=p.sha(data);r["evidence_bytes"]=len(data)
        with self.assertRaisesRegex(s.PreparationError,"evidence identity"):s.verify_provider_inputs(root,d)
    def test_implicit_driver_position_refused(self):
        root,d=self.provider_fixture(driver_order_bad=True)
        with self.assertRaisesRegex(s.PreparationError,"implicit provider"):s.verify_provider_inputs(root,d)
    def test_unresolved_override_driver_refused(self):
        root,d=self.provider_fixture(override=True)
        with self.assertRaisesRegex(s.PreparationError,"unresolved override"):s.verify_provider_inputs(root,d)

if __name__=="__main__":
    unittest.main()
