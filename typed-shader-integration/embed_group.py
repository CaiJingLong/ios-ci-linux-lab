#!/usr/bin/env python3
"""Replay original xxd/GN device-object actions only after separate shader gate."""
import pathlib,sys,zipfile,json,hashlib,shlex,subprocess,struct,re,shutil
from mtlb_gate import ENGINE,GEN_BLOB,BASE,baseline,read_zip,require,blob_sha,parse_group
base,accepted,work,build,tools,out=map(pathlib.Path,sys.argv[1:7]);group=sys.argv[7]
require(__debug__ and group in BASE,"unknown group or assertions disabled")
src=build.parent.parent
aid,digest,zsize,stem,count,oldsha=BASE[group]
engine=ENGINE
out.mkdir(parents=True,exist_ok=True)
def sha(x):
 if isinstance(x,pathlib.Path):x=x.read_bytes()
 return hashlib.sha256(x).hexdigest()
def put(name,v):(out/name).write_text(json.dumps(v,indent=2)+"\n")
prior,m,p=baseline(base,group)
receipt=json.loads((accepted/"shader-integration-admission.json").read_text())
require(receipt["status"]=="all-64-verified-candidate-admission" and receipt["engine"]==ENGINE and receipt["actual_gpu_verified"] is False and receipt["production_runtime_acceptance"] is False,"gate incomplete or invalid scope")
require(set(receipt["groups"])==set(BASE),"all groups required")
r=receipt["groups"][group];require(r["count"]==count and r["old_payload_sha256"]==oldsha,"group acceptance receipt")
b=(accepted/(stem+".metallib")).read_bytes();candidate_sha=sha(b)
require(candidate_sha==r["new_payload_sha256"] and len(b)==r["bytes"],"accepted payload bytes mismatch")
require(len(parse_group(b))==count,"accepted group count")
entries=r["entries"];target=m["target"];source=m["source"];old=p["old_target_command"]
shutil.copyfile(accepted/"shader-integration-admission.json",out/"shader-integration-admission.json")
require(len(entries)==count and [x.name for x in parse_group(b)]==[x["entry"] for x in entries] and all(sha(x.air)==e["air_sha256"] and x.stage==e["mtlb_function_type"] and len(x.air)==e["air_bytes"] for x,e in zip(parse_group(b),entries)),"entry order/hash/stage mismatch")
with read_zip(base/f"{aid}.zip",digest,zsize) as z:
 proof=json.loads(z.read("prior-header-proof.json"));h=proof["headers"][stem+"_shaders"]
 require(proof["engine_pin"]==ENGINE and proof["generator_git_blob"]==GEN_BLOB and proof["historical_current_GN_action_arguments_equal"] and not proof["shader_data_generated"],"original action/header proof")
 gen=src/"flutter/impeller/tools/xxd.py";require(gen.is_file() and blob_sha(gen.read_bytes())==GEN_BLOB and gen.read_bytes()==z.read("public-source/xxd.py"),"wrong source generator")
 action=p["historical_generator_action"];i=next(i for i,x in enumerate(action) if x.endswith("/xxd.py"))
 require((build/action[i]).resolve()==gen.resolve() and action[i+1:]==["--symbol-name",h["symbol_name"],"--output-header",h["output_header"],"--output-source",h["output_source"],"--source",h["original_source_blob"]],"actual action identity")
 require(h["output_source"]=="gen/flutter/impeller/entity/mtl/"+stem+"_shaders.cc" and h["original_source_blob"]=="shaders/"+stem+".metallib","original action paths")
 blob=build/h["original_source_blob"];blob.parent.mkdir(parents=True,exist_ok=True);require(not blob.exists(),"already existing source blob");blob.write_bytes(b)
 header=build/h["output_header"];generated=build/h["output_source"];header.parent.mkdir(parents=True,exist_ok=True)
 require(not header.exists() and not generated.exists(),"existing generated source")
 subprocess.run([sys.executable,str(gen),*action[i+1:]],cwd=build,check=True,timeout=30)
 require(sha(header)==h["header_sha256"]==m["generated_header_sha256"] and header.read_bytes()==z.read("prior-"+stem+"_shaders.h"),"unmodified public header")
 require(sha(blob)==candidate_sha,"original generator input differs")
 require(f"alignas(std::max_align_t) const unsigned char impeller_{stem}_shaders_data[] =" in generated.read_text() and f"const unsigned long impeller_{stem}_shaders_length = {len(b)};" in generated.read_text(),"actual generated source identity/length")
 gd=out/"generated";gd.mkdir(exist_ok=True)
 for q in (blob,header,generated):shutil.copyfile(q,gd/q.name)
 put("original-target-and-generator-proof.json",{**p,"actual_input_file_sha256":candidate_sha,"generated_header_sha256":sha(header),"generated_source_sha256":sha(generated),"shader_payload_source":"new typed ABI admitted candidate; no physical GPU claim","prior_verified_embed_artifact":aid})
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

manifest={**m,"payload_sha256":candidate_sha,"payload_bytes":len(b),"payload_entries":entries,"original_sha256":sha(raw),"native_sha256":sha(native),"generated_header_sha256":sha(header),"generated_source_sha256":sha(generated),"native_readback_sha256":candidate_sha,"raw_readback_sha256":candidate_sha,"length_value":len(b),"compile_exit":0,"lower_exit":0,"producer_artifact":None,"producer_artifact_zip_sha256":None,"producer_member":None,"prior_embed_artifact":aid,"updated_shader_abi_admission_sha256":sha(accepted/"shader-integration-admission.json"),"scope":"structural typed shader proposal only; zero canonical credit; not device validated"}
# Do not retain stale original producer information or old static archive digest.
for key in ("archive_sha256","raw_producer_artifact","raw_producer_artifact_zip_sha256","raw_source_compile_reused_without_recompiling"):
 manifest.pop(key,None)
put("manifest.json",manifest)
print("VERIFIED_TYPED_GENERATED_SHADER_EMBED",group,manifest["native_sha256"],manifest["original_sha256"],candidate_sha,len(b),flush=True)
