#!/usr/bin/env python3
"""Verify exact source-generated candidate MTLB, replay original full xxd action and actual original target command.
This is a new generated payload profile, not the Apple-produced original target, and not device/GPU validation.
"""
import pathlib,sys,zipfile,json,hashlib,sqlite3,shlex,subprocess,struct,re,shutil
work,build,tools,out=map(pathlib.Path,sys.argv[1:])
src=build.parent.parent
engine="95122026668d749d712dbdb069255e7385e5029f"
candidate_sha="d4b7676a2e8b4f3cd2b89e465015929873da5568dcf5479a120b2687e6660767"
names=["imp_advanced_blend_vertex_main","imp_porter_duff_blend_fragment_main","imp_clip_fragment_main","imp_advanced_blend_fragment_main","imp_tiled_texture_fill_external_fragment_main","imp_solid_fill_vertex_main","imp_texture_uv_fill_vertex_main","imp_vertices_uber_1_fragment_main","imp_shadow_vertices_vertex_main","imp_fast_gradient_fragment_main","imp_circle_vertex_main","imp_complex_rse_fragment_main","imp_rsuperellipse_blur_fragment_main","imp_filter_position_vertex_main","imp_conical_gradient_fill_strip_radial_fragment_main","imp_shadow_vertices_fragment_main","imp_texture_downsample_fragment_main","imp_linear_to_srgb_filter_fragment_main","imp_circle_fragment_main","imp_sweep_gradient_uniform_fill_fragment_main","imp_conical_gradient_uniform_fill_radial_fragment_main","imp_conical_gradient_fill_radial_fragment_main","imp_texture_fill_strict_src_fragment_main","imp_texture_fill_fragment_main","imp_gaussian_fragment_main","imp_conical_gradient_fill_strip_fragment_main","imp_radial_gradient_uniform_fill_fragment_main","imp_glyph_atlas_vertex_main","imp_conical_gradient_uniform_fill_conical_fragment_main","imp_fast_gradient_vertex_main","imp_tiled_texture_fill_fragment_main","imp_uber_sdf_fragment_main","imp_texture_downsample_bounded_fragment_main","imp_linear_gradient_uniform_fill_fragment_main","imp_vertices_uber_2_fragment_main","imp_rrect_blur_fragment_main","imp_morphology_filter_fragment_main","imp_sweep_gradient_fill_fragment_main","imp_glyph_atlas_fragment_main","imp_runtime_effect_vertex_main","imp_conical_gradient_uniform_fill_strip_fragment_main","imp_border_mask_blur_fragment_main","imp_gradient_fill_vertex_main","imp_radial_gradient_fill_fragment_main","imp_solid_fill_fragment_main","imp_texture_fill_vertex_main","imp_texture_downsample_gles_fragment_main","imp_conical_gradient_fill_conical_fragment_main","imp_yuv_to_rgb_filter_fragment_main","imp_conical_gradient_uniform_fill_strip_radial_fragment_main","imp_linear_gradient_fill_fragment_main","imp_porter_duff_blend_vertex_main","imp_srgb_to_linear_filter_fragment_main","imp_filter_position_uv_vertex_main","imp_clip_vertex_main","imp_color_matrix_color_filter_fragment_main","imp_rrect_like_blur_vertex_main"]
def sha(x):
 if isinstance(x,pathlib.Path):x=x.read_bytes()
 return hashlib.sha256(x).hexdigest()
def read(p):return json.loads(p.read_text())
def put(name,v):(out/name).write_text(json.dumps(v,indent=2)+"\n")
def tags(s):
 i=0;r={}
 while i<len(s):
  k=s[i:i+4].decode();i+=4
  if k=="ENDT":assert i==len(s);return r
  assert i+2<=len(s);n=struct.unpack_from("<H",s,i)[0];i+=2
  assert k not in r and i+n<=len(s);r[k]=s[i:i+n];i+=n
 raise AssertionError("missing ENDT")
with zipfile.ZipFile(work/"entity.zip") as z:
 b=z.read("entity-group-candidate.metallib")
 assert len(b)==224145 and sha(b)==candidate_sha
 result=json.loads(z.read("partial-library-validation.json"));summary=json.loads(z.read("summary.json"));rows=json.loads(z.read("entity-closure.json"))
 assert result["partial_library_entries"]==result["required_entity_entries"]==57 and result["remaining"]==0
 assert result["sha256"]==candidate_sha and result["bytes"]==len(b) and result["entries_in_original_relative_order"]==names
 assert result["all_embedded_air_exact_verified_source_outputs"] and result["deterministic"] and result["whole_entity_structural_source_candidate"] and result["physical_gpu_verified"] is False
 assert summary["legacy_individual_structural_candidates"]==57 and summary["whole_original_entity_library_structural_source_candidate"] and summary["physical_gpu_verified"] is False
 assert len(rows)==len(summary["results"])==57 and [r["entry"] for r in rows]==names
 assert all(r["verified_legacy_individual"] for r in rows) and all(r["stage"] in (0,1) for r in rows)
 # Independently parse actual complete MTLB and compare every embedded AIR to
 # the 57 exact producer outputs, no stand-ins and no original official AIR.
 assert b[:4]==b"MTLB" and struct.unpack_from("<3H",b,4)==(1,2,2) and b[10:16]==bytes(6)
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from("<9Q",b,16)
 assert total==len(b)==bo+bs and fo+4+fs+4==po and po+ps==qo and qo+qs==bo and struct.unpack_from("<I",b,fo)[0]==57
 prev=(0,0,0);cursor=fo+4;entries=[]
 for name,row in zip(names,rows):
  n=struct.unpack_from("<I",b,cursor)[0];t=tags(b[cursor+4:cursor+n]);cursor+=n
  assert t["NAME"]==name.encode()+b"\0" and t["TYPE"]==bytes([row["stage"]]) and struct.unpack("<4H",t["VERS"])==(2,0,1,2)
  offset=struct.unpack("<3Q",t["OFFT"]);assert offset==prev
  size=struct.unpack("<Q",t["MDSZ"])[0];air=b[bo+offset[2]:bo+offset[2]+size]
  stored=z.read(row["shader"]+".legacy.air")
  assert air==stored and t["HASH"]==hashlib.sha256(air).digest() and air[:4]==b"\xde\xc0\x17\x0b"
  r=next(x for x in summary["results"] if x["entry"]==name)
  assert r["air_sha256"]==sha(air)
  assert r["original_official_air_sha256"]!=sha(air), "official source-prebuilt AIR must not be embedded"
  pn=struct.unpack_from("<I",b,po+offset[0])[0];pt=tags(b[po+offset[0]+4:po+offset[0]+4+pn])
  qn=struct.unpack_from("<I",b,qo+offset[1])[0];qt=tags(b[qo+offset[1]+4:qo+offset[1]+4+qn])
  assert not qt and {k:v.hex() for k,v in pt.items()}==row["public_attribute_tags"]
  prev=(offset[0]+4+pn,offset[1]+4+qn,offset[2]+size)
  entries.append({"entry":name,"shader":row["shader"],"mtlb_function_type":row["stage"],"air_msl_version":[2,0,1,2],"air_bytes":size,"air_sha256":sha(air),"official_air_sha256":r["original_official_air_sha256"],"original_spirv_sha256":r["original_spirv_sha256"],"used_spirv_sha256":r["used_spirv_sha256"]})
 assert prev==(ps,qs,bs) and cursor+4==po and b[cursor:po]==b"ENDT"
 for f in ("partial-library-validation.json","entity-closure.json","summary.json","entity-inventory.json"):
  (out/("producer-"+f)).write_bytes(z.read(f))
put("independent-entity-mtlb-verification.json",{"status":"verified-exact-generated-legacy-mtlb-structural-candidate","sha256":sha(b),"bytes":len(b),"entry_count":len(entries),"entries":entries,"mtlb_file_version":[2,2],"platform":1,"os_marker":0,"os_version":[0,0],"air_msl_version":[2,0,1,2],"physical_gpu_verified":False,"device_runtime_verified":False})
# Recover exact original ordered target identity and its historical GC command.
graph=read(work/"link-required-map.json")
wanted=[r for r in graph if isinstance(r.get("source"),str) and r["source"].endswith("gen/flutter/impeller/entity/mtl/entity_shaders.cc")]
assert len(wanted)==1,wanted
row=wanted[0];target=row["target"];source=row["source"]
assert target=="obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_entity_shaders.entity_shaders.o"
assert row["scope"]=="device-object" and row["status"]=="missing-exact-retained-payload" and not row["candidates"] and not row["native_sha256"] and not row["ir_sha256"]
db=sqlite3.connect("file:"+str(work/"canonical.sqlite")+"?mode=ro",uri=True)
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
record=db.execute("SELECT target,source,status,command_json FROM targets WHERE target=?",(target,)).fetchone()
assert record and record[0]==target and record[1]==source
old=json.loads(record[3]);db.close()
plan=(work/"ninja-commands.txt").read_text()
historical=[];actions=[]
for line in plan.splitlines():
 try:a=shlex.split(line)
 except ValueError:continue
 if "-c" in a and "-o" in a and a[a.index("-o")+1]==target:historical.append(a)
 if "--symbol-name" in a and a[a.index("--symbol-name")+1]=="entity_shaders" and "--output-header" in a and a[a.index("--output-header")+1]=="gen/flutter/impeller/entity/mtl/entity_shaders.h" and any(v.endswith("/xxd.py") for v in a):
  if a not in actions:actions.append(a)
assert any(a==old for a in historical),(target,len(historical))
assert len(actions)==1,actions
action=actions[0]
proof=read(out/"prior-header-proof.json");h=proof["headers"]["entity_shaders"]
assert proof["engine_pin"]==engine and proof["generator_git_blob"]=="53e1dfc56a73e0b990189325f08a09e4783f4fd9"
assert proof["historical_current_GN_action_arguments_equal"] is True and proof["shader_data_generated"] is False
assert h["header_sha256"]=="1a9506636862c02bd27d69ab9a817b7493e023f6e8cf49a98414583cf8f54dae"
for flag,key in (("--symbol-name","symbol_name"),("--output-header","output_header"),("--output-source","output_source"),("--source","original_source_blob")):
 assert action[action.index(flag)+1]==h[key],(action,h,key)
assert h["output_source"]=="gen/flutter/impeller/entity/mtl/entity_shaders.cc" and h["original_source_blob"]=="shaders/entity.metallib"
assert (build/source).resolve()==(build/h["output_source"]).resolve()
# Execute the unmodified full source generator with precisely the original
# action arguments, with the genuine verified source-generated library at the
# historical input path. Never execute a command from an artifact via shell.
gen=src/"flutter/impeller/tools/xxd.py"
assert subprocess.check_output(["git","hash-object",str(gen)],text=True).strip()==proof["generator_git_blob"]
i=next(i for i,x in enumerate(action) if x.endswith("/xxd.py"))
assert (build/action[i]).resolve()==gen.resolve() and action[i+1:]==["--symbol-name",h["symbol_name"],"--output-header",h["output_header"],"--output-source",h["output_source"],"--source",h["original_source_blob"]]
blob=build/h["original_source_blob"];blob.parent.mkdir(parents=True,exist_ok=True);assert not blob.exists();blob.write_bytes(b)
header=build/h["output_header"];generated=build/h["output_source"]
assert not header.exists() and not generated.exists()
# original GN Python action arguments preserved; Python executable is the local
# real interpreter (no custom source generation).
subprocess.run([sys.executable,str(gen),*action[i+1:]],cwd=build,check=True,timeout=30)
assert sha(header)==h["header_sha256"] and header.read_bytes()==(out/"prior-entity_shaders.h").read_bytes()
assert sha(blob)==candidate_sha
generated_text=generated.read_text()
assert "alignas(std::max_align_t) const unsigned char impeller_entity_shaders_data[] =" in generated_text
assert "const unsigned long impeller_entity_shaders_length = 224145;" in generated_text
g=out/"generated";g.mkdir(exist_ok=True)
for p in (blob,header,generated):shutil.copyfile(p,g/p.name)
put("original-target-and-generator-proof.json",{"canonical_index_artifact":18328778246,"canonical_ordered_graph_row":row,"target":target,"source":source,"canonical_original_missing":True,"old_target_command":old,"historical_ninja_plan_artifact":18207972764,"historical_plan_command_matches_canonical":True,"historical_generator_action":action,"executed_generator":[sys.executable,str(gen),*action[i+1:]],"full_original_generator_unmodified":True,"generator_blob":proof["generator_git_blob"],"actual_input_file_sha256":candidate_sha,"shader_payload_source":"new structural source-generated legacy MTLB","generated_header_sha256":sha(header),"generated_source_sha256":sha(generated)})
# Original selected target driver, path rebase only.
assert "/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++" in old[0]
prefix=old[0].split("/source/engine/src/")[0]
cmd=[s.replace(prefix,str(work)) for s in old];assert [s.replace(str(work),prefix) for s in cmd]==old
assert pathlib.Path(cmd[0])==tools/"clang++" and cmd[cmd.index("-o")+1]==target and cmd[cmd.index("-c")+1]==source
assert cmd[cmd.index("-target")+1]=="arm64-apple-ios15.0" and "-flto" in cmd
assert (build/cmd[cmd.index("-isysroot")+1]).resolve()==(work/"isim-0.36.0-linux-x86_64/sdk").resolve()
driver=subprocess.run(cmd+["-###"],cwd=build,text=True,capture_output=True,check=True,timeout=30)
cc1=[shlex.split(l) for l in (driver.stdout+driver.stderr).splitlines() if '"-cc1"' in l]
assert len(cc1)==1 and cc1[0][cc1[0].index("-triple")+1]=="arm64-apple-ios15.0.0"
put("driver-proof.json",{"historical":old,"rebased":cmd,"cc1":cc1[0],"path_rebase_only":True,"generated_payload_profile_distinct":True})
dest=build/target;dest.parent.mkdir(parents=True,exist_ok=True)
q=subprocess.run(cmd,cwd=build,text=True,capture_output=True,timeout=180)
(out/"compile.log").write_text(q.stdout+q.stderr)
if q.returncode:raise RuntimeError(q.stdout+q.stderr)
assert dest.is_file()
raw=out/"generated-profile-raw"/target;native=out/"generated-profile-native"/target
raw.parent.mkdir(parents=True,exist_ok=True);native.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,raw)
assert raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
ll=out/"generated-profile.ll"
subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ll)],check=True,timeout=120)
ir=ll.read_text();assert 'target triple = "arm64-apple-ios15.0.0"' in ir
line=next(l for l in ir.splitlines() if l.startswith("@impeller_entity_shaders_data ="))
def decode_ir_bytes(s):
 result=bytearray();i=0
 while i<len(s):
  if s[i]=="\\":
   if s[i+1] in '\\\\"':result.append(ord(s[i+1]));i+=2
   else:result.append(int(s[i+1:i+3],16));i+=3
  else:assert ord(s[i])<=127;result.append(ord(s[i]));i+=1
 return bytes(result)
# LLVM may represent long trailing zero bytes as a typed packed struct.
flat=re.search(r'\bconstant\s+\[(\d+)\s+x\s+i8\]\s+c"((?:\\(?:[0-9a-fA-F]{2}|["\\])|[^"\\])*)"[, ]+.*?\balign\s+(\d+)',line)
packed=re.search(r'\bconstant\s+<\{\s*\[(\d+) x i8\],\s*\[(\d+) x i8\]\s*\}>\s+<\{\s*\[\1 x i8\]\s+c"((?:\\(?:[0-9a-fA-F]{2}|["\\])|[^"\\])*)",\s*\[\2 x i8\]\s+zeroinitializer\s*\}>,\s*align\s+(\d+)',line)
assert bool(flat)^bool(packed),(line[:150],line[-150:])
if flat:
 assert int(flat.group(1))==len(b);rawbytes=decode_ir_bytes(flat.group(2));align=int(flat.group(3));zero_count=0
else:
 prefix_count,zero_count,encoded,align=int(packed.group(1)),int(packed.group(2)),packed.group(3),int(packed.group(4))
 prefix_data=decode_ir_bytes(encoded)
 assert len(prefix_data)==prefix_count and prefix_count+zero_count==len(b)
 rawbytes=prefix_data+bytes(zero_count)
assert rawbytes==b and sha(rawbytes)==candidate_sha
llength=next(l for l in ir.splitlines() if l.startswith("@impeller_entity_shaders_length ="))
assert re.search(r"\bconstant i64 224145\b",llength),llength
(out/"raw-readback-entity.metallib").write_bytes(rawbytes)
(out/"raw-data-proof.txt").write_text("actual raw LLVM constant bytes "+str(len(rawbytes))+" SHA256 "+sha(rawbytes)+" align "+str(align)+"\n"+llength+"\n")
# Preserve actual original bitcode as well as native object; remove only huge textual IR.
ll.unlink()
lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(raw),"-o",str(native)]
q=subprocess.run(lower,capture_output=True,text=True,timeout=180);(out/"lower.log").write_text(q.stdout+q.stderr)
if q.returncode:raise RuntimeError(q.stdout+q.stderr)
def symbols(p,flag):
 s=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(p)],text=True,timeout=60)
 return {l.split()[0] for l in s.splitlines() if l.split()},s
expected={"_impeller_entity_shaders_data","_impeller_entity_shaders_length"}
for label,p in (("raw",raw),("native",native)):
 defined,dt=symbols(p,"--defined-only");undefined,ut=symbols(p,"--undefined-only")
 assert defined==expected and not undefined,(label,defined,undefined)
 (out/(label+".defined.txt")).write_text(dt);(out/(label+".undefined.txt")).write_text(ut)
# Independent actual Mach-O N_SECT symbol/section parser: read real bytes
# from original selected target object's actual symbol addresses.
nb=native.read_bytes()
assert struct.unpack_from("<II",nb)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",nb,12)[0]==1
n,cmdbytes=struct.unpack_from("<II",nb,16);off=32;sections=[];versions=[];symtab=None
for _ in range(n):
 c,z=struct.unpack_from("<II",nb,off);assert z>=8 and off+z<=32+cmdbytes
 if c==0x19:
  count=struct.unpack_from("<I",nb,off+64)[0]
  for j in range(count):
   a=off+72+80*j
   section=nb[a:a+16].rstrip(b"\0").decode();segment=nb[a+16:a+32].rstrip(b"\0").decode()
   addr,size,offset,salign,reloff,nrel,flags,res1,res2,res3=struct.unpack_from("<QQIIIIIIII",nb,a+32)
   sections.append(dict(section=section,segment=segment,addr=addr,size=size,offset=offset,alignment_log2=salign,flags=flags,relocations=nrel))
 elif c==2:symtab=struct.unpack_from("<IIII",nb,off+8)
 elif c==0x32:versions.append(struct.unpack_from("<II",nb,off+8))
 off+=z
assert off==32+cmdbytes and versions==[(2,0xf0000)] and symtab
so,ns,st,ss=symtab;found={}
for i in range(ns):
 ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",nb,so+i*16)
 name=nb[st+ix:nb.index(b"\0",st+ix,st+ss)].decode("utf-8","replace")
 if name not in expected:continue
 assert typ&0x0e==0x0e and typ&1 and not (desc&0x80) and 1<=sect<=len(sections)
 sec=sections[sect-1];delta=val-sec["addr"];assert 0<=delta<sec["size"]
 count=len(b) if name.endswith("_data") else 8
 assert delta+count<=sec["size"] and sec["offset"]+delta+count<=len(nb)
 content=nb[sec["offset"]+delta:sec["offset"]+delta+count]
 actual_alignment=align if name.endswith("_data") else 8
 assert val%actual_alignment==0 and 2**sec["alignment_log2"]>=actual_alignment
 assert sec["relocations"]==0,"no imported data or fake pointer indirection"
 found[name]={"symbol_address":val,"n_type":typ,"n_desc":desc,"section":sec,"file_offset":sec["offset"]+delta,"bytes":count,"sha256":sha(content),"alignment":actual_alignment}
 if name.endswith("_data"):
  assert content==b and sha(content)==candidate_sha
  (out/"native-readback-entity.metallib").write_bytes(content)
 else:assert struct.unpack("<Q",content)==(len(b),)
assert set(found)==expected
data=found["_impeller_entity_shaders_data"];length=found["_impeller_entity_shaders_length"]
assert data["file_offset"]+data["bytes"]<=length["file_offset"] or length["file_offset"]+length["bytes"]<=data["file_offset"]
put("native-symbol-byte-proof.json",{"native_object_sha256":sha(native),"mach_o":{"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"native_symbols":found,"length_value":len(b),"actual_native_payload_sha256":candidate_sha,"raw_payload_sha256":sha(rawbytes),"byte_identical_to_verified_source_generated_candidate":True})
archive=out/"libFlutterEntityGeneratedProfile.a"
subprocess.run([str(tools/"llvm-ar"),"--format=darwin","rcsD",str(archive),str(native)],check=True)
assert subprocess.check_output([str(tools/"llvm-ar"),"t",str(archive)],text=True).splitlines()==[native.name]
assert sha(subprocess.check_output([str(tools/"llvm-ar"),"p",str(archive),native.name]))==sha(native)
manifest={"schema":"verified-source-generated-entity-shader-payload-profile-v1","status":"verified-generated-entity-shader-payload-profile-native","engine":engine,"target":target,"source":source,"original_canonical_missing_index_artifact":18328778246,"canonical_original_candidate":False,"canonical_new_target_count":0,"canonical_credit":0,"source_change":"original full xxd generator unchanged; input new structural source-generated payload, explicitly not original Apple generated target","generated_profile_distinct":True,"historical_driver_arguments_path_rebase_only":True,"generator_git_blob":proof["generator_git_blob"],"generated_header_sha256":sha(header),"generated_source_sha256":sha(generated),"producer_artifact":18331126069,"producer_artifact_zip_sha256":"2db0c48be8b24412b59d30c05b4e28938f72996e9971b6726731460f00c60a14","producer_member":"entity-group-candidate.metallib","payload_sha256":candidate_sha,"payload_bytes":len(b),"payload_mtlb_profile":{"platform":1,"file_version":[2,2],"os_marker":0,"os_version":[0,0],"air_msl_version":[2,0,1,2],"producer_native_air_triple":"air64-apple-ios11.0.0","physical_gpu_verified":False,"device_runtime_verified":False},"payload_entries":entries,"native_path":str(native.relative_to(out)),"native_sha256":sha(native),"original_path":str(raw.relative_to(out)),"original_sha256":sha(raw),"native_readback_sha256":sha(out/"native-readback-entity.metallib"),"raw_readback_sha256":sha(out/"raw-readback-entity.metallib"),"length_value":len(b),"defined_symbols":sorted(expected),"undefined_symbols":[],"mach_o":{"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"native_byte_readback_proof":"native-symbol-byte-proof.json","archive_sha256":sha(archive),"compile_exit":0,"lower_exit":0,"scope":"True generated profile object for exact original Entity target slot; no fabricated payload, no Apple SDK, no original canonical credit, no device/GPU or full original engine claim."}
put("manifest.json",manifest)
print("VERIFIED_ACTUAL_ENTITY_GENERATED_PAYLOAD",json.dumps(manifest),flush=True)
