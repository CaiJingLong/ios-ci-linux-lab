#!/usr/bin/env python3
"""Read-only baseline audit and fail-closed MTLB integration primitives.
This module never compiles shaders, links an engine, or purports to validate GPU runtime.
"""
import dataclasses, hashlib, json, pathlib, struct, sys, zipfile
ENGINE="95122026668d749d712dbdb069255e7385e5029f"
GEN_BLOB="53e1dfc56a73e0b990189325f08a09e4783f4fd9"
BASE={
 "Entity":(18331725750,"b03a11db7256cdaeee19bd1b2c545e2a5708d05a44ac27811cd80210f5d5c8ea",578187,"entity",57,"d4b7676a2e8b4f3cd2b89e465015929873da5568dcf5479a120b2687e6660767"),
 "Modern":(18330114286,"db34ec2dcb2f61ee58b29a36c2fd95752c354549f9e482a9f0800d1cc118ba2b",145025,"modern",5,"0316044e6d74dcffdd6e720eb55ff47260ac366fabc5a85aef6a444bef0e393b"),
 "Framebuffer":(18331250033,"f6a2d4ad4063004f17c095f7295e5ec3f8d33e24f103cacdf54fbc415c1fc5ea",81166,"framebuffer_blend",2,"fc8398baaeca8880fb681d8bfdee945f52d222a399b1797e2937c74903116248")
}
MAGIC=b"MTLB\x01\x00\x02\x00\x02\x00"+bytes(6)
MTAGS=(b"NAME",b"TYPE",b"HASH",b"MDSZ",b"OFFT",b"VERS")
def require(test,msg):
 if not test: raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def blob_sha(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def u64(n):return struct.pack("<Q",n)
def u32(n):return struct.pack("<I",n)
def read_zip(path,expected_sha,expected_size):
 require(path.is_file() and not path.is_symlink(),"not a regular pinned ZIP")
 require(path.stat().st_size==expected_size and expected_size<=128_000_000,"ZIP size")
 require(file_sha(path)==expected_sha,"ZIP digest")
 z=zipfile.ZipFile(path)
 infos=z.infolist()
 require(len(infos)==len({i.filename for i in infos}),"duplicate ZIP member")
 require(sum(i.file_size for i in infos)<=500_000_000,"expanded ZIP limit")
 require(all(not i.filename.startswith("/") and ".." not in pathlib.PurePosixPath(i.filename).parts for i in infos),"unsafe ZIP member")
 require(z.testzip() is None,"ZIP CRC")
 return z
def tags(b):
 p=0;out={}
 while p+4<=len(b):
  k=b[p:p+4];p+=4
  if k==b"ENDT":
   require(p==len(b),"trailing tag data")
   return out
  require(k not in out and p+2<=len(b),"duplicate/truncated tag")
  n=struct.unpack_from("<H",b,p)[0];p+=2
  require(p+n<=len(b),"truncated tag payload")
  out[k]=b[p:p+n];p+=n
 raise ValueError("missing ENDT")
def encode_tags(d):
 return b"".join(k+struct.pack("<H",len(v))+v for k,v in d.items())+b"ENDT"
def check_air(b):
 require(len(b)>=24 and len(b)<=2_000_000,"AIR size outside expected range")
 magic,version,off,n,cpu=struct.unpack_from("<5I",b)
 require((magic,version,off,cpu)==(0x0b17c0de,0,20,0xffffffff),"AIR wrapper header")
 require(off+n<=len(b) and n>=4 and b[off:off+4]==b"BC\xc0\xde","raw LLVM bitcode wrapper")
 require(len(b)%16==0 and len(b)-off-n<16 and not any(b[off+n:]),"AIR padding")
@dataclasses.dataclass(frozen=True)
class Entry:
 name:str
 stage:int
 air:bytes
 mtags:dict
 pub:bytes
 priv:bytes
def parse_group(b):
 require(len(b)>=92 and len(b)<=32_000_000 and b[:16]==MAGIC,"legacy iOS MTLB header")
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from("<9Q",b,16)
 require(total==len(b)==bo+bs and fo==88 and fo+4+fs+4==po and po+ps==qo and qo+qs==bo,"MTLB section ranges")
 n=struct.unpack_from("<I",b,fo)[0];require(1<=n<=64,"entry count")
 f=fo+4; p=q=a=0; rows=[]; names=set()
 for _ in range(n):
  require(f+4<=po-4,"function size")
  size=struct.unpack_from("<I",b,f)[0];require(size>=8 and f+size<=po-4,"function bounds")
  t=tags(b[f+4:f+size]);f+=size
  require(tuple(t)==MTAGS,"unsupported function tag order")
  require(t[b"NAME"].endswith(b"\0") and b"\0" not in t[b"NAME"][:-1],"invalid name")
  name=t[b"NAME"][:-1].decode("ascii");require(name and name not in names,"duplicate function");names.add(name)
  require(t[b"TYPE"] in (b"\0",b"\x01") and t[b"VERS"]==struct.pack("<4H",2,0,1,2),"stage/profile mismatch")
  require(t[b"OFFT"]==struct.pack("<3Q",p,q,a) and len(t[b"MDSZ"])==8,"noncontiguous offset or size")
  k=struct.unpack("<Q",t[b"MDSZ"])[0];require(bo+a+k<=len(b),"AIR overrun")
  air=b[bo+a:bo+a+k];a+=k
  check_air(air);require(t[b"HASH"]==hashlib.sha256(air).digest(),"AIR hash")
  require(p+4<=ps and q+4<=qs,"attribute size bounds")
  pn=struct.unpack_from("<I",b,po+p)[0];qn=struct.unpack_from("<I",b,qo+q)[0]
  require(p+4+pn<=ps and q+4+qn<=qs,"attribute bounds")
  pub=b[po+p+4:po+p+4+pn];priv=b[qo+q+4:qo+q+4+qn]
  require(not tags(priv),"unsupported private attribute tags")
  require(set(tags(pub))<={b"VATT",b"VATY",b"CNST"},"unsupported public attribute tags")
  p+=4+pn;q+=4+qn
  rows.append(Entry(name,t[b"TYPE"][0],air,t,pub,priv))
 require(f+4==po and b[f:po]==b"ENDT" and (p,q,a)==(ps,qs,bs),"library trailing data")
 return rows
def rebuild_group(rows,replacements):
 require(set(replacements)<={r.name for r in rows},"extra entry")
 f=[];pub=[];priv=[];airs=[];p=q=a=0
 for r in rows:
  data=replacements.get(r.name,r.air);check_air(data)
  m=dict(r.mtags);m[b"HASH"]=hashlib.sha256(data).digest();m[b"MDSZ"]=u64(len(data));m[b"OFFT"]=struct.pack("<3Q",p,q,a)
  t=encode_tags(m);f.append(u32(len(t)+4)+t)
  pub.append(u32(len(r.pub))+r.pub);priv.append(u32(len(r.priv))+r.priv);airs.append(data)
  p+=4+len(r.pub);q+=4+len(r.priv);a+=len(data)
 f,pub,priv,airs=(b"".join(x) for x in (f,pub,priv,airs))
 po=88+4+len(f)+4;qo=po+len(pub);bo=qo+len(priv);total=bo+len(airs)
 out=MAGIC+struct.pack("<9Q",total,88,len(f),po,len(pub),qo,len(priv),bo,len(airs))+u32(len(rows))+f+b"ENDT"+pub+priv+airs
 new=parse_group(out)
 require([(x.name,x.stage,x.pub,x.priv) for x in new]==[(x.name,x.stage,x.pub,x.priv) for x in rows],"entry order or metadata mutated")
 require(all(x.air==replacements.get(x.name,y.air) for x,y in zip(new,rows)),"AIR readback mismatch")
 return out
def baseline(path,group):
 aid,digest,size,stem,count,group_sha=BASE[group]
 with read_zip(path/f"{aid}.zip",digest,size) as z:
  m=json.loads(z.read("manifest.json"));source=z.read("generated/"+stem+".metallib")
  require(m["engine"]==ENGINE and m["generator_git_blob"]==GEN_BLOB,"engine/generator mismatch")
  require(sha(source)==m["payload_sha256"]==m["raw_readback_sha256"]==m["native_readback_sha256"]==group_sha,"group digest")
  require(source==z.read("native-readback-"+stem+".metallib")==z.read("raw-readback-"+stem+".metallib"),"embedded baseline readback")
  require(m["canonical_credit"]==0 and not m["payload_mtlb_profile"]["physical_gpu_verified"],"false baseline scope")
  rows=parse_group(source);require(len(rows)==count and len(m["payload_entries"])==count,"group count")
  closure=next(n for n in z.namelist() if n.startswith("producer-") and n.endswith("-closure.json"))
  c=json.loads(z.read(closure))
  for x,y,w in zip(rows,m["payload_entries"],c):
   require(x.name==y["entry"]==w["entry"] and x.stage==y["mtlb_function_type"]==w["stage"],"baseline original order")
   require(sha(x.air)==y["air_sha256"] and sha(x.air)!=y["official_air_sha256"] and len(x.air)==y["air_bytes"],"baseline actual source AIR")
   require({k.decode():v.hex() for k,v in tags(x.pub).items()}==w["public_attribute_tags"],"baseline attributes")
  require(rebuild_group(rows,{})==source,"byte-exact old group reconstruction")
  p=json.loads(z.read("original-target-and-generator-proof.json"));driver=json.loads(z.read("driver-proof.json"))
  require(p["target"]==m["target"] and p["old_target_command"]==driver["historical"] and p["full_original_generator_unmodified"],"generator/driver provenance")
  require(blob_sha(z.read("public-source/xxd.py"))==GEN_BLOB,"actual pinned source generator")
  return rows,m,p
def audit_baseline(path):
 all_rows={}
 for g in BASE:
  rows,m,proof=baseline(path,g)
  for x,y in zip(rows,m["payload_entries"]):
   require(x.name not in all_rows,"cross-group duplicate")
   all_rows[x.name]=(g,x,y)
 require(len(all_rows)==64,"not all 64 entries")
 return all_rows
if __name__=="__main__":
 require(len(sys.argv)==2,"usage: mtlb_gate.py PINNED_BASELINE_ZIP_DIR")
 all_rows=audit_baseline(pathlib.Path(sys.argv[1]))
 print(json.dumps({"status":"baseline-read-only-exact-64","entries":len(all_rows),"groups":{g:sum(v[0]==g for v in all_rows.values()) for g in BASE},"production_replacement":False,"device_gpu_verified":False},indent=2))
