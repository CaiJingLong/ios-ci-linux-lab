"""Build only non-executable source-derived framework inputs. No Flutter binary."""
import base64, hashlib, io, json, pathlib, plistlib, re, subprocess, sys, urllib.request, zipfile
root=pathlib.Path(sys.argv[1]);cache=pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else None; payload=root/"payload"; proof=root/"source-proof"
payload.mkdir(parents=True); proof.mkdir()
PIN="89c39edfdfae2949f6806e4a315c0c08522238b7"
ICU="d578f2e8b7bd5938e21cfb6bf15c079e0aa5b738"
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
    b=(cache/path).read_bytes() if cache and (cache/path).is_file() else read(raw+path)
    if expected:assert gitblob(b)==expected,(path,gitblob(b),expected)
    manifest_sources[path]={"git_blob":gitblob(b),"sha256":sha(b),"size":len(b),"url":raw+path}
    return b
HEADER_PINS={
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/Flutter.h": "54e1cd3ea19ec8588fee49559519290f9f26103d",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterAppDelegate.h": "ba4b309bc180baf1fa2c32050dff4e3b5002c22a",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterCallbackCache.h": "b6e331d445b6a629ccefeb2ccc1923a3df9c12ab",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterEngine.h": "bd037196e1097651ea65eed9153646cc16922e4f",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterEngineGroup.h": "47cdc07537fe7c19f0b136df2fc07e1c21a5d5c3",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterHeadlessDartRunner.h": "08069ab5b86088d2d3ab42afcd761c44960fa3d9",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterPlatformViews.h": "4742bfe8ebaa2c38e3447718b31812ac24cd5e15",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterPlugin.h": "949fcdc21f9fe0322c169e4b28ecce5f809daa4a",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterPluginAppLifeCycleDelegate.h": "95d1e611e495019aaf08c8a1f0126a1560b7f695",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterSceneDelegate.h": "2238d73338dee971e27750af14c6bc166f943fdf",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterSceneLifeCycle.h": "72f1568a4abef051fff30f3ae62b16cbd89dda4a",
  "engine/src/flutter/shell/platform/darwin/ios/framework/Headers/FlutterViewController.h": "a92b8402272b83501954f41cfbfd0cc447ba2298",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterMacros.h": "7f53b41334ab8d8299578b0aae9483074b9f05ef",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterBinaryMessenger.h": "eb0186fd223c56e45717e44c01932b4e88c510f3",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterChannels.h": "b88b78a901afa7aebdad42890aa360340949ed53",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterCodecs.h": "93e1d32d93ebd605a6c7794b638f4642b820f31a",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterHourFormat.h": "e33e1a0ac66a62b7c8990066f9dc9903598e739c",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterTexture.h": "1fa7a0ef6c2051952d33f2f8a2b9aa22f28670a9",
  "engine/src/flutter/shell/platform/darwin/common/framework/Headers/FlutterDartProject.h": "c1fd8db5053b82b9e474daff07b30aa3e144f21b"
}
manifest_sources={}; inputs={}
def put(path,b):
    p=payload/path; p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    inputs[path]={"sha256":sha(b),"size":len(b)}
def proofput(path,b): (proof/path).write_bytes(b)
gn=source(ios+"BUILD.gn","9e398942d2a152ea25e41f8b7ced9cd810f14c7e")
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
        path=prefix+n.decode();b=source(path,HEADER_PINS[path])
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
deps=source("DEPS","41716c0ef231070ad416c35561049ca63d9bea41")
assert re.search(rb"engine/src/flutter/third_party/icu':\s*Var\('chromium_git'\).*?icu\.git' \+ '@' \+ '"+ICU.encode()+rb"'",deps,re.S)
icu_url="https://chromium.googlesource.com/chromium/deps/icu.git/+/"+ICU+"/flutter/icudtl.dat?format=TEXT"
icu=(cache/"icudtl.dat").read_bytes() if cache and (cache/"icudtl.dat").is_file() else base64.b64decode(read(icu_url,cap=40_000_000).strip(),validate=True)
print("PINNED_ICU_DATA_OBSERVED",len(icu),sha(icu),icu[:32].hex(),flush=True)
assert not icu.startswith(b"version https://git-lfs.github.com/spec/v1"), "source is LFS pointer, not actual packaged data"
assert len(icu)==864880 and gitblob(icu)=="bfb4b51365aa07d293c5c779b4e62120f02caa67" and sha(icu)=="325a86063d26334c2eabe1743cea073b612540fbf3d8fc2ef0b5708e3763a8c7" and icu[2:4].hex()=="da27"
put("icudtl.dat",icu)
icu_license_url="https://chromium.googlesource.com/chromium/deps/icu.git/+/"+ICU+"/LICENSE?format=TEXT"
icu_license=(cache/"LICENSE.icu-source").read_bytes() if cache and (cache/"LICENSE.icu-source").is_file() else base64.b64decode(read(icu_license_url).strip(),validate=True);assert len(icu_license)==27718 and gitblob(icu_license)=="5a2eda629500c36c75377c1d693d8b584fcf40e6" and sha(icu_license)=="e55522d81edc687a341a4411e0776e54ca654e90147f354a90458aaced4116af"
put("LICENSE.icu-source",icu_license)
# Run the original upstream header installer itself into separate temporary path.
# Keep exact outputs and source-path proof without using any Apple SDK.
import tempfile
with tempfile.TemporaryDirectory() as td:
    check=pathlib.Path(td)/"Headers"
    subprocess.run([sys.executable,str(proof/"install_framework_headers.py"),"--location",str(check),"--headers",*[str(payload/"Headers"/n) for n in sorted(header_sources)]],check=True)
    assert {p.name:sha(p.read_bytes()) for p in check.iterdir()}=={n:inputs["Headers/"+n]["sha256"] for n in header_sources}
# Official exact old archive central directory NAMES ONLY. Never read any member,
# not even package headers or signatures. All output resource bytes from old source pins.
url="https://storage.googleapis.com/flutter_infra_release/flutter/"+PIN+"/ios-release/artifacts.zip"
size=140946363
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
        assert self.bytes+n<1_000_000,"metadata-only byte limit"
        req=urllib.request.Request(url,headers={"Range":f"bytes={a}-{last}"})
        with urllib.request.urlopen(req,timeout=60) as r:
            assert r.status==206 and r.headers.get("Content-Range")==f"bytes {a}-{last}/{size}"
            b=r.read(n+1)
        assert len(b)==n;self.pos+=n;self.bytes+=n;return b
r=RangeReader();stock={}
expected=set(["Headers/"+n for n in header_sources]+["Modules/module.modulemap","PrivacyInfo.xcprivacy","icudtl.dat","Info.plist","Flutter","_CodeSignature/CodeResources"])
with zipfile.ZipFile(r) as z:
    names=set(z.namelist())
    for prefix in ("Flutter.xcframework/ios-arm64/Flutter.framework/","extension_safe/Flutter.xcframework/ios-arm64/Flutter.framework/"):
        members={n[len(prefix):] for n in names if n.startswith(prefix) and not n.endswith("/")}
        assert members==expected,(prefix,sorted(expected-members),sorted(members-expected))
        stock[prefix]={"member_names_only":sorted(members),"source_resource_names":sorted(members-{"Flutter","Info.plist","_CodeSignature/CodeResources"})}
assert not (payload/"Flutter").exists()
# Derive gate minimal public ObjC ABI symbols from exact source export declarations.
required=sorted({f"_OBJC_CLASS_$_{n}" for n in classes}|{f"_OBJC_METACLASS_$_{n}" for n in classes}|{"_"+n for n in globals_})
assert required==["_FlutterEndOfEventStream","_FlutterMethodNotImplemented","_FlutterSemanticsUpdateNotification","_OBJC_CLASS_$_FlutterAppDelegate","_OBJC_CLASS_$_FlutterBasicMessageChannel","_OBJC_CLASS_$_FlutterBinaryCodec","_OBJC_CLASS_$_FlutterCallbackCache","_OBJC_CLASS_$_FlutterCallbackInformation","_OBJC_CLASS_$_FlutterDartProject","_OBJC_CLASS_$_FlutterEngine","_OBJC_CLASS_$_FlutterEngineGroup","_OBJC_CLASS_$_FlutterEngineGroupOptions","_OBJC_CLASS_$_FlutterError","_OBJC_CLASS_$_FlutterEventChannel","_OBJC_CLASS_$_FlutterHeadlessDartRunner","_OBJC_CLASS_$_FlutterJSONMessageCodec","_OBJC_CLASS_$_FlutterJSONMethodCodec","_OBJC_CLASS_$_FlutterMethodCall","_OBJC_CLASS_$_FlutterMethodChannel","_OBJC_CLASS_$_FlutterPluginAppLifeCycleDelegate","_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate","_OBJC_CLASS_$_FlutterSceneDelegate","_OBJC_CLASS_$_FlutterStandardMessageCodec","_OBJC_CLASS_$_FlutterStandardMethodCodec","_OBJC_CLASS_$_FlutterStandardReader","_OBJC_CLASS_$_FlutterStandardReaderWriter","_OBJC_CLASS_$_FlutterStandardTypedData","_OBJC_CLASS_$_FlutterStandardWriter","_OBJC_CLASS_$_FlutterStringCodec","_OBJC_CLASS_$_FlutterViewController","_OBJC_METACLASS_$_FlutterAppDelegate","_OBJC_METACLASS_$_FlutterBasicMessageChannel","_OBJC_METACLASS_$_FlutterBinaryCodec","_OBJC_METACLASS_$_FlutterCallbackCache","_OBJC_METACLASS_$_FlutterCallbackInformation","_OBJC_METACLASS_$_FlutterDartProject","_OBJC_METACLASS_$_FlutterEngine","_OBJC_METACLASS_$_FlutterEngineGroup","_OBJC_METACLASS_$_FlutterEngineGroupOptions","_OBJC_METACLASS_$_FlutterError","_OBJC_METACLASS_$_FlutterEventChannel","_OBJC_METACLASS_$_FlutterHeadlessDartRunner","_OBJC_METACLASS_$_FlutterJSONMessageCodec","_OBJC_METACLASS_$_FlutterJSONMethodCodec","_OBJC_METACLASS_$_FlutterMethodCall","_OBJC_METACLASS_$_FlutterMethodChannel","_OBJC_METACLASS_$_FlutterPluginAppLifeCycleDelegate","_OBJC_METACLASS_$_FlutterPluginSceneLifeCycleDelegate","_OBJC_METACLASS_$_FlutterSceneDelegate","_OBJC_METACLASS_$_FlutterStandardMessageCodec","_OBJC_METACLASS_$_FlutterStandardMethodCodec","_OBJC_METACLASS_$_FlutterStandardReader","_OBJC_METACLASS_$_FlutterStandardReaderWriter","_OBJC_METACLASS_$_FlutterStandardTypedData","_OBJC_METACLASS_$_FlutterStandardWriter","_OBJC_METACLASS_$_FlutterStringCodec","_OBJC_METACLASS_$_FlutterViewController"]
manifest={"schema":"source-only-flutter-framework-inputs-v1","engine_revision":PIN,"status":"nonbinary-inputs-only","source_files":manifest_sources,"inputs":inputs,"icu_source":{"url":icu_url,"commit":ICU,"sha256":sha(icu),"size":len(icu),"git_blob":gitblob(icu),"license_url":icu_license_url,"license_sha256":sha(icu_license)},"public_header_count":len(header_sources),"required_public_export_symbols":required,"official_metadata":{"url":url,"archive_size":size,"range_bytes":r.bytes,"members":stock,"binary_retrieved":False,"stock_members_retrieved":False},"assembly_ready":False}
(root/"manifest.json").write_text(json.dumps(manifest,indent=2,default=str)+"\n")
print("PACKAGE_INPUTS_ONLY",json.dumps({"headers":len(header_sources),"source_inputs":len(inputs),"icu_sha":sha(icu),"stock_source_resource_name_matches":[len(v["source_resource_names"]) for v in stock.values()],"required_symbols":required,"official_metadata_bytes":r.bytes,"binary_retrieved":False,"framework_created":False}),flush=True)
