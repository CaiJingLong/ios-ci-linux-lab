#!/usr/bin/env python3
"""Artifact-only audit of an already strictly linked Matrix add dylib."""
import hashlib,json,pathlib,re,struct,subprocess,sys
source,tools,out=map(pathlib.Path,sys.argv[1:4])
out.mkdir(parents=True,exist_ok=True)
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=json.loads((source/"matrix-code-proof.json").read_text())
assert [(r["mode"],r["exit"],r["undefined"]) for r in prior["links"]]==[("normal",1,["___stack_chk_fail","___stack_chk_guard"]),("dead-strip",0,[])]
dylib=source/"dead-strip.dylib";b=dylib.read_bytes()
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from("<I",b,12)[0]==6
assert not subprocess.check_output([str(tools/"llvm-nm"),"--undefined-only",str(dylib)],text=True).strip()
exports=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(dylib)],text=True)
assert {x.split()[0] for x in exports.splitlines() if x.strip()}=={"_impeller_matrix_add_probe"}
(out/"exports.txt").write_text(exports)
disasm=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--disassemble",str(dylib)],text=True)
headers=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--private-headers",str(dylib)],text=True)
(out/"disassembly.txt").write_text(disasm);(out/"load-commands.txt").write_text(headers)
print("ACTUAL_LINKED_DISASSEMBLY\n"+disasm,flush=True)
state={"dylib_sha256":sha(dylib),"compiler_sha256":sha(tools/"clang"),"linker_sha256":sha(tools/"ld64.lld"),"imports":[],"exports":["_impeller_matrix_add_probe"],"fixups":[]}
def publish():
    (out/"matrix-artifact-audit.json").write_text(json.dumps(state,indent=2)+"\n")
try:
    off=32;platforms=set();text=None;symtab=None;segments=0
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
        if cmd==0x32:platforms.add(struct.unpack_from("<I",b,off+8)[0])
        if cmd in (0xc,0x18,0x80000018,0x8000001f,0x80000023,0x20):raise AssertionError("External dylib command")
        if cmd in (0x22,0x80000022):
            fields=struct.unpack_from("<8I",b,off+8)
            assert not any(fields[i] for i in (1,3,5,7)),"Actual dyld rebase/bind present"
        if cmd==0x80000034:
            dataoff,datasize=struct.unpack_from("<II",b,off+8)
            assert dataoff+datasize<=len(b)
            if datasize:
                f=b[dataoff:dataoff+datasize]
                version,starts,imports,symbols,imports_count,imports_format,symbols_format=struct.unpack_from("<7I",f)
                assert version==0 and imports_count==0 and starts+4<=len(f) and imports<=len(f) and symbols<=len(f)
                count=struct.unpack_from("<I",f,starts)[0]
                assert starts+4+4*count<=len(f)
                offsets=list(struct.unpack_from("<"+"I"*count,f,starts+4))
                details={"datasize":datasize,"version":version,"imports_count":imports_count,"segment_count":count,"segment_offsets":offsets,"segments":[]}
                for k,rel in enumerate(offsets):
                    if not rel:continue
                    loc=starts+rel
                    assert loc+22<=len(f)
                    size,page_size,pointer_format,seg_offset,max_valid,page_count=struct.unpack_from("<IHHQIH",f,loc)
                    assert size>=22+2*page_count and loc+size<=len(f)
                    pages=list(struct.unpack_from("<"+"H"*page_count,f,loc+22))
                    details["segments"].append({"index":k,"size":size,"page_count":page_count,"page_starts":pages,"pointer_format":pointer_format,"segment_offset":seg_offset})
                    assert all(x==0xffff for x in pages),"Actual chained page starts present"
                state["fixups"].append(details)
                print("CHAINED_FIXUPS_METADATA",json.dumps(details),flush=True)
        if cmd==0x29:
            dataoff,datasize=struct.unpack_from("<II",b,off+8)
            assert dataoff+datasize<=len(b)
            assert datasize==0,"Actual data-in-code table nonempty"
        if cmd==2:symtab=struct.unpack_from("<IIII",b,off+8)
        if cmd==0x19:
            segments+=1
            nsect=struct.unpack_from("<I",b,off+64)[0]
            for i in range(nsect):
                pos=off+72+80*i
                sect,seg,addr,size,fo,align,reloff,nreloc,flags=struct.unpack_from("<16s16sQQIIIII",b,pos)
                assert nreloc==0,"Linked output retains relocation"
                sect=sect.rstrip(b"\0");seg=seg.rstrip(b"\0")
                if seg==b"__TEXT" and sect==b"__text":text=(addr,size,fo)
                if sect in (b"__stubs",b"__stub_helper",b"__la_symbol_ptr",b"__got") and size:raise AssertionError("External call/data stub")
        off+=n
    assert platforms=={2} and text and symtab
    assert all(x["segment_count"]==segments for x in state["fixups"])
    addr,size,fo=text;assert size>0 and size%4==0 and fo+size<=len(b)
    code=b[fo:fo+size]
    so,ns,stroff,ss=symtab;entry=None
    for i in range(ns):
        idx,typ,sect,desc,value=struct.unpack_from("<IBBHQ",b,so+16*i)
        if not idx:continue
        end=b.find(b"\0",stroff+idx,stroff+ss)
        if b[stroff+idx:end]==b"_impeller_matrix_add_probe" and (typ&0x0e)==0x0e:entry=value-addr
    assert entry is not None and 0<=entry<size and entry%4==0
    def sign(x,b):return x-(1<<b) if x&(1<<(b-1)) else x
    branches=[]
    for pos in range(0,size,4):
        w=struct.unpack_from("<I",code,pos)[0];target=None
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
        if (w&0xff000000)==0xd5000000:assert w==0xd503201f,("system instruction",pos,hex(w))
        if (w&0xfe000000)==0xd6000000:assert w==0xd65f03c0,("indirect branch",pos,hex(w))
        assert w!=0,("zero instruction",pos)
    raw=out/"isolated-arm64-text.bin";raw.write_bytes(code)
    state.update({"text_sha256":sha(raw),"text_size":size,"entry_offset":entry,"internal_direct_branches":branches,"no_external_relocations_imports_pc_relative_data":True,"execution":"Not executed: separate audit phase"})
    print("ISOLATED_ARM64_TEXT_PROOF",size,"ENTRY",entry,"BRANCHES",branches,"SHA",sha(raw),flush=True)
    publish()
except (AssertionError,struct.error,subprocess.CalledProcessError) as e:
    state.update({"proof_failed":str(e),"execution":"Not executed"})
    publish()
    print("NO_EXECUTION_CODE_PROOF_FAILED",repr(e))
    sys.exit(1)
