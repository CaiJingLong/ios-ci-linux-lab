#!/usr/bin/env python3
import json,pathlib,subprocess,sys,hashlib
tmp,out,cli=map(pathlib.Path,sys.argv[1:])
proof=json.loads((out/"modern-typed-proof.json").read_text())
profile=tmp/"independent/reference-profile.json";vertex=tmp/"typed-vertex/gradient-vertex.json"
def run(args,log):
    q=subprocess.run(list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=45)
    (out/log).write_text(q.stdout);return q
records=[]
for row in proof["entries"]:
    name,entry=row["shader"],row["entry"]
    result={"shader":name,"entry":entry,"pair_vertex":"imp_gradient_fill_vertex_main","actual_original_vertex_pair_verified":not name.startswith("uber_"),"physical_gpu_verified":False}
    for mode in ["old","typed"]:
        path=out/(name+"."+mode+"-pair.metallib");spv=out/(name+"."+mode+"-independent.spv")
        q=run([cli,path,spv,"--profile",profile,"--function","imp_gradient_fill_vertex_main","--fragment",entry,"--vertex-descriptor",vertex,"--color-format","0:RGBA8Unorm","--timeout-ms","15000","--emit-meta",out/(name+"."+mode+"-independent.meta.json")],name+"."+mode+"-independent.log")
        result[mode+"_exit"]=q.returncode;result[mode+"_diagnostic_tail"]=q.stdout[-2500:]
        spirvs=sorted(out.glob(name+"."+mode+"-independent*.spv"))
        vals=[]
        if q.returncode==0:
            assert spirvs
            for f in spirvs:
                v=run(["spirv-val",f],f.name+".val.log")
                vals.append({"file":f.name,"sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"bytes":f.stat().st_size,"spirv_val_exit":v.returncode})
        result[mode+"_spirvs"]=vals
    result["old_abi_size_mismatch_observed"]=result["old_exit"]!=0 and "Abi(TypeSizeMismatch)" in result["old_diagnostic_tail"]
    result["new_actual_independent_strict_pass"]=result["typed_exit"]==0 and bool(result["typed_spirvs"]) and all(r["spirv_val_exit"]==0 for r in result["typed_spirvs"])
    records.append(result);print("INDEPENDENT_TYPED_MODERN",json.dumps(result),flush=True)
proof["independent_validator_pending"]=False
proof["independent_validator_revision"]="1273da017d3c735e3e6041a058029a5c9190a8bc"
proof["independent_results"]=records
proof["independent_strict_pass_count"]=sum(r["new_actual_independent_strict_pass"] for r in records)
proof["independent_old_abi_size_mismatch_count"]=sum(r["old_abi_size_mismatch_observed"] for r in records)
(out/"modern-typed-proof.json").write_text(json.dumps(proof,indent=2)+"\n")
print("INDEPENDENT_TYPED_SUMMARY",proof["independent_strict_pass_count"],proof["independent_old_abi_size_mismatch_count"],flush=True)
