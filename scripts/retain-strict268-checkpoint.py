#!/usr/bin/env python3
"""Artifact-only content-addressed checkpoint and restoration; no source compilation."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, zipfile
SHORT = {
 "runtime": (18234163965,"c0e9ff76c04f005395c847568ab6f8e37a537a829391c18209ee95f3a10562be","2027-01-13T11:13:33Z"),
 "tonic": (18233163950,"da8c802a9b93c0067497994e443d73cf46c9b3c905b69698082b92f227eed388","2027-01-13T10:51:16Z"),
 "active": (18230564658,"0fad4141e93332ed60fdeee4f303791c114fffc09f3a4617caf2d861616c6974","2027-01-13T10:06:37Z"),
 "integration": (18234829658,"801a3fb8243d89896d1a80b9a2a18d991dbd04c17b31d5d797414626207c4a6c","2027-01-13T11:20:29Z"),
 "corrected": (18236554121,"4b09a52621d23ff811cee2510819e25193e1c59933d5f0696ffe47faccd2528e","2027-01-13T11:49:48Z"),
 "ui": (18239685327,"641aca3dd61fea4fcdf0cb49f8e793c5160f5b77aa529f6a9d1bfde0f59db591","2027-01-13T12:07:21Z"),
 "ui251": (18240316359,"98a8a5ae48ac4f22d56a0c3b140017b0eb25cc2c4699b119568f9ed5a1d4a9ee","2027-01-13T12:12:46Z"),
 "task-message": (18240375528,"28868f3220b9f3b5084e4152eb3bbc453a1c92c1cb0ae0dce4fe09cdf5bf22dc","2027-01-13T12:18:19Z"),
 "platform-config": (18239966774,"241c846c1a51ddb44a5bcb190412e4596243d8ebd605add9a6b370db48d7636f","2027-01-13T12:19:34Z"),
 "combined268": (18240154381,"60fad65d65f53bb32af047ff450c797c7b90e30e8ef53bb5958462be1ba2d261","2027-01-13T12:28:39Z")
}
LONG = {
 "dart": (18216086571,"a0756086aa402b0ce04f19cbc4f37c9c86e46de8df38b8722166e8e3dfb37bd2","2027-01-29T06:04:06Z"),
 "fml-prior-link": (18238905451,"743f12db34c3b8cc87d4e7b905d8d56c9a8e91be42768ca6e8ab2c753830213b","2027-01-29T11:53:46Z"),
 "fml-transitive": (18239310552,"d5d78e3a94d6ca055a442a1d0262733e834c96b1688b92951ff2e310bf8fa51a","2027-01-29T12:00:46Z"),
 "fml-ui-closure": (18239891307,"f7d943751c8d7e117b6d6619301851c74ed8b0abf675adaed535609b9d2fd87e","2027-01-29T12:16:34Z"),
 "fml6": (18240955208,"3841a3645eb9db6ee5958c140c75efd75ac6422de054bd43e07e369a87427220","2027-01-29T12:22:30Z"),
 "global-index": (18239566647,"02ec76e6e4f1758d47000a047a38cfe411bac0af6cb497c7d11ad951d16f7429","2027-01-29T12:08:54Z")
}
FIXTURE="b7acb6c5986047dafaf9671ec7615a6ea8c030a0d66f2d5aa81ff3019b7f4b7d"
REPLAY_BLOB="f9a49009e2e7d299009c96acefa77f360412d243"
TOOL_SHA="6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3"
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def gitblob(b):return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
def safe(name):
    p=pathlib.PurePosixPath(name)
    assert not p.is_absolute() and ".." not in p.parts,name
    return p
def open_zip(root,label,table):
    p=root/(label+".zip")
    assert filehash(p)==table[label][1],(label,filehash(p))
    return zipfile.ZipFile(p)
def jsonread(p):return json.loads(p.read_text())
def pack(zips,package,replay):
    package.mkdir(parents=True,exist_ok=False)
    blobs=package/"blobs";blobs.mkdir()
    selected=[];inputs={};seen=set()
    def add(label,z,name):
        safe(name);assert (label,name) not in seen,(label,name)
        seen.add((label,name));b=z.read(name);h=sha(b);p=blobs/h
        if p.exists():assert filehash(p)==h
        else:p.write_bytes(b)
        info=z.getinfo(name)
        selected.append({"label":label,"path":name,"sha256":h,"bytes":len(b),"zip_compressed_member_bytes":info.compress_size})
        return b
    for label in SHORT:
        with open_zip(zips,label,SHORT) as z:
            if label=="runtime":
                name="flutter-runtime-device-stage-manifest.json"
                r=json.loads(add(label,z,name))
                assert r["verified"]==18
                for x in r["objects"]:
                    if "native_sha256" in x:
                        b=add(label,z,"flutter-runtime-native/"+x["target"]);assert sha(b)==x["native_sha256"]
                assert sum(x["label"]==label for x in selected)==19
            elif label=="tonic":
                m=json.loads(add(label,z,"tonic-device-stage-manifest.json"))
                b=add(label,z,"libFlutterTonicDeviceStage.a")
                assert sha(b)==m["archive_sha256"] and m["verified"]==22
                # No duplicate .o payload: every native member retained inside exact .a.
                for r in m["objects"]:assert sha(z.read("tonic-native/"+r["target"]))==r["native_sha256"]
            elif label=="active":
                m=json.loads(add(label,z,"final-profile-manifest.json"))
                assert sha(add(label,z,"libFlutterLibcxxCompatibleIOS70.a"))==m["active_ios_archive_sha256"]
            elif label=="integration":
                add(label,z,"runtime-integration-audit.json")
                add(label,z,"runtime-tonic-dart-libcxx.undefined.txt")
            elif label=="corrected":
                r=json.loads(add(label,z,"icu-cabi-closed-runtime-comparison.json"))
                for g in ("tonic","dart","icu-putil","icu-umapfile"):
                    m=json.loads(add(label,z,g+"-repair-manifest.json"));assert m==r["repair_targets"][g]
                    assert sha(add(label,z,g+"-corrected-native.o"))==m["new_native_sha256"]
                for n in ("corrected-after.undefined.txt","corrected-after.why-load.txt","strict-link.exit"):add(label,z,n)
                for n in z.namelist():
                    if n.startswith("driver-proofs/") and n.endswith(".json"):add(label,z,n)
                assert sha(z.read("fixture.o"))==FIXTURE
                assert sha(z.read("libFlutterTonicCABIRepaired.a"))==r["new_tonic_archive_sha256"]
            elif label=="ui":
                m=json.loads(add(label,z,"ui-state-provider-manifest.json"))
                assert sha(add(label,z,"ui_dart_state.native.o"))==m["native_sha256"]
                for n in ("driver-proof.json","actual-preserved-commands.json","runtime-schema-generated-shas.txt","runtime-schema-input-shas.txt","generated-schema-headers/runtime_stage_flatbuffers.h","generated-schema-headers/runtime_stage_types_flatbuffers.h"):add(label,z,n)
            elif label=="ui251":
                m=json.loads(add(label,z,"ui-provider-link-comparison.json"))
                assert sha(z.read("libFlutterUIDartState.a"))==m["ui_archive_sha256"]
                for n in ("with-ui-provider.undefined.txt","with-ui-provider.why-load.txt"):add(label,z,n)
            elif label=="task-message":
                for group in ("common.task_runners","ui.platform_message"):
                    m=json.loads(add(label,z,group+"/provider-manifest.json"))
                    assert sha(add(label,z,group+"/"+group+".native.o"))==m["native_sha256"]
                    for n in ("driver-proof.json","actual-preserved-commands.json"):add(label,z,group+"/"+n)
            elif label=="platform-config":
                m=json.loads(add(label,z,"platform-config-provider-manifest.json"))
                assert sha(add(label,z,"platform_configuration.native.o"))==m["native_sha256"]
                for n in ("driver-proof.json","actual-preserved-commands.json"):add(label,z,n)
            elif label=="combined268":
                m=json.loads(add(label,z,"combined-link-comparison.json"))
                assert m["comparison"][-1]["undefined"]==268 and m["comparison"][-1]["loaded_count"]==381 and m["comparison"][-1]["exit"]==1
                for n in ("batch-provider-manifest.json","with-ui-common-darwin-batch.undefined.txt","with-ui-common-darwin-batch.why-load.txt","actual-strong-definition-candidates.json"):add(label,z,n)
                assert sha(z.read("libFlutterUICommonDarwinBatch.a"))==m["batch_archive_sha256"]
            inputs[label]={"id":SHORT[label][0],"zip_sha256":SHORT[label][1],"expires_at":SHORT[label][2],"zip_bytes":(zips/(label+".zip")).stat().st_size}
    for label in LONG:
        with open_zip(zips,label,LONG):pass
        inputs[label]={"id":LONG[label][0],"zip_sha256":LONG[label][1],"expires_at":LONG[label][2],"zip_bytes":(zips/(label+".zip")).stat().st_size}
    orig=replay.read_bytes();assert gitblob(orig)==REPLAY_BLOB
    (package/"replay-original.py").write_bytes(orig)
    shutil.copyfile(__file__,package/"restore.py")
    manifest={"schema":"current-strict268-retained-macho-checkpoint-v1","repository":"CaiJingLong/ios-ci-linux-lab","engine":"95122026668d749d712dbdb069255e7385e5029f","dart":"a1c36d80a694895d4174b7229251261d7d524d2d","clang_revision":"07d67299a15ce03b053736e2d31a668ee0576987","clang_archive_sha256":TOOL_SHA,"target":"arm64-apple-ios15.0","original_replay_commit":"134926b915cdb29da6b2ddb557f591a936c66b95","original_replay_git_blob":REPLAY_BLOB,"source_zips":inputs,"short_selected":selected,"long_references":list(LONG),"restore_generated":["tonic/tonic-native/<target> exact archive member extraction","corrected/libFlutterTonicCABIRepaired.a deterministic archive from original + one overlay","ui251/libFlutterUIDartState.a deterministic archive from native UI object","corrected/fixture.o exact long FML artifact fixture"],"not_copied":"Long-lived ZIPs, duplicate Tonic object files and corrected archive, duplicate UI archive, obsolete original overlay copies, unrelated SDK/system artifacts; no sources or credentials","selected_unique_blobs":len(list(blobs.iterdir())),"selected_unique_uncompressed_bytes":sum(p.stat().st_size for p in blobs.iterdir()),"previous_member_compressed_sum":sum(x["zip_compressed_member_bytes"] for x in selected)}
    (package/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    (package/"README.md").write_text("""# Exact strict268 checkpoint (native artifact-only)
This checkpoint retains actual upstream-generated ARM64 iPhoneOS objects and verified manifests. It neither supplies Apple system libraries nor implies a complete Flutter Engine build.

Keep the long-lived ZIPs referenced in manifest.json available separately. Download them by exact artifact ID from this public experiment while unexpired, name each <label>.zip, verify the recorded SHA, and get the pinned Linux-x64 LLVM tool archive from the existing workflow (SHA in manifest). Restore into a clean temp directory:
python3 restore.py restore <checkpoint> <long-zip-dir> <fresh-runner-temp> <pinned-llvm-bin>
Then run original exact replay script:
RUNNER_TEMP=<fresh-runner-temp> python3 replay-original.py <pinned-llvm-bin> <new-output> <fresh-runner-temp>/runtime <fresh-runner-temp>/tonic <fresh-runner-temp>/dart <fresh-runner-temp>/active <fresh-runner-temp>/integration <fresh-runner-temp>/corrected
The original strict linker is expected to EXIT 1 (268 unresolved / 381 loaded), no dependency substitution. The replay program reports/records this strict result; it is not a claim of a working binary.
""")
    print("CHECKPOINT_PACK",json.dumps({k:manifest[k] for k in ("selected_unique_blobs","selected_unique_uncompressed_bytes","previous_member_compressed_sum")}),flush=True)
def restore(package,zips,rt,tools):
    manifest=jsonread(package/"manifest.json")
    assert manifest["schema"]=="current-strict268-retained-macho-checkpoint-v1"
    assert gitblob((package/"replay-original.py").read_bytes())==REPLAY_BLOB
    rt.mkdir(parents=True,exist_ok=True)
    assert not any((rt/label).exists() for label in list(SHORT)+list(LONG)),rt
    for row in manifest["short_selected"]:
        label=row["label"];assert label in SHORT
        p=rt/label/safe(row["path"]);p.parent.mkdir(parents=True,exist_ok=True)
        blob=package/"blobs"/row["sha256"];assert filehash(blob)==row["sha256"] and blob.stat().st_size==row["bytes"]
        shutil.copyfile(blob,p)
        assert filehash(p)==row["sha256"]
    for label in LONG:
        with open_zip(zips,label,LONG) as z:
            for info in z.infolist():safe(info.filename)
            target=rt/label;target.mkdir()
            z.extractall(target)
    ar=str(tools/"llvm-ar")
    tonic=rt/"tonic";tm=jsonread(tonic/"tonic-device-stage-manifest.json");ta=tonic/"libFlutterTonicDeviceStage.a"
    members=subprocess.check_output([ar,"t",str(ta)],text=True).splitlines()
    m={}
    for r in tm["objects"]:
        p=tonic/"tonic-native"/safe(r["target"]);p.parent.mkdir(parents=True,exist_ok=True)
        assert p.name in members
        p.write_bytes(subprocess.check_output([ar,"p",str(ta),p.name]));assert filehash(p)==r["native_sha256"]
        m[p.name]=p
    assert len(m)==len(members)==22
    corrected=rt/"corrected";rm=jsonread(corrected/"tonic-repair-manifest.json")
    rname=pathlib.Path(rm["target"]).name
    with tempfile.TemporaryDirectory() as td:
        p=pathlib.Path(td)/rname;shutil.copyfile(corrected/"tonic-corrected-native.o",p)
        assert filehash(p)==rm["new_native_sha256"];m[rname]=p
        regenerated=corrected/"libFlutterTonicCABIRepaired.a"
        subprocess.run([ar,"--format=darwin","rcsD",str(regenerated),*(str(m[n]) for n in members)],check=True)
    assert filehash(regenerated)==jsonread(corrected/"icu-cabi-closed-runtime-comparison.json")["new_tonic_archive_sha256"]
    shared=rt/"fml-ui-closure"/"fixture.o";assert filehash(shared)==FIXTURE
    shutil.copyfile(shared,corrected/"fixture.o")
    ua=rt/"ui251"/"libFlutterUIDartState.a";up=rt/"ui"/"ui_dart_state.native.o"
    subprocess.run([ar,"--format=darwin","rcsD",str(ua),str(up)],check=True)
    assert filehash(ua)==jsonread(rt/"ui251"/"ui-provider-link-comparison.json")["ui_archive_sha256"]
    print("CHECKPOINT_RESTORED",len(manifest["short_selected"]),"canonical path records; exact regenerated tonic and UI archive SHA verified",flush=True)
def compare(rt,out,package):
    previous=jsonread(rt/"combined268"/"combined-link-comparison.json");actual=jsonread(out/"combined-link-comparison.json")
    for k in ("archive_sha256","batch_archive_sha256","four_corrected_overlays","providers","strong_duplicate_candidates","comparison"):
        assert actual[k]==previous[k],k
    final=actual["comparison"][-1]
    assert final["undefined"]==268 and final["loaded_count"]==381 and final["exit"]==1 and not final["linker_duplicate_symbols"]
    last="with-ui-common-darwin-batch"
    assert (rt/"combined268"/(last+".undefined.txt")).read_text()==(out/(last+".undefined.txt")).read_text()
    def identities(p):return {pathlib.Path(s.split("(",1)[0]).name+"("+s.split("(",1)[1] for s in p.read_text().splitlines()}
    assert identities(rt/"combined268"/(last+".why-load.txt"))==identities(out/(last+".why-load.txt"))
    result={"status":"actual strict replay reproduced","archive_sha256":actual["archive_sha256"],"undefined_exact":268,"loaded_exact":381,"duplicate_symbols":0,"strict_link_exit":1,"source_recompiled":0,"native_objects_lowered":0,"same_exact_undefined_names":True,"same_exact_loaded_member_identities":True,"same_exact_archive_hashes":True,"qualification":"real iPhoneOS native linkage diagnostic only, no full system SDK or execution"}
    (package/"verified-replay.json").write_text(json.dumps(result,indent=2)+"\n")
    print("CHECKPOINT_STRICT_REPLAY",json.dumps(result),flush=True)
if __name__=="__main__":
    action=sys.argv[1];args=list(map(pathlib.Path,sys.argv[2:]))
    if action=="pack":pack(*args)
    elif action=="restore":restore(*args)
    elif action=="compare":compare(*args)
    else:raise SystemExit("pack | restore | compare")
