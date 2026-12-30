import subprocess,pathlib,sys,shlex,zipfile,json,sqlite3,hashlib,struct,shutil,traceback,os
build,out,graph,index,prior=map(pathlib.Path,sys.argv[1:]);build=build.resolve();out=out.resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,v):(out/name).write_text(json.dumps(v,indent=2)+"\n")
def run(cmd):return subprocess.run(cmd,cwd=build,capture_output=True,text=True,timeout=180)
def ninja(target):return subprocess.check_output(["ninja","-C",str(build),"-t","commands","-s",target],text=True).strip()
def verify(p):
 b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c);assert struct.unpack_from("<I",b,12)[0]==1
 n,sz=struct.unpack_from("<II",b,16);off=32;versions=[]
 for _ in range(n):
  c,z=struct.unpack_from("<II",b,off);assert z>=8 and off+z<=32+sz
  if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
  off+=z
 assert versions==[(2,0xf0000)],(p,versions)
rows={r["target"]:r for r in json.loads((graph/"ordered-link-object-census.json").read_text())}
past=json.loads((prior/"shader-manifest.json").read_text());assert len(past)==64
db=next(index.rglob("symbol-provider-index.sqlite"));c=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)
oldplan=(graph/"full-ninja-commands.txt").read_text().splitlines()
targets=[f"obj/BUILD_DIR/gen/flutter/impeller/renderer/reflect_mtl_compute_shaders.{name}.comp.o" for name in ["compute_3d_test","prefix_sum_test","threadgroup_sizing_test"]]
for t in targets:
 assert t in rows and rows[t]["scope"]=="device-object"
 assert not list(c.execute("SELECT mappings.sha256 FROM mappings JOIN objects USING(sha256) WHERE target=? AND kind IN ('macho-ios-arm64-min15','llvm-bitcode-ios-arm64-min15')",(t,))),t
 assert all(pathlib.Path(z["path"]).name!=pathlib.Path(t).name.removeprefix("reflect_mtl_compute_shaders.").removesuffix(".o")+".metal" for z in past)
records=[]
for t in targets:
 rec={"target":t}
 try:
  source=rows[t]["original_inputs"]["explicit"][0];rec["source"]=source
  orig_action=ninja(source);assert orig_action in oldplan,orig_action
  orig_command=ninja(t);assert orig_command in oldplan,orig_command
  action=shlex.split(orig_action);args=shlex.split(orig_command)
  assert action[:3]==["/usr/bin/python3","../../build/gn_run_binary.py","clang_x64/impellerc"],action[:3]
  assert "--metal-ios" in action and "--metal-version=2.4" in action and "--entry-point-prefix=imp_" in action
  assert "-target" in args and args[args.index("-target")+1]=="arm64-apple-ios15.0"
  original_shader=next(v.split("=",1)[1] for v in action if v.startswith("--input="));rec["shader_sha256"]=sha((build/original_shader).resolve())
  generated={a.split("=",1)[0][2:]:a.split("=",1)[1] for a in action if a.startswith(("--sl=","--spirv=","--reflection-json=","--reflection-header=","--reflection-cc=","--depfile="))}
  assert len(generated)==6 and generated["reflection-cc"]==source
  for v in generated.values():(build/v).parent.mkdir(parents=True,exist_ok=True)
  rec["original_action"]=action
  r=run(action);(out/(pathlib.Path(t).name+".generation.log")).write_text(r.stdout+r.stderr);assert r.returncode==0,(r.returncode,r.stderr)
  assert (build/generated["spirv"]).read_bytes()[:4]==struct.pack("<I",0x07230203)
  assert b"metal_stdlib" in (build/generated["sl"]).read_bytes()
  j=json.loads((build/generated["reflection-json"]).read_text());assert j
  rec["generated_outputs"]={}
  for k,v in generated.items():
   p=build/v;assert p.is_file() and p.stat().st_size
   dst=out/"generated"/v;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst)
   rec["generated_outputs"][k]={"path":v,"sha256":sha(p),"bytes":p.stat().st_size}
  rec["generation_verified"]=True
  print("COMPUTE_REFLECTION_REAL_GENERATED",t,json.dumps(rec["generated_outputs"]),flush=True)
  # Original graph generated at an ephemeral host root. Exactly one prefix
  # relocation is permitted in the tool path and debug prefix mapping.
  oldroot=args[0].split("/source/engine/src/",1)[0]
  newroot=str(build).split("/source/engine/src/",1)[0]
  actual=[a.replace(oldroot,newroot) for a in args]
  assert [a.replace(newroot,oldroot) for a in actual]==args
  actualclang=pathlib.Path(actual[0]);assert actualclang.is_file()
  dest=build/t;dest.parent.mkdir(parents=True,exist_ok=True)
  proof=run(actual+["-###"]);assert proof.returncode==0,proof.stderr
  cc1=[shlex.split(l) for l in proof.stderr.splitlines() if '"-cc1"' in l]
  assert len(cc1)==1 and cc1[0][cc1[0].index("-triple")+1]=="arm64-apple-ios15.0.0"
  rec.update(original_command=args,relocated_command=actual,effective_cc1=cc1[0],exact_graph_command_match=True)
  (out/(pathlib.Path(t).name+".cc1.txt")).write_text(proof.stdout+proof.stderr)
  buildr=run(actual);(out/(pathlib.Path(t).name+".compile.log")).write_text(buildr.stdout+buildr.stderr)
  assert buildr.returncode==0,(buildr.returncode,buildr.stderr)
  original=out/"original"/pathlib.Path(t).name;original.parent.mkdir(exist_ok=True);shutil.copyfile(dest,original)
  native=out/"native"/pathlib.Path(t).name;native.parent.mkdir(exist_ok=True)
  if original.read_bytes()[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):
   q=run([str(actualclang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(original),"-o",str(out/"verify.ll")]);assert q.returncode==0,q.stderr
   assert 'target triple = "arm64-apple-ios15.0.0"' in (out/"verify.ll").read_text()
   (out/"verify.ll").unlink()
   q=run([str(actualclang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)]);assert q.returncode==0,q.stderr
  else:shutil.copyfile(original,native)
  verify(native)
  rec.update(original_sha256=sha(original),native_sha256=sha(native),source_sha256=sha(build/source))
  print("COMPUTE_REFLECTION_NATIVE",t,rec["native_sha256"],flush=True)
 except Exception as e:
  rec["error"]=traceback.format_exc();print("COMPUTE_REFLECTION_BLOCKED",t,rec["error"][-2500:],flush=True)
 records.append(rec);write("native-object-manifest.json",records)
summary={"expected":3,"generated":sum(z.get("generation_verified",False) for z in records),"native":sum("native_sha256" in z for z in records),"targets":targets,"no_metallib":True,"prior_64_not_repeated":True,"exact_host_generator":"6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7"}
write("summary.json",summary);print("COMPUTE_REFLECTION_RESULT",json.dumps(summary),flush=True)
assert summary["native"]==3
