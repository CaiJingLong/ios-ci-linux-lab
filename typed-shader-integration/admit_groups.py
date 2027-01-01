#!/usr/bin/env python3
"""Admit all 64 exact source-derived candidate entries before embedding.
No source compiler, no device proof. Candidate producer receipts and input
ZIP pins are mandatory; no per-entry silent fallback for affected shaders.
"""
import pathlib,sys,json,hashlib,struct,re,contextlib
from mtlb_gate import *
from raw_air_types import pointer_layout,source_shape
HERE=pathlib.Path(__file__).parent
INV_BLOB="9e305bb4357c9c61d92b667ffbdccf63a22bd776"
LAYOUT_BLOB="4ea1dc93bfe461088e485d5784c17fc39b28a523"
DECODER_BLOB="30909226b9bfd72f9cfd5dcff13fb4cc8a3fe7aa"
def pinned_json(name,digest):
 b=(HERE/name).read_bytes();require(blob_sha(b)==digest,"not exact pinned inventory")
 return json.loads(b)
def source_inventory():
 require(__debug__ and blob_sha((HERE/"raw_air_types.py").read_bytes())==DECODER_BLOB,"raw TYPE decoder pin required")
 v=pinned_json("production-typed-ubo-inventory.json",INV_BLOB);u=pinned_json("production-typed-ubo-layouts.json",LAYOUT_BLOB)
 require(v["engine"]==ENGINE and v["checks"]["entries"]==64 and v["checks"]["affected_entries"]==62 and u["admitted_ubos"]==76 and u["blocked_runtime_ssbo"]==5,"inventory coverage")
 d={r["entry"]:r for r in v["rows"]};require(len(d)==64,"duplicate inventory entry")
 layout={(r["entry"],r["buffer"]):r for r in u["checks"] if r["sourceUniform"]}
 require(len(layout)==76 and all(r["admitted"] for r in layout.values()),"source UBO layouts")
 return d,layout
def verify_typed(air,inv,layout):
 results=[]
 for b in inv["buffers"]:
  observed=pointer_layout(air,inv["entry"],b["arg"])
  p=observed["pointee"]
  if b["source_uniform_buffer"]:
   expected=source_shape(layout[(inv["entry"],b["typename"])]["sourceLayout"]["layout"])
   require(observed["address_space"]==2 and p==expected and p["size"]==b["size"] and p["align"]==b["align"],"raw AS2 UBO source shape mismatch: "+inv["entry"]+" "+b["typename"])
  else:
   # The only permitted dynamic structure in production is exact Modern
   # ColorData: one runtime length array with ColorPoint native 32B stride.
   # Keep the outer non-byte typed pointer, nested member field offsets and
   # explicit source-tail storage; never certify 1B buffer or guessed length.
   require(inv["group"]=="Modern" and b["typename"]=="ColorData" and observed["address_space"]==1 and p["kind"]=="struct" and p["align"]==16 and len(p["members"])==1 and p["members"][0]["offset"]==0,"raw AS1 ColorData outer layout")
   arr=p["members"][0]["layout"]
   require(arr["kind"]=="array" and arr["count"]==1 and arr["stride"]==32 and arr["align"]==16 and p["size"]==arr["size"]==32,"raw dynamic ColorPoint array stride/shape")
   item=arr["item"];require(item["kind"]=="struct" and item["size"]==32 and item["align"]==16,"raw ColorPoint item layout")
   members=item["members"];offsets=[q["offset"] for q in members]
   has_inverse="inverse_delta" in b["meta"]
   expected_offsets=[0,16,20,24] if has_inverse else [0,16,20]
   require(offsets==expected_offsets,"ColorPoint exact fields/tail offsets")
   require(members[0]["layout"]=={"kind":"vec","count":4,"size":16,"align":16,"item":{"kind":"float32","size":4,"align":4}},"ColorPoint color field layout")
   for k in (1,2) if has_inverse else (1,):
    require(members[k]["layout"]=={"kind":"float32","size":4,"align":4},"ColorPoint float field")
   pad=members[-1]["layout"];n=8 if has_inverse else 12
   require(pad=={"kind":"array","count":n,"size":n,"align":1,"stride":1,"item":{"kind":"int8","size":1,"align":1}},"ColorPoint explicit source tail padding")
  results.append({"arg":b["arg"],"slot":b["slot"],"typename":b["typename"],**observed})
 return results
def normalize(group,z):
 if group=="Modern":
  m=json.loads(z.read("modern-typed-proof.json"))
  # Worker schema fixed after actual producer readback; reject unknown shape.
  require(isinstance(m,dict) and m["engine"]==ENGINE and m["schema"]=="flutter3503-modern-dynamic-typed-abi-candidate-v1" and m["independent_strict_pass_count"]==m["independent_old_abi_size_mismatch_count"]==5 and not m["independent_validator_pending"] and m["actual_runtime_array_stride_negative_rejected"] and m["deterministic"] and m["same_public_tags_and_metadata"] and not m["physical_device_runtime_verified"] and not m["gpu_runtime_verified"] and not m["approved_production_replacement"],"Modern actual group/independent validation receipt")
  rows=m["entries"]
  independent={r["entry"]:r for r in m["independent_results"]}
  require(len(independent)==5,"all actual independent receipts")
  require(isinstance(rows,list) and len(rows)==5,"all five Modern rows required")
  result=[]
  for q in rows:
   require(q["same_actual_metadata"] and q["same_actual_normalized_instruction_graph"],"Modern metadata/executable delta")
   require(q["dynamic_stride"]==32 and q["actual_cpu_validation"] and not q["physical_gpu_verified"],"Modern dynamic CPU stride proof absent")
   j=independent[q["entry"]];require(j["old_abi_size_mismatch_observed"] and j["new_actual_independent_strict_pass"] and j["typed_exit"]==0 and j["old_exit"]!=0 and not j["old_spirvs"] and len(j["typed_spirvs"])==2 and not j["physical_gpu_verified"],"Modern independent positive/negative proof")
   for spv in j["typed_spirvs"]:
    body=z.read(spv["file"]);require(len(body)==spv["bytes"] and sha(body)==spv["sha256"] and spv["spirv_val_exit"]==0 and body[:4]==b"\x03\x02\x23\x07","actual independent SPIR-V output")
   result.append({"entry":q["entry"],"shader":q["shader"],"stage":1,"source_original":q["raw_spirv_sha256"],"source_used":q["raw_spirv_sha256"],"source_msl":q["original_msl_sha256"],"source_reflection":None,"old_air_sha256":q["prior_air_sha256"],"air_sha256":q["new_air_sha256"],"air_bytes":q["new_air_bytes"],"air_member":q["shader"]+".typed.air","producer_receipt":q})
  return result,[]
 m=json.loads(z.read("candidate-manifest.json"))
 require(isinstance(m["blocked"],list),"producer blocked identities unavailable")
 rows=m["rows"]
 result=[]
 for q in rows:
  require(q["exact_original_metadata"] and q["exact_specialization_globals"] and q["exact_executable_after_only_noop_cast_and_numbering"] and q["independent_typed_abi_pass"] and q["physical_gpu_verified"] is False,"producer typed/independent/metadata check failed")
  result.append({"entry":q["entry"],"shader":q["shader"],"stage":q["stage"],"source_original":q["original_spirv_sha256"],"source_used":q["used_spirv_sha256"],"source_msl":q["msl_sha256"],"source_reflection":q["reflection_sha256"],"old_air_sha256":q["old_air_sha256"],"air_sha256":q["air_sha256"],"air_bytes":q["air_bytes"],"air_member":q["air_filename"],"producer_receipt":q})
 return result,m["blocked"]
def admit(base,inputs,pins,out):
 inv,layouts=source_inventory()
 pins=json.loads(pins.read_text());require(set(pins)==set(BASE),"all exact producer pins required")
 baseline_rows=audit_baseline(base)
 require(set(inv)==set(baseline_rows),"inventory and baseline exact 64")
 # Original raw source bytes independently re-read, including reflection
 # (Modern worker receipt cites this exact input but did not duplicate its SHA per row).
 with read_zip(base/"18292081518.zip","3c67986e74ad28bb05a8c4fc194d11aee3508b7775987d81d4552d73f74ac24b",1081358) as raw:
  for r in inv.values():
   n=r["shader"]
   require(sha(raw.read(n+".spv"))==r["original_spirv_sha"] and sha(raw.read(n+".metal"))==r["original_msl_sha"] and sha(raw.read(n+".json"))==r["reflection_sha"],"actual original SPIRV/MSL/reflection mismatch "+n)
 all_groups={};all_outputs={};seen=set();buffer_count=0
 for group,(base_id,_,_,stem,count,old_sha) in BASE.items():
  old,m,p=baseline(base,group)
  group_pins=pins[group] if isinstance(pins[group],list) else [pins[group]]
  require(1<=len(group_pins)<=4,"bounded group artifacts")
  with contextlib.ExitStack() as stack:
   c={};blocked=set()
   for pin in group_pins:
    require(set(pin)=={"id","sha256","bytes","run","head"} and type(pin["id"]) is int and pin["id"]>0 and type(pin["run"]) is int and pin["run"]>0,"producer pin schema")
    require(pin["id"] not in {x[0] for x in BASE.values()},"old producer forbidden")
    require(re.fullmatch("[0-9a-f]{40}",pin["head"]),"producer head")
    z=stack.enter_context(read_zip(inputs/f'{pin["id"]}.zip',pin["sha256"],pin["bytes"]))
    candidates,bad=normalize(group,z)
    for q in candidates:
     require(q["entry"] not in c,"duplicate accepted candidate across producer artifacts")
     c[q["entry"]]=(q,z,pin)
    for q in bad:blocked.add(q["entry"])
   require(len(c)==count and set(c)=={r.name for r in old} and blocked<=set(c),"producer group incomplete, duplicate, or blocked identity unresolved")
   replacements={};entries=[]
   for x,y in zip(old,m["payload_entries"]):
    v=inv[x.name];q,z,pin=c[x.name]
    require(x.name not in seen and group==v["group"] and v["group_sha"]==old_sha and v["sha"]==sha(x.air),"old target/group identity")
    seen.add(x.name)
    require(q["shader"]==v["shader"]==y["shader"] and q["stage"]==x.stage and q["source_original"]==y["original_spirv_sha256"]==v["original_spirv_sha"] and q["source_used"]==y["used_spirv_sha256"],"original/used SPIRV or shader stage/identity mismatch")
    require((q["source_reflection"]==v["reflection_sha"] or (group=="Modern" and q["source_reflection"] is None)) and q["source_msl"]==v["original_msl_sha"],"reflection or MSL digest mismatch")
    if group=="Modern":
     rm=json.loads(z.read("input-shaders.json"));require(rm["id"]==18292081518 and rm["digest"]=="sha256:3c67986e74ad28bb05a8c4fc194d11aee3508b7775987d81d4552d73f74ac24b" and rm["size_in_bytes"]==1081358 and rm["workflow_run"]["id"]==52874006116 and rm["workflow_run"]["head_sha"]=="e2b47bc8bb75abf9411abd7021309f29397497c2","Modern raw source artifact identity")
    require(q["old_air_sha256"]==sha(x.air),"old AIR digest mismatch")
    air=z.read(q["air_member"]);check_air(air)
    require(len(air)==q["air_bytes"] and sha(air)==q["air_sha256"] and sha(air)!=v["stock_air_sha"],"AIR actual bytes or forbidden stock AIR")
    if v["buffers"]:require(air!=x.air,"affected shader fell back to old byte-pointer payload")
    else:require(air==x.air,"unaffected shader silently changed")
    typed=verify_typed(air,v,layouts);buffer_count+=len(typed)
    if group!="Modern":
     pm=q["producer_receipt"];individual=z.read(pm["metallib_filename"]);require(sha(individual)==pm["metallib_sha256"] and len(individual)==pm["metallib_bytes"],"actual individual MTLB")
     single=parse_group(individual);require(len(single)==1 and single[0].name==x.name and single[0].stage==x.stage and single[0].air==air and single[0].pub==x.pub and single[0].priv==x.priv,"individual MTLB identity/attribute mismatch")
     require(len(pm["raw_typed_layouts"])==len(typed) and all(b["actual_layout"]==t["pointee"] and b["raw_type"]==t["raw_type"] and b["arg"]==t["arg"] and b["slot"]==t["slot"] for b,t in zip(pm["raw_typed_layouts"],typed)),"independent raw typed receipt differs")
    entries.append({**y,"air_sha256":sha(air),"air_bytes":len(air),"reflection_sha256":v["reflection_sha"],"original_msl_sha256":v["original_msl_sha"],"old_air_sha256":sha(x.air),"affected_typed_changes":bool(v["buffers"]),"raw_typed_layouts":typed,"actual_producer_artifact":pin["id"],"actual_producer_air_member":q["air_member"],"physical_gpu_verified":False})
    replacements[x.name]=air
   new=rebuild_group(old,replacements)
   require(sha(new)!=old_sha,"whole unchanged old group")
   if group=="Modern":
    require(len(group_pins)==1,"Modern complete group required in one proof")
    observed=z.read("typed-modern-ssbo-candidate.metallib");require(observed==new,"independent Modern whole-group rebuild differs")
   all_outputs[stem+".metallib"]=new;all_groups[group]={"count":count,"old_payload_sha256":old_sha,"new_payload_sha256":sha(new),"bytes":len(new),"producers":group_pins,"entries":entries}
 require(len(seen)==64 and buffer_count==81,"64 unique entries and 81 exact raw buffer slots")
 # Atomic output boundary: nothing is written until all groups pass.
 require(not out.exists(),"output must not already exist")
 out.mkdir()
 for n,b in all_outputs.items():(out/n).write_bytes(b)
 receipt={"status":"all-64-verified-candidate-admission","engine":ENGINE,"groups":all_groups,"actual_gpu_verified":False,"production_runtime_acceptance":False,"canonical_original_credit":0,"raw_buffer_slots_verified":buffer_count,"scope":"All actual source-generated typed AIR structural/producer gate, not physical GPU/runtime. No SDK or stock AIR.","warnings":["No iPhone GPU validation. Framebuffer MSAA/device behavior still separately unverified even if structural gate passes."]}
 (out/"shader-integration-admission.json").write_text(json.dumps(receipt,indent=2)+"\n")
 print("ALL_GROUPS_CANDIDATE_ADMISSION",len(seen),buffer_count)
if __name__=="__main__":
 require(len(sys.argv)==5,"admit_groups.py BASELINE_ZIPS PRODUCER_ZIPS PINS.json NEW_OUTPUT")
 admit(*map(pathlib.Path,sys.argv[1:]))
