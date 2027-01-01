#!/usr/bin/env python3
import hashlib,json,os,pathlib,re,struct,subprocess,sys
tmp,out,work=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
raw=tmp/"shaders";prior=tmp/"modern";fixture=tmp/"fixtures";corrected=tmp/"conical";vert=tmp/"typed-vertex"
cli=work/"spirv2air_cli";writer=work/"writer";pair_writer=work/"pair-writer";dis=os.environ["AIR_DIS"]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,log,check=True):
    q=subprocess.run(list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
    (out/log).write_text(q.stdout)
    if check:assert q.returncode==0,(args,q.stdout)
    return q
def inspect(lib):
    b=lib.read_bytes();assert b[:4]==b"MTLB" and struct.unpack_from("<3H",b,4)==(1,2,2) and b[10:16]==bytes(6)
    total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from("<9Q",b,16)
    assert total==len(b)==bo+bs and fo==88 and fo+4+fs+4==po and po+ps==qo and qo+qs==bo
    n=struct.unpack_from("<I",b,fo)[0];cursor=fo+4;prev=(0,0,0);result=[]
    def tags(s):
        i=0;r={}
        while i<len(s):
            k=s[i:i+4].decode();i+=4
            if k=="ENDT":assert i==len(s);return r
            size=struct.unpack_from("<H",s,i)[0];i+=2;assert k not in r;r[k]=s[i:i+size];i+=size
        raise AssertionError("no ENDT")
    for _ in range(n):
        size=struct.unpack_from("<I",b,cursor)[0];t=tags(b[cursor+4:cursor+size]);cursor+=size
        assert struct.unpack("<4H",t["VERS"])==(2,0,1,2)
        off=struct.unpack("<3Q",t["OFFT"]);assert off==prev
        length=struct.unpack("<Q",t["MDSZ"])[0];air=b[bo+off[2]:bo+off[2]+length]
        assert t["HASH"]==hashlib.sha256(air).digest()
        pn=struct.unpack_from("<I",b,po+off[0])[0];pt=tags(b[po+off[0]+4:po+off[0]+4+pn])
        qn=struct.unpack_from("<I",b,qo+off[1])[0];qt=tags(b[qo+off[1]+4:qo+off[1]+4+qn]);assert not qt
        prev=(off[0]+4+pn,off[1]+4+qn,off[2]+length)
        result.append((t["NAME"].rstrip(b"\0").decode(),t["TYPE"][0],air,{k:v.hex() for k,v in pt.items()}))
    assert prev==(ps,qs,bs) and cursor+4==po and b[cursor:po]==b"ENDT"
    return result
def disassemble(air,path):
    # prior LLVM accepts full wrapper; read wrapper exactly for validation.
    assert air[:4]==bytes.fromhex("dec0170b")
    _,_,bo,n,_=struct.unpack_from("<5I",air);assert bo+n<=len(air)
    bp=tmp/(path.name+".bc");bp.write_bytes(air[bo:bo+n])
    q=subprocess.run([dis,str(bp),"-o","-"],text=True,capture_output=True,timeout=45)
    assert q.returncode==0,q.stderr;path.write_text(q.stdout);bp.unlink()
    assert 'target triple = "air64-apple-ios11.0.0"' in q.stdout
    return q.stdout
def metadata(ir):
    nodes={int(m.group(1)):m.group(2) for m in re.finditer(r'^!(\d+) = (!\{.*\})$',ir,re.M)}
    def refs(key):
        m=re.search(r'^!'+re.escape(key)+r' = !\{(.*)\}$',ir,re.M)
        return [nodes[int(x)] for x in re.findall(r'!(\d+)',m.group(1))] if m else []
    stage=[]
    for v in nodes.values():
        if any('!"air.'+x+'"' in v for x in ('vertex_input','vertex_output','position','buffer','render_target','fragment_input','texture','sampler')):
            for _ in range(5):v=re.sub(r'(?<=[, ])!(\d+)(?=[,}])',lambda m:nodes[int(m.group(1))],v)
            stage.append(v)
    flags=[]
    for v in refs('llvm.module.flags'):
        m=re.fullmatch(r'!\{i32 (\d+), !"([^"]+)", i32 (\d+)\}',v)
        if m and (m.group(2).startswith('air.') or m.group(2)=='wchar_size'):flags.append([int(m.group(1)),m.group(2),int(m.group(3))])
    opts=[]
    for v in refs('air.compile_options'):
        m=re.fullmatch(r'!\{!"(air\.compile\.[A-Za-z0-9_]+)"\}',v);assert m,v;opts.append(m.group(1))
    return {'integer_air_module_flags':flags,'compile_options':opts,'stage_binding_metadata':stage,'air_version':refs('air.version'),'air_language_version':refs('air.language_version')}
def fn(ir,entry):
    m=re.search(r"^define [^\n]*@"+re.escape(entry)+r"\([^\n]*\)[^\n]*\{\n.*?^\}",ir,re.M|re.S)
    assert m,entry;return m.group()
def normalize(function):
    # LLVM disassembly is opaque-pointer text. Explicit same-address-space
    # casts collapse to aliases only. Diff excludes no other instructions.
    aliases={};keep=[]
    for line in function.splitlines():
        m=re.fullmatch(r"\s*%(\d+) = bitcast ptr addrspace\((\d+)\) %(\d+) to ptr addrspace\(\2\)",line)
        if m:aliases[m.group(1)]=m.group(3)
        else:keep.append(line.split(";",1)[0].strip())
    def resolve(n):
        while n in aliases:n=aliases[n]
        return n
    ids={}
    def ren(n):
        n=resolve(n)
        if n not in ids:ids[n]=str(len(ids))
        return ids[n]
    result=[]
    for l in keep:
        if not l:continue
        if re.match(r"^\d+:$",l):l=ren(l[:-1])+":"
        l=re.sub(r"%(\d+)\b",lambda m:"%"+ren(m.group(1)),l)
        result.append(l)
    return "\n".join(result)
records=[]
rows={r["shader"]:r for r in json.loads((raw/"summary.json").read_text())["results"]}
orig={r["shader"]:r for r in json.loads((prior/"summary.json").read_text())["results"]}
ref=json.loads((prior/"modern-framebuffer-reference-details.json").read_text())
closure=json.loads((prior/"modern-closure.json").read_text());assert len(closure)==5
oldlib=prior/"complete-modern-ssbo-candidate.metallib";old_entries=inspect(oldlib)
assert [r["entry"] for r in closure]==[x[0] for x in old_entries]
assert len(set(r["entry"] for r in closure))==5
for c in closure:
    name,entry=c["shader"],c["entry"];r=rows[name];p=orig[name];actual=ref[entry]
    orig_spv=raw/(name+".spv");msl=raw/(name+".metal");asm=raw/(name+".spvasm")
    assert sha(orig_spv)==r["spirv_sha256"]==p["original_spirv_sha256"]==p["used_spirv_sha256"]
    assert sha(msl)==r["msl_sha256"] and sha(raw/(name+".json"))==r["reflection_sha256"]
    lin=("linear_" in name or "uber_" in name);s=msl.read_text();a=asm.read_text()
    assert "OpTypeRuntimeArray %ColorPoint" in a and "ArrayStride 32" in a and "%color_data NonWritable" in a
    assert "const device ColorData& color_data [[buffer(1)]]" in s
    assert re.search(r"struct ColorPoint\s*\{\s*float4 color;\s*float stop;\s*"+(r"float inverse_delta;\s*" if lin else "")+r"char _m0_final_padding\["+("8" if lin else "12")+r"\];\s*\};\s*struct ColorData\s*\{\s*ColorPoint colors\[1\];\s*\};",s)
    run(["spirv-val",orig_spv],name+".spv-val.log")
    args=["--platform","ios","--min-os","11","--entry-point",entry,"--direct-bindings","--legacy-ios11-msl12","--native-varying-names"]+r["bindings"]
    newlib=out/(name+".typed.metallib")
    run([cli,orig_spv,newlib,*args],name+".translate.log")
    repeat=tmp/(name+".repeat.metallib");run([cli,orig_spv,repeat,*args],name+".repeat.log");assert newlib.read_bytes()==repeat.read_bytes();repeat.unlink()
    nn=inspect(newlib);assert len(nn)==1 and nn[0][:2]==(entry,1)
    old=next(x for x in old_entries if x[0]==entry)
    assert hashlib.sha256(old[2]).hexdigest()==p["air_sha256"] and old[2]==(prior/(name+".legacy.air")).read_bytes()
    assert nn[0][3]==old[3]==c["public_attribute_tags"]
    air=out/(name+".typed.air");air.write_bytes(nn[0][2]);new_ir=disassemble(nn[0][2],out/(name+".typed.ll"))
    old_ir=disassemble(old[2],out/(name+".old.ll"))
    old_md,new_md=metadata(old_ir),metadata(new_ir)
    assert old_md==new_md
    for key in ("integer_air_module_flags","compile_options","stage_binding_metadata"):assert sorted(new_md[key])==sorted(actual[key]),(name,key)
    assert re.search(r"load (?:<4 x float>|float), ptr addrspace\(1\)",new_ir) and re.search(r"getelementptr i8, ptr addrspace\(1\)",new_ir)
    assert re.search(r"(shl i64 [^,]+, 5|mul i64 [^,]+, 32)",new_ir) and not re.search(r"store .*ptr addrspace\(1\)",new_ir)
    of,nf=fn(old_ir,entry),fn(new_ir,entry)
    on,norm=normalize(of),normalize(nf)
    if on!=norm:
        (out/(name+".normalized.diff")).write_text("\n".join(__import__("difflib").unified_diff(on.splitlines(),norm.splitlines())))
        raise AssertionError(f"non-cast arithmetic/CFG difference {name}")
    assert sha(air)!=p["air_sha256"]
    # Original complete host fixtures, replace only actual native function body
    # from the newly generated AIR—not a handwritten replacement implementation.
    hostroot=prior if "uber_" in name else corrected if "conical_" in name else fixture
    harness=(hostroot/(name+".host.ll")).read_text();oldhost=fn(harness,entry)
    newfn=nf.replace(" local_unnamed_addr {"," {")
    assert newfn.startswith("define ") and harness.count(oldhost)==1
    host_ll=out/(name+".host.ll");host_ll.write_text(harness.replace(oldhost,newfn))
    host_c=hostroot/(name+".host.c");binary=tmp/(name+".host")
    kind=["linear_gradient_ssbo_fill.frag","radial_gradient_ssbo_fill.frag","sweep_gradient_ssbo_fill.frag","conical_gradient_ssbo_fill.frag"].index(name) if "uber_" not in name else None
    run(["clang","-O0",host_ll,host_c,*([f"-DKIND={kind}"] if kind is not None else []),"-lm","-o",binary],name+".host-build.log")
    host_result=run([binary],name+".host-run.log").stdout.strip()
    assert host_result==p["actual_cpu_validation"],(name,host_result,p["actual_cpu_validation"])
    records.append({"shader":name,"entry":entry,"raw_spirv_sha256":sha(orig_spv),"original_msl_sha256":sha(msl),"prior_air_sha256":p["air_sha256"],"new_air_sha256":sha(air),"new_air_bytes":air.stat().st_size,"new_metallib_sha256":sha(newlib),"same_actual_metadata":True,"same_actual_normalized_instruction_graph":True,"explicit_source_tail_pad_bytes":8 if lin else 12,"dynamic_stride":32,"actual_cpu_validation":host_result,"physical_gpu_verified":False})
    print("TYPED_DYNAMIC",name,records[-1],flush=True)
# Valid wrong runtime stride negative test, never relax prior exact gate.
name="linear_gradient_ssbo_fill.frag";r=rows[name];orig_spv=raw/(name+".spv");b=orig_spv.read_bytes();ws=list(struct.unpack("<"+"I"*(len(b)//4),b));i=5;changes=[]
while i<len(ws):
    count=ws[i]>>16;op=ws[i]&65535;assert count>0
    if op==71 and count==4 and ws[i+2]==6 and ws[i+3]==32:ws[i+3]=48;changes.append(i)
    i+=count
assert len(changes)==1
neg=out/"wrong-stride48.spv";neg.write_bytes(struct.pack("<"+"I"*len(ws),*ws));run(["spirv-val",neg],"wrong-stride-val.log")
q=run([cli,neg,tmp/"must-not-exist.metallib","--platform","ios","--min-os","11","--entry-point",r["entry"],"--direct-bindings","--legacy-ios11-msl12","--native-varying-names",*r["bindings"]],"wrong-stride-rejected.log",False)
assert q.returncode!=0 and "SSBO requires runtime ColorPoint array stride32" in q.stdout and not (tmp/"must-not-exist.metallib").exists()
# Exactly five Modern fragment entries, same ordering/tags, separate from
# independent Entity vertex pairing; retain exact genuine generated payload.
tsv=[];old_tsv=[]
for c in closure:
    entry,name=c["entry"],c["shader"];tags=c["public_attribute_tags"]
    constants="kind_tmp:0" if name=="conical_gradient_ssbo_fill.frag" else ""
    assert ("CNST" in tags)==bool(constants)
    tsv.append(f"{entry}\t1\t{out/(name+'.typed.air')}\t\t{constants}\n")
    old_tsv.append(f"{entry}\t1\t{prior/(name+'.legacy.air')}\t\t{constants}\n")
manifest=out/"modern-typed-writer.tsv";manifest.write_text("".join(tsv));group=out/"typed-modern-ssbo-candidate.metallib"
run([writer,manifest,group],"group-write.log");repeat=tmp/"group-repeat.metallib";run([writer,manifest,repeat],"group-repeat.log");assert group.read_bytes()==repeat.read_bytes()
g=inspect(group);assert [x[0] for x in g]==[r["entry"] for r in closure]
for row,old,c in zip(g,old_entries,closure):
    assert row[0:2]==old[0:2] and row[3]==old[3] and row[2]==(out/(c["shader"]+".typed.air")).read_bytes()
# Pair real typed prior Entity gradient vertex, with each actual Modern
# fragment; the fifth uses ABI-compatible float2 varying but no claim
# that specific pipeline is the actual Flutter source until independently shown.
vertex=vert/"gradient_fill.vert.air";assert sha(vertex)=="27e56a699a55659fd94290716a0e15d263e4d74e7003ebbeb02e7ae25ce52b49"
vrow=f"imp_gradient_fill_vertex_main\t0\t{vertex}\tposition:0:4\t\n"
for c,row,oldrow in zip(closure,tsv,old_tsv):
    n=c["shader"];p=out/(n+".pair.tsv");p.write_text(vrow+row);run([pair_writer,p,out/(n+".typed-pair.metallib")],n+".pair.log")
    p=out/(n+".old-pair.tsv");p.write_text(vrow+oldrow);run([pair_writer,p,out/(n+".old-pair.metallib")],n+".old-pair.log")
proof={"schema":"flutter3503-modern-dynamic-typed-abi-candidate-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","entries":records,"entry_count":5,"entries_in_original_order":[r["entry"] for r in closure],"typed_modern_metallib":group.name,"typed_modern_metallib_sha256":sha(group),"typed_modern_metallib_bytes":group.stat().st_size,"baseline_modern_metallib_sha256":sha(oldlib),"actual_runtime_array_stride_negative_rejected":True,"deterministic":True,"same_public_tags_and_metadata":True,"independent_validator_pending":True,"physical_device_runtime_verified":False,"gpu_runtime_verified":False,"approved_production_replacement":False}
(out/"modern-typed-proof.json").write_text(json.dumps(proof,indent=2)+"\n")
print("TYPED_MODERN_SOURCE_CANDIDATE",sha(group),group.stat().st_size,flush=True)
