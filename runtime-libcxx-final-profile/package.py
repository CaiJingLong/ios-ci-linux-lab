import collections,concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
build,tools,out,sdk,temp=map(pathlib.Path,sys.argv[1:6]);host=sys.argv[6]
build=build.resolve();tools=tools.resolve();out=out.resolve();src=build.parent.parent/"flutter/third_party"
ar=tools/"llvm-ar";clang=tools/"clang";linker=tools/"ld64.lld"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
producers={n:temp/("p"+str(n)) for n in (49,19,3)}
records={};bases={}
for count,base in producers.items():
    rows=[r for r in json.loads((base/"runtime-object-manifest.json").read_text()) if "native_sha256" in r]
    assert len(rows)==count
    for r in rows:
        t=r["target"];assert t not in records
        name=pathlib.Path(t).name
        for kind,key in [("native","native_sha256"),("original","original_sha256")]:
            assert digest(base/kind/name)==r[key],(t,kind)
        records[t]=r;bases[t]=count
    for file in ("public-headers.patch","metal-public-headers.patch","libcxx.__config_site","libcxx.BUILD.gn","libcxxabi.BUILD.gn"):
        assert digest(base/file)==digest(out/file),(count,file)
for count in (19,3): assert digest(out/"public-locale-declarations.patch")==digest(producers[count]/"public-locale-declarations.patch")
assert digest(out/"public-filesystem-declarations.patch")==digest(producers[3]/"public-filesystem-declarations.patch")
assert len(records)==71 and set(records)==set((out/"runtime-device-targets.txt").read_text().splitlines())
audit_path=temp/"classification"/("x64.json" if host=="x64" else "arm.json")
audit={r["target"]:r for r in json.loads(audit_path.read_text())}
assert set(audit)==set(records)
targets=sorted(t for t,r in audit.items() if r["classification"]=="wctype-public-declarations-only")
assert len(targets)==13 and all(bases[t]==49 for t in targets)
assert collections.Counter(r["classification"] for r in audit.values())=={"wctype-public-declarations-only":13,"identical-preprocessor-output":55,"final-profile-already-built":3}
print("PROFILE_FINAL_VERIFIED_PRODUCER_71_SELECT_13_REUSE_58",flush=True)
def canonical(args):
    tool=args[0];assert "/source/engine/src/" in tool
    prefix=tool.split("/source/engine/src/",1)[0]
    return [s.replace(prefix,"<WORK>") for s in args]
commands={}
for t,row in records.items():
    dest=(build/t).resolve(); candidates=[]
    for line in subprocess.check_output(["ninja","-C",str(build),"-t","commands",t],text=True).splitlines():
        args=shlex.split(line)
        if not args or "-o" not in args or "-c" not in args: continue
        if pathlib.Path(args[0]).absolute() not in (tools/"clang",tools/"clang++"): continue
        if (build/args[args.index("-o")+1]).resolve()!=dest: continue
        source=(build/args[args.index("-c")+1]).resolve()
        assert any(source.is_relative_to(src/x/"src") for x in ("libcxx","libcxxabi"))
        candidates.append((args,source))
    assert len(candidates)==1,(t,len(candidates))
    args,source=candidates[0]
    assert canonical(args)==canonical(row["command"]),t
    assert digest(source)==row["source_sha256"],t
    commands[t]=(args,source)
print("PROFILE_FINAL_EXACT_71_GN_COMMANDS_SOURCES_AND_PATCHES",flush=True)
marker=re.compile(r'^#\s+\d+\s+"([^"]+)"(?:\s+.*)?$')
scratch=temp/"final-profile-scratch";scratch.mkdir()
def preproc_verify(t,args):
    cli=[args[0]];i=1
    while i<len(args):
        v=args[i];i+=1
        if v in ("-MMD","-MD","-MP","-c"):continue
        if v in ("-MF","-MT","-MQ","-o"):i+=1;continue
        cli.append(v)
    name=pathlib.Path(t).name
    ii=scratch/(name+".ii");dep=scratch/(name+".d")
    cli+=["-E","-MD","-MF",str(dep),"-o",str(ii)]
    subprocess.run(cli,cwd=build,check=True,capture_output=True,timeout=180)
    flat="\n".join(line for line in ii.read_text().splitlines() if not marker.match(line))
    sha=hashlib.sha256(flat.encode()).hexdigest()
    assert sha==audit[t]["final_sha256"],(t,sha,audit[t]["final_sha256"])
    ii.unlink();dep.unlink()
    return sha
def macho(p):
    b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c),p
    assert struct.unpack_from("<I",b,12)[0]==1,p
    n,cmdsize=struct.unpack_from("<II",b,16);off=32;versions=[];table=None;sections={}
    for _ in range(n):
        cmd,size=struct.unpack_from("<II",b,off)
        assert size>=8 and off+size<=32+cmdsize
        if cmd==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        if cmd==2:table=struct.unpack_from("<4I",b,off+8)
        if cmd==0x19:
            nsects=struct.unpack_from("<I",b,off+64)[0]
            for i in range(nsects):
                so=off+72+80*i
                sect,seg,addr,sz,fileoff,align,reloff,nreloc,flags,_,_,_=struct.unpack_from("<16s16sQQIIIIIIII",b,so)
                name=seg.rstrip(b"\0").decode()+","+sect.rstrip(b"\0").decode()
                if flags&0xff in (1,0xc,0x12): data=b""
                else:
                    assert fileoff+sz<=len(b)
                    data=b[fileoff:fileoff+sz]
                assert reloff+8*nreloc<=len(b)
                reloc=b[reloff:reloff+8*nreloc]
                sections[name]={"size":sz,"align":align,"content_sha256":hashlib.sha256(data).hexdigest(),"relocations_sha256":hashlib.sha256(reloc).hexdigest(),"relocation_count":nreloc,"instruction":bool(flags&0x80000400) or name.endswith(",__text")}
        off+=size
    assert versions==[(2,0xf0000)] and table
    symoff,nsyms,stroff,strsize=table
    assert symoff+16*nsyms<=len(b) and stroff+strsize<=len(b)
    definitions={};undefined=set()
    for j in range(nsyms):
        idx,typ,sect,desc,value=struct.unpack_from("<IBBHQ",b,symoff+16*j)
        if typ&0xe0 or not typ&1 or not idx:continue
        end=b.find(b"\0",stroff+idx,stroff+strsize)
        assert end>=0
        name=b[stroff+idx:end].decode()
        if typ&0x0e==0 and value==0:undefined.add(name)
        else:definitions[name]="weak" if desc&0x80 else "strong"
    return {"sections":sections,"definitions":definitions,"undefined":sorted(undefined)}
def compile(t):
    args,source=commands[t]; name=pathlib.Path(t).name
    pre_sha=preproc_verify(t,args)
    dest=build/t;dest.parent.mkdir(parents=True,exist_ok=True)
    r=subprocess.run(args,cwd=build,capture_output=True,text=True,timeout=180)
    diag=out/"diagnostics"/(name+".log");diag.parent.mkdir(parents=True,exist_ok=True);diag.write_text(r.stdout+r.stderr)
    assert r.returncode==0,(t,r.stderr[-1000:])
    original=out/"new-original"/name; original.parent.mkdir(exist_ok=True)
    shutil.copyfile(dest,original)
    native=out/"new-native"/name; native.parent.mkdir(exist_ok=True)
    if dest.read_bytes()[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):
        ll=scratch/(name+".ll")
        subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(dest),"-o",str(ll)],check=True,capture_output=True)
        assert 'target triple = "arm64-apple-ios15.0.0"' in ll.read_text()
        ll.unlink()
        subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(dest),"-o",str(native)],check=True,capture_output=True)
    else:shutil.copyfile(dest,native)
    before=macho(producers[49]/"native"/name);after=macho(native)
    oldcode={k:v for k,v in before["sections"].items() if v["instruction"]}
    newcode={k:v for k,v in after["sections"].items() if v["instruction"]}
    row={"target":t,"source_sha256":digest(source),"command":args,"final_preprocessor_sha256":pre_sha,"old_native_sha256":records[t]["native_sha256"],"native_sha256":digest(native),"old_original_sha256":records[t]["original_sha256"],"original_sha256":digest(original),"symbol_definitions_equal":before["definitions"]==after["definitions"],"undefined_symbols_equal":before["undefined"]==after["undefined"],"instruction_sections_equal":oldcode==newcode,"old":before,"new":after}
    print("FINAL_RECOMPILED",t,"definitions_equal",row["symbol_definitions_equal"],"undefined_equal",row["undefined_symbols_equal"],"instruction_sections_equal",row["instruction_sections_equal"],flush=True)
    return row
new={}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for row in pool.map(compile,targets):
        new[row["target"]]=row
        (out/"new-13-comparison.json").write_text(json.dumps(new,indent=2)+"\n")
assert len(new)==13
members=[];defs=collections.defaultdict(list);all_objects=[]
provenance_ids={49:{"x64":18225789384,"arm64":18226812290},19:{"x64":18228470463,"arm64":18228300356},3:{"x64":18229442287,"arm64":18227774543}}
for t in sorted(records):
    name=pathlib.Path(t).name
    if t in new:
        p=out/"new-native"/name;r=new[t];origin="recompiled-final-profile"
        original_sha=r["original_sha256"];native_sha=r["native_sha256"]
    else:
        base=producers[bases[t]];p=base/"native"/name;r=records[t];origin="reused-verified-prior-profile"
        original_sha=r["original_sha256"];native_sha=r["native_sha256"]
    assert digest(p)==native_sha
    info=macho(p)
    for sym,strength in info["definitions"].items(): defs[sym].append([name,strength])
    all_objects.append(p)
    members.append({"target":t,"name":name,"source_sha256":records[t]["source_sha256"],"native_sha256":native_sha,"original_sha256":original_sha,"origin":origin,"historical_producer_artifact":provenance_ids[bases[t]][host],"profile_audit":audit[t]["classification"]})
assert len(all_objects)==71 and len({p.name for p in all_objects})==71
duplicates={k:v for k,v in defs.items() if len(v)>1}
strong={k:v for k,v in duplicates.items() if sum(x[1]=="strong" for x in v)>1}
(out/"duplicate-definitions.json").write_text(json.dumps({"all":duplicates,"strong":strong},indent=2)+"\n")
assert not strong,strong
print("FINAL_PROFILE_NO_STRONG_DUPLICATE_DEFINITIONS",len(duplicates),"weak-or-coalescible duplicate symbols",flush=True)
def archive(name,objects):
    p=out/name
    subprocess.run([str(ar),"--format=darwin","rcsD",str(p),*map(str,objects)],check=True)
    assert subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()==[x.name for x in objects]
    for x in objects: assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(p),x.name])).hexdigest()==digest(x)
    return p
all_archive=archive("libFlutterLibcxxAllGenerated71.a",all_objects)
alternate=[p for p in all_objects if "libcxx_nolto.new.o"==p.name]
assert len(alternate)==1
assert "libcxx_nolto" not in (out/"libcxx-active-ios-deps.txt").read_text()
active_archive=archive("libFlutterLibcxxCompatibleIOS70.a",[p for p in all_objects if p not in alternate])
manifest={"recompiled":len(new),"reused":71-len(new),"all_generated_archive_sha256":digest(all_archive),"active_ios_archive_sha256":digest(active_archive),"inactive_alternate":alternate[0].name,"members":members,"strong_duplicate_count":len(strong),"instruction_sections_equal_count":sum(r["instruction_sections_equal"] for r in new.values()),"defined_symbols_equal_count":sum(r["symbol_definitions_equal"] for r in new.values()),"undefined_symbols_equal_count":sum(r["undefined_symbols_equal"] for r in new.values())}
(out/"final-profile-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print("FINAL_PROFILE_71_GENERATED_70_ACTIVE",json.dumps({k:v for k,v in manifest.items() if k!="members"}),flush=True)
# Only the existing strict renderer comparator, not a new consumer or engine.
renderer=temp/"renderer";prior=renderer/"libimpeller_renderer_complete_mixed_diagnostic.a"
assert digest(prior)==json.loads((renderer/"strict-comparison.json").read_text())["mixed_profile_archive_sha256"]
prior_archives=[producers[49]/"libFlutterLibcxxRuntimeSubset.a",producers[19]/"libFlutterLibcxxRuntimeRetry.a",producers[3]/"libFlutterLibcxxFilesystemRetry.a"]
for n,p in zip((49,19,3),prior_archives):
    assert digest(p)==json.loads((producers[n]/"runtime-strict-comparison.json").read_text())["archive_sha256"]
def strict(name, archives):
    args=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-force_load",str(prior)]
    for p in archives:args+=["-force_load",str(p)]
    args+=["-o",str(out/(name+".dylib"))]
    r=subprocess.run(args,capture_output=True,text=True,timeout=120)
    log=r.stdout+r.stderr
    (out/(name+".log")).write_text(log)
    symbols=set(re.findall(r"undefined symbol: (.+)",log))
    (out/(name+".undefined.txt")).write_text("\n".join(sorted(symbols))+"\n")
    return r.returncode,symbols
rc,old_expected=strict("old-force",prior_archives)
assert rc!=0 and old_expected==set((producers[3]/"after.undefined.txt").read_text().splitlines()) and len(old_expected)==256
comparison={}
for tag,p in [("final-all71-force",all_archive),("final-active70-force",active_archive)]:
    r,syms=strict(tag,[p])
    comparison[tag]={"exit":r,"undefined_count":len(syms),"removed":sorted(old_expected-syms),"new":sorted(syms-old_expected)}
(out/"strict-comparison.json").write_text(json.dumps(comparison,indent=2)+"\n")
print("FINAL_STRICT_RENDERER_COMPARE",json.dumps(comparison),flush=True)
