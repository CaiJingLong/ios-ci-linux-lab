import pathlib,sys,urllib.request,io,zipfile,struct,hashlib,json
out=pathlib.Path(sys.argv[1])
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

# Exact unique relative method-list selector entry was independently discovered
# in this same binary. Validate all fields and actual machine instructions.
entry=0x8443d8
nameoff,typesoff,impoff=struct.unpack_from("<iii",b,entry)
assert entry+nameoff==0x8c8d18
selref=struct.unpack_from("<Q",b,0x8c8d18)[0]
assert selref&((1<<36)-1)==0x72fe1d and b[0x72fe1d:0x72fe1d+12]==b"hoverEvent:\0"
assert entry+4+typesoff==0x6d8de0 and b[0x6d8de0:0x6d8de0+11]==b"v24@0:8@16\0"
assert entry+8+impoff==0x6a734
# Validate instruction words observed by LLVM disassembly in artifact 18326153316.
point={0x6a774:("09 2b 40 6d","ldp d9,d10,[x24]"),0x6a860:("00 07 40 6d","ldp d0,d1,[x24]"),0x6a864:("20 21 60 1e","fcmp d9,d0"),0x6a868:("40 05 61 1e","fccmp d10,d1,#0,eq"),0x6a86c:("61 0e 00 54","b.ne")}
logging={0x6c37c:("01 02 80 52","mov w1,#0x10"),0x6c380:("4c a2 19 94","bl os_log_type_enabled"),0x6c384:("60 01 00 35","cbnz w0"),0x6c3b0:("48 20 80 52","mov w8,#0x102"),0x6c3b4:("08 08 a1 72","movk w8,#0x840,lsl#16"),0x6c3b8:("e8 03 00 b9","str w8,[sp]"),0x6c3bc:("f3 43 00 f8","stur x19,[sp,#4]"),0x6c3c0:("00 e2 c9 10","adr x0,dso"),0x6c3cc:("21 e4 45 f9","ldr x1,os_log_default"),0x6c3d4:("63 9c 0c 91","add x3,exact format"),0x6c3d8:("e4 03 00 91","mov x4,sp"),0x6c3dc:("02 02 80 52","mov w2,#0x10"),0x6c3e0:("85 01 80 52","mov w5,#0xc"),0x6c3e4:("30 a2 19 94","bl __os_log_error_impl")}
for a,(encoded,mnemonic) in (point|logging).items():assert b[a:a+4]==bytes.fromhex(encoded),(hex(a),mnemonic)
assert b[0x723327:0x723327+40]==b"Failed to change device orientation: %@\0"
(out/"official-point-log-instruction-proof.json").write_text(json.dumps({"engine":"95122026668d749d712dbdb069255e7385e5029f","binary_sha256":hashlib.sha256(b).hexdigest(),"http_range_bytes":r.bytes,"public_source":"FlutterViewController.mm blob dde8e451661a1381a4a19bf2028218aebd86f2ad","llvm_disassembly_artifact":18326153316,"selector":"hoverEvent:","relative_method_entry":hex(entry),"imp":"0x6a734","point_instructions":{hex(a):v for a,v in point.items()},"logging_instructions":{hex(a):v for a,v in logging.items()}},indent=2)+"\n")
print("OFFICIAL_POINT_LOG_MACHINE_WORDS_VERIFIED",flush=True)
