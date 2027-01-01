#!/usr/bin/env python3
"""Read only source-derived native Mach-O metadata, not SDK files."""
import sys, struct, pathlib, json, hashlib
p=pathlib.Path(sys.argv[1]); dest=pathlib.Path(sys.argv[2]); expected=sys.argv[3]
b=p.read_bytes()
magic,cpu,sub,ft,ncmd,sz,flags,res=struct.unpack_from("<8I",b)
assert magic==0xfeedfacf and cpu==0x0100000c,(hex(magic),hex(cpu))
assert ft==(1 if expected=="object" else 6),(ft,expected)
def version(x):return f"{x>>16}.{(x>>8)&255}.{x&255}"
pos=32;dylibs=[];linker_options=[];platform=None;minos=None;sdk=None;syminfo=None
for i in range(ncmd):
    cmd,n=struct.unpack_from("<II",b,pos)
    assert n>=8 and pos+n<=32+sz,(i,cmd,n)
    segment=b[pos:pos+n]
    if cmd==0x32:
        _,_,platform,mi,sd,nt=struct.unpack_from("<6I",segment)
        minos=version(mi);sdk=version(sd)
    elif cmd==2:
        syminfo=struct.unpack_from("<6I",segment)[2:]
    elif cmd in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
        offset=struct.unpack_from("<I",segment,8)[0]
        name=segment[offset:].split(b"\0",1)[0].decode()
        dylibs.append({"ordinal":len(dylibs)+1,"path":name,"load_command":hex(cmd)})
    elif cmd==0x2d:
        count=struct.unpack_from("<I",segment,8)[0]
        linker_options.append([x.decode() for x in segment[12:].split(b"\0")[:count]])
    pos+=n
assert platform==2 and minos=="15.0.0",(platform,minos)
assert syminfo
symoff,nsyms,stroff,strsize=syminfo
assert symoff+16*nsyms<=len(b) and stroff+strsize<=len(b)
strings=b[stroff:stroff+strsize]
undef=[];defined=[]
for i in range(nsyms):
    strx,typ,sec,desc,value=struct.unpack_from("<IBBHQ",b,symoff+16*i)
    if typ&0xe0 or not typ&1:continue
    assert strx<len(strings)
    name=strings[strx:].split(b"\0",1)[0].decode(errors="replace")
    row={"name":name,"type":hex(typ),"desc":hex(desc),"private_external":bool(typ&0x10),"weak_ref":bool(desc&0x40),"weak_def_or_ref_to_weak":bool(desc&0x80)}
    if typ&0x0e==0:
        if expected=="dylib":
            ordinal=(desc>>8)&255;row["library_ordinal"]=ordinal
            if 1<=ordinal<=len(dylibs):row["library_path"]=dylibs[ordinal-1]["path"]
            else:row["library_path"]=None
        undef.append(row)
    else:defined.append(row)
if expected=="object":
    names={r["name"] for r in defined}
    assert "_OBJC_CLASS_$_FlutterTranslateViewController" in names,names
    assert "_OBJC_METACLASS_$_FlutterTranslateViewController" in names,names
    assert any("SwiftUI" in r["name"] or "Translation" in r["name"] for r in undef),undef
data={"kind":expected,"sha256":hashlib.sha256(b).hexdigest(),"size":len(b),"cpu":hex(cpu),"cpu_subtype":hex(sub),"filetype":ft,"platform":platform,"minos":minos,"sdk":sdk,"flags":hex(flags),"dylibs":dylibs,"linker_options":linker_options,"undefined_external":sorted(undef,key=lambda r:r["name"]),"defined_external":sorted(defined,key=lambda r:r["name"])}
dest.write_text(json.dumps(data,indent=2)+"\n")
print(expected,len(b),data["sha256"],len(defined),len(undef))
