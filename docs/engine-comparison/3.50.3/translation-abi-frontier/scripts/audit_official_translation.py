#!/usr/bin/env python3
# Derived symbol/address facts only; no binary bytes or instruction copies are output.
import lief,bisect,struct,pathlib,hashlib,json,sys
f,df,out=map(pathlib.Path,sys.argv[1:])
assert hashlib.sha256(f.read_bytes()).hexdigest()=="7edde2cb037cba41063dbcb0713b7c092b06d9e4c75341ac16c8d2e728e31619"
assert hashlib.sha256(df.read_bytes()).hexdigest()=="30849bc29e9cf0ecf96d315b731f922b7470752b81c7da0cc51a21bad9cf05db"
b=lief.MachO.parse(str(f)).at(0);d=lief.MachO.parse(str(df)).at(0);raw=f.read_bytes()
assert bytes(b.uuid.uuid)==bytes(d.uuid.uuid)
syms={}
for x in d.symbols:
    if x.value:syms.setdefault(x.value,[]).append(x.name)
fst=sorted(b.function_starts.functions)
st=next(s for s in b.sections if s.name=='__stubs')
ind=list(b.dynamic_symbol_command.indirect_symbols)
stubs={st.virtual_address+i*st.reserved2:ind[st.reserved1+i].name for i in range(st.size//st.reserved2)}
def call_rows(start):
    assert start in fst,start
    end=fst[bisect.bisect(fst,start)]
    section=next(s for s in b.sections if s.virtual_address<=start<end<=s.virtual_address+s.size)
    rows=[]
    for a in range(start,end,4):
        p=section.offset+(a-section.virtual_address)
        x=struct.unpack_from('<I',raw,p)[0]
        if x&0x7c000000!=0x14000000:continue
        k=x&0x3ffffff
        if k&0x2000000:k-=0x4000000
        dst=a+4*k
        sym=stubs.get(dst) or syms.get(dst)
        if sym: rows.append({"address":hex(a),"target":hex(dst),"call":"BL" if x>>31 else "B","symbol":sym,"via_indirect_symbol_stub":dst in stubs})
    return {"function":syms[start],"address":hex(start),"end":hex(end),"named_direct_branch_targets":rows}
starts=[0x35ab4,0x9d70,0xa118,0xa638,0xa8bc,0xa8c0,0xa8c4,0xa8dc,0xad3c]
calls=[call_rows(a) for a in starts]
bindings={}
for x in b.bindings:
    if not x.has_symbol or not x.has_library:continue
    lib=x.library.name
    if not ('SwiftUI.framework' in lib or '_Translation_SwiftUI.framework' in lib): continue
    row={"library":lib,"weak":bool(x.weak_import)}
    if x.symbol.name in bindings:assert bindings[x.symbol.name]==row
    bindings[x.symbol.name]=row
assert len(bindings)==30
assert sum(x["weak"] for x in bindings.values())==2
out.write_text(json.dumps({"schema":1,"uuid":bytes(b.uuid.uuid).hex(),"official_binary_sha256":hashlib.sha256(raw).hexdigest(),"official_dsym_sha256":hashlib.sha256(df.read_bytes()).hexdigest(),"binding_symbols":bindings,"functions":calls},indent=2)+'\n')
