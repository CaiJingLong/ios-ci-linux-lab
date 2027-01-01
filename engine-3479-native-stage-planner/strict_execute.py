#!/usr/bin/env python3
"""Exact old native observed-interface strict link. Does not claim an SDK or framework."""
import collections, json, pathlib, shlex, struct, subprocess, zipfile, os
import planner as p
import admission as a
import strict_native as s

OBS={"artifact_id":18379498573,"zip_bytes":64651,"zip_sha256":"35b045b2c3e067a040d4086fde20bf9cb1441958696a22707e2d79a9423bd2e2","expires_at":None}
OBS_JSON="b64fc5fe41ffbd4046c8f557a61270cd9c42d792bd9d22f672b04bc1887047b9"
STOCK_ARCHIVE="74ae4aafa7dcef5a96d0a7bddd727fb8c2bf73617d45cb01440c5820952cbf43"
STOCK_BINARIES={
 "Flutter.xcframework/ios-arm64/Flutter.framework/Flutter":"6ea9b99400feb60dd0638c92a4375955d0e02b5ce22be4b4147cc00cf1af6fff",
 "extension_safe/Flutter.xcframework/ios-arm64/Flutter.framework/Flutter":"c5a4fb7b1a5a05532797b40419c0a51b609b7128ccd5292adffec17091a66664"}
COMPUTE="obj/BUILD_DIR/gen/flutter/impeller/renderer/mtl/embed_mtl_compute_shaders.compute_shaders.o"
def require(v,msg):s.require(v,msg)
def write_json(path,data):
    with pathlib.Path(path).open("x") as f:json.dump(data,f,sort_keys=True,indent=2);f.write("\n")
def load_observed(provider):
    with provider(OBS) as (file,meta):
        with a.verified_zip(file,meta,OBS) as (z,names):
            raw=a.read_small(z,"public-import-contract.json")
            require(p.sha(raw)==OBS_JSON,"old observation member mismatch")
            j=p.json_data(raw)
    require(j["schema"]=="public-flutter-release-import-contract-v1" and j["engine"]==p.ENGINE and j["release"]=="3.47.9"
            and j["archive_sha256"]==STOCK_ARCHIVE and set(j["records"])==set(STOCK_BINARIES),"wrong old same-pin metadata")
    for path,record in j["records"].items():
        require(record["binary_sha256"]==STOCK_BINARIES[path] and record["cpu"]=="ARM64"
                and record["mach_type"]=="MH_DYLIB" and record["platform"]==[{"platform":2,"minimum":983040,"sdk":1704448}],
                "wrong old stock binary metadata")
        libs=record["load_dylibs"]
        require([r["ordinal"] for r in libs]==list(range(1,len(libs)+1))
                and len({r["install_name"] for r in libs})==len(libs)==39
                and all(r["load_command"] in ("0xc","0x80000018") and r["install_name"].startswith("/") for r in libs),
                "old metadata library load order/identity")
        require(len(record["observed_imports"])==1032,"old observed import count")
    return j

def nlist(path):
    """Local Mach-O only. N_WEAK_REF is not provider definition strength."""
    path=pathlib.Path(path);a.verify_macho(path)
    n=path.stat().st_size
    with path.open("rb") as f:
        hdr=f.read(32);nc,sz=struct.unpack_from("<II",hdr,16)
        lc=f.read(sz);pos=0;tables=[]
        for _ in range(nc):
            cmd,ln=struct.unpack_from("<II",lc,pos)
            if cmd==2:
                require(ln==24,"LC_SYMTAB malformed")
                tables.append(struct.unpack_from("<4I",lc,pos+8))
            pos+=ln
        require(len(tables)==1,"missing/duplicate symbol table")
        so,sc,st,ss=tables[0]
        require(so+sc*16<=n and st+ss<=n and sc<=2000000 and ss<=a.MAX_METADATA,"symbol table extent")
        f.seek(so);syms=f.read(sc*16);f.seek(st);strings=f.read(ss)
    defs={};refs={}
    for i in range(sc):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",syms,i*16)
        if not typ&1 or typ&0xe0:continue
        require(ix<len(strings),"symbol string extent")
        end=strings.find(b"\0",ix);require(end>ix,"invalid symbol string")
        name=strings[ix:end].decode("utf-8","strict")
        # N_UNDF with nonzero value is a tentative/common definition.
        if typ&0xe==0 and val==0:
            refs.setdefault(name,[]).append(bool(desc&0x40))
        else:defs.setdefault(name,[]).append(bool(desc&0x80))
    return defs,refs

def selected_symbols(paths):
    definitions=collections.defaultdict(list);refs=collections.defaultdict(list)
    for name,path in paths:
        ds,rs=nlist(path)
        for k,flags in ds.items():definitions[k].extend({"target":name,"weak":v} for v in flags)
        for k,flags in rs.items():refs[k].extend({"target":name,"weak":v} for v in flags)
    return definitions,refs

def contract(record,name):
    obs=record["observed_imports"].get(name,[])
    if not obs:return None,"unobserved"
    # Both nlist and chain observations are allowed but must agree on actual contract.
    rows=set()
    for o in obs:
        if o["source"] not in ("LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import","LC_DYLD_INFO.bind","LC_DYLD_INFO.weak_bind","LC_DYLD_INFO.lazy_bind"):
            return None,"unreviewed observation source"
        oi=o["ordinal"]
        if type(oi)!=int or not 1<=oi<=len(record["load_dylibs"]):return None,"nonpositive/invalid ordinal"
        lib=record["load_dylibs"][oi-1]
        if o["install_name"]!=lib["install_name"]:return None,"ordinal/path mismatch"
        rows.add((oi,lib["install_name"],lib["current_version"],lib["compatibility_version"],lib["load_command"],o["weak_reference"]))
    if len(rows)!=1:return None,"ambiguous import contract"
    return next(iter(rows)),None

def observed_projection(j,defs,refs):
    groups=collections.defaultdict(dict);reject={}
    normal=j["records"][j["default_variant"]]
    require(j["default_variant"]=="Flutter.xcframework/ios-arm64/Flutter.framework/Flutter","wrong normal variant")
    extension=j["records"][next(k for k in STOCK_BINARIES if k.startswith("extension_safe/"))]
    # Only actually referenced unresolved names, never include all observed or guessed symbols.
    want=set(refs)-set(defs)
    for n in sorted(want):
        x,why=contract(normal,n);y,other=contract(extension,n)
        if x is None or y is None or x!=y:
            reject[n]=why or other or "cross-variant contract difference";continue
        oi,path,cur,compat,cmd,weak=x
        if (weak or cmd=="0x80000018") and not all(r["weak"] for r in refs[n]):
            reject[n]="actual strong reference lacks matching strong old observation";continue
        groups[(oi,path,cur,compat,cmd)][n]={"normal":normal["observed_imports"][n],"extension_safe":extension["observed_imports"][n],
                                             "actual_native_refs":refs[n],"observed_weak_reference":weak}
    return groups,reject

def ver(v):
    require(type(v)==int and 0<=v<=0xffffffff,"bad observed version")
    return ".".join(map(str,(v>>16,(v>>8)&255,v&255)))
def render_observed(groups,root):
    root=pathlib.Path(root);root.mkdir();args=[];manifest=[]
    for (ordinal,install,current,compat,cmd),symbols in sorted(groups.items()):
        require(symbols and len(symbols)==len(set(symbols)),"empty/duplicate contract group")
        f=root/("observed-%02d.tbd"%ordinal)
        body="--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+json.dumps(install)+"\ncurrent-version: "+ver(current)+"\ncompatibility-version: "+ver(compat)+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(x) for x in sorted(symbols))+ " ]\n...\n"
        with f.open("x") as fh:fh.write(body)
        if cmd=="0x80000018":args.append("-weak_library")
        args.append(str(f.resolve()))
        manifest.append({"ordinal":ordinal,"install_name":install,"current":current,"compatibility":compat,"load_command":cmd,
                         "interface_sha256":p.sha(body.encode()),"symbols":symbols,"scope":"observed imports, no implementation or runtime"})
    return args,manifest

def original_driver(command_raw,toolchain,stage,root,exports):
    """Execute exact verified Clang driver only in -### preview mode, empty sysroot.
    Never execute the historical shell command, and never use an Apple SDK."""
    require(p.sha(command_raw)==p.GRAPH_HASHES["link-command.txt"],"original historical link command hash")
    argv=shlex.split(command_raw.decode("utf-8")); start=[i for i,v in enumerate(argv) if v.endswith("/clang/bin/clang++")]
    require(len(start)==2,"unexpected two historical driver occurrences")
    def driver(i):return argv[i:argv.index("&&",i)]
    historical=driver(start[0]); require(historical==driver(start[1]),"driver branches differ")
    require(historical[historical.index("-target")+1]=="arm64-apple-ios15.0"
            and historical[historical.index("-o")+1]=="./libFlutter.dylib","unexpected target/output")
    # Exact option order, replacing path-only arguments and argv[0] mode alias.
    clang=s.checked_tool(toolchain,"clang")
    root=pathlib.Path(root);empty=root/"empty-sysroot";empty.mkdir()
    actual=[clang,"--driver-mode=g++","-###"]+historical[1:]
    actual[actual.index("-isysroot")+1]=str(empty.resolve())
    old_exp=[v for v in actual if v.startswith("-Wl,-unexported_symbols_list,")]
    require(len(old_exp)==1,"historical export flag")
    actual[actual.index(old_exp[0])]="-Wl,-unexported_symbols_list,"+str(pathlib.Path(exports).resolve())
    res=subprocess.run(actual,cwd=stage,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60,check=False)
    raw=res.stderr+res.stdout;(root/"driver-actual.txt").write_bytes(raw)
    candidates=[]
    for line in raw.decode("utf-8","strict").splitlines():
        try:tokens=shlex.split(line)
        except ValueError:continue
        if tokens and pathlib.Path(tokens[0]).name in ("ld64.lld","ld64","ld"):candidates.append(tokens)
    require(res.returncode==0 and len(candidates)==1,"old actual Clang -### could not expose exact native linker argv")
    ldargv=candidates[0];require(pathlib.Path(ldargv[0]).resolve()==pathlib.Path(s.checked_tool(toolchain,"ld64.lld")).resolve(),"actual pinned linker mismatch")
    explicit=[]
    for i,v in enumerate(ldargv):
        if v in ("-ldl","-lpthread"):explicit.append("lib"+v[2:])
        elif v=="-framework":explicit.append("framework:"+ldargv[i+1])
    require(explicit==list(s.ORIGINAL_PROVIDER_ORDER),"actual driver explicit providers differ")
    require("-lSystem" in ldargv or "-lSystem.B" in ldargv,"actual driver lacks expected System")
    implicit=[v for v in ldargv if pathlib.PurePosixPath(v).name.startswith("libclang_rt.") or v.startswith("-lclang_rt.")]
    # Refuse substituted or guessed compiler-rt. If not present, record exact absence;
    # unresolved compiler-rt references will remain visible in strict stderr.
    return {"schema":"older-3479-pinned-clang-driver-preview-v1","engine":p.ENGINE,"graph_link_command_sha256":p.sha(command_raw),
            "clang_sha256":s.CLANG_BIN,"historical_argv":historical,"actual_preview_argv":actual,
            "actual_driver_exit":res.returncode,"raw_driver_output_sha256":p.sha(raw),"ld64_argv":ldargv,
            "explicit_framework_and_library_order":explicit,"implicit_compiler_rt_paths":implicit,
            "empty_sysroot_not_actual_SDK":True}

def verified_link(stage,g,admitted,toolchain,export_path,command_raw,provider,support,out,*,authorized=False):
    require(authorized is True,"real old strict execution not authorized")
    s.exact_graph(g);toolchain=s.revalidate_toolchain(toolchain);s.verify_export_list(export_path)
    paths=[(t,s.checked_local(stage,t)) for t in g["flat"]]
    require(len({t for t,_ in support})==len(support) and not (set(g["flat"])&{t for t,_ in support}),"unexpected companion identity")
    paths+=support
    defs,refs=selected_symbols(paths)
    groups,reject=observed_projection(load_observed(provider),defs,refs)
    # Do not mask internal symbols or silently count a guessed system library.
    pth=pathlib.Path(out).resolve(strict=True)
    require(not pth.is_relative_to(pathlib.Path(stage).resolve(strict=True)),"output cannot alter stage")
    ifaces,man=render_observed(groups,pth/"interfaces")
    write_json(pth/"observed-projection.json",{"providers":man,"unobserved_or_rejected":reject,"wanted":len(set(refs)-set(defs)),
                                             "metadata_artifact":OBS,"metadata_member_sha256":OBS_JSON,
                                             "system_sdk_used":False,"device_runtime_verified":False})
    driver=original_driver(command_raw,toolchain,stage,pth,export_path);write_json(pth/"driver.json",driver)
    # The stock metadata projects actual direct providers (libdl/pthread are not
    # separate stock load commands). This differs from SDK driver implicit
    # reexports, so never label the run a complete SDK-equivalent link.
    # An actual compiler-rt archive, if requested by the real old driver, must
    # be supplied and independently verified; do not substitute a guessed archive.
    runtime_args=[];runtime_receipts=[]
    for name in driver["implicit_compiler_rt_paths"]:
        candidate=pathlib.Path(name)
        if not candidate.is_absolute() or not candidate.is_file() or candidate.is_symlink():
            runtime_receipts.append({"actual_driver_argument":name,"admitted":False,"reason":"not a pinned actual extracted archive; no replacement"});continue
        tr=pathlib.Path(toolchain["root"]).resolve()
        if not candidate.resolve().is_relative_to(tr):
            runtime_receipts.append({"actual_driver_argument":name,"admitted":False,"reason":"outside pinned old toolchain; no replacement"});continue
        # Actual pinned compiler-rt archive only; reject unsupported Mach-O members.
        rel=candidate.relative_to(tr).as_posix()
        with zipfile.ZipFile(toolchain["archive_path"]) as zz:
            require(rel in zz.namelist(),"actual requested runtime absent from verified pinned ZIP")
            with zz.open(rel) as f:zh,zn=a.hash_copy(f)
        require(s.file_hash(candidate)==(zh,zn),"actual compiler-rt archive differs from pinned ZIP")
        with candidate.open("rb") as f:require(f.read(8)==b"!<arch>\n","unsupported old runtime nonregular archive")
        ar=s.checked_tool(toolchain,"llvm-ar")
        listing=subprocess.run([ar,"t",str(candidate)],check=True,capture_output=True,timeout=60).stdout.decode().splitlines()
        require(listing and len(set(listing))==len(listing),"actual compiler-rt archive ambiguous members")
        member_receipts=[]
        for member in listing:
            raw=subprocess.run([ar,"p",str(candidate),member],check=True,capture_output=True,timeout=60).stdout
            require(len(raw)>=32 and struct.unpack_from("<II",raw)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",raw,12)[0]==1,
                    "actual pinned runtime member is not ARM64 MH_OBJECT")
            ncmd,sz=struct.unpack_from("<II",raw,16);off=32;platforms=[]
            require(32+sz<=len(raw),"runtime load commands extent")
            for _ in range(ncmd):
                cmd,ln=struct.unpack_from("<II",raw,off);require(ln>=8 and off+ln<=32+sz,"runtime load command")
                if cmd==0x32:platforms.append(struct.unpack_from("<II",raw,off+8))
                if cmd==0x25:platforms.append((2,struct.unpack_from("<I",raw,off+8)[0]))
                off+=ln
            require(off==32+sz and len(platforms)==1 and platforms[0][0]==2 and platforms[0][1]<=0xf0000,"actual runtime member not device iOS <=15")
            member_receipts.append({"member":member,"bytes":len(raw),"sha256":p.sha(raw),"platform":platforms[0]})
        runtime_args.append(str(candidate))
        runtime_receipts.append({"actual_driver_argument":name,"admitted":True,"archive_sha256":zh,"archive_bytes":zn,"members":member_receipts})
    write_json(pth/"actual-compiler-rt-evidence.json",{"actual_old_driver_paths":driver["implicit_compiler_rt_paths"],
              "receipts":runtime_receipts,"missing_not_replaced":any(not r["admitted"] for r in runtime_receipts),
              "sdk_equivalence_verified":False})
    arc=s.reconstruct_archives(stage,g,admitted,toolchain,authorized=True);write_json(pth/"archive-receipt.json",arc)
    s.verify_archive_receipt(stage,g,admitted,arc,ar=s.checked_tool(toolchain,"llvm-ar"))
    old=s.response_bytes(g)
    (pth/"original.rsp").write_bytes(old)
    require(COMPUTE in g["flat"],"test-only compute classification mismatch")
    all_rows=old.decode().splitlines();require(all_rows.count(COMPUTE)==1,"compute slot is not direct exact original RSP")
    production="\n".join(v for v in all_rows if v!=COMPUTE).encode()+ (b"\n" if old.endswith(b"\n") else b"")
    (pth/"production-without-compute-test.rsp").write_bytes(production)
    ld=s.checked_tool(toolchain,"ld64.lld")
    reports=[]
    for label,rsp in [("original-test-inclusive","original.rsp"),("production-without-compute-test","production-without-compute-test.rsp")]:
        output=pth/(label+".dylib");map_path=pth/(label+".map")
        require(not output.exists() and not map_path.exists(),"old link output already exists")
        # Preserve relative original filelist order; support objects explicitly
        # follow original entries, then actual old observed provider load order.
        args=[ld,"--error-limit=0","-dylib","-arch","arm64","-platform_version","ios","15.0","15.0","-install_name","@rpath/Flutter.framework/Flutter",
              "-application_extension","-dead_strip","-unexported_symbols_list",str(pathlib.Path(export_path).resolve()),
              "-undefined","error","-filelist",str(pth/rsp),"-why_load","-map",str(map_path),"-o",str(output)]+[str(f.resolve()) for _,f in support]+ifaces+runtime_args
        require("-flat_namespace" not in args and "dynamic_lookup" not in args and "-U" not in args and "-all_load" not in args,"unresolved coercion forbidden")
        result=subprocess.run(args,cwd=stage,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=600,check=False)
        (pth/(label+".stdout")).write_bytes(result.stdout);(pth/(label+".stderr")).write_bytes(result.stderr)
        success=result.returncode==0
        result_row={"profile":label,"exit":result.returncode,"argv":args,"rsp_sha256":s.file_hash(pth/rsp)[0],
                    "strict_undefined_error_link":success,"framework_created":False,"actual_sdk_used":False,
                    "system_provider_runtime_verified":False,"device_runtime_verified":False,
                    "alternate_companions": [t for t,_ in support], "compiler_rt_missing":any(not r["admitted"] for r in runtime_receipts)}
        if success:
            # Validate output type, platform/minimum and install ID; still diagnostic.
            with output.open("rb") as f:
                hdr=f.read(32);magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack("<8I",hdr)
                require((magic,cpu,typ)==(0xfeedfacf,0x0100000c,6),"strict output not ARM64 MH_DYLIB")
                require(0<sz<=a.MAX_METADATA and sz<=output.stat().st_size-32,"dylib load commands extent")
                lc=f.read(sz)
            off=0;platform=[];ids=[]
            for _ in range(ncmd):
                cmd,n=struct.unpack_from("<II",lc,off);require(n>=8 and off+n<=sz,"dylib load command extent")
                if cmd==0x32:platform.append(struct.unpack_from("<II",lc,off+8))
                if cmd==0xd:
                    idx=struct.unpack_from("<I",lc,off+8)[0];require(24<=idx<n,"LC_ID_DYLIB name extent")
                    ids.append(lc[off+idx:off+n].split(b"\0",1)[0])
                off+=n
            require(off==sz and platform==[(2,0xf0000)] and ids==[b"@rpath/Flutter.framework/Flutter"],"strict output platform or id")
            h,n=s.file_hash(output);result_row.update(diagnostic_dylib_sha256=h,diagnostic_dylib_bytes=n)
        elif output.exists():
            # Do not publish partial failed linker output.
            output.unlink()
        reports.append(result_row);write_json(pth/(label+".json"),result_row)
    write_json(pth/"strict-summary.json",{"engine":p.ENGINE,"reports":reports,"canonical_credit":0,
                 "original_order_verified":True,"test_only_omission_explicit":True,"framework_created":False,"runtime_verified":False})
    return reports
