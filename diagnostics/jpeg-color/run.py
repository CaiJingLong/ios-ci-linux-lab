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
bundle_id="org.cjl.imageeditor.jpegcolorprobe"
app=temp/"Probe.app"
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
    "-mios-simulator-version-min=15.0","-isysroot",sdk,"-I",header,"-F",framework_root,
    pathlib.Path(__file__).with_name("Probe.m"),source/"EditorUIImageHandler.m",source/"FIConvertUtils.m",
    "-framework","UIKit","-framework","Foundation","-framework","CoreGraphics","-framework","CoreImage",
    "-framework","ImageIO","-framework","MobileCoreServices","-o",app/"Probe"],timeout=180,log="compile.log")
run(["codesign","--force","--sign","-",app],timeout=30)
run(["xcrun","simctl","install",udid,app],timeout=60)
data=pathlib.Path(run(["xcrun","simctl","get_app_container",udid,bundle_id,"data"]).strip())/"Documents"
log=run(["xcrun","simctl","launch","--terminate-running-process","--console",udid,bundle_id],timeout=180,log="run.log")
assert "JPEG_COLOR_PROBE_OK" in log,log[-500:]
report=json.loads((data/"report.json").read_text())
for row in report["rows"]:
    name=row["file"]
    assert re.fullmatch(r"[a-z0-9-]+\.(png|jpg)",name),name
    p=data/name
    assert p.stat().st_size==row["bytes"]
    row["sha256"]=digest(p)
    shutil.copyfile(p,receipt/name)
assert {r["case"] for r in report["rows"]} >= {"srgb-direct","srgb-composed","displayp3-direct","displayp3-composed"}
report.update(source_commit=commit,source_git_blobs=checks,flutter_header_engine=engine,
              flutter_header_archive_sha256=expected_archive,architecture=arch,xcode=xcode,device_name=device["name"],
              runtime=runtime,probe_executable_sha256=digest(app/"Probe"))
(receipt/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
for row in report["rows"]:
    print(row["case"],row["encoder"],row["quality"],row["input_space"],row["profile_name"],
          "sRGB white:",row["srgb_samples"]["white_tl"],"sha256",row["sha256"])
run(["xcrun","simctl","uninstall",udid,bundle_id],timeout=30,check=False)
shutil.rmtree(temp)
