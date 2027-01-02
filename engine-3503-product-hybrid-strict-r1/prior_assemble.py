"""Fail-closed post-link assembler for eventual actual Linux-built device dylib.

No binary is supplied by this experiment. A future genuine strict aggregate
must explicitly supply both binary and link proof. Packaging never signs it.
"""
import argparse, hashlib, json, pathlib, plistlib, shutil, struct, tempfile
from xml.sax.saxutils import escape
class GateError(RuntimeError):pass
def require(v,msg):
    if not v:raise GateError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def readj(p):
    require(p.is_file(),f"missing manifest: {p}");return json.loads(p.read_text())
def exports_trie(data):
    result=set();seen=set()
    def uleb(off):
        val=0;shift=0
        while True:
            require(off<len(data) and shift<=63,"invalid export trie uleb")
            b=data[off];off+=1;val|=(b&127)<<shift
            if not b&128:return val,off
            shift+=7
    def walk(node,prefix,depth):
        require(depth<256 and node<len(data) and (node,prefix) not in seen,"invalid repeated export trie")
        seen.add((node,prefix));size,off=uleb(node)
        if size:
            flags,_=uleb(off)
            # Actual definitions only, not reexports.
            if not flags&8:result.add(prefix)
        off+=size;require(off<len(data),"invalid terminal length")
        n=data[off];off+=1
        for i in range(n):
            end=data.find(b"\0",off);require(end>=off,"invalid export edge")
            edge=data[off:end].decode("utf8","strict");child,off=uleb(end+1)
            walk(child,prefix+edge,depth+1)
    walk(0,"",0);return result
def macho(b):
    require(len(b)>=32,"binary not native Mach-O")
    magic,cpu,sub,filetype,n,size,flags,res=struct.unpack_from("<IIIIIIII",b)
    require(magic==0xfeedfacf and cpu==0x0100000c and filetype==6,"expected thin ARM64 MH_DYLIB")
    require(flags&0x80 and not flags&0x100,"expected two-level namespace, not FORCE_FLAT")
    require(32+size<=len(b),"invalid Mach-O commands")
    off=32;platform=[];dylibs=[];idname=[];sym=None;exptrie=None;chain=None
    for _ in range(n):
        c,z=struct.unpack_from("<II",b,off)
        require(z>=8 and off+z<=32+size,"invalid load command")
        if c==0x32:platform.append(struct.unpack_from("<II",b,off+8))
        elif c==0x25:platform.append((2,struct.unpack_from("<I",b,off+8)[0]))
        elif c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20):
            p=struct.unpack_from("<I",b,off+8)[0]
            require(0<p<z,"invalid dylib name offset")
            end=b.find(b"\0",off+p,off+z);require(end>=off+p,"invalid dylib name")
            name=b[off+p:end].decode("utf8","strict")
            (idname if c==0xd else dylibs).append(name)
        elif c==2:sym=struct.unpack_from("<IIII",b,off+8)
        elif c==0x80000033:exptrie=struct.unpack_from("<II",b,off+8)
        elif c in (0x22,0x80000022):
            fallback=struct.unpack_from("<II",b,off+40)
            if fallback[1] and not exptrie:exptrie=fallback
        elif c==0x80000034:chain=struct.unpack_from("<II",b,off+8)
        off+=z
    require(platform==[(2,0xf0000)],f"expected iPhoneOS min15.0, observed {platform}")
    require(idname==["@rpath/Flutter.framework/Flutter"],f"incorrect install name {idname}")
    require(exptrie and exptrie[1] and exptrie[0]+exptrie[1]<=len(b),"missing export trie")
    exports=exports_trie(b[exptrie[0]:exptrie[0]+exptrie[1]])
    # Positive allowed dependencies must be real named provider files, not flat /
    # dynamic lookup or fabricated local libraries. Extra @rpath runtime libs
    # require a future explicit bundled-dependency design, not silently accepted.
    require(dylibs and all(x.startswith(("/System/Library/Frameworks/","/usr/lib/")) for x in dylibs),f"non-system dylib dependency: {dylibs}")
    imports={}
    def record(name,ordinal):
        require(1<=ordinal<=len(dylibs),f"non-two-level or unbound import {name} ordinal={ordinal}")
        provider=dylibs[ordinal-1]
        require(name not in imports or imports[name]==provider,f"ambiguous import {name}")
        imports[name]=provider
    if sym:
        so,ns,st,ss=sym
        require(so+16*ns<=len(b) and st+ss<=len(b),"invalid symtab")
        for i in range(ns):
            ix,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
            if (t&0xe)==0 and t&1 and not t&0xe0:
                end=b.find(b"\0",st+ix,st+ss);require(end>=st+ix,"invalid symbol")
                name=b[st+ix:end].decode("utf8","strict")
                record(name,desc>>8)
    if chain:
        o,z=chain;require(o+z<=len(b) and z>=28,"invalid chained fixups")
        version,starts,io,sy,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
        require(version==0 and sfmt==0 and fmt in (1,2,3),"unsupported chained import encoding")
        for i in range(nimp):
            if fmt in (1,2):
                packed=struct.unpack_from("<I",b,o+io+i*(4 if fmt==1 else 8))[0];ordn=packed&255;nameoff=packed>>9
                if ordn&128:ordn-=256
            else:
                packed=struct.unpack_from("<Q",b,o+io+i*16)[0];ordn=packed&65535;nameoff=packed>>32
                if ordn&32768:ordn-=65536
            start=o+sy+nameoff;end=b.find(b"\0",start,o+z)
            require(end>=start,"invalid chained name")
            record(b[start:end].decode("utf8","strict"),ordn)
    require(imports,"no observed two-level dynamic import metadata")
    return {"platform":2,"minimum_ios":"15.0","install_name":idname[0],"dylibs":dylibs,"exports":sorted(exports),"imports":imports}
def assemble(inputs,binary,linkproof,out):
    require(not out.exists(),"output already exists, refusing overwrite")
    m=readj(inputs/"manifest.json")
    require(m.get("schema")=="source-only-flutter-framework-inputs-v1" and m.get("status")=="nonbinary-inputs-only","invalid input manifest")
    require(binary.is_file() and binary.stat().st_size>0,"actual complete linked Flutter binary required")
    p=readj(linkproof)
    require(p.get("schema")=="strict-full-flutter-source-link-proof-v1","actual strict full source link proof required")
    require(p.get("status")=="strict-complete" and p.get("strict_link_exit")==0 and p.get("undefined_policy")=="error","strict linked source output required")
    require(p.get("engine_revision")==m["engine_revision"] and p.get("build_mode")=="release" and p.get("minimum_ios")=="15.0","link proof revision/mode/platform mismatch")
    require(p.get("origin")=="linux-source-built" and p.get("whole_framework_feature_profile")=="full" and p.get("unresolved_non_system")==[],"no prebuilt binary/reduced feature/unresolved imports")
    require(p.get("missing_runtime_target_identities")==[] and p.get("actual_source_selection_manifest_sha256") and p.get("source_link_run_url"),"full proven actual target selection required")
    require(isinstance(p.get("compiler_version"),str) and p["compiler_version"],"actual compiler version required")
    require(p.get("link_argv") and "-undefined" in p["link_argv"] and "error" in p["link_argv"],"actual strict link argv missing")
    require(not any(v in {"dynamic_lookup","-flat_namespace","-undefined=dynamic_lookup"} for v in p["link_argv"]),"permissive link option")
    b=binary.read_bytes();require(sha(b)==p.get("binary_sha256"),"linked binary SHA mismatch")
    a=macho(b)
    required=set(m["required_public_export_symbols"])
    require(required<=set(a["exports"]),f"missing actual public exports: {sorted(required-set(a['exports']))}")
    require(p.get("observed_system_import_providers")==a["imports"],"observed actual provider ordinals do not exactly match strict proof")
    # Every staged nonbinary file must match source-derived payload manifest.
    payload=inputs/"payload"
    for name,record in m["inputs"].items():
        path=pathlib.PurePosixPath(name);require(not path.is_absolute() and ".." not in path.parts,"bad input path")
        f=payload/name;require(f.is_file() and not f.is_symlink() and f.stat().st_size==record["size"] and sha(f.read_bytes())==record["sha256"],f"input SHA mismatch {name}")
    require(not (payload/"Flutter").exists(),"unexpected binary in source inputs")
    # A genuine framework is created atomically only after all gates pass.
    out.parent.mkdir(parents=True,exist_ok=True)
    license_names=("LICENSE","LICENSE.flutter-source","LICENSE.icu-source")
    require(not any((out.parent/name).exists() for name in license_names),"refusing to overwrite sibling source licenses")
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        stage=pathlib.Path(td)/"Flutter.framework";stage.mkdir()
        for name in m["inputs"]:
            if name.startswith(("Headers/","Modules/")) or name in ("PrivacyInfo.xcprivacy","icudtl.dat"):
                target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(payload/name,target)
        txt=(payload/"Info.plist.template").read_text().format(revision=escape(m["engine_revision"]),clang_version=escape(p["compiler_version"]),min_version="15.0",build_mode="release")
        v=plistlib.loads(txt.encode())
        require(v["CFBundleExecutable"]=="Flutter" and v["CFBundlePackageType"]=="FMWK" and v["ClangVersion"]==p["compiler_version"],"invalid generated plist")
        (stage/"Info.plist").write_text(txt)
        shutil.copyfile(binary,stage/"Flutter");(stage/"Flutter").chmod(0o755)
        require(sha((stage/"Flutter").read_bytes())==sha(b),"copied binary mismatch")
        # License at output root follows upstream GN copy_license; bundled alongside
        # framework as sibling, not converted into fake framework resources.
        copied=[]
        try:
            for name in license_names:
                target=out.parent/name
                with target.open("xb") as fp:fp.write((payload/name).read_bytes())
                copied.append(target)
            stage.rename(out)
        except Exception:
            for target in copied:target.unlink()
            raise
    return {"scope":"unsigned genuine source-built framework layout, not runtime or Xcode acceptance","binary_sha256":sha(b),"macho":a}
if __name__=="__main__":
    pa=argparse.ArgumentParser();pa.add_argument("--inputs",type=pathlib.Path,required=True);pa.add_argument("--binary",type=pathlib.Path,required=True);pa.add_argument("--link-proof",type=pathlib.Path,required=True);pa.add_argument("--out",type=pathlib.Path,required=True)
    args=pa.parse_args()
    try: print(json.dumps(assemble(args.inputs,args.binary,args.link_proof,args.out),indent=2))
    except GateError as exc:raise SystemExit("REFUSED: "+str(exc))
