#!/usr/bin/env python3
"""Admit old 3.47.9 production shader sources and create exact 3 group candidate MTLBs.
Original stock receipt is metadata only; actual stock AIR or engine binary never read.
"""
import pathlib,sys,json,re,contextlib,struct
from mtlb_gate import require,sha,blob_sha,read_zip,parse_group,rebuild_group,check_air,tags
from raw_air_types import pointer_layout
HERE=pathlib.Path(__file__).parent
ENGINE="89c39edfdfae2949f6806e4a315c0c08522238b7"
META_BLOB="e087365e7c90225892d0708b2b71df5ac976ba9f"
RECEIPT_BLOB="1c8a785b727b38ad7ad146d77e0a142d8599d1ef"
VERTEX_BLOB="884d0033dc32da7fd6faf7ad52ea8ce098c72e54"
DECODER_BLOB="30909226b9bfd72f9cfd5dcff13fb4cc8a3fe7aa"
PINS={
 18379513942:("095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba",686335),
 18382895916:("448510254983698acf79b307d7bbd11d6829a156fbe6a1bbff906300a2676c9c",513607),
 18381953730:("4d33c90cd89e2d23929a31169b6b681e099112b09f9fc7d86aa3ad94004e79aa",38342),
 18381426778:("3c7d92ab79326c5e8d741e2facba3620f70574b2567df7f327a04ebb0238c5a4",534566),
 18381756128:("e8ee4db9a286ca6d4662934d387108f9c9e63ea4b6431cf4bd1ffc869d74000b",33066),
 18325378325:("f844cb511ec4d78f8c0a9291cc7f20d0e34820919f5c2c4568bd23fb4f53531a",565949),
 18325286382:("b01f7d545ffba33496ab2de6092ebba9ad160a9d4ab3c5eae488ceab4ac9b5b5",435823),
 18325778928:("83881c486c528abe3a0277f04c50ced706d193b2574985fd25dfa2cb65224b98",632733),
 18326156134:("63d5cf48ace2d726b0c584145dacb8e4fe15d783e6e444550d31f25a78b083f8",577794),
 18323220263:("978b928fe857a0f2bbf6604a37969965c81fe0958acddb207fe959b156f4670d",201088)
}
GROUPS={"shaders/entity.metallib":59,"shaders/modern.metallib":4,"shaders/framebuffer_blend.metallib":2}
def pinned(name,b):
 x=(HERE/name).read_bytes();require(blob_sha(x)==b,"wrong pinned old receipt/blob")
 return json.loads(x)
def source_buffer_contract(f):
 result=[]
 for l in f["stage_binding_metadata"]:
  if '!"air.buffer"' not in l:continue
  m=re.search(r'^!\{i32 (\d+), !"air.buffer", !"air.buffer_size", i32 (\d+), !"air.location_index", i32 (\d+),',l)
  size=re.search(r'!"air.arg_type_size", i32 (\d+)',l)
  align=re.search(r'!"air.arg_type_align_size", i32 (\d+)',l)
  name=re.search(r'!"air.arg_type_name", !"([^"]+)"',l)
  require(m and size and align and name,"unexpected old stock buffer metadata")
  require(int(m[2])==int(size[1]),"old stock buffer size mismatch")
  result.append({"arg":int(m[1]),"slot":int(m[3]),"size":int(size[1]),"align":int(align[1]),"name":name[1]})
 return result
def verify_raw_types(air,f,pr):
 expected=source_buffer_contract(f)
 require(len(expected)==len(pr["raw_typed_layouts"]),f["name"]+" old raw buffer count")
 actual=[]
 for c,x in zip(expected,pr["raw_typed_layouts"]):
  require(all(x[k]==c[k] for k in c),"producer raw buffer metadata does not match original")
  q=pointer_layout(air,f["name"],c["arg"])
  require(q["raw_type"]==x["raw_type"] and q["pointee"]==x["actual_layout"],"actual raw TYPE differs from producer")
  p=q["pointee"];require(p["size"]==c["size"] and p["align"]==c["align"] and p["kind"]=="struct","actual raw TYPE size/alignment")
  if c["name"]=="ColorData":
   require(q["address_space"]==1 and len(p["members"])==1 and p["members"][0]["offset"]==0,"actual old dynamic AS1 structure")
   a=p["members"][0]["layout"];require(a["kind"]=="array" and a["count"]==1 and a["stride"]==a["item"]["size"]==32 and a["item"]["align"]==16,"dynamic ColorPoint stride")
  else:require(q["address_space"]==2,"actual old AS2 UBO")
  actual.append({**c,**q})
 return actual
def rederive_old_spirv(b,pr):
 w=list(struct.unpack("<"+"I"*(len(b)//4),b));require(w[0]==0x07230203,"original SPIRV magic")
 p=pr["variant_proof"];shader=pr["shader"];x=w[:]
 if shader=="line.vert":
  ins=[];off=5
  while off<len(w):
   n=w[off]>>16;require(n>=1 and off+n<=len(w),"source instruction bounds")
   ins.append((w[off]&65535,w[off+1:off+n]));off+=n
  require(len(ins)==p["original_instruction_count"]==120 and p["other_builtin_members_unused"] and p["negative_non_position_member_rejected"] and p["whole_accesses"]==1 and p["component_accesses"]==0,"actual old Line position proof")
  adds={};moves={};removes=set();changes={}
  for e in p["edits"]:
   if "changed" in e:
    i=e["changed"];require(ins[i]==(e["opcode"],e["old"]),"line old changed instruction");changes[i]=(e["opcode"],e["new"])
   elif "insert_before" in e:adds[e["insert_before"]]=(71,e["decoration"])
   elif "moved_exact_type_declaration" in e:
    i=e["moved_exact_type_declaration"];require(ins[i]==tuple(e["instruction"]),"line moved declaration");moves[e["before"]]=ins[i];removes.add(i)
   elif "removed" in e:
    i=e["removed"];require(ins[i]==tuple(e["instruction"]),"line removed access");removes.add(i)
   else:raise ValueError("unknown line variant edit")
  new=[]
  for i,row in enumerate(ins):
   if i in adds:new.append(adds[i])
   if i in moves:new.append(moves[i])
   if i not in removes:new.append(changes.get(i,row))
  require(len(new)==p["variant_instruction_count"]==120,"line variant count")
  x=w[:5]
  for op,args in new:x.append(((len(args)+1)<<16)|op);x+=args
 else:
  if p.get("previous_actual_old_generation"):
   offs=[];off=5
   while off<len(x):
    n=x[off]>>16;op=x[off]&65535;require(n>=1 and off+n<=len(x),"source instruction bounds")
    if op==16 and n>=3 and x[off+2]==8:offs.append(off+2)
    off+=n
  else:offs=p["origin_mode_word_offsets"]
  for i in offs:require(x[i]==8,"not original OriginLowerLeft mode");x[i]=7
  for e in sorted(p.get("removed_dead_declarations",[]),key=lambda x:x["word"],reverse=True):
   i=e["word"];n=len(e["exact_words"])
   require(x[i:i+n]==e["exact_words"] and (x[i]&65535)==e["opcode"] and e["opcode"] in (5,71,59),"unproven dead declaration removal")
   del x[i:i+n]
 return struct.pack("<"+"I"*len(x),*x)
def gate(indir,out):
 require(__debug__ and blob_sha((HERE/"raw_air_types.py").read_bytes())==DECODER_BLOB,"actual raw decoder pin")
 meta=pinned("old-stock-metal-profile.json",META_BLOB)
 unified=pinned("old-production-65-receipts.json",RECEIPT_BLOB)
 vertices=pinned("exact-vertex-reuse-receipts.json",VERTEX_BLOB)
 require(meta["engine"]==unified["engine"]==vertices["engine"]==ENGINE and meta["metadata_only"] and not meta["stock_air_retained"] and not meta["Apple_GPU_verified"],"wrong old metadata scope")
 require(unified["production_entries"]==65 and unified["group_counts"]==GROUPS and unified["actual_old_source_generated"]==49 and unified["exact_cross_version_vertex_receipts"]==16 and unified["all_independent_typed_abi_pass"] and not unified["stock_air_used_as_output"] and not unified["Apple_GPU_verified"] and unified["compute3_tests_excluded"],"wrong old unified receipt")
 require(unified["source_artifact_id"]==18379513942 and unified["source_artifact_sha256"]==PINS[18379513942][0],"wrong old source artifact")
 rows={r["entry"]:r for r in unified["rows"]};vr={r["entry"]:r for r in vertices["rows"]}
 require(len(rows)==len(unified["rows"])==65 and len(vr)==len(vertices["rows"])==16,"duplicate old entry")
 with contextlib.ExitStack() as stack:
  zips={id:stack.enter_context(read_zip(indir/f"{id}.zip",digest,size)) for id,(digest,size) in PINS.items()}
  source=zips[18379513942];sr=json.loads(source.read("shader-results.json"));og=json.loads(source.read("original-groups.json"))
  src={r["entrypoint"]:r for r in sr if r["group"] in GROUPS};require(len(src)==65 and len(sr)==68,"old source coverage")
  for aid,filename,manifest_sha,count in [(18382895916,"old-common-fragment-manifest.json","1f279b69b5fd4746e6d3e64ce43693977eabef8b13583cffe4498e7a571e2246",47),(18381953730,"old-line-candidate-manifest.json","a09c11c7260868885ae40405d1ef2bc027c3fa2d5304cd45ea418e722102df61",2)]:
   raw=zips[aid].read(filename);require(sha(raw)==manifest_sha,"old producer manifest digest")
   m=json.loads(raw);require(len(m["rows"])==count and not m["Apple_GPU_verified"],"old producer count/runtime")
   if aid==18382895916:
    audit=zips[aid].read("independent-typed-audit.tsv").decode().splitlines()
    require(not m["blocked"] and m["counts"]["independent_pass"]==47 and len(audit)==48 and set(audit[:-1])=={"PASS\t"+q["entry"] for q in m["rows"]} and audit[-1]=="SUMMARY\tpass=47\tfail=0\tApple_GPU_verified=false","old fragment verifier receipts")
   else:require(zips[aid].read("independent-result.txt").strip()==b"independent_exit=0" and b"OLD_LINE_CPU" in zips[aid].read("host-result.log") and b"max_error=0" in zips[aid].read("host-result.log"),"old line pair real fixture")
  pm={aid:{r["entry"]:r for r in json.loads(zips[aid].read(fn))["rows"]} for aid,fn in [(18382895916,"old-common-fragment-manifest.json"),(18381953730,"old-line-candidate-manifest.json"),(18381426778,"candidate-manifest.json"),(18381756128,"candidate-manifest.json")]}
  typed_groups={};payloads={};seen=set();typed_count=0
  for g,count in GROUPS.items():
   # Exact order of the observed original emitted MTLB; the historical GN
   # source order is separately retained and checked for the same identities.
   stock=next(t for t in meta["groups"] if t["count"]==count)
   ext=next(t for t in meta["extension_safe_binary"]["groups"] if t["count"]==count)
   require(stock["sha256"]==ext["sha256"] and [f["name"] for f in stock["functions"]]==ext["order"],"old stock normal/extension-safe order or identity differs")
   require(stock["file_version"]==[2,2] and stock["os_marker"]==0 and stock["os_version"]==[0,0],"old stock legacy profile")
   rr=[r for r in rows.values() if r["group"]==g]
   historical=sorted(rr,key=lambda r:r["order"])
   require([r["order"] for r in historical]==list(range(count)),"old GN order gap")
   require([src[r["entry"]]["outputs"]["sl"]["path"].removeprefix("generated/") for r in historical]==og[g]["members"],"old original GN action source order mismatch")
   require(len(rr)==count and {r["entry"] for r in rr}=={f["name"] for f in stock["functions"]},"old group identities")
   require([r["entry"] for r in sorted(rr,key=lambda r:r["stock_order"])]==ext["order"],"old stock order receipt mismatch")
   actual_entries=[];proofs=[]
   for i,f in enumerate(stock["functions"]):
    name=f["name"];q=rows[name];r=src[name];aid=q["artifact_id"];pr=pm[aid][name];z=zips[aid]
    require(name not in seen and q["stock_order"]==i and q["independent_typed_abi_pass"] and q["artifact_sha256"]==PINS[aid][0],"duplicate/unverified old object")
    seen.add(name)
    require(r["status"]=="pass" and r["exit"]==0 and r["path_only_rebase"] and r["sha256"]==q["source_sha256"],"old original source proof")
    for sourcekey,receiptkey in [("spirv","original_spirv_sha256"),("sl","msl_sha256"),("reflection-json","reflection_sha256")]:
     sr0=r["outputs"][sourcekey];b=source.read(sr0["path"])
     require(len(b)==sr0["bytes"] and sha(b)==sr0["sha256"]==q[receiptkey],"old original SPIRV/MSL/reflection actual bytes")
    require(f["air_sha256"]==q["stock_air_sha256"] and f["version_air_msl"]==[2,0,1,2],"old original entry profile")
    if name in vr:
     v=vr[name]
     require(v["eligible"] and v["same_variant_provenance"] and all(v["checks"].values()),"cross-version source proof missing")
     require(v["candidate_artifact"]==aid and v["candidate_artifact_sha256"]==q["artifact_sha256"] and v["candidate_air_sha256"]==q["air_sha256"] and v["candidate_mtlb_sha256"]==q["metallib_sha256"] and v["candidate_used_spirv_sha256"]==q["used_spirv_sha256"],"cross-version exact source derivative identity")
     require(v["old_raw_spirv_sha256"]==q["original_spirv_sha256"] and v["old_msl_sha256"]==q["msl_sha256"] and v["old_reflection_sha256"]==q["reflection_sha256"] and v["old_stock_air_sha256"]==q["stock_air_sha256"] and v["source_sha256"]==q["source_sha256"],"cross-version original hashes")
     require(v["exact_variant_artifact_sha256"]==PINS[v["exact_variant_artifact"]][0] and sha(zips[v["exact_variant_artifact"]].read(v["exact_variant_path"]))==q["used_spirv_sha256"],"actual transformed vertex SPIRV")
     require(pr["independent_typed_abi_pass"] and pr["exact_original_metadata"] and pr["original_spirv_sha256"]==q["original_spirv_sha256"] and pr["used_spirv_sha256"]==q["used_spirv_sha256"] and pr["msl_sha256"]==q["msl_sha256"] and pr["reflection_sha256"]==q["reflection_sha256"],"actual qualified reused vertex source")
    else:
     require(pr["original_spirv_sha256"]==q["original_spirv_sha256"] and pr["used_spirv_sha256"]==q["used_spirv_sha256"] and pr["msl_sha256"]==q["msl_sha256"] and pr["reflection_sha256"]==q["reflection_sha256"] and pr["source_sha256"]==q["source_sha256"] and pr["exact_old_stock_stage_metadata"] and pr["exact_old_stock_profile"],"actual old-specific source proof")
     require(sha(rederive_old_spirv(source.read(r["outputs"]["spirv"]["path"]),pr))==q["used_spirv_sha256"],"actual old transformed variant digest from recorded exact instruction edits")
     if aid!=18381953730:require(pr["independent_typed_abi_pass"],"old fragment independent typed failure")
    air=z.read(q["air_filename"]);individual=z.read(q["metallib_filename"])
    require(sha(air)==q["air_sha256"]==pr["air_sha256"]!=f["air_sha256"] and sha(individual)==q["metallib_sha256"]==pr["metallib_sha256"],"actual source AIR/container bytes or forbidden stock output")
    check_air(air);single=parse_group(individual)
    require(len(single)==1 and single[0].name==name and single[0].stage==f["type"] and single[0].air==air and {k.decode():v.hex() for k,v in tags(single[0].pub).items()}==f["public_tags"] and not tags(single[0].priv),"actual old original entry name/type/public tag metadata")
    typed=verify_raw_types(air,f,pr);typed_count+=len(typed)
    actual_entries.append(single[0])
    proofs.append({**q,"air_bytes":len(air),"mtlb_function_type":f["type"],"air_msl_version":f["version_air_msl"],"public_tags":f["public_tags"],"actual_raw_typed_layouts":typed,"physical_gpu_verified":False})
   data=rebuild_group(actual_entries,{})
   outrows=parse_group(data)
   require([v.name for v in outrows]==ext["order"] and sha(data)!=stock["sha256"] and all(sha(v.air)!=f["air_sha256"] for v,f in zip(outrows,stock["functions"])),"old group output is not genuine source-derived")
   payloads[g.rsplit("/",1)[-1]]=data
   typed_groups[g]={"count":count,"bytes":len(data),"sha256":sha(data),"old_observed_order":ext["order"],"historical_GN_source_order":[v["entry"] for v in historical],"source_entries":proofs,"old_stock_metadata_only_sha256":stock["sha256"],"physical_gpu_verified":False}
 require(len(seen)==65 and len(payloads)==3,"old production group coverage")
 require(not out.exists(),"output directory already exists")
 out.mkdir()
 for n,b in payloads.items():(out/n).write_bytes(b)
 receipt={"schema":"old-3479-source-derived-production-metal-candidate-v1","engine":ENGINE,"status":"all-65-actual-source-candidate-entries","groups":typed_groups,"actual_old_source_candidates":49,"all_65_used_spirv_verified_from_exact_artifact_or_rederived_source_edits":True,"exact_source_proven_same_pin_vertex_reuse":16,"actual_raw_type_slots":typed_count,"canonical_credit":0,"physical_gpu_verified":False,"device_runtime_verified":False,"stock_air_used":False,"compute_test_group_excluded":True}
 (out/"old-shader-admission.json").write_text(json.dumps(receipt,indent=2)+"\n")
 print("OLD_ACTUAL_SOURCE_GROUPS",len(seen),typed_count,{k:(v["bytes"],v["sha256"]) for k,v in typed_groups.items()},flush=True)
if __name__=="__main__":
 require(len(sys.argv)==3,"usage old_gate.py PINNED_ZIP_DIR NEW_OUTPUT")
 gate(*map(pathlib.Path,sys.argv[1:]))
