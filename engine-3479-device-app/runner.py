from pathlib import Path
import hashlib,io,json,struct,zipfile,subprocess,sys,os,tarfile,shutil,plistlib
from pathlib import PurePosixPath
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"engine-3479-framework-package"))
from gate import exports_trie
def sha(b):return hashlib.sha256(b).hexdigest()
def inspect(b,kind,check_chain=False,import_filter=None):
    magic,cpu,sub,ft,n,sz,flags,res=struct.unpack_from("<8I",b)
    assert magic==0xfeedfacf and cpu==0x100000c and ft==kind and 32+sz<=len(b)
    off=32;ver=[];loads=[];ids=[];rpaths=[];sym=None;exp=None;chain=None;entry=[];sections=[]
    for _ in range(n):
        c,size=struct.unpack_from("<II",b,off);assert size>=8 and off+size<=32+sz
        seg=b[off:off+size]
        if c==0x32:ver.append(struct.unpack_from("<III",seg,8))
        if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20,0x8000001c):
            o=struct.unpack_from("<I",seg,8)[0];assert 0<o<size
            name=seg[o:seg.index(b"\0",o)].decode()
            if c==0xd:ids.append(name)
            elif c==0x8000001c:rpaths.append(name)
            else:
                cur,compat=struct.unpack_from("<II",seg,16)
                loads.append(dict(path=name,command=hex(c),current=cur,compat=compat))
        if c==2:sym=struct.unpack_from("<IIII",seg,8)
        if c==0x80000033:exp=struct.unpack_from("<II",seg,8)
        if c in (0x22,0x80000022):
            fallback=struct.unpack_from("<II",seg,40)
            if fallback[1] and not exp:exp=fallback
        if c==0x80000034:chain=struct.unpack_from("<II",seg,8)
        if c==0x80000028:entry.append(struct.unpack_from("<QQ",seg,8))
        if c==0x19:
            for i in range(struct.unpack_from("<I",seg,64)[0]):
                s=seg[72+i*80:72+(i+1)*80];sections.append((s[16:32].split(b"\0",1)[0].decode(),s[:16].split(b"\0",1)[0].decode(),struct.unpack_from("<Q",s,40)[0]))
        off+=size
    assert off==32+sz and len(ver)==1 and ver[0][0]==2
    if kind in (2,6):assert flags&0x80 and not flags&0x100
    raw={};defs={};imports={}
    def add(name,ord,weak,source):
        if import_filter is not None and name not in import_filter:return
        assert 1<=ord<=len(loads),(name,ord)
        d={"provider":loads[ord-1]["path"],"weak":bool(weak)}
        if name not in imports:imports[name]={**d,"sources":[]}
        assert all(imports[name][k]==v for k,v in d.items()),(name,imports[name],d)
        imports[name]["sources"].append(source)
    if sym:
        so,ns,st,ss=sym;assert so+16*ns<=len(b) and st+ss<=len(b)
        for j in range(ns):
            ni,t,s,d,v=struct.unpack_from("<IBBHQ",b,so+16*j)
            if t&0xe0 or not t&1 or not ni:continue
            name=b[st+ni:b.index(b"\0",st+ni,st+ss)].decode()
            if not t&0x0e and not v:
                raw[name]=dict(weak=bool(d&0x40),desc=d)
                if kind!=1:add(name,d>>8,d&0x40,"nlist")
            else:defs[name]=dict(type=t,section=s,value=v)
    if chain and check_chain:
        o,size=chain;assert o+size<=len(b) and size>=28
        version,starts,ioff,symoff,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
        assert version==0 and sfmt==0 and fmt in (1,2,3)
        for i in range(nimp):
            if fmt in (1,2):
                packed=struct.unpack_from("<I",b,o+ioff+i*(4 if fmt==1 else 8))[0];ord=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
                if ord&128:ord-=256
            else:
                packed=struct.unpack_from("<Q",b,o+ioff+i*16)[0];ord=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
                if ord&32768:ord-=65536
            begin=o+symoff+nameoff;end=b.index(b"\0",begin,o+size)
            add(b[begin:end].decode(),ord,weak,"chained-fixups")
    exports=sorted(exports_trie(b[exp[0]:sum(exp)])) if exp and exp[1] else []
    return dict(sha256=sha(b),bytes=len(b),platform=ver[0],flags=hex(flags),filetype=kind,install_name=ids,rpaths=rpaths,loads=loads,undefined=raw,defined=defs,actual_imports=imports,exports=exports,entry=entry,sections=sections)
# Fresh AOT App.framework was generated in this workflow from only the new
def main():
    root,out,sdk,tools=map(Path,sys.argv[1:]); out.mkdir(parents=True,exist_ok=True)
    src=Path(__file__).resolve().parent
    def dump(n,v):(out/n).write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
    def pin(p,n,h):assert p.stat().st_size==n and sha(p.read_bytes())==h
    pin(root/"framework.zip",5750784,"01ee9444770595d2318a76a1ce623ade7c9d84007c6a725a515d9762fff13f8c")
    pin(root/"strict.zip",14663935,"be394ac8b50ec85db76b63d73597648debeff546bc52d6c23d997e597b56bb6f")
    z=zipfile.ZipFile(root/"strict.zip");assert z.testzip() is None
    with zipfile.ZipFile(root/"framework.zip") as pkg:
        assert pkg.testzip() is None
        receipt=json.loads(pkg.read("old-framework-package-receipt.json"))
        assert receipt["engine_revision"]=="89c39edfdfae2949f6806e4a315c0c08522238b7" and receipt["strict_artifact"]==18417144622 and receipt["public_exports_verified"]==57 and receipt["source_resource_count"]==22 and receipt["actual_consumer_strict_link_exit"]==0 and not receipt["device_runtime_verified"] and not receipt["stock_binary_used"]
        tb=pkg.read("flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz")
        assert len(tb)==5737747 and sha(tb)=="dee16d846278fbbebc9650dd6196309625279d46c7d5b2984af56845593a3121"
        stage=root/"framework-stage";stage.mkdir()
        ff={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as tar:
            for m in tar:
                p=PurePosixPath(m.name)
                assert not p.is_absolute() and ".." not in p.parts
                if m.isdir():continue
                assert m.isfile() and m.name not in ff
                ff[m.name]=(tar.extractfile(m).read(),m.mode)
        man=json.loads(ff["diagnostic-package-manifest.json"][0])
        assert set(ff)==set(man["files"])|{"diagnostic-package-manifest.json"} and len(ff)==29
        for n,r in man["files"].items():
            data,mode=ff[n];assert len(data)==r["bytes"] and sha(data)==r["sha256"] and oct(mode)==r["mode"]
        for n,(data,mode) in ff.items():
            p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);p.chmod(mode)
    fw=stage/"Flutter.framework/Flutter";pin(fw,17088168,"cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c")
    assert fw.read_bytes()==z.read("production-without-compute-test.dylib")
    contract=json.loads(z.read("projected-provider-evidence.json"))["providers"]
    by={n:r for r in contract for n in r["symbols"]}
    fwinfo=inspect(fw.read_bytes(),6,True)
    aidoku=(root/"provider-aidoku.ipa").read_bytes()
    assert len(aidoku)==1715569 and sha(aidoku)=="9fe74d90a60ce30d388ab9e95f5e656f5a1cdb98e13e962d74d96bdcaf7a82fb"
    with zipfile.ZipFile(io.BytesIO(aidoku)) as zi: app=zi.read("Payload/Aidoku.app/Aidoku")
    if struct.unpack_from(">I",app)==(0xcafebabe,):
        rows=[struct.unpack_from(">IIIII",app,8+20*i) for i in range(struct.unpack_from(">I",app,4)[0])]
        hits=[r for r in rows if r[0]==0x100000c and r[1]==0];assert len(hits)==1
        _,_,o,size,_=hits[0];app=app[o:o+size]
    assert sha(app)=="d534b6c1b8abb83c2b3cc1987a0b0ef70924e3b4e52c6126ac2b759c8f2ade34"
    real=inspect(app,2,True,{"_UIApplicationMain"});assert real["platform"][:2]==(2,0xe0000)
    obs=real["actual_imports"]["_UIApplicationMain"];assert obs["provider"]=="/System/Library/Frameworks/UIKit.framework/UIKit" and not obs["weak"] and set(obs["sources"])=={"nlist","chained-fixups"}
    uikit=by["_OBJC_CLASS_$_UIWindow"];assert uikit["install_name"]==obs["provider"] and uikit["compatibility"]==next(l["compat"] for l in real["loads"] if l["path"]==obs["provider"])
    by["_UIApplicationMain"]=uikit
    obj=root/"Runner.o"
    args=[tools/"clang","-target","arm64-apple-ios15.0","-fno-objc-arc","-fblocks","-isysroot",sdk,"-F"+str(stage),"-fmodules","-fimplicit-module-maps","-fmodules-cache-path="+str(root/"module-cache"),"-Werror=implicit-function-declaration","-Rmodule-import","-c",src/"Runner.m","-o",obj]
    q=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=180)
    (out/"actual-runner-compile.log").write_text(q.stdout+q.stderr);assert q.returncode==0 and "module 'Flutter'" in q.stderr
    dump("actual-runner-compile.argv.json",list(map(str,args)))
    ro=inspect(obj.read_bytes(),1);assert ro["platform"][:2]==(2,0xf0000) and "_main" in ro["defined"] and "_OBJC_CLASS_$_OldLabSceneDelegate" in ro["defined"]
    fr=set(ro["undefined"]) & set(fwinfo["exports"])
    sr=set(ro["undefined"])-fr
    assert fr=={"_OBJC_CLASS_$_FlutterAppDelegate","_OBJC_CLASS_$_FlutterSceneDelegate","_OBJC_CLASS_$_FlutterViewController","_OBJC_METACLASS_$_FlutterSceneDelegate"}
    assert all(n in by for n in sr)
    sr.add("_malloc")
    spec={}
    for n in sorted(sr):
        r=by[n];spec.setdefault((r["install_name"],r["current"],r["compatibility"]),[]).append(n)
    def ver(v):return f"{v>>16}.{(v>>8)&255}.{v&255}"
    t=[]
    for i,((path,current,compat),names) in enumerate(sorted(spec.items())):
        p=root/f"runner-contract-{i}.tbd"
        p.write_text("--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+json.dumps(path)+"\ncurrent-version: "+ver(current)+"\ncompatibility-version: "+ver(compat)+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(n) for n in names)+" ]\n...\n")
        if path=="/usr/lib/libSystem.B.dylib":t.extend(["-needed_library",p])
        else:t.append(p)
    exe=root/"Runner"
    argv=[tools/"ld64.lld","-arch","arm64","-platform_version","ios","15.0","15.0","-pie","-e","_main","-undefined","error","--error-limit=0","-fixup_chains","-rpath","@executable_path/Frameworks",obj,fw,*t,"-o",exe]
    dump("actual-runner-strict-link.argv.json",list(map(str,argv)))
    q=subprocess.run(list(map(str,argv)),capture_output=True,text=True,timeout=180)
    (out/"actual-runner-strict-link.log").write_text(q.stdout+q.stderr);assert q.returncode==0
    rexe=inspect(exe.read_bytes(),2,True)
    assert rexe["platform"][:2]==(2,0xf0000) and rexe["entry"] and rexe["rpaths"]==["@executable_path/Frameworks"]
    assert fr<=set(rexe["actual_imports"])
    for n,r in rexe["actual_imports"].items():
        assert not r["weak"] and set(r["sources"])=={"nlist","chained-fixups"}
        assert r["provider"]==("@rpath/Flutter.framework/Flutter" if n in fr else by[n]["install_name"])
    runnerproof={"native":ro["sha256"],"actual_runner":rexe["sha256"],"bytes":rexe["bytes"],"imports":len(rexe["actual_imports"]),"flutter_imports":sorted(fr),"actual_imports":rexe["actual_imports"],"strict_exit":0,"actual_observed_UIApplicationMain":obs,"provider_receipt_source":"Aidoku/Aidoku v0.4 public iPhoneOS app nlist and chained metadata only"}
    dump("old-runner-proof.json",runnerproof)
    print("ACTUAL_OLD_RUNNER_STRICT_LINK",json.dumps(runnerproof),flush=True)
    
if __name__=='__main__': main()
