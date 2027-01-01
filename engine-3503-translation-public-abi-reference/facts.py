#!/usr/bin/env python3
# Only factual metadata from our own compiled consumer is written.
import pathlib,sys,struct,json,re,hashlib
mode,w,out,extra=sys.argv[1:]
w=pathlib.Path(w);out=pathlib.Path(out)
def read(name): return (w/name).read_text(errors="replace")
def write(name,data): (out/name).write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
if mode=="failure":
    errors={}
    for f in sorted(w.glob("*.log")):
        rows=[line for line in f.read_text(errors="replace").splitlines() if re.search(r"\b(error|fatal error):",line,re.I)]
        if rows:
            errors[f.name]=[re.sub(r"/(?:Applications|Users)/[^ ]+", "<runner-local-path>",x)[:300] for x in rows[:10]]
    write("failure.json",{"exit":int(extra),"errors":errors,"completed_strict_link_profiles":[x.stem.removesuffix("-link-ok") for x in w.glob("*-link-ok")],"toolchain":read("toolchain.txt").splitlines() if (w/"toolchain.txt").is_file() else [],"no_raw_artifacts_uploaded":True})
    sys.exit(0)
prior=set(pathlib.Path(extra).read_text().splitlines());assert len(prior)==30
def typefacts(text):
    # Extract normalized public Swift call convention shape only, no raw IR or private type layout.
    t=text.strip()
    m=re.match(r"^(?:(?:noundef|noalias|nocapture|zeroext|signext|nonnull|swiftself|swiftasync|returned|inreg)\s+)*(\{[^}]*\}|<[^>]*>|\[[^\]]*\]|ptr|void|i\d+|half|float|double|%[^ ,()]+)",t)
    kind=m.group(1) if m else "unknown"
    if kind.startswith("%"): kind="named_type"
    if kind.startswith(("{","<","[")):
        kind={"aggregate_element_types":re.findall(r"\b(?:ptr|i\d+|half|float|double)\b",kind)}
    attrs=[x for x in ["sret","byval","inreg","swiftself","swiftasync","swifterror","zeroext","signext","noalias"] if re.search(r"\b"+x+r"\b",t)]
    align=re.search(r"\balign (\d+)\b",t)
    return {"type":kind,"attributes":attrs,"alignment_attribute":int(align.group(1)) if align else None}
def args_after(line,start):
    pos=start; depth=1; quote=False; last=pos; params=[]
    while pos<len(line):
        ch=line[pos]
        if ch=='"':quote=not quote
        elif not quote:
            if ch in "([{<":depth+=1
            elif ch in ")]}>":
                depth-=1
                if depth==0:
                    if line[last:pos].strip():params.append(line[last:pos])
                    return params
            elif ch=="," and depth==1:
                params.append(line[last:pos]);last=pos+1
        pos+=1
    raise ValueError("unbalanced consumer signature")
def shapes(ir,needle,forms):
    facts=[]
    for l in ir.splitlines():
        if needle not in l: continue
        if not any(re.search(fr"\b{x}\b",l) for x in forms): continue
        # Only direct function signatures/calls carrying the public function name.
        m=re.search(r'@(?:"([^"]*'+re.escape(needle)+r'[^"]*)"|([^\s(]*'+re.escape(needle)+r'[^\s(]*))\(',l)
        if not m:continue
        symbol=m.group(1) or m.group(2)
        prefix=l[:m.start()]
        conv="swiftcc" if "swiftcc " in prefix else ("swiftasync" if "swifttailcc " in prefix else "other")
        if conv!="swiftcc":continue
        ret=typefacts(prefix.rsplit("swiftcc ",1)[1])
        row={"function_kind":"define" if l.startswith("define ") else "declare" if l.startswith("declare ") else "call","public_symbol":symbol,"calling_convention":conv,"return":ret,"parameters":[typefacts(x) for x in args_after(l,m.end())]}
        if row not in facts:facts.append(row)
    return facts
def layout(ir,name):
    vals=[]
    for m in re.finditer(r'(?m)^define [^\n]*'+re.escape(name)+r'[^\n]*\{\n(.*?)^\}',ir,re.S|re.M):
        # Prevent a broad multiline regex matching unrelated functions; exact definition line checked below.
        head=m.group(0).splitlines()[0]
        if name not in head:continue
        nums=re.findall(r"\bret i64 (\d+)\b",m.group(1))
        vals.extend(int(x) for x in nums)
    return {"constant_return_values":sorted(set(vals)),"constant_proven":bool(vals)}
def macho(file):
    b=file.read_bytes()
    magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from("<8I",b)
    assert magic==0xfeedfacf and cpu==0x100000c
    pos=32;ver=[];loads=[]
    for _ in range(ncmd):
        c,n=struct.unpack_from("<II",b,pos);assert n>=8 and pos+n<=32+sz
        if c==0x32:ver.append(struct.unpack_from("<III",b,pos+8))
        if c in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
            off=struct.unpack_from("<I",b,pos+8)[0]
            name=b[pos+off:pos+n].split(b"\0",1)[0].decode()
            if "SwiftUI" in name or "Translation" in name: loads.append({"install_name":name,"weak_load":c==0x80000018})
        pos+=n
    assert len(ver)==1 and ver[0][:2]==(2,0xf0000)
    return {"file_type":typ,"platform":ver[0][0],"minos_hex":hex(ver[0][1]),"sdk_hex":hex(ver[0][2]),"swiftui_translation_loads":loads}
def symbols(name):
    return {line.strip().split()[-1] for line in read(name).splitlines() if line.strip() and ("SwiftUI" in line or "Translation" in line)}
res={"scope":"Self-authored tiny public API reference only; no Apple SDK/module/source, raw IR or binary exported; not Linux build or physical device evidence","target":"arm64-apple-ios15.0","toolchain":read("toolchain.txt").splitlines(),"prior_actual_stock_and_hybrid_exact_30":{"artifacts":[18333810811,18379206379],"symbol_count":len(prior)},"profiles":{}}
for p in ("Osize","Onone"):
    ir=read(p+".ll")
    us=symbols(p+"-native-undefined.txt")
    # Only symbols owned by the actual public SwiftUI/Translation providers; own namespace excluded.
    us={x for x in us if "PublicTranslationABIReference" not in x and (x.startswith("_$s") and ("SwiftUI" in x or "Translation" in x))}
    linked=read(p+"-linked-imports.txt")
    weak_overlay=[line.strip() for line in linked.splitlines() if "translationPresentation" in line]
    facts=dict(binding_identity=shapes(ir,"bindingIdentityReference",["define"]),binding_initializer=shapes(ir,"BindingV3get3set",["declare","call"]),translation_modifier=shapes(ir,"translationPresentation",["declare","call"]),binding_factory=shapes(ir,"bindingFactoryReference",["define"]))
    parsed_all_required_shapes=bool(facts["binding_identity"] and facts["binding_initializer"] and facts["translation_modifier"])
    layout_rows={}
    for metric,needle in [("size","bindingSizeReference"),("stride","bindingStrideReference"),("alignment","bindingAlignmentReference")]:
        row=layout(ir,needle); c=layout(ir,"reference_binding_"+metric)
        row["cdecl_constant_return_values"]=c["constant_return_values"]
        layout_rows[metric]=row
    res["profiles"][p]={"binding_layout":layout_rows,"normalized_swift_call_abi":facts,"parsed_all_required_shapes":parsed_all_required_shapes,"actual_undefined_swiftui_translation_count":len(us),"actual_undefined_swiftui_translation":sorted(us),"same_prior_30":sorted(us&prior),"prior_names_not_used_by_toy":sorted(prior-us),"new_names":sorted(us-prior),"direct_frame_or_hit_testing_imports":sorted(x for x in us if re.search(r"View.*(?:5frame|16allowsHitTesting)",x)),"actual_linked_overlay_import_observations":weak_overlay,"object_identity":macho(w/(p+".o")),"actual_strict_link":(w/(p+"-link-ok")).exists(),"linked_consumer_identity":macho(w/(p+".dylib"))}
write("public-abi-facts.json",res)
