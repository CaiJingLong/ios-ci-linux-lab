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

sec=next(x for x in sections if x["seg"]=="__TEXT" and x["name"]=="__text")
base=sec["addr"];end=base+sec["size"]
def vmaddr(a):return any(x["addr"]<=a<x["addr"]+x["size"] for x in sections)
def cstring(a):
 for x in sections:
  if x["addr"]<=a<x["addr"]+x["size"]:
   i=x["offset"]+a-x["addr"];j=b.find(b"\0",i,min(i+1024,len(b)))
   return b[i:j].decode("utf-8","replace") if j>=0 else ""
 return ""
names={"affineWithMatrix:","setIntrinsicContentSize:","updateDisplays","getTransformedPath:matrix:"}
methods=[]
for name,typ,sect,desc,val in symbols:
 if val and base<=val<end and any(n in name for n in names):methods.append(dict(name=name,address=val,source="local-nlist"))
methlist=next((x for x in sections if x["name"]=="__objc_methlist"),None)
selrefs=[x for x in sections if x["name"]=="__objc_selrefs"]
if methlist:
 for i in range(0,methlist["size"]-12,4):
  off=methlist["offset"]+i;a=methlist["addr"]+i;dn,dt,di=struct.unpack_from("<iii",b,off)
  na=a+dn;ta=a+4+dt;imp=a+8+di
  if not (base<=imp<end and imp%4==0):continue
  ns=[cstring(na)]
  for sr in selrefs:
   if sr["addr"]<=na<=sr["addr"]+sr["size"]-8 and na%8==0:
    raw=struct.unpack_from("<Q",b,sr["offset"]+na-sr["addr"])[0]
    ns.extend(cstring(x) for x in (raw,raw&((1<<36)-1),raw&((1<<43)-1)) if vmaddr(x))
  for name in ns:
   if name not in names:continue
   types=cstring(ta)
   if not types or ":" not in types:continue
   methods.append(dict(name=name,address=imp,source="actual-relative-objc-method-metadata",types=types,method_record=a))
methods=list({(m["name"],m["address"]):m for m in methods}.values())
# Actual import stubs and BL call sites.
stubsecs=[x for x in sections if x["flags"]&255==8]
indirectoff,nindirect=dysym[12:14];stubs={}
for x in stubsecs:
 assert x["res2"]>0
 for i in range(x["size"]//x["res2"]):
  j=x["res1"]+i;assert j<nindirect
  sym=struct.unpack_from("<I",b,indirectoff+4*j)[0]
  if sym&0xc0000000:continue
  stubs[x["addr"]+i*x["res2"]]=symbols[sym][0]
targs={a:s for a,s in stubs.items() if any(x in s for x in ("CTFontGetAdvancesForGlyphs","CTFontGetBoundingRectsForGlyphs"))}
calls=[]
for i in range(0,sec["size"],4):
 instr=struct.unpack_from("<I",b,sec["offset"]+i)[0]
 if instr>>26!=0b100101:continue
 imm=instr&0x3ffffff
 if imm&(1<<25):imm-=1<<26
 pc=base+i;tt=pc+imm*4
 if tt in targs:calls.append(dict(addr=pc,stub=tt,symbol=targs[tt]))
# Actual LC_FUNCTION_STARTS.
off=32;starts=[];segbase=0
for _ in range(n):
 cmd,cs=struct.unpack_from("<II",b,off)
 if cmd==0x19 and b[off+8:off+24].rstrip(b"\0")==b"__TEXT":segbase=struct.unpack_from("<Q",b,off+24)[0]
 if cmd==0x26:
  fo,fl=struct.unpack_from("<II",b,off+8);cur=0;v=0;sh=0
  for byte in b[fo:fo+fl]:
   v|=(byte&127)<<sh
   if byte&128:sh+=7;continue
   if not v:break
   cur+=v;starts.append(cur);v=0;sh=0
 off+=cs
starts=[x+segbase for x in starts]
def upper(a,cap=4096):return min(a+cap,next((x for x in starts if x>a),end),end)
ranges=[]
for i,m in enumerate(methods):
 a=m["address"];z=upper(a);f=f"method-{i}.txt"
 ranges.append((a,z,f));m.update(end=z,file=f)
for i,c in enumerate(x for x in calls if "Advances" in x["symbol"]):
 a=c["addr"];f=f"glyph-advance-{i}.txt";ranges.append((max(base,a-100),min(a+320,end),f));c["file"]=f
for i,(name,typ,sect,desc,val) in enumerate(x for x in symbols if x[4] and base<=x[4]<end and ("SkScalerContext_Mac" in x[0] or "MatrixToCGAffineTransform" in x[0])):
 if "generateMetrics" not in name and "MatrixToCGAffineTransform" not in name:continue
 f=f"skia-{i}.txt";ranges.append((val,upper(val),f));methods.append(dict(name=name,address=val,end=upper(val),source="local-nlist",file=f))
files={f:(out/f).open("w") for _,_,f in ranges}
# One actual disassembly; keep only method/call evidence windows.
proc=subprocess.Popen([str(tools/"llvm-objdump"),"--macho","--disassemble","--symbolize-operands",str(p)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
for line in proc.stdout:
 m=re.match(r"^\s*([0-9a-fA-F]{4,16}):?\s+",line)
 if not m:continue
 a=int(m.group(1),16)
 for lo,hi,f in ranges:
  if lo<=a<hi:files[f].write(line)
for f in files.values():f.close()
assert proc.wait()==0,proc.stderr.read()
wanted=["_CGAffineTransformMake","_CGSizeApplyAffineTransform","_CGSizeEqualToSize"]
m=dict(engine="95122026668d749d712dbdb069255e7385e5029f",official_member_sha256=hashlib.sha256(b).hexdigest(),archive_url=url,official_range_bytes=r.bytes,platform=2,requested_nlist=[[q,[(ty,de,va) for x,ty,se,de,va in symbols if x==q]] for q in wanted],methods=methods,font_advance_and_bounds_calls=calls,function_starts_count=len(starts),range_line_counts={f.name:len(f.read_text().splitlines()) for f in out.glob("*.txt")},scope="Public compiled Flutter actual metadata/instructions only, no SDK or runtime claim")
(out/"official-geometry-manifest.json").write_text(json.dumps(m,indent=2)+"\n")
assert all(m["range_line_counts"].get(x["file"],0)>0 for x in methods if x.get("file")), m
print("OFFICIAL_GEOMETRY_METADATA",json.dumps(m),flush=True)
for f in sorted(files):
 q=out/f
 if f.startswith("glyph-advance") or "affineWithMatrix:" in next((x["name"] for x in methods if x.get("file")==f),""):
  print("ACTUAL_INSTRUCTIONS",f,flush=True);print(q.read_text()[:8500],flush=True)
 elif f.startswith("method"):
  rows=q.read_text().splitlines();indices=[i for i,l in enumerate(rows) if re.search(r"\b(fcmp|fccmp|fcmpe|fcmge|fcmeq|fmadd|fmul)\b",l)]
  keep=set(j for i in indices for j in range(max(0,i-4),min(len(rows),i+5)))
  print("ACTUAL_COMPARE_INSTRUCTIONS",f,flush=True);print("\n".join(l for j,l in enumerate(rows) if j in keep)[:8500],flush=True)
