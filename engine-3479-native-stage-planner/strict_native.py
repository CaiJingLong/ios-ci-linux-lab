#!/usr/bin/env python3
"""Prepare the six exact old archives and a strict native command; NEVER run a linker."""
import collections
import hashlib
import json
import os
import pathlib
import posixpath
import stat
import subprocess
import tempfile
import zipfile

import admission as a
import planner as p

CLANG_REV = "80743bd43fd5b38fedc503308e7a652e23d3ec93"
CLANG_ZIP = "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09"
CLANG_BIN = "a50ded9e62bb90048748f46106e31bf57f3e5262c5ab93134db9d8f082e89c4b"
EXPORT_LIST = "c91e6574491b8b45f003e85a18f201b4ad3df976b4294fd609295a5df67b1a11"
EXPORT_LIST_BLOB = "4f97de7e8bb6f4100432b4dd79a084ed75206fd4"
EXPORT_LIST_REV = "a4dda1589d37a7e4b4f7a81ebad01b1083f2e726"
TOOL_NAMES = ("clang","llvm-ar","llvm-ranlib","ld64.lld")
FRAMEWORKS = ("AudioToolbox","CoreMedia","CoreVideo","IOSurface","QuartzCore","WebKit","UIKit",
              "Foundation","CoreFoundation","ImageIO","MobileCoreServices","CoreGraphics","CoreText",
              "Metal","MetalPerformanceShaders","Security","CoreServices")
ORIGINAL_PROVIDER_ORDER = ("libdl","libpthread")+tuple("framework:"+x for x in FRAMEWORKS)

class PreparationError(p.PlanError):
    pass

def require(ok,msg):
    if not ok:
        raise PreparationError(msg)

def file_hash(path):
    path=pathlib.Path(path)
    require(path.is_file() and not path.is_symlink(),"expected regular file: "+str(path))
    h=hashlib.sha256();n=0
    with path.open("rb") as f:
        while b:=f.read(a.CHUNK):h.update(b);n+=len(b)
    return h.hexdigest(),n

def checked_local(root,relative):
    root=pathlib.Path(root).resolve(strict=True)
    path=root/p.path(relative)
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
            "unsafe or unavailable local stage/evidence path: "+relative)
    return path

def exact_graph(g):
    require(g["rsp_sha256"]==p.GRAPH_HASHES["libFlutter.dylib.rsp.exact-in_newline"]
            and g["expanded_sha256"]==p.EXPANDED_HASH
            and g["link_command_sha256"]==p.GRAPH_HASHES["link-command.txt"]
            and len(g["flat"])==3070 and len(g["ordered"])==2998
            and [e["path"] for e in g["ordered"] if e["kind"]=="archive"]==list(p.ARCHIVES),
            "not the exact old production graph")

def verify_toolchain(zip_path,root,*,expected_zip=CLANG_ZIP,expected_clang=CLANG_BIN):
    """Verify actual selected tool bytes from the exact old ZIP. Alternate pins only fixture-level."""
    zip_path=pathlib.Path(zip_path);root=pathlib.Path(root)
    require(root.is_dir() and not root.is_symlink(),"unsafe extracted toolchain root")
    root=root.resolve(strict=True)
    h,n=file_hash(zip_path)
    require(h==p.digest(expected_zip),"pinned Clang ZIP SHA mismatch")
    result={}
    with zipfile.ZipFile(zip_path,"r") as z:
        names=z.namelist();require(len(names)==len(set(names)),"duplicate toolchain ZIP entry")
        def resolve(member,seen):
            member=p.path(member)
            require(member.startswith("bin/") and member not in seen and len(seen)<8,"unsafe toolchain link chain")
            try:info=z.getinfo(member)
            except KeyError as ex:raise PreparationError("missing pinned tool member: "+member) from ex
            require(not info.is_dir() and not(info.flag_bits&1),"invalid tool ZIP member")
            full=root/member;mode=(info.external_attr>>16)&0xffff
            if stat.S_ISLNK(mode):
                with z.open(info) as f:raw=f.read(4097)
                require(len(raw)==info.file_size and len(raw)<=4096,"toolchain symlink size")
                target=raw.decode("utf-8","strict")
                require(full.is_symlink() and os.readlink(full)==target,"extracted tool symlink mismatch")
                target=p.path(target)
                nested=posixpath.join(posixpath.dirname(member),target)
                return resolve(nested,seen+[member])
            require(stat.S_IFMT(mode) in (0,stat.S_IFREG),"tool member not regular")
            require(full.is_file() and not full.is_symlink() and full.resolve().is_relative_to(root),
                    "extracted executable not regular inside verified root")
            with z.open(info) as src:reference,size=a.hash_copy(src,expected_bytes=info.file_size)
            actual,actual_size=file_hash(full)
            require((actual,actual_size)==(reference,size) and os.access(full,os.X_OK),"extracted tool bytes/execute mismatch")
            return full,actual,actual_size
        for name in TOOL_NAMES:
            alias=root/"bin"/name
            real,hsh,size=resolve("bin/"+name,[])
            # Invoke alias, not the resolved binary: LLVM uses argv[0] mode dispatch.
            require(alias.resolve(strict=True)==real.resolve(strict=True),"tool alias mismatch")
            result[name]={"alias":str(alias),"real":str(real),"sha256":hsh,"bytes":size}
    require(result["clang"]["sha256"]==p.digest(expected_clang),"older Clang executable SHA mismatch")
    return {"production_pin_verified":expected_zip==CLANG_ZIP and expected_clang==CLANG_BIN,
            "archive_path":str(zip_path.resolve(strict=True)),"root":str(root),"archive_sha256":h,"archive_bytes":n,"clang_revision":CLANG_REV,"tools":result}

def revalidate_toolchain(attested):
    require(attested.get("production_pin_verified") is True,"actual pinned toolchain required")
    fresh=verify_toolchain(attested["archive_path"],attested["root"])
    require(fresh==attested,"pinned toolchain attestation differs from actual archive/extraction")
    return fresh

def checked_tool(attested,name):
    require(attested.get("production_pin_verified") is True and attested.get("archive_sha256")==CLANG_ZIP
            and attested.get("clang_revision")==CLANG_REV,"actual pinned toolchain required")
    row=attested["tools"][name];alias=pathlib.Path(row["alias"]);real=pathlib.Path(row["real"])
    require(alias.resolve(strict=True)==real.resolve(strict=True),"tool alias changed")
    require(file_hash(real)==(row["sha256"],row["bytes"]) and os.access(real,os.X_OK),"pinned executable changed")
    if name=="clang":
        require(row["sha256"]==CLANG_BIN,"wrong older Clang executable")
    return str(alias)

def verify_admitted_stage(stage,g,manifest,*,with_archives=False):
    stage=pathlib.Path(stage)
    require(stage.is_dir() and not stage.is_symlink(),"unsafe stage root")
    require(manifest["engine"]==p.ENGINE and manifest["graph_artifact_id"]==p.GRAPH_ARTIFACT
            and manifest["native_payload_admission_verified"] is True
            and manifest["raw_objects_materialized"]==0 and manifest["raw_lto_link_verified"] is False
            and manifest["link_permitted"] is False and manifest["strict_link_verified"] is False
            and manifest["archive_created"] is False
            and manifest["original_rsp_sha256"]==g["rsp_sha256"]
            and manifest["expanded_order_sha256"]==g["expanded_sha256"],"not a verified native-only admission stage")
    rows=manifest["ordered_native_receipts"]
    require([r["target"] for r in rows]==g["flat"] and len(rows)==len(set(g["flat"]))
            and manifest["native_objects_admitted"]==len(rows),"admission slot/order/count mismatch")
    result={}
    for r in rows:
        t=p.path(r["target"],target=True)
        require(r["raw_credited"] is False and t not in result,"raw or duplicate admitted native identity")
        f=checked_local(stage,t)
        require(file_hash(f)==(p.digest(r["native_sha256"]),p.positive(r["native_bytes"],"native bytes")),
                "native stage object SHA/size changed: "+t)
        require(a.verify_macho(f)==r["macho"],"native stage Mach-O evidence changed: "+t)
        result[t]=r
    require(sum(r["native_bytes"] for r in rows)==manifest["native_bytes_admitted"],"admission byte sum mismatch")
    expected=set(g["flat"])
    if with_archives:expected.update(e["path"] for e in g["ordered"] if e["kind"]=="archive")
    actual=set()
    for f in stage.rglob("*"):
        require(not f.is_symlink(),"unexpected symlink in stage")
        if f.is_file():actual.add(f.relative_to(stage).as_posix())
        else:require(f.is_dir(),"special file in stage")
    require(actual==expected,"stage contains missing or unexpected file")
    graph_archives=[x for x in g["ordered"] if x["kind"]=="archive"]
    instructions=manifest["archive_reconstruction_instructions"]
    require([x["path"] for x in instructions]==[x["path"] for x in graph_archives],"archive instruction order changed")
    for entry,ins in zip(graph_archives,instructions):
        require(ins["archive_created"] is False and ins["reconstruct_exact_order_only"] is True,
                "admission is instructions, not archive creation")
        want=[{"target":t,"basename":pathlib.PurePosixPath(t).name,
               "native_sha256":result[t]["native_sha256"],"native_bytes":result[t]["native_bytes"]}
              for t in entry["members"]]
        require(ins["members"]==want and len({m["basename"] for m in want})==len(want),
                "archive member instructions differ from original ordered graph")
    return result

def reconstruction_plan(stage,g,admitted):
    verify_admitted_stage(stage,g,admitted)
    rows=[]
    for arow in admitted["archive_reconstruction_instructions"]:
        members=arow["members"]
        command=["llvm-ar","rcD","<private-fresh-archive>"]+[m["target"] for m in members]
        rows.append({"path":arow["path"],"members":members,"ar_argv_template":command,
                     "ranlib_argv_template":["llvm-ranlib","-D","<private-fresh-archive>"],
                     "listing_expected":[m["basename"] for m in members],
                     "readback_argv_templates":[["llvm-ar","p","<private-fresh-archive>",m["basename"]] for m in members]})
    return {"archive_count":len(rows),"archive_order":rows,"verify_after_build":True,
            "archive_created":False,"link_permitted":False}

def verify_archive_listing(listing,expected):
    actual=listing.decode("utf-8","strict").splitlines()
    require(actual==expected,"archive actual member order/list differs")
    return actual

def verify_member_receipt(actual_sha,actual_bytes,member):
    require(actual_sha==member["native_sha256"] and actual_bytes==member["native_bytes"],
            "archive readback member mismatch: "+member["target"])

def actual_archive_readback(ar,archive,stage,members):
    with archive.open("rb") as f:
        require(f.read(8)==b"!<arch>\n","not a regular (non-thin) archive")
    listing=subprocess.run([ar,"t",str(archive)],cwd=stage,check=True,timeout=60,capture_output=True).stdout
    verify_archive_listing(listing,[m["basename"] for m in members])
    member_receipts=[]
    for m in members:
        proc=subprocess.Popen([ar,"p",str(archive),m["basename"]],cwd=stage,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            h,n=a.hash_copy(proc.stdout,expected_bytes=m["native_bytes"],cap=m["native_bytes"])
            require(proc.wait(timeout=60)==0,"archive member readback failed")
            verify_member_receipt(h,n,m)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            proc.stdout.close()
        member_receipts.append(dict(m))
    return member_receipts

def reconstruct_archives(stage,g,admitted,toolchain,*,authorized=False):
    """For a later authorized real runner ONLY. No link. No destructive change to existing artifacts."""
    require(authorized is True,"archive creation is not authorized")
    exact_graph(g)
    toolchain=revalidate_toolchain(toolchain)
    ar=checked_tool(toolchain,"llvm-ar");ranlib=checked_tool(toolchain,"llvm-ranlib")
    plan=reconstruction_plan(stage,g,admitted)
    stage=pathlib.Path(stage).resolve(strict=True)
    created=[];receipts=[]
    try:
        for ins in plan["archive_order"]:
            dest=stage/p.path(ins["path"],archive=True)
            require(not dest.exists() and not dest.is_symlink(),"archive destination already exists")
            dest.parent.mkdir(parents=True,exist_ok=True)
            require(dest.parent.resolve().is_relative_to(stage),"archive destination escapes stage")
            with tempfile.TemporaryDirectory(prefix="ar-",dir=dest.parent) as temp:
                archive=pathlib.Path(temp)/dest.name
                argv=[ar,"rcD",str(archive)]+[m["target"] for m in ins["members"]]
                subprocess.run(argv,cwd=stage,check=True,timeout=120,capture_output=True)
                subprocess.run([ranlib,"-D",str(archive)],cwd=stage,check=True,timeout=120,capture_output=True)
                member_receipts=actual_archive_readback(ar,archive,stage,ins["members"])
                h,n=file_hash(archive)
                # Private stage, no overwrite even if destination unexpectedly appears.
                os.link(archive,dest)
                created.append(dest)
                receipts.append({"path":ins["path"],"archive_sha256":h,"archive_bytes":n,
                                 "members":member_receipts,"listing":ins["listing_expected"],
                                 "regular_non_thin":True,"deterministic_flags":["rcD","-D"],
                                 "all_member_readbacks_verified":True})
        verify_admitted_stage(stage,g,admitted,with_archives=True)
    except BaseException:
        for f in reversed(created):f.unlink(missing_ok=True)
        raise
    return {"engine":p.ENGINE,"archive_count":len(receipts),"archives":receipts,
            "all_original_archives_reconstructed":True,"link_permitted":False,"strict_link_verified":False,
            "toolchain_archive_sha256":CLANG_ZIP,"archive_tool_sha256":toolchain["tools"]["llvm-ar"]["sha256"],
            "ranlib_tool_sha256":toolchain["tools"]["llvm-ranlib"]["sha256"]}

def response_bytes(g):
    paths=[p.path(x["path"],archive=x["kind"]=="archive",target=x["kind"]=="object") for x in g["ordered"]]
    body="\n".join(paths).encode("utf-8")
    choices=[v for v in (body,body+b"\n") if p.sha(v)==g["rsp_sha256"]]
    require(len(choices)==1,"exact original response bytes cannot be reconstructed")
    return choices[0]

def verify_archive_receipt(stage,g,admitted,archive_receipt,*,ar):
    verify_admitted_stage(stage,g,admitted,with_archives=True)
    require(archive_receipt["engine"]==p.ENGINE and archive_receipt["all_original_archives_reconstructed"] is True
            and archive_receipt["link_permitted"] is False and archive_receipt["strict_link_verified"] is False
            and archive_receipt["toolchain_archive_sha256"]==CLANG_ZIP,"archive reconstruction receipt missing/unverified")
    rows=archive_receipt["archives"];instructions=admitted["archive_reconstruction_instructions"]
    require(archive_receipt["archive_count"]==len(rows)==len(instructions)
            and [x["path"] for x in rows]==[x["path"] for x in instructions],"archive receipt order/count differs")
    for r,ins in zip(rows,instructions):
        require(r["members"]==ins["members"] and r["listing"]==[m["basename"] for m in ins["members"]]
                and r["regular_non_thin"] is True and r["all_member_readbacks_verified"] is True
                and r["deterministic_flags"]==["rcD","-D"],"archive receipt member proof differs")
        f=checked_local(stage,r["path"])
        require(file_hash(f)==(p.digest(r["archive_sha256"]),p.positive(r["archive_bytes"],"archive bytes")),
                "archive changed after readback")
        with f.open("rb") as h:require(h.read(8)==b"!<arch>\n","archive not regular")
        require(actual_archive_readback(ar,f,stage,ins["members"])==r["members"],"actual archive readback differs from receipt")
    return True

def verify_export_list(path):
    h,n=file_hash(path)
    require(h==EXPORT_LIST and n==479,"original libcxxabi new-delete.exp mismatch")
    data=pathlib.Path(path).read_bytes()
    git=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()
    require(git==EXPORT_LIST_BLOB,"original unexported symbols list git blob mismatch")
    return {"sha256":h,"bytes":n,"git_blob":git,"source_revision":EXPORT_LIST_REV}

def verify_provider_inputs(root,descriptor):
    """No provider is synthesized, inferred, fetched, or trusted from a bare symbol list.
    The evidence files must be supplied by a separately authorized provider investigation.
    Hash checks alone cannot establish licensing or real runtime functionality.
    """
    require(descriptor["mode"] in ("observed-interface-diagnostic","authorized-native-provider-diagnostic"),
            "explicit provider diagnostic mode required")
    require(descriptor["original_link_command_sha256"]==p.GRAPH_HASHES["link-command.txt"],
            "provider receipt original link-command mismatch")
    driver=descriptor["implicit_driver_evidence"]
    # The implicit additions must be derived from actual old pinned clang driver -### evidence.
    evidence=checked_local(root,driver["file"])
    h,n=file_hash(evidence)
    require((h,n)==(p.digest(driver["sha256"]),p.positive(driver["bytes"],"driver evidence bytes"))
            and driver["clang_sha256"]==CLANG_BIN,"missing or wrong implicit old Clang driver receipt")
    require(n<=a.MAX_METADATA,"oversized implicit driver evidence")
    driver_record=p.json_data(evidence.read_bytes())
    require(driver_record.get("schema")=="older-3479-pinned-clang-driver-preview-v1"
            and driver_record.get("engine")==p.ENGINE
            and driver_record.get("graph_link_command_sha256")==p.GRAPH_HASHES["link-command.txt"]
            and driver_record.get("clang_sha256")==CLANG_BIN and driver_record.get("actual_driver_exit")==0,
            "driver evidence identity mismatch")
    p.digest(driver_record["raw_driver_output_sha256"],"actual driver output SHA")
    expanded=driver_record["ld64_argv"]
    require(isinstance(expanded,list) and all(isinstance(x,str) for x in expanded) and expanded,
            "invalid actual driver argv evidence")
    forbidden={"-all_load","-flat_namespace","-r","-U","-force_load"}
    require(not(set(expanded)&forbidden),"unsupported driver coercion/unresolved override")
    require(all(i+1<len(expanded) and expanded[i+1]=="error" for i,x in enumerate(expanded) if x=="-undefined"),
            "driver unresolved override is not strict error")
    explicit=[];derived_implicit=[];observed_order=[]
    for i,v in enumerate(expanded):
        if v=="-ldl":explicit.append("libdl");observed_order.append("libdl")
        elif v=="-lpthread":explicit.append("libpthread");observed_order.append("libpthread")
        elif v=="-framework":
            require(i+1<len(expanded),"truncated driver framework")
            explicit.append("framework:"+expanded[i+1]);observed_order.append("framework:"+expanded[i+1])
        elif v in ("-lSystem","-lSystem.B") or pathlib.PurePosixPath(v).name in ("libSystem.tbd","libSystem.B.dylib"):
            derived_implicit.append("libSystem");observed_order.append("libSystem")
        elif pathlib.PurePosixPath(v).name=="libclang_rt.ios.a":derived_implicit.append("compiler-rt");observed_order.append("compiler-rt")
    require(explicit==list(ORIGINAL_PROVIDER_ORDER),"driver original provider order mismatch")
    implicit=descriptor["implicit_provider_order"]
    require(isinstance(implicit,list) and len(implicit)==len(set(implicit)) and "libSystem" in implicit
            and all(x in ("libSystem","compiler-rt") for x in implicit) and implicit==derived_implicit
            and implicit==driver_record.get("implicit_provider_order"),"unsupported/mismatched implicit provider sequence")
    names=list(ORIGINAL_PROVIDER_ORDER)+implicit
    require(observed_order==names,"implicit provider position differs; explicit adapter required")
    rows=descriptor["providers"]
    require([r["logical_name"] for r in rows]==names,"missing, duplicate or reordered original/implicit provider input")
    paths=[];records=[]
    for row in rows:
        require(row["kind"]==descriptor["mode"],"mixed provider evidence mode")
        f=checked_local(root,row["file"])
        h,n=file_hash(f)
        require((h,n)==(p.digest(row["sha256"]),p.positive(row["bytes"],"provider bytes")),"provider file hash/size mismatch")
        ev=checked_local(root,row["evidence_file"])
        eh,en=file_hash(ev)
        require((eh,en)==(p.digest(row["evidence_sha256"]),p.positive(row["evidence_bytes"],"provider evidence bytes")),
                "provider evidence file mismatch")
        require(en<=a.MAX_METADATA,"oversized provider evidence")
        er=p.json_data(ev.read_bytes())
        require(er.get("schema")=="verified-provider-evidence-v1" and er.get("logical_name")==row["logical_name"]
                and er.get("kind")==row["kind"] and er.get("provider_sha256")==h
                and er.get("source_evidence_verified") is True and er.get("not_stock_flutter_engine") is True
                and isinstance(er.get("source_identity"),str) and bool(er["source_identity"]),
                "provider evidence identity/content mismatch")
        require(f!=ev and str(f) not in paths,"ambiguous provider file reuse; no inferred aliases")
        paths.append(str(f))
        records.append({"logical_name":row["logical_name"],"path":str(f),"sha256":h,"bytes":n,
                        "evidence_sha256":eh,"kind":row["kind"]})
    return {"mode":descriptor["mode"],"provider_paths":paths,"providers":records,
            "driver_evidence_sha256":driver["sha256"],"runtime_verified":False}

def strict_argv_template(ld,filelist,exports,providers,output,map_path):
    # Direct native diagnostic, no LTO-specific arguments. Absolute provider files only,
    # no ambient framework/lib search paths and no inferred missing Apple libraries.
    paths=[str(x) for x in (ld,filelist,exports,output,map_path)]+list(providers)
    require(all(pathlib.Path(x).is_absolute() and "\x00" not in x for x in paths),"absolute controlled paths required")
    require(len(providers)==len(set(providers)) and providers,"missing or duplicate provider paths")
    require(len(paths)==len(set(paths)),"strict input/output/provider paths collide")
    return [str(ld),"-dylib","-arch","arm64","-platform_version","ios","15.0","15.0",
            "-install_name","@rpath/Flutter.framework/Flutter","-application_extension","-dead_strip",
            "-unexported_symbols_list",str(exports),"-undefined","error","-filelist",str(filelist),
            "-why_load","-map",str(map_path),"-o",str(output)]+list(providers)

def assemble_strict_native_preview(stage,g,admitted,archive_receipt,toolchain,export_path,
                                   provider_root,provider_descriptor,output_directory):
    """Build exact response and command data, but NEVER execute it or authorize a link."""
    exact_graph(g)
    toolchain=revalidate_toolchain(toolchain)
    ld=checked_tool(toolchain,"ld64.lld")
    require(archive_receipt["archive_tool_sha256"]==toolchain["tools"]["llvm-ar"]["sha256"]
            and archive_receipt["ranlib_tool_sha256"]==toolchain["tools"]["llvm-ranlib"]["sha256"],
            "archive receipt toolchain differs")
    verify_archive_receipt(stage,g,admitted,archive_receipt,ar=checked_tool(toolchain,"llvm-ar"))
    export=verify_export_list(export_path)
    providers=verify_provider_inputs(provider_root,provider_descriptor)
    directory=pathlib.Path(output_directory)
    require(directory.is_dir() and not directory.is_symlink(),"output preview directory unsafe")
    directory=directory.resolve(strict=True)
    require(not directory.is_relative_to(pathlib.Path(stage).resolve(strict=True)),"preview directory must be outside native stage")
    paths={k:directory/name for k,name in (("rsp","libFlutter.dylib.rsp"),("output","libFlutter.dylib"),("map","libFlutter.map"))}
    require(all(not v.exists() and not v.is_symlink() for v in paths.values()),"strict preview output paths already exist")
    raw=response_bytes(g)
    # A response preview is data only. No object output or map is created.
    with paths["rsp"].open("xb") as f:f.write(raw)
    cmd=strict_argv_template(ld,paths["rsp"],pathlib.Path(export_path).resolve(strict=True),providers["provider_paths"],
                             paths["output"],paths["map"])
    return {"engine":p.ENGINE,"mode":providers["mode"],"cwd":str(pathlib.Path(stage).resolve(strict=True)),
            "original_rsp_sha256":p.sha(raw),"rsp_entries":len(g["ordered"]),"response_path":str(paths["rsp"]),
            "unexported_list":export,"provider_receipt":providers,"argv_preview":cmd,
            "native_only":True,"diagnostic_platform_version":["ios","15.0","15.0"],
            "diagnostic_sdk_field_not_actual_sdk":True,"raw_lto_link_verified":False,"link_permitted":False,
            "link_executed":False,"strict_link_verified":False,"framework_created":False,"device_runtime_verified":False}
