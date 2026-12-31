import json,pathlib,tempfile,sys
from assemble import GateError,assemble
inputs=pathlib.Path(sys.argv[1])
with tempfile.TemporaryDirectory() as td:
    td=pathlib.Path(td); out=td/"Flutter.framework"
    fake=td/"not-a-binary.txt";fake.write_text("not a linked framework")
    invalid=td/"bad-proof.json";invalid.write_text("{}")
    m=json.loads((inputs/"manifest.json").read_text())
    def refusal(bin,proof,expected):
        try:assemble(inputs,bin,proof,out)
        except GateError as e:
            assert expected in str(e),str(e)
            assert not out.exists()
            return str(e)
        raise AssertionError("unsafe assembly accepted")
    outcomes=[refusal(td/"missing",invalid,"actual complete linked"),refusal(fake,invalid,"strict full source link proof")]
    proof=td/"mismatch.json"
    proof.write_text(json.dumps({"schema":"strict-full-flutter-source-link-proof-v1","status":"strict-complete","strict_link_exit":0,"undefined_policy":"error","engine_revision":m["engine_revision"],"build_mode":"release","minimum_ios":"15.0","origin":"linux-source-built","whole_framework_feature_profile":"full","unresolved_non_system":[],"missing_runtime_target_identities":[],"actual_source_selection_manifest_sha256":"test-only","source_link_run_url":"test-only","compiler_version":"test only","link_argv":["-undefined","error"],"binary_sha256":"incorrect"}))
    outcomes.append(refusal(fake,proof,"linked binary SHA mismatch"))
    proofdata=json.loads(proof.read_text());import hashlib
    proofdata["binary_sha256"]=hashlib.sha256(fake.read_bytes()).hexdigest();proof.write_text(json.dumps(proofdata))
    outcomes.append(refusal(fake,proof,"binary not native Mach-O"))
    (inputs/"negative-gate-tests.json").write_text(json.dumps({"passed":len(outcomes),"refusals":outcomes,"framework_created":False,"dummy_macho_created":False},indent=2))
    print("FAIL_CLOSED_PACKAGE_GATE",outcomes)
