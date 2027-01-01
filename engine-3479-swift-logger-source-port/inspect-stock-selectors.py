#!/usr/bin/env python3
"""Read only the needed public official binary member via HTTP range; verify exact stock Logger selector strings, no binary persistence."""
import urllib.request,struct,hashlib,zlib,json,pathlib
receipt=json.loads(pathlib.Path(__file__).with_name("stock-logger-selectors.json").read_text())
url=receipt["archive_url"];size=140946363
def rng(a,b):
 req=urllib.request.Request(url,headers={"Range":f"bytes={a}-{b}","Accept-Encoding":"identity"})
 with urllib.request.urlopen(req,timeout=30) as r:
  assert r.status==206,(r.status,r.headers)
  content=r.read(b-a+1);assert len(content)==b-a+1
  return content
tail=rng(size-65536,size-1);i=tail.rfind(b"PK\x05\x06");assert i>=0
sig,disc,dc,n1,n2,central_size,central_offset,comment=struct.unpack_from("<4s4H2IH",tail,i);assert disc==dc==0 and n1==n2
central=rng(central_offset,central_offset+central_size-1);p=0;entries={}
while p<len(central):
 h=struct.unpack_from("<4s6H3I5H2I",central,p);assert h[0]==b"PK\x01\x02"
 n,e,c=h[10:13];name=central[p+46:p+46+n].decode()
 entries[name]={"method":h[4],"compressed":h[8],"uncompressed":h[9],"offset":h[-1],"crc":h[7]}
 p+=46+n+e+c
r=entries[receipt["member"]];assert r["compressed"]==receipt["compressed_member_bytes"] and r["uncompressed"]==receipt["native_member_bytes"]
h=struct.unpack("<4s5H3I2H",rng(r["offset"],r["offset"]+29));assert h[0]==b"PK\x03\x04"
start=r["offset"]+30+h[-2]+h[-1];data=rng(start,start+r["compressed"]-1)
b=zlib.decompress(data,-15) if r["method"]==8 else data
assert len(b)==r["uncompressed"] and zlib.crc32(b)==r["crc"] and hashlib.sha256(b).hexdigest()==receipt["member_binary_sha256"]
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
off=32;section=None
for _ in range(struct.unpack_from("<I",b,16)[0]):
 cmd,n=struct.unpack_from("<II",b,off)
 if cmd==0x19:
  nsects=struct.unpack_from("<I",b,off+64)[0]
  for i in range(nsects):
   q=off+72+80*i;sect=b[q:q+16].split(b"\0",1)[0]
   if sect==b"__objc_methname":
    addr,nbytes,fo=struct.unpack_from("<QQI",b,q+32);section=b[fo:fo+nbytes]
 off+=n
assert section and len(section)==receipt['method_name_section_bytes'] and hashlib.sha256(section).hexdigest()==receipt['method_name_section_sha256']
names={s.decode(errors="replace") for s in section.split(b"\0") if s}
assert set(receipt['actual_logger_selectors'])<=names
print(json.dumps({"actual_selector_count":len(receipt['actual_logger_selectors']),"selectors":receipt['actual_logger_selectors'],"member_sha256":receipt['member_binary_sha256'],"metadata_sha256":receipt['method_name_section_sha256']},indent=2))
