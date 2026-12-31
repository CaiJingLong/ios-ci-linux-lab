import pathlib,sys,urllib.request,io,zipfile,struct,hashlib,json,subprocess,re
work,out,tools=map(pathlib.Path,sys.argv[1:])
url="https://storage.googleapis.com/flutter_infra_release/flutter/95122026668d749d712dbdb069255e7385e5029f/ios-release/artifacts.zip"
size=133043966
class RangeReader(io.RawIOBase):
    def __init__(self):self.pos=0;self.bytes=0
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.pos
    def seek(self,off,whence=0):
        self.pos=off if whence==0 else self.pos+off if whence==1 else size+off
        assert 0<=self.pos<=size
        return self.pos
    def read(self,n=-1):
        if n<0:n=size-self.pos
        n=min(n,size-self.pos)
        if not n:return b""
        a=self.pos;last=a+n-1
        req=urllib.request.Request(url,headers={"Range":f"bytes={a}-{last}"})
        with urllib.request.urlopen(req,timeout=60) as r:
            assert r.status==206 and r.headers.get("Content-Range")==f"bytes {a}-{last}/{size}"
            b=r.read()
        assert len(b)==n
        self.pos+=n;self.bytes+=n
        return b
r=RangeReader()
with zipfile.ZipFile(r) as z:b=z.read("Flutter.xcframework/ios-arm64/Flutter.framework/Flutter")
assert hashlib.sha256(b).hexdigest()=="7edde2cb037cba41063dbcb0713b7c092b06d9e4c75341ac16c8d2e728e31619"
p=work/"verified-official-Flutter";p.write_bytes(b)
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from("<I",b,12)[0]==6
n,sz=struct.unpack_from("<II",b,16);off=32;sections=[];symtab=None;dysym=None;versions=[]
for _ in range(n):
    c,z=struct.unpack_from("<II",b,off)
    assert z and off+z<=32+sz
    if c==0x19:
        seg,nsec= b[off+8:off+24].rstrip(b"\0").decode(),struct.unpack_from("<I",b,off+64)[0]
        for j in range(nsec):
            q=off+72+80*j
            name=b[q:q+16].rstrip(b"\0").decode()
            addr,length,offset,align,reloff,nreloc,flags,res1,res2,res3=struct.unpack_from("<QQIIIIIIII",b,q+32)
            sections.append({"seg":seg,"name":name,"addr":addr,"size":length,"offset":offset,"flags":flags,"res1":res1,"res2":res2})
    elif c==2:symtab=struct.unpack_from("<IIII",b,off+8)
    elif c==0xb:dysym=struct.unpack_from("<"+"I"*18,b,off+8)
    elif c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
    off+=z
assert versions and versions[0][0]==2 and symtab and dysym
so,ns,st,ss=symtab
symbols=[]
for i in range(ns):
    ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+i*16)
    name=b[st+ix:b.index(b"\0",st+ix,st+ss)].decode("utf-8",errors="replace")
    symbols.append((name,typ,sect,desc,val))
# Find actual call sites to the observed severity-specific logging stub.
section=next(x for x in sections if x["seg"]=="__TEXT" and x["name"]=="__text")
stubsecs=[x for x in sections if x["flags"]&255==8]
indirectoff,nindirect=dysym[12:14]
stubs={}
for sec in stubsecs:
    assert sec["res2"]>0
    for i in range(sec["size"]//sec["res2"]):
        j=sec["res1"]+i;assert j<nindirect
        sym=struct.unpack_from("<I",b,indirectoff+4*j)[0]
        if sym&0xc0000000:continue
        stubs[sec["addr"]+i*sec["res2"]]=symbols[sym][0]
targets={a for a,s in stubs.items() if s=="__os_log_error_impl"}
assert targets,[(hex(a),s) for a,s in stubs.items() if "os_log" in s]
calls=[]
for i in range(0,section["size"],4):
    instr=struct.unpack_from("<I",b,section["offset"]+i)[0]
    if instr>>26!=0b100101:continue
    imm=instr&0x3ffffff
    if imm&(1<<25):imm-=1<<26
    pc=section["addr"]+i
    if pc+imm*4 in targets:calls.append(pc)
assert calls
def dis(a,z):
    r=subprocess.run([str(tools/"llvm-objdump"),"--macho","--disassemble","--symbolize-operands",f"--start-address={a:#x}",f"--stop-address={z:#x}",str(p)],capture_output=True,text=True)
    assert r.returncode==0,r.stderr
    return r.stdout
for i,a in enumerate(calls):
    (out/f"log-severity-call-{i}.txt").write_text(dis(max(section["addr"],a-160),a+28))
# Find hoverEvent implementation via local symbols if available, otherwise
# actual ObjC metadata. Never infer an address from name substrings alone.
hover=[(name,val) for name,typ,sect,desc,val in symbols if "FlutterViewController hoverEvent:" in name and val]
if hover:
    for i,(name,a) in enumerate(hover):
        following=sorted({val for _,typ,sect,desc,val in symbols if val>a and val<section["addr"]+section["size"]})
        z=min(a+4096,following[0] if following else a+4096)
        (out/f"hoverEvent-{i}.txt").write_text(dis(a,z))
else:
    q=subprocess.run([str(tools/"llvm-objdump"),"--macho","--objc-meta-data",str(p)],capture_output=True,text=True)
    lines=q.stdout.splitlines();hits=[]
    for i,l in enumerate(lines):
        if "hoverEvent:" in l:hits.extend(lines[max(0,i-5):i+9])
    (out/"hoverEvent-objc-metadata.txt").write_text("\n".join(hits)+"\n")
    # Each method-list record has a selector name then types and IMP.
    for i,l in enumerate(lines):
        if "hoverEvent:" not in l:continue
        for v in lines[i+1:i+6]:
            if "imp" not in v.lower():continue
            vals=[int(x,16) for x in re.findall(r"0x[0-9a-fA-F]+",v)]
            vals=[x for x in vals if section["addr"]<=x<section["addr"]+section["size"]]
            for a in vals:
                hover.append((l.strip(),a))
    for i,(name,a) in enumerate(hover):
        (out/f"hoverEvent-{i}.txt").write_text(dis(a,min(a+3072,section["addr"]+section["size"])))
m={"engine":"95122026668d749d712dbdb069255e7385e5029f","official_url":url,"verified_member_sha256":hashlib.sha256(b).hexdigest(),"range_bytes":r.bytes,"official_archive_total_bytes":size,"mach_o_platform":2,"severity_specific_log_stubs":[hex(a) for a in targets],"actual_bl_call_sites":[hex(a) for a in calls],"hover_method_symbols_or_actual_metadata":[[name,hex(a)] for name,a in hover],"scope":"Only metadata/instruction observations from verified public Flutter binary, no Apple SDK or binary delivered; not a runtime execution."}
(out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
print("OFFICIAL_VIEWCONTROLLER_ABI",json.dumps(m),flush=True)
