#!/usr/bin/env python3
"""Independent artifact-only Mach-O readback; no compiler, SDK or link."""
import hashlib, json, pathlib, struct, sys, zipfile
oldz, newz, out=map(pathlib.Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def open_zip(p,size,digest):
    b=p.read_bytes()
    assert len(b)==size and sha(b)==digest
    z=zipfile.ZipFile(p)
    assert z.testzip() is None
    return z
with open_zip(oldz,4154614,"2e057dac7a18128128d77167363d810cad48f166712aa143a123116b921ccf7a") as old, open_zip(newz,17266,"f919b0f0f7e8241eb111dad0438d46e715313fafc15e19d9f992cece72433273") as new:
    a=old.read("FlutterConnectionCollection.o")
    b=new.read("FlutterConnectionCollection.o")
    assert sha(a)=="2f485f4e1f65ac7252c0e7842ea3c99f21429dd2001762e799183d5b3116ebdf"
    assert len(b)==8800 and sha(b)=="dfa3458610dcc136a072963f4b2ac2b8ca00971d0790fbba3571fafab2a34ecd"
    assert old.read("ConnectionCollection.swift")==new.read("ConnectionCollection.swift")
    assert old.read("FlutterConnectionCollection.h")==new.read("FlutterConnectionCollection.h")
    assert old.read("FlutterConnectionCollection.m")==new.read("FlutterConnectionCollection.m")
    assert sha(new.read("FlutterConnectionCollection.candidate.m"))=="1bcc0ed1ffbeae35992b98284bc0d7fa14c8d5adedb4af67fb5dfb3810606ed2"
    traces={n:new.read(n).splitlines() for n in ("old.trace","swift.trace","candidate.trace")}
    assert len(traces["swift.trace"])==len(traces["old.trace"])==len(traces["candidate.trace"])==56
    assert traces["swift.trace"]==traces["candidate.trace"]
    differing=[{"reference":a0.decode(),"old":b0.decode()} for a0,b0 in zip(traces["swift.trace"],traces["old.trace"]) if a0!=b0]
    assert len(differing)==10
    assert {x["reference"].split("|")[1] for x in differing}=={"nfc-first","nfd-first","hangul","combining-order","embedded-nul"}
    for n in ("FlutterConnectionCollection.o","FlutterConnectionCollection.candidate.m","FlutterConnectionCollection.h","ConnectionCollection.swift","LICENSE","swift.trace","candidate.trace","old.trace","baseline.diff","operations.json","swift-host-version.txt","ConnectionCollection.load-commands.txt","ConnectionCollection.objc-metadata.txt","ConnectionCollection.symbols.txt"):
        (out/n).write_bytes(new.read(n))

def inspect(b):
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    pos=32; sections=[]; platforms=[]; table=None
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,size=struct.unpack_from("<II",b,pos)
        assert size>=8 and pos+size<=len(b)
        if cmd==0x32: platforms.append(struct.unpack_from("<II",b,pos+8))
        elif cmd==0x19:
            for j in range(struct.unpack_from("<I",b,pos+64)[0]):
                n,sg,addr,sz,o,align,ro,nr,flags,*_=struct.unpack_from("<16s16sQQIIIIIIII",b,pos+72+80*j)
                assert o+sz<=len(b) and ro+8*nr<=len(b)
                sections.append({"name":n.rstrip(b"\0").decode(),"addr":addr,"size":sz,"offset":o,"reloff":ro,"nreloc":nr})
        elif cmd==2:
            table=struct.unpack_from("<IIII",b,pos+8)
        pos+=size
    assert platforms==[(2,0xf0000)] and table
    so,ns,st,ss=table
    assert so+ns*16<=len(b) and st+ss<=len(b)
    syms=[]
    for i in range(ns):
        ni,nt,se,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
        assert ni<ss
        name=b[st+ni:b.index(b"\0",st+ni,st+ss)].decode()
        syms.append({"name":name,"type":nt,"section":se,"desc":desc,"value":val})
    external_undefined={s["name"]:s["desc"] for s in syms if not(s["type"]&0xe0) and s["type"]&1 and not s["type"]&0x0e}
    external_defined={s["name"]:s["desc"] for s in syms if not(s["type"]&0xe0) and s["type"]&1 and s["type"]&0x0e}
    def relocation(s,ra):
        found=[rw for a,rw in [struct.unpack_from("<iI",b,s["reloff"]+8*j) for j in range(s["nreloc"])] if a==ra]
        assert len(found)==1
        rw=found[0]
        assert not (rw>>24)&1 and (rw>>25)&3==3 and (rw>>27)&1 and (rw>>28)==0
        ix=rw&0xffffff
        sym=syms[ix]
        section=sections[sym["section"]-1]
        val=struct.unpack_from("<Q",b,s["offset"]+ra)[0]
        off=section["offset"]+sym["value"]-section["addr"]+val
        assert section["offset"]<=off<section["offset"]+section["size"]
        return sym,section,off
    def cstring(section,off):
        return b[off:b.index(b"\0",off,section["offset"]+section["size"])].decode()
    methods={}
    for sym in syms:
        n=sym["name"]
        if "METHODS_FlutterConnectionCollection" not in n:continue
        s=sections[sym["section"]-1]; ro=sym["value"]-s["addr"]
        entsize,count=struct.unpack_from("<II",b,s["offset"]+ro)
        assert entsize==24
        for j in range(count):
            a=ro+8+j*entsize
            name,meth,ofs=relocation(s,a)
            selector=cstring(meth,ofs)
            assert meth["name"]=="__objc_methname"
            _,typ,ofs=relocation(s,a+8)
            assert typ["name"]=="__objc_methtype"
            encoding=cstring(typ,ofs)
            imp,text,ofs=relocation(s,a+16)
            assert text["name"]=="__text"
            methods[imp["name"]]={"selector":selector,"type_encoding":encoding}
    sel=next(s for s in sections if s["name"]=="__objc_selrefs")
    refs={}
    for ra,rw in [struct.unpack_from("<iI",b,sel["reloff"]+8*j) for j in range(sel["nreloc"])]:
        sy,sec,ofs=relocation(sel,ra)
        assert sec["name"]=="__objc_methname"
        refs[cstring(sec,ofs)]={"selector_ref_offset":ra,"relocated_symbol":sy["name"],"methname_section":sec["name"]}
    return {"native_sha256":sha(b),"native_bytes":len(b),"platform":2,"minimum":"15.0.0","external_undefined":external_undefined,"external_defined":external_defined,"methods":methods,"selector_refs":refs}

previous,current=map(inspect,(a,b))
assert current["methods"]==previous["methods"]
required={
  "-[FlutterConnectionCollection init]": {"selector":"init","type_encoding":"@16@0:8"},
  "-[FlutterConnectionCollection acquireConnectionForChannel:]":{"selector":"acquireConnectionForChannel:","type_encoding":"q24@0:8@16"},
  "-[FlutterConnectionCollection cleanupConnectionWithID:]":{"selector":"cleanupConnectionWithID:","type_encoding":"@24@0:8q16"},
  "+[FlutterConnectionCollection makeErrorConnectionWithErrorCode:]":{"selector":"makeErrorConnectionWithErrorCode:","type_encoding":"q24@0:8q16"},
}
assert all(current["methods"][k]==v for k,v in required.items())
assert {"_OBJC_CLASS_$_FlutterConnectionCollection","_OBJC_METACLASS_$_FlutterConnectionCollection"}<=current["external_defined"].keys()
assert current["external_undefined"]=={k:v for k,v in previous["external_undefined"].items() if k!="_memset"}
assert set(current["external_defined"])-set(previous["external_defined"])=={"_OBJC_IVAR_$_FlutterConnectionCollection._originalSpellings"}
assert "precomposedStringWithCanonicalMapping" in current["selector_refs"]
assert "precomposedStringWithCanonicalMapping" not in previous["selector_refs"]
result={"engine":"95122026668d749d712dbdb069255e7385e5029f","target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/ConnectionCollection.o","artifact_only":True,"host_parity_trace_rows":56,"host_prior_mismatches":differing,"host_original_swift":"6.4.3, @objc annotations removed only","prior_artifact":18326316277,"native_producer_artifact":18378962562,"host_producer_artifact":18377969563,"previous":previous,"candidate":current,"removed_undefined":["_memset"],"new_undefined":[],"source_sha256":"1bcc0ed1ffbeae35992b98284bc0d7fa14c8d5adedb4af67fb5dfb3810606ed2","canonical_credit":0,"physical_device_verified":False}
(out/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
print("ACTUAL_NATIVE_METHOD_TYPE_AND_SELECTOR_RELOCATION_PARITY",json.dumps({"old_mismatch":10,"candidate_rows_match":56,"native_sha256":current["native_sha256"],"new_undefined":[],"method_count":len(current["methods"]),"actual_normalization_selector":current["selector_refs"]["precomposedStringWithCanonicalMapping"]}),flush=True)
