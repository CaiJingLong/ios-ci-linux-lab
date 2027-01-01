#!/usr/bin/env python3
"""Reproduce only public app native nlist/provider observations. No execution or binary retention."""
import urllib.request,zipfile,io,hashlib,struct,json,pathlib
receipt=json.loads(pathlib.Path(__file__).with_name("logger-provider-observation.json").read_text())
for r in receipt["records"]:
    archive=urllib.request.urlopen(r["asset_url"],timeout=60).read()
    assert hashlib.sha256(archive).hexdigest()==r["asset_sha256"]
    b=zipfile.ZipFile(io.BytesIO(archive)).read(r["native_member"])
    assert hashlib.sha256(b).hexdigest()==r["native_sha256"]
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    off=32; dylibs=[]; tab=None; plat=[]
    for i in range(struct.unpack_from("<I",b,16)[0]):
        cmd,size=struct.unpack_from("<II",b,off)
        if cmd in (0xc,0x20,0x80000018,0x8000001f,0x80000023):
            st=off+struct.unpack_from("<I",b,off+8)[0]
            dylibs.append(b[st:b.index(b"\0",st,off+size)].decode())
        if cmd==2:tab=struct.unpack_from("<IIII",b,off+8)
        if cmd==0x32:plat.append(struct.unpack_from("<II",b,off+8))
        off+=size
    assert plat==[(2,int(r["min_os"].split(".")[0])<<16)]
    symoff,nsyms,stroff,strsize=tab
    found=[]
    requested={n[0] for n in r["nlist"]}
    for i in range(nsyms):
        idx,ntype,nsect,desc,nval=struct.unpack_from("<IBBHQ",b,symoff+16*i)
        if ntype&0xe0 or ntype&0xe or not ntype&1:continue
        name=b[stroff+idx:b.index(b"\0",stroff+idx,stroff+strsize)].decode(errors="replace")
        if name in requested:
            ordinal=desc>>8
            found.append([name,ordinal,dylibs[ordinal-1] if 0<ordinal<=len(dylibs) else None,bool(desc&0x40)])
    assert sorted(found)==sorted(r["nlist"]),(r["release_tag"],found)
    print(r["release_tag"],found)
