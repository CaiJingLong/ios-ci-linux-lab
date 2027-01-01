#!/usr/bin/env python3
"""Old 3.47.9 exact original xxd and original device-object driver only."""
import pathlib,sys,zipfile,json,hashlib,shlex,subprocess,struct,re,shutil
from mtlb_gate import require,blob_sha,parse_group
plan,accepted,work,build,tools,out=map(pathlib.Path,sys.argv[1:7]);stem=sys.argv[7]
require(__debug__ and stem in ("entity","modern","framebuffer_blend"),"unknown old shader group")
src=build.parent.parent
engine="89c39edfdfae2949f6806e4a315c0c08522238b7"
target=f"obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_{'entity' if stem=='entity' else (stem+'_entity')}_shaders.{stem}_shaders.o"
# Exact target identity for Entity (the older GN spelling has no duplicate).
source=f"gen/flutter/impeller/entity/mtl/{stem}_shaders.cc"
expected_target={"entity":"obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_entity_shaders.entity_shaders.o","modern":"obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_modern_entity_shaders.modern_shaders.o","framebuffer_blend":"obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_framebuffer_blend_entity_shaders.framebuffer_blend_shaders.o"}[stem]
require(target==expected_target,"old exact slot spelling")
def sha(x):
 if isinstance(x,pathlib.Path):x=x.read_bytes()
 return hashlib.sha256(x).hexdigest()
def put(name,v):(out/name).write_text(json.dumps(v,indent=2)+"\n")
out.mkdir(parents=True,exist_ok=True)
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
actual=[r for r in rows if r["target"]==target]
require(len(actual)==1 and actual[0]["scope"]=="device-object" and actual[0]["original_inputs"]["explicit"]==[source],"not original older target")
commands=[];actions=[]
for line in (plan/"ninja-commands.txt").read_text().splitlines():
 if target not in line and not ("xxd.py" in line and f"--symbol-name {stem}_shaders " in line):continue
 a=shlex.split(line)
 if "-c" in a and "-o" in a and a[a.index("-o")+1]==target:commands.append(a)
 if "--symbol-name" in a and a[a.index("--symbol-name")+1]==stem+"_shaders":actions.append(a)
require(len({tuple(x) for x in commands})==len({tuple(x) for x in actions})==1,"ambiguous original old driver or xxd action")
old=commands[0];action=actions[0]
receipt=json.loads((accepted/"old-shader-admission.json").read_text())
require(receipt["status"]=="all-65-actual-source-candidate-entries" and receipt["engine"]==engine and receipt["all_65_used_spirv_verified_from_exact_artifact_or_rederived_source_edits"] and receipt["canonical_credit"]==0 and not receipt["physical_gpu_verified"] and not receipt["device_runtime_verified"] and not receipt["stock_air_used"],"old group gate incomplete")
require(set(receipt["groups"])=={"shaders/entity.metallib","shaders/modern.metallib","shaders/framebuffer_blend.metallib"},"three original groups required")
row=receipt["groups"]["shaders/"+stem+".metallib"];entries=row["source_entries"]
b=(accepted/(stem+".metallib")).read_bytes();candidate_sha=sha(b)
require(candidate_sha==row["sha256"] and len(b)==row["bytes"],"old payload digest")
actual_group=parse_group(b)
require(len(actual_group)==row["count"] and [e.name for e in actual_group]==row["old_observed_order"] and all(e.name==p["entry"] and sha(e.air)==p["air_sha256"] and len(e.air)==p["air_bytes"] for e,p in zip(actual_group,entries)),"old actual group entry order")
shutil.copyfile(accepted/"old-shader-admission.json",out/"old-shader-admission.json")
gen=src/"flutter/impeller/tools/xxd.py"
require(gen.is_file() and blob_sha(gen.read_bytes())=="53e1dfc56a73e0b990189325f08a09e4783f4fd9","old exact original xxd source")
i=next(i for i,x in enumerate(action) if x.endswith("/xxd.py"))
require((build/action[i]).resolve()==gen.resolve() and action[i+1:]==["--symbol-name",stem+"_shaders","--output-header",source.removesuffix(".cc")+".h","--output-source",source,"--source","shaders/"+stem+".metallib"],"actual old xxd action arguments")
blob=build/"shaders"/(stem+".metallib");blob.parent.mkdir(parents=True,exist_ok=True);require(not blob.exists(),"existing old candidate source");blob.write_bytes(b)
header=build/(source.removesuffix(".cc")+".h");generated=build/source;header.parent.mkdir(parents=True,exist_ok=True)
require(not header.exists() and not generated.exists(),"existing generated source")
subprocess.run([sys.executable,str(gen),*action[i+1:]],cwd=build,check=True,timeout=30)
require(sha(blob)==candidate_sha,"actual old generator input changed")
require(f"alignas(std::max_align_t) const unsigned char impeller_{stem}_shaders_data[] =" in generated.read_text() and f"const unsigned long impeller_{stem}_shaders_length = {len(b)};" in generated.read_text(),"actual old generated source identity and length")
require(f"impeller_{stem}_shaders_data[]" in header.read_text() and f"impeller_{stem}_shaders_length" in header.read_text(),"old actual public declarations")
gd=out/"generated";gd.mkdir(exist_ok=True)
for p in (blob,header,generated):shutil.copyfile(p,gd/p.name)
put("original-target-and-generator-proof.json",{"engine":engine,"graph_artifact":18380045030,"target":target,"source":source,"original_ordered_graph_row":actual[0],"old_target_command":old,"historical_generator_action":action,"actual_generator_execution":[sys.executable,str(gen),*action[i+1:]],"full_original_generator_unmodified":True,"generator_git_blob":"53e1dfc56a73e0b990189325f08a09e4783f4fd9","generated_header_sha256":sha(header),"generated_source_sha256":sha(generated),"actual_input_file_sha256":candidate_sha,"generated_profile_distinct":True})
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
line=next(l for l in ir.splitlines() if l.startswith(f"@impeller_{stem}_shaders_data ="))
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
llength=next(l for l in ir.splitlines() if l.startswith(f"@impeller_{stem}_shaders_length ="))
assert re.search(rf"\bconstant i64 {len(b)}\b",llength),llength
(out/f"raw-readback-{stem}.metallib").write_bytes(rawbytes)
(out/"raw-data-proof.txt").write_text("actual raw LLVM constant bytes "+str(len(rawbytes))+" SHA256 "+sha(rawbytes)+" align "+str(align)+"\n"+llength+"\n")
# Preserve actual original bitcode as well as native object; remove only huge textual IR.
ll.unlink()
lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(raw),"-o",str(native)]
q=subprocess.run(lower,capture_output=True,text=True,timeout=180);(out/"lower.log").write_text(q.stdout+q.stderr)
if q.returncode:raise RuntimeError(q.stdout+q.stderr)
def symbols(p,flag):
 s=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(p)],text=True,timeout=60)
 return {l.split()[0] for l in s.splitlines() if l.split()},s
expected={f"_impeller_{stem}_shaders_data",f"_impeller_{stem}_shaders_length"}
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
  (out/f"native-readback-{stem}.metallib").write_bytes(content)
 else:assert struct.unpack("<Q",content)==(len(b),)
assert set(found)==expected
data=found[f"_impeller_{stem}_shaders_data"];length=found[f"_impeller_{stem}_shaders_length"]
assert data["file_offset"]+data["bytes"]<=length["file_offset"] or length["file_offset"]+length["bytes"]<=data["file_offset"]
put("native-symbol-byte-proof.json",{"native_object_sha256":sha(native),"mach_o":{"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"native_symbols":found,"length_value":len(b),"actual_native_payload_sha256":candidate_sha,"raw_payload_sha256":sha(rawbytes),"byte_identical_to_verified_source_generated_candidate":True})


manifest={"schema":"older-3479-verified-generated-shader-payload-profile-v1","engine":engine,"target":target,"source":source,"status":"verified-generated-profile-native-and-raw","canonical_credit":0,"canonical_new_target_count":0,"canonical_original_candidate":False,"generated_profile_distinct":True,"original_graph_artifact":18380045030,"original_driver_path_rebase_only":True,"generator_git_blob":"53e1dfc56a73e0b990189325f08a09e4783f4fd9","generated_header_sha256":sha(header),"generated_source_sha256":sha(generated),"payload_sha256":candidate_sha,"payload_bytes":len(b),"payload_entries":entries,"native_path":str(native.relative_to(out)),"native_sha256":sha(native),"native_bytes":native.stat().st_size,"raw_path":str(raw.relative_to(out)),"raw_sha256":sha(raw),"raw_bytes":raw.stat().st_size,"raw_kind":"llvm-bitcode-ios-arm64-min15","mach_o":{"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"native_platform":[[2,0xf0000]],"native_readback_sha256":candidate_sha,"raw_readback_sha256":candidate_sha,"length_value":len(b),"defined_symbols":sorted(expected),"undefined_symbols":[],"compile_exit":0,"lower_exit":0,"old_source_admission_sha256":sha(accepted/"old-shader-admission.json"),"physical_gpu_verified":False,"device_runtime_verified":False,"scope":"Old same-version original xxd/GN driver and source-derived candidate payload, modified profile, no canonical original Apple-generated target credit, no stock AIR/runtime or Apple SDK."}
put("manifest.json",manifest)
print("OLD_3479_VERIFIED_SHADER_EMBED",stem,target,manifest["native_sha256"],manifest["raw_sha256"],candidate_sha,len(b),flush=True)
