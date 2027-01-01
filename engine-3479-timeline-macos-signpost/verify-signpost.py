#!/usr/bin/env python3
"""Attest actual native Darwin section+relocation structure; never link or run Apple code."""
import pathlib,struct,sys,re,json,hashlib

def native(path):
 b=path.read_bytes()
 magic,cpu=struct.unpack_from("<II",b)
 assert (magic,cpu)==(0xfeedfacf,0x0100000c)
 assert struct.unpack_from("<I",b,12)[0]==1
 ncmd=struct.unpack_from("<I",b,16)[0]; off=32; sections=[]; symtab=None; platforms=[]
 for _ in range(ncmd):
  cmd,n=struct.unpack_from("<II",b,off); assert n>=8 and off+n<=len(b)
  if cmd==0x19:
   count=struct.unpack_from("<I",b,off+64)[0]
   assert 72+80*count<=n
   for i in range(count):
    p=off+72+i*80
    sect,seg,addr,size,offset,align,reloff,nreloc,flags,_,_,_=struct.unpack_from("<16s16sQQIIIIIIII",b,p)
    sections.append(dict(sect=sect.rstrip(b"\0").decode(),seg=seg.rstrip(b"\0").decode(),addr=addr,size=size,offset=offset,align=align,reloff=reloff,nreloc=nreloc,flags=flags,ordinal=len(sections)+1))
  elif cmd==2:
   symtab=struct.unpack_from("<IIII",b,off+8)
  elif cmd==0x32:
   platforms.append(struct.unpack_from("<II",b,off+8))
  off+=n
 assert platforms==[(2,0xf0000)],platforms
 assert symtab
 symoff,nsym,stroff,strsize=symtab
 symbols=[]
 for i in range(nsym):
  strx,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+16*i)
  assert strx<strsize
  end=b.find(b"\0",stroff+strx,stroff+strsize)
  assert end>=0
  symbols.append((b[stroff+strx:end].decode(errors="replace"),typ,sect,val))
 logsects=[s for s in sections if s["sect"]=="__oslogstring" and s["seg"]=="__TEXT"]
 assert len(logsects)==1,logsects
 s=logsects[0]; assert s["flags"]&255==2,s
 data=b[s["offset"]:s["offset"]+s["size"]]
 strings=set(data.split(b"\0"))
 assert {b"Event",b"Counter",b"%s",b"%s=%s"}<=strings,strings
 relocnames=set(); logrel=[]
 for sec in sections:
  for i in range(sec["nreloc"]):
   ra,w=struct.unpack_from("<II",b,sec["reloff"]+i*8)
   if ra&0x80000000:continue
   ref=w&0xffffff; ext=bool(w&(1<<27)); typ=w>>28
   if ext:
    assert ref<len(symbols)
    name,st,ordinal,val=symbols[ref]
    relocnames.add(name)
   else:
    ordinal=ref; name=""
   if ordinal==s["ordinal"]:logrel.append([sec["sect"],ra,typ,name])
 assert "__os_signpost_emit_with_name_impl" in relocnames,relocnames
 assert "___dso_handle" in relocnames,relocnames
 assert logrel, (s,sections)
 return {"file":str(path),"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"platform":platforms,"literal_section":s,"literal_strings":sorted(x.decode(errors="replace") for x in strings),"literal_relocations":logrel,"real_emitter_and_dso_relocations":True}
def ir(path,fixture):
 s=path.read_text()
 assert 'target triple = "arm64-apple-ios15.0.0"' in s, path
 assert "__TEXT,__oslogstring,cstring_literals" in s
 calls=[l.strip() for l in s.splitlines() if "call" in l and "@_os_signpost_emit_with_name_impl(" in l]
 assert calls,calls
 sizes={int(x) for l in calls for x in re.findall(r"i32(?: [a-zA-Z_][a-zA-Z_0-9()]*)* (\d+)\)",l)}
 required={2,12,22} if fixture else set()
 assert required<=sizes,(sizes,calls)
 if not fixture:assert 64 in sizes or "[64 x i8]" in s or re.search(r"phi i32[^\n]*\b64\b",s),calls
 assert "@os_signpost_enabled(" in s
 assert "__dso_handle" in s
 if fixture:
  for x in ("guard_null","guard_invalid"):
   function=re.search(r"(?ms)^define[^\n]*@"+x+r"\([^\n]*\).*?^}",s)
   assert function and "_os_signpost_emit_with_name_impl" not in function.group(0) and "@os_signpost_enabled" not in function.group(0),(x,function.group(0) if function else None)
 else:
  assert "TimelineEventMacosRecorder" in s
 return {"file":str(path),"real_emitter_calls":calls,"actual_literal_section":True,"observed_call_buffer_sizes":sorted(sizes),"actual_guarded_import":True,"fixture_invalid_id_optimized_out":fixture}

if __name__=="__main__":
 p=pathlib.Path(sys.argv[1]); q=pathlib.Path(sys.argv[2]); fixture=sys.argv[3]=="fixture"
 result={"native":native(p),"ir":ir(q,fixture),"real_system_runtime_verified":False,"no_system_implementation":True,"evidence":"Actual compiler IR/native relocation and section check, not runtime ABI warranty."}
 pathlib.Path(sys.argv[4]).write_text(json.dumps(result,indent=2)+"\n")
 print("ACTUAL_SIGNPOST_STRUCTURAL_PROOF",json.dumps(result),flush=True)
