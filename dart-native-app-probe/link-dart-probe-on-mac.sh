#!/usr/bin/env bash
# Experimental FALLBACK: final link on the user's Mac using their installed
# Xcode SDK. Native VM, app shell and pure Dart snapshot were built on Linux.
# This is not a proof of pure-Linux link, and never bypasses signing/link checks.
set -euo pipefail
if [ "$#" -ne 4 ]; then
  echo "Usage: bash link-dart-probe-on-mac.sh native-objects.tar.gz shell-artifact-directory PureDartSnapshot output.app" >&2
  exit 2
fi
archive="$1"; shell="$2"; snapshot="$3"; app="$4"
test "$(uname -s)" = Darwin
test -f "$archive" && test -f "$shell/Runner.o" && test -f "$shell/runtime_consumer.o" && test -f "$snapshot"
test ! -e "$app" || { echo "Output already exists: $app" >&2; exit 2; }
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
python3 - "$archive" "$tmp" <<'PY'
import hashlib,json,pathlib,shutil,sys,tarfile
archive,root=map(pathlib.Path,sys.argv[1:])
with tarfile.open(archive,"r:gz") as tar:
    for member in tar.getmembers():
        rel=pathlib.PurePosixPath(member.name)
        assert not rel.is_absolute() and ".." not in rel.parts, member.name
        assert member.isfile() or member.isdir(), member.name
        target=root.joinpath(*rel.parts)
        if member.isdir():
            target.mkdir(parents=True,exist_ok=True)
        else:
            target.parent.mkdir(parents=True,exist_ok=True)
            with tar.extractfile(member) as src,target.open("wb") as dst:
                shutil.copyfileobj(src,dst)
entries=json.loads((root/"native-device-object-manifest.json").read_text())["objects"]
assert len(entries)==534
expected=set()
for e in entries:
    p=root/e["path"]; expected.add(p)
    assert p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==e["sha256"],p
assert set((root/"obj").rglob("*.o"))==expected
print("Verified 534 native Linux-built source objects.")
PY
objs=()
while IFS= read -r -d '' obj; do objs+=("$obj"); done < <(find "$tmp/obj" -type f -name '*.o' -print0)
test "${#objs[@]}" = 534
mkdir -p "$app/Frameworks/PureDartSnapshot.framework"
fw="$app/Frameworks/PureDartSnapshot.framework"
cp "$snapshot" "$fw/PureDartSnapshot"
log="${app}.link.log"
# The real Xcode SDK supplies normal OS imports and system libc++ for this
# experimental consumer. This may expose an ABI mismatch against the pinned
# source libc++ headers. Never use undefined dynamic_lookup or fake libraries.
rc=0
xcrun --sdk iphoneos clang++ -target arm64-apple-ios15.0 -isysroot "$sdk" \
  -framework UIKit -framework Foundation -framework CoreFoundation \
  -Wl,-dead_strip -Wl,-rpath,@executable_path/Frameworks \
  -o "$app/Runner" "$shell/Runner.o" "$shell/runtime_consumer.o" "${objs[@]}" > "$log" 2>&1 || rc=$?
cat "$log"
if [ "$rc" != 0 ]; then
  echo "Real Xcode link failed; inspect $log. No app success claimed." >&2
  exit "$rc"
fi
python3 - "$app" "$fw" <<'PY'
import pathlib,plistlib,struct,sys
app,fw=map(pathlib.Path,sys.argv[1:])
for p,kind in [(app/"Runner",2),(fw/"PureDartSnapshot",6)]:
    b=p.read_bytes()
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==kind
    off=32;platforms=set()
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,n=struct.unpack_from("<II",b,off);assert n>=8
        if cmd==0x32: platforms.add(struct.unpack_from("<I",b,off+8)[0])
        off+=n
    assert platforms=={2},(p,platforms)
    p.chmod(0o755)
info=dict(CFBundleName="NativeDartProbe",CFBundleDisplayName="Native Dart Probe",
          CFBundleIdentifier="com.example.ioscilinuxlab.dartnativeprobe",
          CFBundleExecutable="Runner",CFBundlePackageType="APPL",CFBundleVersion="1",
          CFBundleShortVersionString="1.0",CFBundleSupportedPlatforms=["iPhoneOS"],
          MinimumOSVersion="15.0",LSRequiresIPhoneOS=True,UIDeviceFamily=[1,2],
          UILaunchScreen={},UISupportedInterfaceOrientations=["UIInterfaceOrientationPortrait"],
          UIApplicationSceneManifest={"UIApplicationSupportsMultipleScenes":False,
          "UISceneConfigurations":{"UIWindowSceneSessionRoleApplication":[{
              "UISceneConfigurationName":"Source Dart Probe","UISceneClassName":"UIWindowScene",
              "UISceneDelegateClassName":"NativeDartSceneDelegate"}]}})
(app/"Info.plist").write_bytes(plistlib.dumps(info))
(fw/"Info.plist").write_bytes(plistlib.dumps(dict(CFBundleName="PureDartSnapshot",
    CFBundleIdentifier="com.example.ioscilinuxlab.puredartsnapshot",
    CFBundleExecutable="PureDartSnapshot",CFBundlePackageType="FMWK",
    CFBundleVersion="1",CFBundleShortVersionString="1.0",
    CFBundleSupportedPlatforms=["iPhoneOS"],MinimumOSVersion="15.0")))
PY
echo "Real Mac SDK final link produced an unsigned device candidate. Sign normally and install on the iPhone; runtime not verified."
