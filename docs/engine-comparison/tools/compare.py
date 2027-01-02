#!/usr/bin/env python3
"""Compare pinned official iPhoneOS arm64 and experimental Framework binaries.
Temporary official files are neither emitted as results nor copied to a repository.
"""
import argparse, collections, hashlib, json, pathlib, re, struct, tarfile, urllib.request, uuid, zipfile
from macho import unpack
from objc import analyze
from pathlib import Path
def sha(x): return hashlib.sha256(x).hexdigest()
def write(path, obj): path.write_text(json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=True)+"\n")
def names(a,b):
    a,b=set(a),set(b)
    return {"official_count":len(a),"lab_count":len(b),"common_count":len(a&b),"official_only":sorted(a-b),"lab_only":sorted(b-a)}
def retrieve(spec, optional, cache):
    p=Path(optional) if optional else cache/spec["archive_name"]
    if not p.exists():
        with urllib.request.urlopen(spec["url"],timeout=180) as r, p.open("wb") as f:
            while block:=r.read(1024*1024):f.write(block)
    assert p.stat().st_size==spec["archive_bytes"] and sha(p.read_bytes())==spec["archive_sha256"],p
    return p
def archive_read(p, fmt, members, prefix):
    data={}; receipt={}
    if fmt=="zip":
        with zipfile.ZipFile(p) as z:
            for label,member in members.items():data[label]=z.read(member)
            for i in z.infolist():
                if i.filename.startswith(prefix) and not i.is_dir():
                    b=z.read(i);receipt[i.filename[len(prefix):]]={"bytes":len(b),"sha256":sha(b)}
    else:
        with tarfile.open(p,"r:gz") as t:
            for label,member in members.items():
                m=t.getmember(member);assert m.isfile();data[label]=t.extractfile(m).read()
            for m in t.getmembers():
                if m.name.startswith(prefix) and m.isfile():
                    b=t.extractfile(m).read();receipt[m.name[len(prefix):]]={"bytes":len(b),"sha256":sha(b)}
    return data,receipt
def nlist_defined(path):
    b=path.read_bytes();h=struct.unpack_from("<8I",b);assert h[:2]==(0xfeedfacf,0x100000c);pos=32;sections=[];sy=None;uid=None
    for _ in range(h[4]):
        cmd,sz=struct.unpack_from("<II",b,pos);assert sz>=8 and pos+sz<=32+h[5]
        if cmd==0x1b:uid=str(uuid.UUID(bytes=b[pos+8:pos+24])).upper()
        if cmd==2:sy=struct.unpack_from("<4I",b,pos+8)
        if cmd==0x19:
            for j in range(struct.unpack_from("<I",b,pos+64)[0]):
                p=pos+72+j*80
                sections.append(b[p+16:p+32].rstrip(b"\0").decode()+":"+b[p:p+16].rstrip(b"\0").decode())
        pos+=sz
    assert pos==32+h[5] and uid and sy
    so,ns,st,ss=sy;assert so+16*ns<=len(b) and st+ss<=len(b)
    strings=b[st:st+ss];defs=set();code=set()
    for i in range(ns):
        ni,t,s,d,v=struct.unpack_from("<IBBHQ",b,so+16*i)
        if not ni or t&0xe0 or t&0xe!=0xe or not s:continue
        assert ni<len(strings) and s<=len(sections)
        name=strings[ni:strings.index(0,ni)].decode("utf-8","replace");defs.add(name)
        if sections[s-1]=="__TEXT:__text":code.add(name)
    return uid,h[3],ns,defs,code
def component(s):
    if s.startswith(('_$s','_swift','__swift','_Tt')) or "InternalFlutterSwift" in s:return "Swift"
    if s.startswith("_Dart") or "N4dart" in s:return "Dart VM"
    if "impeller" in s.lower():return "Impeller"
    if "display_list" in s.lower() or "DisplayList" in s:return "DisplayList"
    if s.startswith(("+[","-[","_OBJC_")) or "N7flutter" in s or "Flutter" in s:return "Flutter embedder/engine"
    if "N3fml" in s or "NKS_3fml" in s:return "FML"
    if re.match(r"_(?:hb_|FT_|tt_|cff_|png_|jpeg_|WebP|ZSTD_|BZ2_|deflate|inflate|CRC|crc32|u_|ucnv_|ubidi_|uloc_|ucol_|utext_|uregex_|uprop_|utf8_|icu_|XML_|EVP_|SSL_|BN_)",s) or "N6icu_" in s:return "third-party (prefix heuristic)"
    if "Skia" in s or re.match(r"__(?:Z[NKTVIS]+)?[0-9]+(?:Sk|sk)[A-Z_a-z]",s) or re.search(r"N[0-9]+(?:Sk|sk)[A-Z_a-z]",s) or "skgpu" in s:return "Skia (name heuristic)"
    if s.startswith(("__ZNSt","__ZNKSt","__ZTVNSt","__ZTSNSt","__ZTINSt","__ZGVNSt")):return "C++ stdlib"
    return "unclassified"
def internal_set(a,b,full):
    d=names(a,b);counts={}
    for k,x in (("official_only",a-b),("lab_only",b-a),("common",a&b)):
        counts[k]=dict(collections.Counter(component(n) for n in x))
        d[k+"_names_sha256"]=sha("\n".join(sorted(x)).encode())
    d["components"]=counts
    if not full:d.pop("lab_only")
    return d
def methods_diff(a,b,method_keys):
    d=names(a,b);rows={}
    for n in sorted(set(a)&set(b)):
        for tag in method_keys:
            x,y=a[n][tag],b[n][tag];diff=names(x,y)
            # Compare sequences of type encodings, never implementation addresses.
            types={k:[ [e["type"] for e in x[k]], [e["type"] for e in y[k]]] for k in sorted(set(x)&set(y)) if [e["type"] for e in x[k]]!=[e["type"] for e in y[k]]}
            if diff["official_only"] or diff["lab_only"] or types:
                rows.setdefault(n,{})[tag]={"official_only":{k:[e["type"] for e in x[k]] for k in diff["official_only"]},"lab_only":{k:[e["type"] for e in y[k]] for k in diff["lab_only"]},"type_changes":types}
    d["method_changes"]=rows
    d["totals_by_method_kind"]={k:{"official_unique":sum(len(v[k]) for v in a.values()),"lab_unique":sum(len(v[k]) for v in b.values()),"official_records":sum(len(es) for v in a.values() for es in v[k].values()),"lab_records":sum(len(es) for v in b.values() for es in v[k].values())} for k in method_keys}
    return d
def mtlb(path):
    b=path.read_bytes();out={}
    u=lambda d,o:struct.unpack_from("<I",d,o)[0]
    for m in re.finditer(rb"MTLB\x01\x00\x02\x00\x02\x00",b):
        p=m.start();sz,*f=struct.unpack_from("<9Q",b,p+16);a=b[p:p+sz];assert len(a)==sz
        fo,fs,po,ps,vo,vs,bo,bs=f;assert fo>=88 and po+ps<=len(a) and vo+vs<=len(a) and bo+bs<=len(a)
        count=u(a,fo);pos=fo+4;functions=[]
        for i in range(count):
            start=pos;decl=u(a,pos);pos+=4;tags={}
            while True:
                tag=a[pos:pos+4];pos+=4
                if tag==b"ENDT":break
                n=struct.unpack_from("<H",a,pos)[0];pos+=2
                assert tag not in tags;tags[tag]=a[pos:pos+n];pos+=n
            assert pos-start==decl
            name=tags[b"NAME"].rstrip(b"\0").decode()
            offsets=struct.unpack("<3Q",tags[b"OFFT"])
            functions.append({"name":name,"type":tags[b"TYPE"][0],"version":tags[b"VERS"].hex(),"hash":tags[b"HASH"].hex(),"offsets":offsets})
        gap=a[pos:po];assert gap in (b"",b"ENDT")
        records=[]
        for i,fn in enumerate(functions):
            row={}
            for k,offset,total in ((0,po,ps),(1,vo,vs)):
                start=fn["offsets"][k];end=functions[i+1]["offsets"][k] if i+1<count else total
                assert 4<=end-start and 0<=start<end<=total
                raw=a[offset+start:offset+end];decl=u(raw,0)
                body=raw[4:];cur=0
                while True:
                    tag=body[cur:cur+4];cur+=4
                    if tag==b"ENDT":break
                    n=struct.unpack_from("<H",body,cur)[0];cur+=2+n
                    assert cur<=len(body)
                assert cur==len(body)
                row["public" if k==0 else "private"]={"declared":decl,"actual_including_length":len(raw),"body_sha256":sha(body),"offset":start}
            records.append(row)
        assert count not in out
        out[count]={"bytes":sz,"sha256":sha(a),"offset":p,"function_table_bytes":fs,"function_table_gap_hex":gap.hex(),"functions":functions,"records":records}
    return out
def main():
    parser=argparse.ArgumentParser();parser.add_argument("config",type=Path);parser.add_argument("--official-archive");parser.add_argument("--lab-archive");parser.add_argument("--cache",type=Path,required=True);parser.add_argument("--out",type=Path,required=True);parser.add_argument("--full",action="store_true");args=parser.parse_args()
    cfg=json.loads(args.config.read_text());out=args.out;out.mkdir(parents=True,exist_ok=True);cache=args.cache;cache.mkdir(parents=True,exist_ok=True)
    official=retrieve(cfg["official"],args.official_archive,cache);lab=retrieve(cfg["lab"],args.lab_archive,cache)
    od,orpc=archive_read(official,"zip",cfg["official"]["members"],cfg["official"]["framework_prefix"])
    ld,lrpc=archive_read(lab,"tar.gz",cfg["lab"]["members"],cfg["lab"]["framework_prefix"])
    binaries={}
    for label,data,expected in (("official",od["framework"],cfg["official"]["framework_sha256"]),("official-extension",od["extension"],cfg["official"]["extension_sha256"]),("official-dsym",od["dsym"],cfg["official"]["dsym_sha256"]),("lab",ld["framework"],cfg["lab"]["framework_sha256"])):
        assert sha(data)==expected,label;p=cache/(cfg["version"]+"-"+label+".macho");p.write_bytes(data);binaries[label]=p
    a,b,c=[unpack(binaries[x]) for x in ("official","lab","official-extension")]
    ext_matches={k:a[k]==c[k] for k in ("exports","chain_imports","undefs","sections","load","strings")}
    ext_matches["export_names"]=set(a["exports"])==set(c["exports"])
    write(out/"inputs.json",{"version":cfg["version"],"official":{k:a[k] for k in ("sha","bytes","UUID","build_version","install_name")},"lab":{k:b[k] for k in ("sha","bytes","UUID","build_version","install_name")},"extension_comparison":ext_matches,"source_config":cfg})
    ea=names(a["exports"],b["exports"]);ea["changed_export_flags"]={n:[a["exports"][n]["flags"],b["exports"][n]["flags"]] for n in sorted(set(a["exports"])&set(b["exports"])) if a["exports"][n]["flags"]!=b["exports"][n]["flags"]}
    write(out/"exports.json",ea)
    imports={}
    for k in ("undefs","chain_imports"):
        d=names(a[k],b[k]);d["changed_provider_or_weak"]={n:[{x:y for x,y in a[k][n].items() if x!="desc"},{x:y for x,y in b[k][n].items() if x!="desc"}] for n in sorted(set(a[k])&set(b[k])) if {x:y for x,y in a[k][n].items() if x!="desc"}!={x:y for x,y in b[k][n].items() if x!="desc"}}
        imports[k]=d
    imports["dylibs"]=names([x["path"] for x in a["load"]],[x["path"] for x in b["load"]])
    write(out/"dependencies.json",imports)
    write(out/"sections.json",{"official":a["sections"],"lab":b["sections"],"official_symbols":a["symtab_count"],"lab_symbols":b["symtab_count"],"official_stabs":a["stab_count"],"lab_stabs":b["stab_count"],"metadata_name_deltas":{k:names(a["strings"].get(k,[]),b["strings"].get(k,[])) for k in ("__objc_classname","__objc_methname","__objc_methtype","__swift5_reflstr","__swift5_typeref")}})
    ac,ag,ap=analyze(binaries["official"],a);bc,bg,bp=analyze(binaries["lab"],b)
    layout={n:{k:[ac[n][k],bc[n][k]] for k in ("instance_start","instance_size","ivars","properties") if ac[n][k]!=bc[n][k]} for n in sorted(set(ac)&set(bc))}
    write(out/"objc.json",{"classes":methods_diff(ac,bc,("-","+")),"categories":methods_diff(ag,bg,("-","+")),"protocols":methods_diff(ap,bp,("required_instance","required_class","optional_instance","optional_class")),"layout_changes":{n:v for n,v in layout.items() if v}})
    au,af,an,ad,at=nlist_defined(binaries["official"]);du,df,dn,dd,dt=nlist_defined(binaries["official-dsym"]);bu,bf,bn,bd,bt=nlist_defined(binaries["lab"])
    assert au==du==a["UUID"] and af==bf==6 and df==10
    write(out/"internal-symbols.json",{"official_dsym_sha256":cfg["official"]["dsym_sha256"],"official_runtime_uuid":au,"official_dsym_uuid":du,"lab_uuid":bu,"official_dsym_nlist":dn,"official_runtime_nlist":an,"lab_nlist":bn,"defined":internal_set(dd,bd,args.full),"text":internal_set(dt,bt,args.full),"classification":"Name heuristics only, not source CU attribution or proof of missing behavior."})
    am,bm=mtlb(binaries["official"]),mtlb(binaries["lab"])
    assert sorted(am)==sorted(bm)
    groups={}
    for n in sorted(am):
        x,y=am[n],bm[n];fnx,fny=x["functions"],y["functions"]
        assert [(f["name"],f["type"],f["version"]) for f in fnx]==[(f["name"],f["type"],f["version"]) for f in fny]
        rows=[]
        for f,g,u,v in zip(fnx,fny,x["records"],y["records"]):
            rows.append({"name":f["name"],"official_code_hash":f["hash"],"lab_code_hash":g["hash"],"public_metadata":{"official":u["public"],"lab":v["public"]},"private_metadata":{"official":u["private"],"lab":v["private"]}})
        groups[n]={"official":{k:v for k,v in x.items() if k not in ("functions","records")},"lab":{k:v for k,v in y.items() if k not in ("functions","records")},"records":rows}
    write(out/"metal.json",groups)
    write(out/"framework-resources.json",{"official":orpc,"lab":lrpc,"only_official":sorted(set(orpc)-set(lrpc)),"only_lab":sorted(set(lrpc)-set(orpc)),"differing":sorted(n for n in set(orpc)&set(lrpc) if orpc[n]!=lrpc[n])})
    print("COMPARISON_OK",cfg["version"],"exports",ea["official_count"],ea["lab_count"],"DSYM text",len(dt),len(bt),len(dt&bt),"shader groups",sorted(am))
if __name__=="__main__":main()
