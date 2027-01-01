#!/usr/bin/env python3
"""Admit exact source-derived old compute test-only inputs; no stock payload or production credit.
The existing iOS18 AIR group is reused only if the older original GLSL/command/SPIR-V/MSL/reflection are identical to its proven source inputs.
"""
import sys,pathlib,hashlib,zipfile,json,struct,re,shlex
from mtlb_gate import read_zip,require,blob_sha
inp,plan,src,out=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
PINS={"old":(18379513942,"095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba",686335),"current":(18292081518,"3c67986e74ad28bb05a8c4fc194d11aee3508b7775987d81d4552d73f74ac24b",1081358),"air":(18378469523,"3303cedecfed68f072028ebe244bceccb9f63342dd241fb0d3f82999f0f1b30d",26428),"group":(18378573636,"2f73fa6813c8287d08af59cb6fd777d0cd7bd554aa7ad8caa627ed5c447a0b14",71530)}
z={n:read_zip(inp/(n+".zip"),h,s) for n,(_,h,s) in PINS.items()}
names=["compute_3d_test.comp","prefix_sum_test.comp","threadgroup_sizing_test.comp"]
engine="89c39edfdfae2949f6806e4a315c0c08522238b7"
os=json.loads(z["old"].read("shader-summary.json"));require(os["engine"]==engine and os["graph_artifact_id"]==18380045030 and os["counts"]=={"pass":68},"old shader generation summary")
old={r["entrypoint"]:r for r in json.loads(z["old"].read("shader-results.json"))}
cur={r["shader"]:r for r in json.loads(z["current"].read("summary.json"))["results"]}
assert len(old)==68
producer=json.loads(z["air"].read("summary.json"));group=json.loads(z["group"].read("group-manifest.json"))
assert producer["individual_modern_structural_candidates"]==3 and not producer["actual_gpu_verified"] and producer["original_msl2_4_target_not_claimed"]
assert [r["shader"] for r in producer["records"]]==names and group["entry_count"]==3 and group["deterministic"] and group["metal_profile_341_ios18_not_original_2_4"] and not group["physical_gpu_verified"]
proof=json.loads(z["air"].read("exact-dead-specialization-proof.json"))
assert proof==json.loads(z["group"].read("producer-exact-dead-specialization-proof.json")) and producer==json.loads(z["group"].read("producer-summary.json"))
assert z["air"].read("original-compute-graph.json")==z["group"].read("producer-original-compute-graph.json")
assert z["air"].read("inputs.txt").decode().splitlines()[0]=="shader 18292081518 "+PINS["current"][1]
records=[];spv={}
for n,p in zip(names,producer["records"]):
 c=cur[n];o=old[c["entry"]];assert c["upstream_command"]==o["actual_command"]==o["historical_command"]
 assert o["status"]=="pass" and o["group"]=="shaders/compute.metallib" and o["sha256"]==c["source_sha256"] and o["shader_stage"]=="compute"
 a=(src/"flutter/impeller/renderer"/n).read_bytes()
 assert blob_sha(a)==o["git_blob"] and sha(a)==o["sha256"]
 assert c["stage"]==2 and c["spirv_val_exit"]==0 and c["reflection_msl_slots_match"] and c["reflection_slots"]["buffer"]==p["buffer_slots"]
 for okey,ext,ckey in [("spirv","spv","spirv_sha256"),("sl","metal","msl_sha256"),("reflection-json","json","reflection_sha256")]:
  x=o["outputs"][okey];b=z["old"].read(x["path"]);assert len(b)==x["bytes"] and sha(b)==x["sha256"]==c[ckey] and b==z["current"].read(n+"."+ext)
  if okey=="spirv":spv[n]=b
 assert p["entry"]==c["entry"] and p["actual_air_kernel"] and not p["gpu_verified"] and p["ios_minimum"]==18 and p["air_profile"]==[2,7,3,1]
 air=z["air"].read(n+".air");assert sha(air)==p["air_sha256"]
 if n!="prefix_sum_test.comp":assert air==z["current"].read(n+".air") and sha(air)==c["air_sha256"]
 records.append({"shader":n,"entry":p["entry"],"source_git_blob":o["git_blob"],"source_sha256":o["sha256"],"spirv_sha256":c["spirv_sha256"],"msl_sha256":c["msl_sha256"],"reflection_sha256":c["reflection_sha256"],"buffer_slots":p["buffer_slots"],"workgroup":o["workgroup_size"],"air_sha256":p["air_sha256"],"air_bytes":len(air)})
assert [r["workgroup"] for r in records]==[[2,3,4],[0,1,1],[32,1,1]]
# Independently replay exact prefix non-executed declaration transformation, no executable body changed.
b=spv[names[1]];w=list(struct.unpack("<%dI"%(len(b)//4),b));assert w[0]==0x07230203
removed=[];expected=[(71,[167,1,0]),(71,[168,11,25]),(50,[8,167,1]),(51,[11,168,167,56,56])]
v=w[:5];body=[];newbody=[];i=5;live=False
while i<len(w):
 count=w[i]>>16;op=w[i]&65535;assert count and i+count<=len(w)
 ins=w[i:i+count];args=ins[1:];i+=count
 if op==54:live=True
 if live:body.extend(ins)
 if 167 in args or 168 in args:
  assert (op,args) in expected and not live;removed.append((op,args));continue
 if (op,args)==(16,[6,17,1,1,1]):
  assert not live;ins=ins[:];ins[3]=1024
 v.extend(ins)
 if live:newbody.extend(ins)
 if op==56:live=False
assert i==len(w) and removed==expected and body==newbody
variant=struct.pack("<%dI"%len(v),*v)
assert variant==z["air"].read(names[1]+".metal-dead-spec.spv") and sha(variant)==proof["variant_sha256"] and sha(b)==proof["input_sha256"]
assert sha(struct.pack("<%dI"%len(body),*body))==proof["executable_sha256"] and proof["executable_words_unchanged"] and proof["metal_dispatch_runtime_size_from_original_reflection"]
# Verify original older GN and actual native consumer conditions from the pinned old checkout.
renderer=src/"flutter/impeller/renderer"
def pinned(p,h):
 data=p.read_bytes();assert blob_sha(data)==h;return data.decode()
gn=pinned(renderer/"BUILD.gn","4c9190707e33942b4bca7f0c258596769185d432")
assert 'impeller_shaders("compute_shaders")' in gn and 'public_deps += [ ":compute_shaders" ]' in gn and 'metal_version = "2.4"' in gn and all('"'+n+'"' in gn for n in names)
tests=pinned(renderer/"compute_unittests.cc","b9ca7147bf33d5101b95a9d636a54744cf339d1c");assert "CanComputePrefixSum" in tests and "expected[kCount] = {1, 3, 6, 10, 15}" in tests
play=pinned(src/"flutter/impeller/playground/backend/metal/playground_impl_mtl.mm","12c596f6bd987dfb4439191abc9fe1625cd37c98");assert "impeller_compute_shaders_data, impeller_compute_shaders_length" in play
dispatch=pinned(renderer/"backend/metal/compute_pass_mtl.mm","d45f45392bb2a8222d4df9060c8185962827e29f")
assert "workgroup_size_[0] == 0u" in dispatch and "maxTotalThreadsPerThreadgroup" in dispatch and "threadsPerThreadgroup:threads_per_threadgroup" in dispatch
pipe=pinned(renderer/"backend/metal/pipeline_library_mtl.mm","270fbe5653d43af658b53fa965295a5c93b2f700")
compute=pipe[pipe.index("static MTLComputePipelineDescriptor* GetMTLComputePipelineDescriptor("):pipe.index("static id<MTLDepthStencilState>")]
assert "GetMTLFunction()" in compute and "Specializ" not in compute
pinned(src/"flutter/impeller/tools/metal_library.py","864b952387df408e8bddc44d28fea05a821d00ac")
lines=(plan/"ninja-commands.txt").read_text().splitlines()
a=[shlex.split(l) for l in lines if "metal_library.py" in l and "--output shaders/compute.metallib " in l]
assert len(a)==1 and a[0][a[0].index("--metal-version=2.4"):] == ["--metal-version=2.4","--platform=ios"]+sum((["--source","gen/flutter/impeller/renderer/"+n+".metal"] for n in names),[])
xxd=[shlex.split(l) for l in lines if "xxd.py --symbol-name compute_shaders " in l];assert len(xxd)==1
# Parse existing combined group independently against exact AIR source-derived producer.
payload=z["group"].read("compute-group-candidate.metallib")
assert payload==z["group"].read("generated/compute.metallib")==z["group"].read("native-readback-compute.metallib")==z["group"].read("raw-readback-compute.metallib")
assert len(payload)==9450 and sha(payload)==group["sha256"]=="6530b062bdca28d26a52e18b6523c790069f764bf24ef2e06cacef8fc39c8d77"
def tags(b):
 i=0;r={}
 while i<len(b):
  k=b[i:i+4].decode();i+=4
  if k=="ENDT":assert i==len(b);return r
  assert i+2<=len(b);n=struct.unpack_from("<H",b,i)[0];i+=2
  assert k not in r and i+n<=len(b);r[k]=b[i:i+n];i+=n
 raise AssertionError("missing ENDT")
def parse(b,records):
 assert b[:4]==b"MTLB" and struct.unpack_from("<3H",b,4)==(1,2,8) and b[10:12]==bytes([0,0x82]) and struct.unpack_from("<2H",b,12)==(18,0)
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from("<9Q",b,16)
 assert total==len(b)==bo+bs and fo==88 and fo+4+fs+4==po and po+ps==qo and qo+qs==bo and struct.unpack_from("<I",b,fo)[0]==len(records)
 prev=(0,0,0);cursor=fo+4
 for r,g in zip(records,group["entries"]):
  n=struct.unpack_from("<I",b,cursor)[0];assert n>=8 and cursor+n<=po-4
  t=tags(b[cursor+4:cursor+n]);cursor+=n
  assert t["NAME"]==r["entry"].encode()+b"\0" and t["TYPE"]==b"\x02" and struct.unpack("<4H",t["VERS"])==(2,7,3,1)
  off=struct.unpack("<3Q",t["OFFT"]);assert off==prev
  n=struct.unpack("<Q",t["MDSZ"])[0];air=b[bo+off[2]:bo+off[2]+n]
  assert air==z["air"].read(r["shader"]+".air") and sha(air)==r["air_sha256"]==g["air_sha256"] and len(air)==n==r["air_bytes"]==g["air_bytes"] and t["HASH"]==hashlib.sha256(air).digest()
  assert r["entry"]==g["entry"] and r["buffer_slots"]==g["buffer_slots"] and g["mtlb_function_type"]==2
  pn=struct.unpack_from("<I",b,po+off[0])[0];qn=struct.unpack_from("<I",b,qo+off[1])[0]
  assert not tags(b[po+off[0]+4:po+off[0]+4+pn]) and not tags(b[qo+off[1]+4:qo+off[1]+4+qn])
  prev=(off[0]+4+pn,off[1]+4+qn,off[2]+n)
 assert prev==(ps,qs,bs) and cursor+4==po and b[cursor:po]==b"ENDT"
parse(payload,records)
for bad,rs in ((payload[:-1],records),(payload,records[:-1]),(payload[:-5]+bytes([payload[-5]^1])+payload[-4:],records)):
 try:parse(bad,rs)
 except AssertionError:pass
 else:raise AssertionError("negative accepted")
host=z["group"].read("host-run.log").decode()
assert "cases=21 values=7746" in host and "workgroup_barrier_arrivals=494592" in host and "values=2048" in host and "values=144" in host and "values=288" in host
(out/"compute.metallib").write_bytes(payload)
(out/"old-compute-admission.json").write_text(json.dumps(dict(status="old-compute-exact-cross-version-source-reuse-test-only",engine=engine,original_graph_artifact=18380045030,inputs=PINS,all_9_inputs_byte_identical=True,entries=records,original_metal_action=a[0],original_xxd_action=xxd[0],payload_sha256=sha(payload),payload_bytes=len(payload),prefix_normalization_proof=proof,prior_host_receipt_sha256=sha(host.encode()),prior_host_check_reused_by_identical_inputs=True,new_host_check_run=False,canonical_credit=0,test_only_profile=True,stock_air_used=False,original_msl_2_4_claimed=False,metal_profile="AIR2.7/MSL3.1/iOS18",physical_gpu_verified=False,negative_checks=3),indent=2)+"\n")
print("OLD_TEST_ONLY_COMPUTE_ADMISSION_VERIFIED",sha(payload),len(payload),len(records),flush=True)
