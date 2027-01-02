#!/usr/bin/env python3
"""Run a bounded, direct UIKit A/B on an ordinary GitHub iOS simulator."""
import hashlib
import json
import os
import pathlib
import plistlib
import re
import shutil
import subprocess
import tempfile
import zipfile

repo = pathlib.Path(__file__).resolve().parents[2]
receipt = repo / "lab-output" / "image-editor-jpeg-color"
receipt.mkdir(parents=True, exist_ok=True)
temp = pathlib.Path(tempfile.mkdtemp(prefix="image-editor-color-"))
source = temp / "native-source"
header = source / "include/image_editor_common"

def run(argv, timeout=180, log=None, check=True):
    print("command:", " ".join(map(str, argv)), flush=True)
    try:
        p = subprocess.run(list(map(str, argv)), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True,
                           timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        if log:
            partial = exc.stdout or b""
            if isinstance(partial, bytes):
                partial = partial.decode(errors="replace")
            (receipt / log).write_text(partial+f"\nTIMEOUT {timeout}s\n")
        raise
    if log:
        (receipt / log).write_text(p.stdout)
    if p.returncode and check:
        raise RuntimeError(f"{argv[0]} exit {p.returncode}\n{p.stdout[-4000:]}")
    return p.stdout

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

# Exact source blobs at the issue-audit base.
commit="2d1d1943c4e38a2aea7c6823676c697baabe8e4c"
base = f"https://raw.githubusercontent.com/fluttercandies/flutter_image_editor/{commit}/image_editor_common/ios/image_editor_common/Sources/image_editor_common/"
checks={
    "EditorUIImageHandler.m":"b67af1ff944e996996934ffa683fce3571946dbf",
    "FIConvertUtils.m":"051d9bed21464ae172d87c9646e856603b248cf1",
    "include/image_editor_common/EditorUIImageHandler.h":"aa40670ac15caf25637e4b8817cb3ea7ed93fe98",
    "include/image_editor_common/FIConvertUtils.h":"ae110b13bfa200c1ef291de99ae00a8e01f82d84",
    "FIMerger.m":"938162d2156d7c8ce50d56ef1e3f3083bd5c8f62",
    "include/image_editor_common/FIMerger.h":"3f3da37abe91600f9b75eef4f065fa958bc94ae5",
}
for name, expected in checks.items():
    path=source/name
    path.parent.mkdir(parents=True,exist_ok=True)
    run(["curl","-fLsS","--retry","2","--max-time","90",base+name,"-o",path])
    assert run(["git","hash-object",path]).strip()==expected,name
engine = "95122026668d749d712dbdb069255e7385e5029f"
archive = temp / "flutter-ios-release.zip"
run(["curl", "-fLsS", "--retry", "2", "--max-time", "180",
     f"https://storage.googleapis.com/flutter_infra_release/flutter/{engine}/ios-release/artifacts.zip",
     "-o", archive], timeout=240)
expected_archive = "5abf16a0a11c722414637b7e0bf448c4bb81cbe648f041786b99a4eec9ce1bed"
assert digest(archive) == expected_archive, "Pinned Flutter header archive digest"
prefix = "Flutter.xcframework/ios-arm64_x86_64-simulator/Flutter.framework/Headers/"
framework_root = temp / "include"
header_dir = framework_root / "Flutter.framework/Headers"
header_dir.mkdir(parents=True)
header_hashes = {}
with zipfile.ZipFile(archive) as z:
    for name in z.namelist():
        if not name.startswith(prefix) or name.endswith("/"):
            continue
        leaf = name[len(prefix):]
        assert "/" not in leaf and leaf.endswith(".h")
        data = z.read(name)
        (header_dir / leaf).write_bytes(data)
        header_hashes[leaf] = hashlib.sha256(data).hexdigest()
assert len(header_hashes) == 19 and "Flutter.h" in header_hashes
archive.unlink()
arch = run(["uname", "-m"]).strip()
assert arch in ("arm64", "x86_64")
sdk = run(["xcrun", "--sdk", "iphonesimulator", "--show-sdk-path"]).strip()
xcode = run(["xcodebuild", "-version"])
devices_json = run(["xcrun", "simctl", "list", "devices", "available", "-j"])
(receipt / "devices.json").write_text(devices_json)
devices = json.loads(devices_json)["devices"]
runtime_names = sorted(
    (k for k in devices if re.search(r"\.iOS-\d", k)),
    key=lambda k: tuple(map(int, re.findall(r"\d+", k.split(".iOS-")[1]))),
    reverse=True)
selected = next(
    ((runtime, device) for runtime in runtime_names for device in devices[runtime]
      if device.get("isAvailable", True) and device["name"].startswith("iPhone")),
    None)
assert selected, "No available iPhone simulator"
runtime, device = selected
udid = device["udid"]
run(["xcrun", "simctl", "bootstatus", udid, "-b"], timeout=300,
    log="boot.log")
# Generate candidate versions by replacing only the duplicated JPEG branch.
candidate_sources=temp/"candidate-source"
candidate_sources.mkdir()
helper=pathlib.Path(__file__).with_name("FIJPEGEncoding.h")
for filename, argument in (("EditorUIImageHandler.m","outImage.CGImage"),("FIMerger.m","image.CGImage")):
    baseline=(source/filename).read_text()
    old=("        NSMutableData *data = [NSMutableData new];\n"
        "        CGImageDestinationRef imageDestination = CGImageDestinationCreateWithData((__bridge CFMutableDataRef)data, kUTTypeJPEG, 1, NULL);\n"
        "        NSDictionary *options = @{\n"
        "            (id)kCGImageDestinationLossyCompressionQuality : @(((CGFloat)fmt.quality) / 100),\n"
        "            (id)kCGImageDestinationOptimizeColorForSharing: (id)kCFBooleanTrue\n"
        "        };\n"
        f"        CGImageDestinationAddImage(imageDestination, {argument}, (CFDictionaryRef)options);\n"
        "        CGImageDestinationFinalize(imageDestination);\n"
        "        CFRelease(imageDestination);\n"
        "        return data;")
    replacement=f"        return FIEncodeJPEGWithColorManagement({argument}, ((CGFloat)fmt.quality) / 100);"
    assert baseline.count(old)==1,filename
    candidate=baseline.replace(old,replacement).replace("#import <MobileCoreServices/MobileCoreServices.h>","#import <MobileCoreServices/MobileCoreServices.h>\n#import \"FIJPEGEncoding.h\"")
    (candidate_sources/filename).write_text(candidate)
    (receipt/(filename+".diff")).write_text(run(["diff","-u",source/filename,candidate_sources/filename],check=False))
summary={"source_commit":commit,"source_git_blobs":checks,
    "candidate_sha256":{name:digest(candidate_sources/name) for name in ("EditorUIImageHandler.m","FIMerger.m")},
    "helper_sha256":digest(helper),"flutter_header_engine":engine,"flutter_header_archive_sha256":expected_archive,
    "architecture":arch,"xcode":xcode,"device_name":device["name"],"runtime":runtime,"variants":{}}
for variant, handler_dir in [("baseline",source),("candidate",candidate_sources)]:
    bundle_id=f"org.cjl.imageeditor.jpegcolorprobe.{variant}"
    app=temp/(variant+".app")
    app.mkdir()
    with (app/"Info.plist").open("wb") as f:
        plistlib.dump({"CFBundleIdentifier":bundle_id,"CFBundleExecutable":"Probe","CFBundlePackageType":"APPL",
            "CFBundleName":"Image Editor JPEG Color Probe","CFBundleVersion":"1","CFBundleShortVersionString":"1.0",
            "MinimumOSVersion":"15.0","CFBundleSupportedPlatforms":["iPhoneSimulator"],"LSRequiresIPhoneOS":True,
            "UIDeviceFamily":[1,2],"UILaunchScreen":{},"UIApplicationSceneManifest":{
                "UIApplicationSupportsMultipleScenes":False,"UISceneConfigurations":{"UIWindowSceneSessionRoleApplication":[
                {"UISceneConfigurationName":"Probe Configuration","UISceneClassName":"UIWindowScene",
                "UISceneDelegateClassName":"ProbeSceneDelegate"}]}}},f)
    run(["xcrun","--sdk","iphonesimulator","clang","-fobjc-arc","-arch",arch,
        "-mios-simulator-version-min=15.0","-isysroot",sdk,"-I",header,"-I",helper.parent,"-F",framework_root,
        pathlib.Path(__file__).with_name("Probe.m"),handler_dir/"EditorUIImageHandler.m",handler_dir/"FIMerger.m",source/"FIConvertUtils.m",
        "-framework","UIKit","-framework","Foundation","-framework","CoreGraphics","-framework","CoreImage",
        "-framework","ImageIO","-framework","MobileCoreServices","-o",app/"Probe"],timeout=180,log=f"compile-{variant}.log")
    run(["codesign","--force","--sign","-",app],timeout=30)
    run(["xcrun","simctl","install",udid,app],timeout=60)
    data=pathlib.Path(run(["xcrun","simctl","get_app_container",udid,bundle_id,"data"]).strip())/"Documents"
    log=run(["xcrun","simctl","launch","--terminate-running-process","--console",udid,bundle_id],timeout=240,log=f"run-{variant}.log")
    assert "JPEG_COLOR_PROBE_OK" in log,log[-500:]
    report=json.loads((data/"report.json").read_text())
    sub=receipt/variant;sub.mkdir()
    for row in report["rows"]:
        name=row["file"]
        assert re.fullmatch(r"[a-z0-9-]+\.(png|jpg)",name),name
        p=data/name
        assert p.stat().st_size==row["bytes"]
        row["sha256"]=digest(p)
        shutil.copyfile(p,sub/name)
    assert len(report["rows"])==288, len(report["rows"])
    report["executable_sha256"]=digest(app/"Probe")
    print(variant, len(report["rows"]), "outputs")
    summary["variants"][variant]=report
    run(["xcrun","simctl","uninstall",udid,bundle_id],timeout=30,check=False)
(receipt/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
for variant in ("baseline","candidate"):
    rows=summary["variants"][variant]["rows"]
    v={(x["case"],x["encoder"],x["quality"]):x for x in rows}
    for row in rows:
        if row["encoder"]!="plugin":continue
        control="imageio-on" if variant=="baseline" else "candidate"
        other=v[(row["case"],control,row["quality"])]
        print(variant,row["case"],row["quality"],row["input_space"],row["profile_name"],
              "white",row["srgb_samples"]["white_tl"],"control_sha_match",row["sha256"]==other["sha256"])
        assert row["sha256"]==other["sha256"], (variant,row,other)
shutil.rmtree(temp)
