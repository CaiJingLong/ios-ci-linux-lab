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

def extras(b,expected_id,allowed_local=()):
 # Inspect actual two-level imports, including reference strength and load commands.
 require(struct.unpack_from("<IIII",b)==(0xfeedfacf,0x0100000c,struct.unpack_from("<I",b,8)[0],6),"expected ARM64 dylib")
 n,sz,flags=struct.unpack_from("<III",b,16);require(flags&0x80 and not flags&0x100,"flat namespace")
 off=32;idname=[];loads=[];rpaths=[];vers=[];sym=None;chain=None;code_signature=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+sz,"bad load command")
  if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20,0x8000001c):
   q=struct.unpack_from("<I",b,off+8)[0];end=b.find(b"\0",off+q,off+s);require(0<q<s and end>=off+q,"bad dylib/rpath")
   name=b[off+q:end].decode()
   if c==0xd:idname.append(name)
   elif c==0x8000001c:rpaths.append(name)
   else:loads.append({"install_name":name,"load_command":hex(c),"weak_load":c==0x80000018})
  elif c==0x32:vers.append(struct.unpack_from("<II",b,off+8))
  elif c==2:sym=struct.unpack_from("<IIII",b,off+8)
  elif c==0x80000034:chain=struct.unpack_from("<II",b,off+8)
  elif c==0x1d:code_signature.append(list(struct.unpack_from("<II",b,off+8)))
  off+=s
 require(idname==[expected_id] and vers==[(2,0xf0000)],"install name or minOS mismatch")
 require(all(x["install_name"].startswith(("/System/Library/Frameworks/","/usr/lib/")) or x["install_name"] in allowed_local for x in loads),"unexpected load provider")
 require(not rpaths,"unexpected embedded rpath")
 imports={}
 def add(name,ordinal,weak,source):
  require(1<=ordinal<=len(loads),"nonordinary ordinal "+name)
  v={"provider":loads[ordinal-1]["install_name"],"weak":bool(weak)}
  if name not in imports: imports[name]={**v,"observations":[]}
  require(imports[name]["provider"]==v["provider"] and imports[name]["weak"]==v["weak"],"import strength/provider disagreement "+name)
  imports[name]["observations"].append(source)
 if sym:
  so,ns,st,ss=sym
  for i in range(ns):
   ix,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
   if (t&0xe)==0 and t&1 and not t&0xe0:
    end=b.find(b"\0",st+ix,st+ss);require(end>=st+ix,"bad symbol")
    add(b[st+ix:end].decode(),desc>>8,desc&0x40,"nlist")
 if chain:
  o,z=chain;v,starts,io,sy,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
  require(v==0 and sfmt==0 and fmt in (1,2,3),"unsupported chained imports")
  for i in range(nimp):
   if fmt in (1,2):
    packed=struct.unpack_from("<I",b,o+io+i*(4 if fmt==1 else 8))[0];ordinal=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
    if ordinal&128:ordinal-=256
   else:
    packed=struct.unpack_from("<Q",b,o+io+i*16)[0];ordinal=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
    if ordinal&32768:ordinal-=65536
   begin=o+sy+nameoff;end=b.find(b"\0",begin,o+z);require(end>=begin,"bad chained name")
   add(b[begin:end].decode(),ordinal,weak,"chained-fixups")
 require(imports,"no actual import evidence")
 return {"install_name":expected_id,"platform":2,"minimum":"15.0","loads":loads,"rpaths":rpaths,"imports":imports,"code_signature_load_commands":code_signature,"application_extension_safe":bool(flags&0x02000000)}

import io,tarfile,gzip,subprocess,zipfile,sys,re
PIN="89c39edfdfae2949f6806e4a315c0c08522238b7"
ARCHIVE_SHA="be394ac8b50ec85db76b63d73597648debeff546bc52d6c23d997e597b56bb6f"
ARCHIVE_SIZE=14663935
BIN_SHA="cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c"
BIN_SIZE=17088168
STRICT_RUN=53179276082
STRICT_ART=18417144622
STRICT_HEAD="bb147286618c240a9131707092fa45257552949c"
PROF="production-without-compute-test"
SHADERS={
 "_impeller_entity_shaders_data":(231339,"4ac23e7de2dc4e55df8d636cce015c826baef497b910a87bbc1cc1b42da9b33f"),
 "_impeller_framebuffer_blend_shaders_data":(10996,"245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f"),
 "_impeller_modern_shaders_data":(20105,"e94fe523376434cc27e5344252f07af2c7fadd6989aa369d8dcbd24a6246b919")}
def run(out,name,args):
 args=list(map(str,args));(out/(name+".argv.json")).write_text(json.dumps(args,indent=2)+"\n")
 q=subprocess.run(args,text=True,capture_output=True,timeout=120);(out/(name+".log")).write_text(q.stdout+q.stderr)
 require(q.returncode==0,name+" failed: "+q.stderr[-6000:]);return q
def check_shader_bytes(b,meta):
 sections=[];sym=None;pos=32
 for _ in range(struct.unpack_from("<I",b,16)[0]):
  c,s=struct.unpack_from("<II",b,pos)
  if c==0x19:
   count=struct.unpack_from("<I",b,pos+64)[0]
   require(72+80*count<=s,"bad linked section list")
   for i in range(count):
    off=pos+72+80*i;addr,size,fo=struct.unpack_from("<QQI",b,off+32)
    sections.append((addr,size,fo))
  elif c==2:sym=struct.unpack_from("<IIII",b,pos+8)
  pos+=s
 require(sym is not None,"missing linked nlist")
 so,ns,st,ss=sym;symbols={}
 for i in range(ns):
  ix,t,sec,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
  if t&0xe0 or t&0xe!=0xe or not sec:continue
  end=b.find(b"\0",st+ix,st+ss)
  if end<0:continue
  name=b[st+ix:end].decode(errors="replace")
  if name.startswith("_impeller_") and name.endswith(("_data","_length")):
   addr,size,fo=sections[sec-1];require(addr<=val<addr+size,"shader symbol outside linked section")
   symbols[name]=(fo+val-addr,addr+size-val)
 rows={}
 for name,(n,h) in SHADERS.items():
  length=name.removesuffix("_data")+"_length"
  require(name in symbols and length in symbols,"shader data/length symbol absent")
  off,remaining=symbols[name];loff,lrem=symbols[length];require(remaining>=n and lrem>=8 and off+n<=len(b) and loff+8<=len(b),"shader bytes outside linked section")
  data=b[off:off+n];value=struct.unpack_from("<Q",b,loff)[0]
  require(value==n and data.startswith(b"MTLB") and sha(data)==h,"actual embedded shader bytes or length mismatch")
  r=meta["native_embedded_shader_payload_receipts"][name]
  require(r["actual_payload_hash_match"] and r["linked_length_symbol_matches"] and r["expected_sha256"]==h and r["expected_bytes"]==n and not r["test_only"],"wrong strict shader receipt")
  rows[name]={"bytes":n,"sha256":h,"actual_file_offset":off,"actual_linked_length":value}
 require("_impeller_compute_shaders_data" not in symbols and "_impeller_compute_shaders_length" not in symbols,"test-only compute shader embedded in production")
 return rows
def gate(zip_path,inp,consumer_proof,out,tools):
 require(zip_path.stat().st_size==ARCHIVE_SIZE and sha(zip_path.read_bytes())==ARCHIVE_SHA,"wrong successful production-link artifact")
 z=zipfile.ZipFile(zip_path);require(z.testzip() is None,"strict artifact CRC failure")
 read=lambda f:json.loads(z.read(f))
 p=read(PROF+".json");meta=read(PROF+".candidate-macho-metadata.json");ss=read("strict-summary.json")
 require(ss["engine"]==PIN and ss["actual_source_overlay_count"]==7 and ss["actual_CRT_direct_supplement"]==1 and ss["actual_Swift56_regular_archive_supplement"]==1 and not ss["prior_artifacts_modified"] and not ss["framework_created"] and not ss["system_provider_runtime_verified"],"wrong actual old strict lineage")
 require(p["profile"]==PROF and p["exit"]==0 and p["actual_unique_undefined"]==[] and p["actual_unique_undefined_count"]==0 and p["other_link_errors"]==[] and z.read(PROF+".stderr")==b"","old production strict link not genuinely clean")
 require(p["strict_undefined_error_link"] and p["error_limit_unlimited"] and "--error-limit=0" in p["argv"] and p["argv"][p["argv"].index("-undefined")+1]=="error" and not any(x in ("dynamic_lookup","-flat_namespace","-undefined=dynamic_lookup","-all_load","-force_load") for x in p["argv"]),"non-strict or forced load link")
 require(p["candidate_inspection_completed"] and p["native_candidate_structural_core_ok"] and p["natural_archive_search_only"] and not p["runtime_force_load_override_used"] and p["production_all_three_shader_payload_hashes_match"],"strict native structural or archive evidence missing")
 require(not p["actual_SDK_used"] and not p["device_runtime_verified"] and not p["framework_created"],"unexpected prior runtime or SDK claim")
 require(p["original_slot_count"]==3069 and p["rsp_sha256"]=="5f22872c90e2661edb56b1267c7a44ac83921b8a0f81d060b4d1d24a23a0bf34" and sha(z.read(PROF+".rsp"))==p["rsp_sha256"] and b"embed_mtl_compute_shaders.compute_shaders.o" not in z.read(PROF+".rsp"),"production test omission proof mismatch")
 a=read("actual-native-admission.json");snap=read("snapshot-restored.json");over=read("overlay-reselection.json");ar=read("archive-receipt.json")
 require(a["engine"]==PIN and a["native_objects_admitted"]==3070 and a["native_payload_admission_verified"] and a["production_shader_alternate_slots"]==3 and a["Swift_alternate_slots"]==9 and a["test_only_shader_slot"]==1 and len(a["ordered_native_receipts"])==3070,"actual old complete selected source graph mismatch")
 require(snap["actual_all_members_rehashed"] and snap["actual_six_archives_member_readback_verified"] and snap["native_slots"]==3070 and snap["support_objects"]==4 and over["all_six_actual_readbacks_verified"] and over["overlay_count"]==7 and over["original_graph_order_preserved"] and ar["all_original_archives_reconstructed"] and ar["archive_count"]==6,"actual snapshot/archive proof mismatch")
 require(a["baseline_selection_sha256"]==snap["baseline_selection_sha256"]==over["baseline_selection_sha256"],"different baseline snapshot lineage")
 require(meta["native_sha256"]==p["diagnostic_dylib_sha256"]==BIN_SHA and meta["native_bytes"]==p["diagnostic_dylib_bytes"]==BIN_SIZE,"wrong production native binary proof")
 b=z.read(PROF+".dylib");require(len(b)==BIN_SIZE and sha(b)==BIN_SHA,"production dylib SHA mismatch")
 require(meta["cpu"]=="ARM64" and meta["filetype"]=="MH_DYLIB" and meta["platform"]==2 and meta["minimum"]==0xf0000 and meta["install_name"]=="@rpath/Flutter.framework/Flutter" and meta["actual_provider_binding_mismatches"]==[] and meta["special_or_unbound_ordinal_imports"]==[] and not meta["dynamic_lookup_import_present"],"bad measured native structure")
 actual=macho(b);ex=extras(b,"@rpath/Flutter.framework/Flutter")
 require(set(actual["exports"])==set(meta["actual_export_trie_symbols"]) and len(actual["exports"])==567 and meta["actual_export_count"]==567,"export trie differs from strict metadata")
 expected_imports={r["symbol"]:(r["provider"],r["weak_reference"]) for r in meta["actual_dynamic_imports"]}
 observed_imports={n:(r["provider"],r["weak"]) for n,r in ex["imports"].items()}
 require(expected_imports==observed_imports and len(expected_imports)==931 and sum(v[1] for v in observed_imports.values())==9,"actual imports/strength differ from strict metadata")
 require([r["install_name"] for r in ex["loads"]]==[r["path"] for r in meta["actual_loaded_dylibs"]],"actual dylib load order mismatch")
 require(ex["application_extension_safe"] and not ex["rpaths"],"unexpected extension profile or rpath")
 shaders=check_shader_bytes(b,meta)
 m=readj(inp/"manifest.json");require(m["engine_revision"]==PIN and m["public_header_count"]==19 and len(m["inputs"])==26 and not m["official_metadata"]["binary_retrieved"] and not m["official_metadata"]["stock_members_retrieved"] and not m["assembly_ready"],"wrong old independent source manifest")
 required=set(m["required_public_export_symbols"]);require(len(required)==57 and required<=set(actual["exports"]),"missing real old public export "+str(sorted(required-set(actual["exports"]))))
 # Never modify previous framework candidates; stage only genuine old production selected bytes.
 stage=out/"old-diagnostic-stage";require(not stage.exists(),"refusing package overwrite");fw=stage/"Flutter.framework";fw.mkdir(parents=True)
 source_files={}
 for n,r in m["inputs"].items():
  src=inp/"payload"/n;require(src.is_file() and not src.is_symlink(),"missing or unsafe source payload "+n)
  sb=src.read_bytes();require(len(sb)==r["size"] and sha(sb)==r["sha256"],"source input differs "+n)
  if n.startswith(("Headers/","Modules/")) or n in ("PrivacyInfo.xcprivacy","icudtl.dat"):
   target=fw/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(sb);source_files[n]=r["sha256"]
  elif n in ("LICENSE","LICENSE.flutter-source","LICENSE.icu-source"):(stage/n).write_bytes(sb)
 require(len(source_files)==22 and "Flutter" not in source_files,"invalid old resource count")
 compiler=subprocess.check_output([str(tools/"clang"),"--version"],text=True).splitlines()[0];require("80743bd43fd5b38fedc503308e7a652e23d3ec93" in compiler,"wrong old compiler")
 text=(inp/"payload/Info.plist.template").read_text().format(revision=escape(PIN),min_version="15.0",build_mode="release",clang_version=escape(compiler))
 info=plistlib.loads(text.encode());require(info["CFBundleExecutable"]=="Flutter" and info["CFBundlePackageType"]=="FMWK" and info["FlutterEngine"]==PIN and info["MinimumOSVersion"]=="15.0" and info["ClangVersion"]==compiler and info["CFBundleIdentifier"]=="io.flutter.flutter","wrong generated old plist")
 (fw/"Info.plist").write_text(text);(fw/"Flutter").write_bytes(b);(fw/"Flutter").chmod(0o755)
 require(sha((fw/"Flutter").read_bytes())==BIN_SHA,"stage copied wrong binary")
 require(not (fw/"_CodeSignature").exists(),"unexpected copied signature")
 # Genuine separately compiled 19-header, 30-reference public ObjC consumer.
 cp=readj(consumer_proof/"header-consumer-compile-receipt.json")
 require(cp["source_input_manifest_sha256"]==sha((inp/"manifest.json").read_bytes()) and cp["engine_revision"]==PIN and cp["actual_module_import"] and not cp["apple_sdk_used"],"consumer old public header receipt mismatch")
 obj=consumer_proof/"PublicConsumer.o";require(sha(obj.read_bytes())==cp["results"]["PublicConsumer"]["native"]["sha256"],"consumer actual native SHA mismatch")
 expected=set(cp["expected_consumer_flutter_imports"]);require(len(expected)==30 and expected<=required,"consumer required public imports mismatch")
 u=run(out,"actual-consumer-undefined",[tools/"llvm-nm","-u","-j",obj]);undef=set(u.stdout.splitlines());require(undef==set(cp["actual_consumer_undefined"]) and expected<=undef,"consumer native undefined mismatch")
 selector_stubs={n for n in undef if n.startswith("_objc_msgSend$")}
 system=undef-expected-selector_stubs
 if selector_stubs:system.add("_objc_msgSend")
 projection=read("projected-provider-evidence.json")
 providers={v["install_name"]:v for v in projection["providers"]}
 loads={x["path"]:x for x in meta["actual_loaded_dylibs"]}
 assigned={}
 for n in system:
  require(n in observed_imports and not observed_imports[n][1],"actual candidate lacks consumer system provider "+n)
  path=observed_imports[n][0];require(path in providers and n in providers[path]["symbols"] and path in loads,"unverified consumer provider "+n)
  assigned.setdefault(path,set()).add(n)
 contracts=out/"consumer-observed-interfaces";contracts.mkdir()
 tbds=[];ver=lambda x:f"{x>>16}.{(x>>8)&255}.{x&255}"
 for i,(path,names) in enumerate(sorted(assigned.items())):
  row=loads[path];p0=contracts/f"contract-{i}.tbd"
  p0.write_text("--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+json.dumps(path)+"\ncurrent-version: "+ver(row["current"])+"\ncompatibility-version: "+ver(row["compatibility"])+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(n) for n in sorted(names))+" ]\n...\n")
  tbds.append(p0)
 consumer=out/"PublicConsumer.diagnostic.dylib"
 argv=[tools/"ld64.lld","-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-install_name","@rpath/PublicConsumer.diagnostic.dylib","-undefined","error","--error-limit=0",obj,fw/"Flutter",*tbds,"-o",consumer]
 run(out,"actual-old-public-consumer-strict-link",argv)
 cb=consumer.read_bytes();cx=extras(cb,"@rpath/PublicConsumer.diagnostic.dylib",("@rpath/Flutter.framework/Flutter",))
 require({n for n,r in cx["imports"].items() if r["provider"]=="@rpath/Flutter.framework/Flutter"}==expected,"consumer actual Flutter import set differs")
 require({n for n,r in cx["imports"].items() if r["provider"]!="@rpath/Flutter.framework/Flutter"}==system,"unexpected extra consumer system import")
 for n in system:require(cx["imports"][n]["provider"]==observed_imports[n][0] and not cx["imports"][n]["weak"],"consumer actual provider/strength mismatch")
 # No packaged bytes emitted until all link, resource and ABI checks pass.
 readme="""Experimental Flutter 3.47.9 source-derived production-profile Flutter.framework. The actual Engine was strictly linked on Linux, with original target slots represented by retained native source/compatibility profiles and genuine supplemental compiler-runtime and Swift compatibility archive. Three production Metal libraries are source-derived candidates, not vendor Metal binaries; test-only Compute embed excluded. 57/57 source public exports and 22/22 source resources, 30 actual Flutter public consumer imports plus observed system imports passed static link. This is not an untouched upstream output, not Apple SDK/linker verification, not signed, not verified on a physical device, and not a production/App Store candidate. Swift and Metal compatibility and voucher runtime SPI limitations remain. Use only for controlled experiments. No stock Flutter executable, Mac build, or copied signature was used.
"""
 (stage/"README-DIAGNOSTIC.txt").write_text(readme)
 files={}
 for f in sorted(stage.rglob("*")):
  if f.is_file():
   require(not f.is_symlink(),"unsafe package symlink")
   files[str(f.relative_to(stage))]={"bytes":f.stat().st_size,"sha256":sha(f.read_bytes()),"mode":oct(f.stat().st_mode&0o777)}
 package_manifest={"engine_revision":PIN,"build_mode":"release","scope":"unsigned-old-linux-source-profile-diagnostic-framework","strict_run":STRICT_RUN,"strict_artifact":STRICT_ART,"strict_head":STRICT_HEAD,"strict_zip_sha256":ARCHIVE_SHA,"production_profile":PROF,"production_binary_sha256":BIN_SHA,"files":files,"device_runtime_verified":False,"physical_gpu_verified":False,"apple_sdk_used":False,"stock_binary_used":False,"mac_build_used":False,"voucher_spi_not_app_safe":True}
 (stage/"diagnostic-package-manifest.json").write_text(json.dumps(package_manifest,indent=2,sort_keys=True)+"\n")
 manifest_path=stage/"diagnostic-package-manifest.json";files[str(manifest_path.relative_to(stage))]={"bytes":manifest_path.stat().st_size,"sha256":sha(manifest_path.read_bytes()),"mode":oct(manifest_path.stat().st_mode&0o777)}
 tar=out/"flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz"
 require(not tar.exists(),"refusing overwrite")
 with tar.open("wb") as raw,gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as gz,tarfile.open(fileobj=gz,mode="w") as t:
  for n,r in sorted(files.items()):
   f=stage/n;i=tarfile.TarInfo(n);i.size=r["bytes"];i.mode=int(r["mode"],8);i.uid=i.gid=i.mtime=0
   with f.open("rb") as fp:t.addfile(i,fp)
 with tarfile.open(tar,"r:gz") as t:
  require(set(t.getnames())==set(files),"actual archive file member set mismatch")
  for n,r in files.items():
   f=t.getmember(n);require(f.isfile() and f.size==r["bytes"] and f.mode==int(r["mode"],8) and sha(t.extractfile(f).read())==r["sha256"],"actual tar readback differs "+n)
 receipt={"schema":"old-3479-linux-source-profile-framework-package-static-gate-v1","status":package_manifest["scope"],"engine_revision":PIN,"strict_run":STRICT_RUN,"strict_artifact":STRICT_ART,"strict_head":STRICT_HEAD,"strict_zip_sha256":ARCHIVE_SHA,"original_source_slot_count":3069,"original_canonical_full_profile_verified":False,"test_only_compute_omitted":True,"production_binary_sha256":BIN_SHA,"production_binary_bytes":BIN_SIZE,"public_exports_verified":57,"actual_exports":len(actual["exports"]),"actual_dynamic_imports":len(observed_imports),"actual_weak_dynamic_imports":sum(v[1] for v in observed_imports.values()),"source_resource_count":22,"source_resource_sha256":source_files,"source_input_manifest_sha256":sha((inp/"manifest.json").read_bytes()),"actual_native_admission_sha256":sha(z.read("actual-native-admission.json")),"strict_summary_sha256":sha(z.read("strict-summary.json")),"actual_shader_payloads":shaders,"actual_consumer_native":cp["results"]["PublicConsumer"]["native"],"actual_consumer_strict_link_exit":0,"actual_consumer_flutter_imports":len(expected),"actual_consumer_system_imports":sorted(system),"actual_consumer_binary_sha256":sha(cb),"actual_consumer_binary_bytes":len(cb),"actual_consumer_imports":cx["imports"],"package_tar_sha256":sha(tar.read_bytes()),"package_tar_bytes":tar.stat().st_size,"package_tar_regular_members_verified":len(files),"framework_created":True,"device_runtime_verified":False,"physical_gpu_verified":False,"apple_sdk_used":False,"stock_binary_used":False,"mac_build_used":False,"signed":False,"voucher_spi_not_app_safe":True}
 (out/"old-framework-package-receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
 print("OLD_FRAMEWORK_REAL_PACKAGE_STATIC_GATE",json.dumps({k:v for k,v in receipt.items() if k not in ("actual_consumer_imports","source_resource_sha256")}),flush=True)
if __name__=="__main__":
 try:gate(*[pathlib.Path(x).resolve() for x in sys.argv[1:]])
 except GateError as e:raise SystemExit("REFUSED OLD FRAMEWORK PACKAGE: "+str(e))
