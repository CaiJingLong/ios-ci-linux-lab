#!/usr/bin/env python3
"""Inspect a successful diagnostic native dylib, not a framework/package/runtime proof."""
import hashlib,mmap,pathlib,struct
import planner as p
import strict_native as s

PRODUCTION_PAYLOADS={
 "_impeller_entity_shaders_data":(231339,"4ac23e7de2dc4e55df8d636cce015c826baef497b910a87bbc1cc1b42da9b33f"),
 "_impeller_modern_shaders_data":(20105,"e94fe523376434cc27e5344252f07af2c7fadd6989aa369d8dcbd24a6246b919"),
 "_impeller_framebuffer_blend_shaders_data":(10996,"245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f")}
TEST_PAYLOAD={"_impeller_compute_shaders_data":(9450,"6530b062bdca28d26a52e18b6523c790069f764bf24ef2e06cacef8fc39c8d77")}
CORE_CLASSES=["FlutterEngine","FlutterViewController","FlutterAppDelegate","FlutterDartProject","FlutterMethodChannel",
              "FlutterBasicMessageChannel","FlutterEventChannel","FlutterEngineGroup"]
def require(ok,msg):s.require(ok,msg)
def cstr(raw,off,stop):
    require(0<=off<stop<=len(raw),"string bounds");end=raw.find(b"\0",off,stop);require(end>=off,"unterminated string")
    return raw[off:end].decode("utf-8","backslashreplace"),end+1
def uleb(raw,off,stop):
    value=shift=0
    while True:
        require(off<stop and shift<70,"invalid export trie ULEB")
        b=raw[off];off+=1;value|=(b&127)<<shift
        if not b&128:return value,off
        shift+=7
def exports_trie(raw):
    stack=[(0,"",frozenset())];names=set();visited=0
    while stack:
        node,prefix,anc=stack.pop();require(0<=node<len(raw) and node not in anc,"invalid export trie node/cycle")
        visited+=1;require(visited<=2_000_000,"export trie traversal cap")
        size,pos=uleb(raw,node,len(raw));end=pos+size;require(end<len(raw),"terminal exceeds trie")
        if size:
            require(prefix and prefix not in names,"duplicate/empty exported name")
            names.add(prefix)
        count=raw[end];pos=end+1
        for _ in range(count):
            part,pos=cstr(raw,pos,len(raw));child,pos=uleb(raw,pos,len(raw));require(part and child<len(raw),"invalid export trie edge")
            stack.append((child,prefix+part,anc|{node}))
    return sorted(names)
def inspect_dylib(path,label,groups):
    file=pathlib.Path(path);hh,nn=s.file_hash(file)
    by_provider={n:key[1] for key,syms in groups.items() for n in syms}
    with file.open("rb") as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:
        magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from("<8I",mm)
        require((magic,cpu,typ)==(0xfeedfacf,0x0100000c,6) and 32+sz<=len(mm),"candidate not ARM64 MH_DYLIB")
        off=32;libraries=[];ids=[];platforms=[];sections=[];segments=[];symtabs=[];exports=[]
        for _ in range(ncmd):
            cmd,n=struct.unpack_from("<II",mm,off);require(n>=8 and off+n<=32+sz,"candidate load command extent")
            if cmd in (0xc,0x80000018,0x8000001f,0x80000023,0xd):
                idx,ts,cv,compat=struct.unpack_from("<4I",mm,off+8);name,_=cstr(mm,off+idx,off+n)
                if cmd==0xd:ids.append(name)
                else:libraries.append({"ordinal":len(libraries)+1,"path":name,"load_command":hex(cmd),"current":cv,"compatibility":compat})
            if cmd==0x32:platforms.append(struct.unpack_from("<3I",mm,off+8))
            if cmd==0x2:symtabs.append(struct.unpack_from("<4I",mm,off+8))
            if cmd==0x80000033:exports.append(struct.unpack_from("<II",mm,off+8))
            if cmd in (0x22,0x80000022):
                eo,es=struct.unpack_from("<II",mm,off+40)
                if es:exports.append((eo,es))
            if cmd==0x19:
                seg=bytes(mm[off+8:off+24]).split(b"\0",1)[0].decode("ascii","replace");segments.append(seg)
                count=struct.unpack_from("<I",mm,off+64)[0];require(72+80*count<=n,"candidate section table extent")
                for i in range(count):
                    at=off+72+80*i;name=bytes(mm[at:at+16]).split(b"\0",1)[0].decode("ascii","replace")
                    addr,size,fo=struct.unpack_from("<QQI",mm,at+32)
                    sections.append({"segment":seg,"section":name,"address":addr,"size":size,"file_offset":fo})
            off+=n
        require(off==32+sz and ids==["@rpath/Flutter.framework/Flutter"] and len(platforms)==1 and platforms[0][:2]==(2,0xf0000),
                "candidate actual install ID / iPhoneOS minimum mismatch")
        require(len(symtabs)==1 and len(set(exports))==1,"candidate exact symtab/export trie missing/ambiguous")
        so,sc,st,ss=symtabs[0];require(so+16*sc<=len(mm) and st+ss<=len(mm),"candidate nlist/string bounds")
        # Avoid reading whole dylib or large string table into Python.
        undef=[];payload_symbols={}
        for i in range(sc):
            ix,nt,sect,desc,val=struct.unpack_from("<IBBHQ",mm,so+i*16)
            if nt&0xe0 or ix==0:continue
            require(ix<ss,"candidate symbol string offset")
            if nt&1 and nt&0xe==0 and val==0:
                name,_=cstr(mm,st+ix,st+ss)
                ordinal=(desc>>8)&255
                undef.append({"symbol":name,"ordinal":ordinal,"weak_reference":bool(desc&0x40),
                              "provider":libraries[ordinal-1]["path"] if 1<=ordinal<=len(libraries) else None})
            elif nt&0xe==0xe and sect:
                name,_=cstr(mm,st+ix,st+ss)
                if name in PRODUCTION_PAYLOADS or name in TEST_PAYLOAD or name.endswith("_shaders_length"):
                    require(1<=sect<=len(sections),"candidate payload section ordinal")
                    sec=sections[sect-1];addr=val-sec["address"]
                    if 0<=addr<sec["size"] and sec["file_offset"]+addr<len(mm):
                        payload_symbols[name]=(sec["file_offset"]+addr,sec["size"]-addr)
        (eo,es)=next(iter(set(exports)));require(0<es<=a_MAX_EXPORT_BYTES and eo+es<=len(mm),"candidate export trie size out of bounds")
        exported=exports_trie(bytes(mm[eo:eo+es]))
        missing_core=[n for n in CORE_CLASSES if "_OBJC_CLASS_$_"+n not in exported]
        specials=[u for u in undef if u["provider"] is None]
        mismatches=[u for u in undef if u["symbol"] in by_provider and u["provider"]!=by_provider[u["symbol"]]]
        payloads={}
        for n,(size,h) in {**PRODUCTION_PAYLOADS,**TEST_PAYLOAD}.items():
            target=payload_symbols.get(n)
            ok=False;method=None
            if target and target[1]>=size and target[0]+size<=len(mm):
                ok=p.sha(bytes(mm[target[0]:target[0]+size]))==h
                if ok:method="actual_linked_nlist_section_address"
            if not ok:
                # If symbol table stripped, exact payload bytes are independent
                # evidence only, not proof of named reference. MTLB container
                # has an exact measured start; hash candidate range.
                pos=mm.find(b"MTLB")
                while pos>=0 and pos+size<=len(mm):
                    if p.sha(bytes(mm[pos:pos+size]))==h:ok=True;method="actual_exact_payload_bytes_without_symbol_binding";break
                    pos=mm.find(b"MTLB",pos+4)
            length_name=n.removesuffix("_data")+"_length";length_loc=payload_symbols.get(length_name)
            length_match=bool(length_loc and length_loc[1]>=4 and struct.unpack_from("<I",mm,length_loc[0])[0]==size)
            payloads[n]={"expected_bytes":size,"expected_sha256":h,"actual_payload_hash_match":ok,"method":method,
                         "linked_length_symbol_matches":length_match,"test_only":n in TEST_PAYLOAD}
        return {"native_sha256":hh,"native_bytes":nn,"cpu":"ARM64","filetype":"MH_DYLIB","install_name":ids[0],
                "platform":platforms[0][0],"minimum":platforms[0][1],"diagnostic_sdk_field_not_actual_SDK":platforms[0][2],
                "segments":segments,"actual_export_count":len(exported),"actual_export_trie_symbols":exported,
                "public_core_class_check_missing":missing_core,"actual_loaded_dylibs":libraries,"actual_dynamic_imports":undef,
                "actual_dynamic_import_count":len(undef),"actual_weak_dynamic_import_count":sum(x["weak_reference"] for x in undef),
                "special_or_unbound_ordinal_imports":specials,"dynamic_lookup_import_present":any(x["ordinal"]==0xfe for x in undef),
                "actual_provider_binding_mismatches":mismatches,"native_embedded_shader_payload_receipts":payloads,
                "production_all_three_shader_payload_hashes_match":all(payloads[n]["actual_payload_hash_match"] for n in PRODUCTION_PAYLOADS),
                "native_candidate_structural_core_ok":not missing_core and not specials and not mismatches,
                "resource_scope":"native linked generated shader payloads only; external framework headers/modulemap/ICU/Info.plist assembly separate",
                "framework_created":False,"actual_Apple_SDK_used":False,"device_runtime_verified":False}
a_MAX_EXPORT_BYTES=64*1024*1024
