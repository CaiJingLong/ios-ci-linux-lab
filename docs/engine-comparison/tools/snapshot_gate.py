#!/usr/bin/env python3
"""Exact source-supported Dart FeaturesString literal vs actual App AOT header.
Static mismatch gate; no physical launch claim. ARM64 device images only.
"""
import argparse, hashlib, json, pathlib, re, struct, zipfile
def sha(b): return hashlib.sha256(b).hexdigest()
def signed(n,bits): return n-(1<<bits) if n&(1<<(bits-1)) else n
def parse(b,kind):
    h=struct.unpack_from("<8I",b)
    assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==kind
    off=32;segments=[];symbols={};sym=None;versions=[]
    for _ in range(h[4]):
        cmd,size=struct.unpack_from("<II",b,off);assert size>=8 and off+size<=32+h[5]
        if cmd==0x19:
            va,ms,fo,fs=struct.unpack_from("<4Q",b,off+24);segments.append((va,fs,fo))
        if cmd==2:sym=struct.unpack_from("<4I",b,off+8)
        if cmd==0x32:versions.append(struct.unpack_from("<III",b,off+8))
        off+=size
    assert off==32+h[5] and len(versions)==1 and versions[0][0]==2 and sym
    so,ns,st,ss=sym;assert so+16*ns<=len(b) and st+ss<=len(b)
    for i in range(ns):
        ni,t,s,d,v=struct.unpack_from("<IBBHQ",b,so+16*i)
        if not ni or t&0xe0 or t&0xe!=0xe or not s:continue
        n=b[st+ni:b.index(0,st+ni,st+ss)].decode(errors="replace")
        symbols.setdefault(n,set()).add(v)
    def fmap(va):
        for start,size,fo in segments:
            if start<=va<start+size:return fo+va-start
        raise ValueError(hex(va))
    return symbols,fmap
def examine(path,ipa_sha,engine_sha):
    raw=path.read_bytes();assert sha(raw)==ipa_sha
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        eng=[n for n in z.namelist() if n.endswith('/Flutter.framework/Flutter')]
        app=[n for n in z.namelist() if n.endswith('/App.framework/App')]
        assert len(eng)==len(app)==1
        e=z.read(eng[0]);a=z.read(app[0])
    assert sha(e)==engine_sha
    symbols,fo=parse(e,6);parse(a,6)
    features=[(n,next(iter(v))) for n,v in symbols.items() if n=="__ZN4dart4Dart14FeaturesStringEPNS_12IsolateGroupENS_8Snapshot4KindE" and len(v)==1]
    assert len(features)==1,features
    targets={v for n,vs in symbols.items() if "BaseTextBuffer9AddStringEPKc" in n for v in vs}
    assert targets,[(n,v) for n,v in symbols.items() if "AddString" in n][:20]
    n,va=features[0];start=fo(va);calls=[]
    # Locate exact consecutive ADRP x1; ADD x1,x1,#imm; BL known AddString.
    for i in range(0,192,4):
        x,y,z=struct.unpack_from("<III",e,start+i)
        if x&0x9f00001f!=0x90000001 or y&0xffc003ff!=0x91000021:continue
        branch_offset=8
        if z==0x910003e0: # mov x0, sp: old compiler sets TextBuffer receiver
            branch_offset=12;z=struct.unpack_from("<I",e,start+i+12)[0]
        if z&0xfc000000!=0x94000000:continue
        pc=va+i;imm=signed(((x>>5)&0x7ffff)<<2|((x>>29)&3),21)
        ptr=(pc&~0xfff)+(imm<<12)+((y>>10)&0xfff)
        target=pc+branch_offset+(signed(z&0x03ffffff,26)<<2)
        if target not in targets:continue
        p=fo(ptr);literal=e[p:e.index(b"\0",p,p+128)].decode(errors="replace")
        if literal in ("release","product","debug"):
            calls.append({"instruction_address":hex(pc),"instruction_bytes":e[start+i:start+i+branch_offset+4].hex(),"literal_address":hex(ptr),"literal":literal,"call_target":hex(target)})
    assert len(calls)==1,calls
    matches=list(re.finditer(rb"[0-9a-f]{32}(product|release|debug) [ -~]{20,250}(?=\x00)",a))
    assert len(matches)==1,[(m.start(),m.group()[:50]) for m in matches]
    m=matches[0];header=m.group().decode();mode=m.group(1).decode()
    return {"ipa_sha256":ipa_sha,"engine_sha256":engine_sha,"app_sha256":sha(a),"features_function":n,"features_function_address":hex(va),"actual_engine_feature_literal":calls[0],"actual_app_header_offset":hex(m.start()),"actual_app_header":header,"mode_match":calls[0]["literal"]==mode,"physical_runtime_verified":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("ipa",type=pathlib.Path);p.add_argument("--ipa-sha256",required=True);p.add_argument("--engine-sha256",required=True);p.add_argument("--output",type=pathlib.Path,required=True);p.add_argument("--require-match",action="store_true");a=p.parse_args();r=examine(a.ipa,a.ipa_sha256,a.engine_sha256);a.output.write_text(json.dumps(r,indent=2)+"\n");print("SNAPSHOT_MODE_MATCH",r["mode_match"],r["actual_engine_feature_literal"],r["actual_app_header"])
    if a.require_match and not r["mode_match"]:raise SystemExit(1)
if __name__=="__main__":main()
