"""Build only non-executable source-derived framework inputs. No Flutter binary."""
import base64, hashlib, io, json, pathlib, plistlib, re, subprocess, sys, urllib.request, zipfile
root=pathlib.Path(sys.argv[1]); payload=root/"payload"; proof=root/"source-proof"
payload.mkdir(parents=True); proof.mkdir()
PIN="95122026668d749d712dbdb069255e7385e5029f"
ICU="5aa526207171ecadf31597f0980a7b7ad8872f33"
raw="https://raw.githubusercontent.com/flutter/flutter/"+PIN+"/"
ios="engine/src/flutter/shell/platform/darwin/ios/"
common="engine/src/flutter/shell/platform/darwin/common/"
def sha(b):return hashlib.sha256(b).hexdigest()
def gitblob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(url, cap=20_000_000):
    with urllib.request.urlopen(url,timeout=90) as r:
        b=r.read(cap+1)
    assert len(b)<=cap,(url,len(b));return b
def source(path,expected=None):
    b=read(raw+path)
    if expected:assert gitblob(b)==expected,(path,gitblob(b),expected)
    manifest_sources[path]={"git_blob":gitblob(b),"sha256":sha(b),"size":len(b),"url":raw+path}
    return b
manifest_sources={}; inputs={}
def put(path,b):
    p=payload/path; p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    inputs[path]={"sha256":sha(b),"size":len(b)}
def proofput(path,b): (proof/path).write_bytes(b)
gn=source(ios+"BUILD.gn","0a7828b513b7a46414261b97deb406f5e99ccaad")
gni=source(common+"framework_common.gni","e2fa8eedad8d4991deb48f8d318f90e4a0ec7ab1")
proofput("ios-BUILD.gn",gn);proofput("framework_common.gni",gni)
assert b'"-Wl,-install_name,@rpath/Flutter.framework/Flutter"' in gn
assert b'//flutter/third_party/icu/flutter/icudtl.dat' in gn
assert b'copy_and_verify_framework_module' in gn
iosheaders=re.findall(rb'"(framework/Headers/[^"]+\.h)"',gn.split(b"_flutter_framework_headers = [",1)[1].split(b"]",1)[0])
commonheaders=re.findall(rb'"(framework/Headers/[^"]+\.h)"',gni)
assert len(iosheaders)==12 and len(commonheaders)==7
header_sources={};classes=set(); globals_=set()
for prefix,hs in ((ios,iosheaders),(common,commonheaders)):
    for n in hs:
        path=prefix+n.decode();b=source(path)
        name=pathlib.PurePosixPath(path).name
        assert name not in header_sources
        header_sources[name]=path;put("Headers/"+name,b)
        classes.update(x.decode() for x in re.findall(rb"FLUTTER_DARWIN_EXPORT\s+(?:(?:FLUTTER_DEPRECATED\([^\n]*\)|API_AVAILABLE\([^\n]*\)|#[^\n]+)\s+)*@interface\s+(Flutter\w+)",b))
        globals_.update(x.decode() for x in re.findall(rb"FLUTTER_DARWIN_EXPORT\s+(?://[^\n]+\s+)?extern\s+[^;\n]*?\b(Flutter\w+)\s*;",b))
assert "FlutterEngine" in classes and "FlutterViewController" in classes and "FlutterEngineGroup" in classes
umbrella=(payload/"Headers/Flutter.h").read_bytes()
assert all(n.decode() in header_sources for n in re.findall(rb'#import "([^"]+\.h)"',umbrella))
module=source(ios+"framework/module.modulemap","bf81c8a86519f1408959dc65141c7aacea71b2e0")
put("Modules/module.modulemap",module)
privacy=source(ios+"framework/PrivacyInfo.xcprivacy","d4bc7fc2eda844cd89eb1b4aaf04611e511912ed")
assert plistlib.loads(privacy)["NSPrivacyTracking"] is False
put("PrivacyInfo.xcprivacy",privacy)
template=source(ios+"framework/Info.plist","0edcdde7cab587ce8b9043a654396c5038c0bd19")
put("Info.plist.template",template)
proofput("copy_info_plist.py",source("engine/src/flutter/build/copy_info_plist.py","8b2fec8d4887ba069565ffec1020a03f011cfd05"))
proofput("install_framework_headers.py",source("engine/src/flutter/sky/tools/install_framework_headers.py","3719b5ed5afb80d92b1276bb39dcb204c53a1e38"))
proofput("create_xcframework.py",source("engine/src/flutter/sky/tools/create_xcframework.py","fadd0cb79e5bf2dce6a9aea13c77cfe6292e59d0"))
proofput("FlutterUmbrellaImport.m",source(ios+"framework/Source/FlutterUmbrellaImport.m","849a05e5a052a23f22937673f816d77090632f98"))
proofput("git_revision.py",source("engine/src/flutter/build/git_revision.py","8f7759e51f0fa262efeedf394fce3c32ffbcf5e1"))
put("LICENSE",source("engine/src/LICENSE","972bb2edb099e58b6a1939fa57f8e74391159c0c"))
put("LICENSE.flutter-source",source("engine/src/flutter/LICENSE","c6823b81eb845db89cee59cbbc7ee0b0b63d86ec"))
deps=source("DEPS")
assert re.search(rb"engine/src/flutter/third_party/icu':\s*Var\('chromium_git'\).*?icu\.git' \+ '@' \+ '"+ICU.encode()+rb"'",deps,re.S)
icu_url="https://chromium.googlesource.com/chromium/deps/icu.git/+/"+ICU+"/flutter/icudtl.dat?format=TEXT"
icu=base64.b64decode(read(icu_url,cap=40_000_000).strip(),validate=True)
print("PINNED_ICU_DATA_OBSERVED",len(icu),sha(icu),icu[:32].hex(),flush=True)
assert not icu.startswith(b"version https://git-lfs.github.com/spec/v1"), "source is LFS pointer, not actual packaged data"
put("icudtl.dat",icu)
icu_license_url="https://chromium.googlesource.com/chromium/deps/icu.git/+/"+ICU+"/LICENSE?format=TEXT"
icu_license=base64.b64decode(read(icu_license_url).strip(),validate=True);put("LICENSE.icu-source",icu_license)
# Run the original upstream header installer itself into separate temporary path.
# Keep exact outputs and source-path proof without using any Apple SDK.
import tempfile
with tempfile.TemporaryDirectory() as td:
    check=pathlib.Path(td)/"Headers"
    subprocess.run([sys.executable,str(proof/"install_framework_headers.py"),"--location",str(check),"--headers",*[str(payload/"Headers"/n) for n in sorted(header_sources)]],check=True)
    assert {p.name:sha(p.read_bytes()) for p in check.iterdir()}=={n:inputs["Headers/"+n]["sha256"] for n in header_sources}
# Read official exact Release archive central directory and ONLY NON-BINARY
# small package members for metadata/hash comparison. Never retrieve Flutter.
url="https://storage.googleapis.com/flutter_infra_release/flutter/"+PIN+"/ios-release/artifacts.zip"
size=133043966
class RangeReader(io.RawIOBase):
    def __init__(self):self.pos=0;self.bytes=0
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.pos
    def seek(self,off,whence=0):
        self.pos=off if whence==0 else self.pos+off if whence==1 else size+off
        assert 0<=self.pos<=size;return self.pos
    def read(self,n=-1):
        if n<0:n=size-self.pos
        n=min(n,size-self.pos)
        if not n:return b""
        a=self.pos;last=a+n-1
        assert self.bytes+n<30_000_000,"metadata-only byte limit"
        req=urllib.request.Request(url,headers={"Range":f"bytes={a}-{last}"})
        with urllib.request.urlopen(req,timeout=60) as r:
            assert r.status==206 and r.headers.get("Content-Range")==f"bytes {a}-{last}/{size}"
            b=r.read()
        assert len(b)==n;self.pos+=n;self.bytes+=n;return b
r=RangeReader(); stock={}
with zipfile.ZipFile(r) as z:
    names=set(z.namelist())
    for prefix in ("Flutter.xcframework/ios-arm64/Flutter.framework/","extension_safe/Flutter.xcframework/ios-arm64/Flutter.framework/"):
        members={n[len(prefix):]:z.getinfo(n) for n in names if n.startswith(prefix) and not n.endswith("/")}
        assert "Flutter" in members
        observed={"binary_metadata_only":{"crc32":members["Flutter"].CRC,"uncompressed_size":members["Flutter"].file_size,"compressed_size":members["Flutter"].compress_size},"files":{k:{"size":v.file_size,"crc32":v.CRC} for k,v in sorted(members.items())}}
        expect=set(["Headers/"+n for n in header_sources]+["Modules/module.modulemap","PrivacyInfo.xcprivacy","icudtl.dat","Info.plist"])
        # Verify source-derived files that the official package actually ships.
        direct={k:{"exists":k in members} for k in sorted(expect-{"Info.plist"})}
        for k,v in direct.items():
            if not v["exists"]:continue
            # Metadata-only equality by actual CRC and bytes. ICU may be identical
            # across normal/extension-safe; only read first unique CRC/size pair.
            info=members[k]; source_bytes=(payload/k).read_bytes()
            import zlib
            v["source_sha256"]=sha(source_bytes)
            v["same_crc_and_length"]=(len(source_bytes)==info.file_size and zlib.crc32(source_bytes)==info.CRC)
            stock_bytes=z.read(info)
            v["actual_byte_equal"]=stock_bytes==source_bytes
            v["official_file_sha256"]=sha(stock_bytes)
        observed["source_comparison"]=direct
        values=plistlib.loads(z.read(members["Info.plist"]))
        assert values["CFBundleExecutable"]=="Flutter" and values["CFBundlePackageType"]=="FMWK"
        assert values["FlutterEngine"]==PIN and values["BuildMode"].lower()=="release"
        observed["plist"]=values
        observed["source_only_header_matches"]=sum(v.get("actual_byte_equal",False) for k,v in direct.items() if k.startswith("Headers/"))
        stock[prefix]=observed
    xc={n:plistlib.loads(z.read(n)) for n in names if n.endswith("Flutter.xcframework/Info.plist")}
    stock["xcframework_plists"]=xc
assert not (payload/"Flutter").exists()
# Derive gate minimal public ObjC ABI symbols from exact source export declarations.
required=sorted({f"_OBJC_CLASS_$_{n}" for n in classes}|{f"_OBJC_METACLASS_$_{n}" for n in classes}|{"_"+n for n in globals_})
manifest={"schema":"source-only-flutter-framework-inputs-v1","engine_revision":PIN,"status":"nonbinary-inputs-only","source_files":manifest_sources,"inputs":inputs,"icu_source":{"url":icu_url,"commit":ICU,"sha256":sha(icu),"size":len(icu),"git_blob":gitblob(icu),"license_url":icu_license_url,"license_sha256":sha(icu_license)},"public_header_count":len(header_sources),"required_public_export_symbols":required,"official_metadata":{"url":url,"archive_size":size,"range_bytes":r.bytes,"members":stock,"binary_retrieved":False},"assembly_ready":False}
(root/"manifest.json").write_text(json.dumps(manifest,indent=2,default=str)+"\n")
print("PACKAGE_INPUTS_ONLY",json.dumps({"headers":len(header_sources),"source_inputs":len(inputs),"icu_sha":sha(icu),"stock_header_matches":[v["source_only_header_matches"] for k,v in stock.items() if isinstance(v,dict) and "source_only_header_matches" in v],"required_symbols":required,"official_metadata_bytes":r.bytes,"binary_retrieved":False,"framework_created":False}),flush=True)
