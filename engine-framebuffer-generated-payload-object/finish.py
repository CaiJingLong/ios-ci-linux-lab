#!/usr/bin/env python3
"""Resume from actual prior raw bitcode; no source or xxd generator replay."""
import pathlib,sys,json,hashlib,struct,re,subprocess
tools,out=map(pathlib.Path,sys.argv[1:])
engine="95122026668d749d712dbdb069255e7385e5029f"
candidate_sha="fc8398baaeca8880fb681d8bfdee945f52d222a399b1797e2937c74903116248"
def sha(x):
 if isinstance(x,pathlib.Path):x=x.read_bytes()
 return hashlib.sha256(x).hexdigest()
def read(p):return json.loads(p.read_text())
def put(name,v):(out/name).write_text(json.dumps(v,indent=2)+"\n")
p=read(out/"original-target-and-generator-proof.json");target=p["target"];source=p["source"]
assert p["canonical_original_missing"] and p["historical_plan_command_matches_canonical"] and p["full_original_generator_unmodified"]
assert p["actual_input_file_sha256"]==candidate_sha
assert p["generator_blob"]=="53e1dfc56a73e0b990189325f08a09e4783f4fd9"
proof=read(out/"prior-header-proof.json")
assert proof["engine_pin"]==engine and proof["generator_git_blob"]==p["generator_blob"]
assert subprocess.check_output(["git","hash-object",str(out/"public-source/xxd.py")],text=True).strip()==p["generator_blob"]
header=out/"generated/framebuffer_blend_shaders.h";generated=out/"generated/framebuffer_blend_shaders.cc";b=(out/"generated/framebuffer_blend.metallib").read_bytes()
assert sha(b)==candidate_sha and len(b)==10964
assert sha(header)==p["generated_header_sha256"]=="a66eb6bc8d4ec7b8ec9a6f4e1e31a55166a7c293564e5f6a62549d9df02fb5d1"
assert sha(generated)==p["generated_source_sha256"]
d=read(out/"independent-framebuffer-mtlb-verification.json")
assert d["sha256"]==candidate_sha and d["entry_count"]==2 and d["physical_gpu_verified"] is False
entries=d["entries"]
driver=read(out/"driver-proof.json");assert driver["path_rebase_only"] and driver["generated_payload_profile_distinct"]
assert driver["historical"]==p["old_target_command"] and driver["cc1"][driver["cc1"].index("-triple")+1]=="arm64-apple-ios15.0.0"
raw=out/"generated-profile-raw"/target;native=out/"generated-profile-native"/target;native.parent.mkdir(parents=True,exist_ok=True)
assert raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
assert (out/"compile.log").is_file()
old_ir=(out/"generated-profile.ll").read_text()
ll=out/"rechecked-framebuffer.ll"
subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ll)],check=True,timeout=120)
ir=ll.read_text();assert 'target triple = "arm64-apple-ios15.0.0"' in ir
line=next(l for l in ir.splitlines() if l.startswith("@impeller_framebuffer_blend_shaders_data ="))
assert line==next(l for l in old_ir.splitlines() if l.startswith("@impeller_framebuffer_blend_shaders_data ="))
# LLVM optimizes long trailing zero sequences into a packed struct of the
# nonzero prefix array plus an explicit zeroinitializer array. Decode both
# actual typed members, never append guessed/padded bytes.
m=re.search(r'\bconstant\s+<\{\s*\[(\d+) x i8\],\s*\[(\d+) x i8\]\s*\}>\s+<\{\s*\[\1 x i8\]\s+c"((?:\\(?:[0-9a-fA-F]{2}|["\\])|[^"\\])*)",\s*\[\2 x i8\]\s+zeroinitializer\s*\}>,\s*align\s+(\d+)',line)
assert m,(line[:150],line[-150:])
prefix_count,zero_count,encoded,align=int(m.group(1)),int(m.group(2)),m.group(3),int(m.group(4))
def decode(s):
 result=bytearray();i=0
 while i<len(s):
  if s[i]=="\\":
   if s[i+1] in '\\\\"':result.append(ord(s[i+1]));i+=2
   else:result.append(int(s[i+1:i+3],16));i+=3
  else:assert ord(s[i])<=127;result.append(ord(s[i]));i+=1
 return bytes(result)
prefix=decode(encoded);assert len(prefix)==prefix_count and prefix_count+zero_count==len(b)
rawbytes=prefix+bytes(zero_count)
assert rawbytes==b and sha(rawbytes)==candidate_sha
llength=next(l for l in ir.splitlines() if l.startswith("@impeller_framebuffer_blend_shaders_length ="))
assert re.search(r"\bconstant i64 10964\b",llength),llength
assert llength==next(l for l in old_ir.splitlines() if l.startswith("@impeller_framebuffer_blend_shaders_length ="))
(out/"raw-readback-framebuffer_blend.metallib").write_bytes(rawbytes)
(out/"raw-data-proof.txt").write_text(f"actual raw LLVM constant bytes {len(rawbytes)}, prefix {prefix_count}, exact zeroinitializer {zero_count}, SHA256 {sha(rawbytes)}, align {align}\n"+llength+"\n")
ll.unlink();(out/"generated-profile.ll").unlink()
print("RAW_PAYLOAD_RECHECKED",sha(raw),sha(rawbytes),"prefix",prefix_count,"explicit_zero_initializer",zero_count,flush=True)
lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(raw),"-o",str(native)]
q=subprocess.run(lower,capture_output=True,text=True,timeout=180);(out/"lower.log").write_text(q.stdout+q.stderr)
if q.returncode:raise RuntimeError(q.stdout+q.stderr)
def symbols(p,flag):
 s=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(p)],text=True,timeout=60)
 return {l.split()[0] for l in s.splitlines() if l.split()},s
expected={"_impeller_framebuffer_blend_shaders_data","_impeller_framebuffer_blend_shaders_length"}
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
  (out/"native-readback-framebuffer_blend.metallib").write_bytes(content)
 else:assert struct.unpack("<Q",content)==(len(b),)
assert set(found)==expected
data=found["_impeller_framebuffer_blend_shaders_data"];length=found["_impeller_framebuffer_blend_shaders_length"]
assert data["file_offset"]+data["bytes"]<=length["file_offset"] or length["file_offset"]+length["bytes"]<=data["file_offset"]
put("native-symbol-byte-proof.json",{"native_object_sha256":sha(native),"mach_o":{"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"native_symbols":found,"length_value":len(b),"actual_native_payload_sha256":candidate_sha,"raw_payload_sha256":sha(rawbytes),"byte_identical_to_verified_source_generated_candidate":True})
archive=out/"libFlutterFramebufferGeneratedProfile.a"
subprocess.run([str(tools/"llvm-ar"),"--format=darwin","rcsD",str(archive),str(native)],check=True)
assert subprocess.check_output([str(tools/"llvm-ar"),"t",str(archive)],text=True).splitlines()==[native.name]
assert sha(subprocess.check_output([str(tools/"llvm-ar"),"p",str(archive),native.name]))==sha(native)
manifest={"schema":"verified-source-generated-framebuffer-shader-payload-profile-v1","status":"verified-generated-framebuffer-shader-payload-profile-native","engine":engine,"target":target,"source":source,"original_canonical_missing_index_artifact":18328778246,"canonical_original_candidate":False,"canonical_new_target_count":0,"canonical_credit":0,"source_change":"original full xxd generator unchanged; input new structural source-generated payload, explicitly not original Apple generated target","generated_profile_distinct":True,"historical_driver_arguments_path_rebase_only":True,"generator_git_blob":proof["generator_git_blob"],"generated_header_sha256":sha(header),"generated_source_sha256":sha(generated),"producer_artifact":18329193235,"producer_artifact_zip_sha256":"a7a983e262d388f0f547b5caeb1003cda6544ad3bb732e1bc3513896142de708","producer_member":"framebuffer-group-candidate.metallib","payload_sha256":candidate_sha,"payload_bytes":len(b),"payload_mtlb_profile":{"platform":1,"file_version":[2,2],"os_marker":0,"os_version":[0,0],"air_msl_version":[2,0,1,2],"producer_native_air_triple":"air64-apple-ios11.0.0","physical_gpu_verified":False,"device_runtime_verified":False},"payload_entries":entries,"native_path":str(native.relative_to(out)),"native_sha256":sha(native),"original_path":str(raw.relative_to(out)),"original_sha256":sha(raw),"native_readback_sha256":sha(out/"native-readback-framebuffer_blend.metallib"),"raw_readback_sha256":sha(out/"raw-readback-framebuffer_blend.metallib"),"length_value":len(b),"defined_symbols":sorted(expected),"undefined_symbols":[],"mach_o":{"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"},"native_byte_readback_proof":"native-symbol-byte-proof.json","archive_sha256":sha(archive),"compile_exit":0,"lower_exit":0,"raw_producer_artifact":18329698134,"raw_producer_artifact_zip_sha256":"44fb3fbd62103bccb35c2271b28779f4540bd7b2c8add3f7e2f701a44aa4a3e0","raw_source_compile_reused_without_recompiling":True,"scope":"True generated profile object for exact original Framebuffer target slot; no fabricated payload, no Apple SDK, no original canonical credit, no device/GPU or full original engine claim."}
put("manifest.json",manifest)
print("VERIFIED_ACTUAL_FRAMEBUFFER_GENERATED_PAYLOAD",json.dumps(manifest),flush=True)
