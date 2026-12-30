#!/usr/bin/env python3
"""Strict genuine Matrix add call and isolated verified ARM64 code segment probe."""
import hashlib,json,pathlib,re,struct,subprocess,sys,platform
mixed,r49,r19,tools,out,src,harness=map(pathlib.Path,sys.argv[1:8])
clang=tools/"clang";linker=tools/"ld64.lld"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
a=mixed/"libimpeller_abseil_transitive_mixed_diagnostic.a"
assert sha(a)==json.loads((mixed/"strict-comparison.json").read_text())["mixed_profile_archive_sha256"]
prior=json.loads((mixed/"abseil-transitive-stage-manifest.json").read_text())
assert sha(clang)==prior["compiler_sha256"] and sha(linker)==prior["linker_sha256"]
def runtime(root,name,n):
    m=json.loads((root/"runtime-strict-comparison.json").read_text());a=root/name
    assert sha(a)==m["archive_sha256"]
    assert len([r for r in json.loads((root/"runtime-object-manifest.json").read_text()) if "native_sha256" in r])==n
    return a
b=runtime(r49,"libFlutterLibcxxRuntimeSubset.a",49);c=runtime(r19,"libFlutterLibcxxRuntimeRetry.a",19)
manifest=json.loads((out/"consumer-fixture-manifest.json").read_text())
assert manifest["compiler_sha256"]==sha(clang)
f=out/"fixture-native/matrix_add.o";assert sha(f)==manifest["fixtures"][0]["native_sha256"]
archives=[a,b,c]
report={"archive_sha256":{p.name:sha(p) for p in archives},"fixture_sha256":sha(f),"compiler_sha256":sha(clang),"linker_sha256":sha(linker),"links":[]}
success=None
for mode in ("normal","dead-strip"):
    dylib=out/(mode+".dylib")
    cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load",str(f),*map(str,archives)]
    if mode=="dead-strip":cmd+=["-dead_strip","-exported_symbol","_impeller_matrix_add_probe"]
    cmd+=["-o",str(dylib)]
    q=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
    log=q.stdout+q.stderr
    (out/(mode+".log")).write_text(log);(out/(mode+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
    undefined=set(re.findall(r"undefined symbol: (.+)",log))
    row={"mode":mode,"exit":q.returncode,"undefined":sorted(undefined)}
    report["links"].append(row)
    print("MATRIX_ADD_STRICT",mode,"EXIT",q.returncode,"UNDEFINED",sorted(undefined),flush=True)
    (out/"matrix-code-proof.json").write_text(json.dumps(report,indent=2)+"\n")
    if q.returncode==0:
        assert not undefined
        success=dylib
    else:assert undefined,log
if success is None:
    print("NO_STRICT_LINK_NO_EXECUTION")
    sys.exit(1)
# Only the actual linked machine code is eligible, after conservative verification.
try:
    data=success.read_bytes()
    assert struct.unpack_from("<II",data)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",data,12)[0]==6
    assert not subprocess.check_output([str(tools/"llvm-nm"),"--undefined-only",str(success)],text=True).strip()
    off=32;platforms=set();text=None;symtab=None
    for _ in range(struct.unpack_from("<I",data,16)[0]):
        cmd,n=struct.unpack_from("<II",data,off);assert n>=8 and off+n<=len(data)
        if cmd==0x32:platforms.add(struct.unpack_from("<I",data,off+8)[0])
        if cmd in (0xc,0x18,0x80000018,0x8000001f,0x80000023,0x20):raise AssertionError("External dylib command")
        if cmd in (0x22,0x80000022):
            rebase_off,rebase_size,bind_off,bind_size,weak_off,weak_size,lazy_off,lazy_size=struct.unpack_from("<8I",data,off+8)
            assert not (rebase_size or bind_size or weak_size or lazy_size),"Dyld bindings/rebase present"
        if cmd in (0x80000034,0x29):assert struct.unpack_from("<I",data,off+12)[0]==0,"Nonempty fixups or data in code"
        if cmd==2:symtab=struct.unpack_from("<IIII",data,off+8)
        if cmd==0x19:
            nsect=struct.unpack_from("<I",data,off+64)[0]
            for i in range(nsect):
                pos=off+72+80*i
                sect,seg,addr,size,fo,align,reloff,nreloc,flags=struct.unpack_from("<16s16sQQIIIII",data,pos)
                assert nreloc==0,"Linked output retains relocation"
                sect=sect.rstrip(b"\0");seg=seg.rstrip(b"\0")
                if seg==b"__TEXT" and sect==b"__text":text=(addr,size,fo)
                if sect in (b"__stubs",b"__stub_helper",b"__la_symbol_ptr",b"__got") and size:raise AssertionError("External call/data stub")
        off+=n
    assert platforms=={2} and text and symtab
    addr,size,fo=text;assert size>0 and size%4==0 and fo+size<=len(data)
    code=data[fo:fo+size]
    so,ns,stroff,ss=symtab;entry=None
    for i in range(ns):
        idx,typ,sect,desc,value=struct.unpack_from("<IBBHQ",data,so+16*i)
        if not idx:continue
        end=data.find(b"\0",stroff+idx,stroff+ss)
        if data[stroff+idx:end]==b"_impeller_matrix_add_probe" and (typ&0x0e)==0x0e:entry=value-addr
    assert entry is not None and 0<=entry<size and entry%4==0
    # Conservatively prove the raw text contains no PC-relative data,
    # external branches, system calls, indirect calls or branch registers.
    def sign(x,b):return x-(1<<b) if x&(1<<(b-1)) else x
    branches=[]
    for pos in range(0,size,4):
        w=struct.unpack_from("<I",code,pos)[0]
        target=None
        if (w&0x7c000000)==0x14000000:target=pos+4*sign(w&0x03ffffff,26)
        elif (w&0xff000010)==0x54000000:target=pos+4*sign((w>>5)&0x7ffff,19)
        elif (w&0x7e000000)==0x34000000:target=pos+4*sign((w>>5)&0x7ffff,19)
        elif (w&0x7e000000)==0x36000000:target=pos+4*sign((w>>5)&0x3fff,14)
        if target is not None:
            assert 0<=target<size and target%4==0,(pos,target)
            branches.append((pos,target))
        assert (w&0x1f000000)!=0x10000000,("ADR/ADRP",pos,hex(w))
        assert (w&0x3b000000)!=0x18000000,("literal load",pos,hex(w))
        assert (w&0xff000000)!=0xd4000000,("system exception",pos,hex(w))
        if (w&0xfe000000)==0xd6000000:assert w==0xd65f03c0,("indirect branch",pos,hex(w))
        assert w!=0,("zero instruction",pos)
    raw=out/"isolated-arm64-text.bin";raw.write_bytes(code)
    disasm=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--disassemble",str(success)],text=True)
    (out/"matrix-linked-disassembly.txt").write_text(disasm)
    report["code_proof"]={"linked_dylib_sha256":sha(success),"text_sha256":sha(raw),"text_size":size,"entry_offset":entry,"internal_direct_branches":branches,"no_external_relocations_imports_pc_relative_data":True}
    print("ISOLATED_ARM64_TEXT_PROOF",size,"ENTRY",entry,"BRANCHES",len(branches),"SHA",sha(raw),flush=True)
except (AssertionError,struct.error,subprocess.CalledProcessError) as e:
    report["code_proof"]={"failed":str(e)}
    print("NO_EXECUTION_CODE_PROOF_FAILED",repr(e))
    (out/"matrix-code-proof.json").write_text(json.dumps(report,indent=2)+"\n")
    sys.exit(1)
if platform.machine()=="aarch64":
    exe=out/"host-matrix-harness"
    cmd=[str(tools/"clang++"),"-std=c++20","-O2","-I",str(src/"flutter"),"-I",str(src),str(harness),"-o",str(exe)]
    (out/"host-harness-command.json").write_text(json.dumps(cmd,indent=2)+"\n")
    q=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
    (out/"host-harness-build.log").write_text(q.stdout+q.stderr)
    if q.returncode:
        report["host_execution"]={"compile_exit":q.returncode,"diagnostic":q.stderr}
        (out/"matrix-code-proof.json").write_text(json.dumps(report,indent=2)+"\n")
        print("HOST_HARNESS_COMPILE_FAILED",q.stderr)
        sys.exit(1)
    q=subprocess.run([str(exe.resolve()),str(raw.resolve()),str(entry)],text=True,capture_output=True,timeout=30)
    report["host_execution"]={"exit":q.returncode,"stdout":q.stdout,"stderr":q.stderr}
    (out/"host-execution.log").write_text(q.stdout+q.stderr)
    print(q.stdout+q.stderr)
    (out/"matrix-code-proof.json").write_text(json.dumps(report,indent=2)+"\n")
    assert q.returncode==0 and "ACTUAL_EXTRACTED_ARM64_MATRIX_ADD_PASS 4096 CASES 256" in q.stdout
else:
    report["host_execution"]={"not_executed":"x86 host, raw ARM64 text verified only"}
    (out/"matrix-code-proof.json").write_text(json.dumps(report,indent=2)+"\n")
