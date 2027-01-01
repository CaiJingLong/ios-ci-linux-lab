#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
src="$root/engine-3503-hybrid-device-app"
stage="$RUNNER_TEMP/graphics-probe-aot-stage"
aot_tmp="$RUNNER_TEMP/arm64-aot-probe"
w="$RUNNER_TEMP/hybrid-device-app"
out="$root/lab-output/engine-3503-hybrid-device-app"
mkdir -p "$stage/scripts" "$stage/flutter-app/lib" "$w" "$out"
test "$(uname -m)" = x86_64
test "$(git hash-object "$root/scripts/flutter-arm64-aot.sh")" = b3862b20daa54342a247a7760731812a35eb20a0
test "$(git hash-object "$root/flutter-app/pubspec.yaml")" = d3c56f4ad35c2df9cd44f3ef1a1bb616bddfb3ce
cp "$root/scripts/flutter-arm64-aot.sh" "$stage/scripts/"
cp -a "$root/flutter-app/." "$stage/flutter-app/"
cp "$src/main.dart" "$stage/flutter-app/lib/main.dart"
cp "$src/shader-probe-asset.txt" "$stage/flutter-app/assets/lab.txt"
cmp "$src/main.dart" "$stage/flutter-app/lib/main.dart"
case "${1:-}" in
verify)
  bash "$stage/scripts/flutter-arm64-aot.sh" verify
  ;;
build)
  unset GH_TOKEN GITHUB_TOKEN
  # Same exact attested AOT compiler and official pinned Linux host frontend;
  # no prior App.framework or stock iOS Flutter.framework selected.
  bash "$stage/scripts/flutter-arm64-aot.sh" build
  af="$w/fresh-aot/App.framework";mkdir -p "$af"
  cp "$stage/lab-output/arm64-aot-x64/App" "$af/App"
  chmod 755 "$af/App"
  export FLUTTER_ROOT="$aot_tmp/flutter" PATH="$aot_tmp/flutter/bin:$PATH"
  cd "$aot_tmp/project"
  cmp "$src/main.dart" lib/main.dart
  flutter build bundle --release --target-platform=ios --no-tree-shake-icons --asset-dir="$af/flutter_assets"
  test -s "$af/flutter_assets/AssetManifest.bin"
  cmp "$src/shader-probe-asset.txt" "$af/flutter_assets/assets/lab.txt"
  test ! -e "$af/flutter_assets/kernel_blob.bin"
  python3 - "$af" "$src" "$stage/lab-output/arm64-aot-x64" "$w" "$out" <<'PY'
import pathlib,plistlib,sys,hashlib,json,shutil
af,src,aot,w,out=map(pathlib.Path,sys.argv[1:])
p=af/"Info.plist"
info=dict(CFBundleName="App",CFBundleIdentifier="com.example.ioscilinuxlab.app",CFBundleExecutable="App",CFBundlePackageType="FMWK",CFBundleVersion="1",CFBundleShortVersionString="1.0.0",CFBundleInfoDictionaryVersion="6.0",CFBundleSupportedPlatforms=["iPhoneOS"],MinimumOSVersion="15.0")
p.write_bytes(plistlib.dumps(info))
def digest(b):return hashlib.sha256(b).hexdigest()
log=(aot/"probe.log").read_text()
markers=["PINNED_AOT_COMPILER_ATTESTATION_VERIFIED","Flutter 3.50.3","revision 493b58a7f9","revision 9512202666","Dart 3.14.3","FLUTTER_IOS_RELEASE_KERNEL_COMPILED","UNIFIED_DART_AOT_DYNAMIC_EXPORTS_VERIFIED","FLUTTER_IOS_DEVICE_ARM64_AOT_COMPILED"]
assert all(m in log for m in markers),[m for m in markers if m not in log]
files={}
for f in sorted(af.rglob("*")):
 assert not f.is_symlink()
 if f.is_file():
  rel=str(f.relative_to(af))
  assert rel in ("App","Info.plist") or rel.startswith("flutter_assets/")
  assert "kernel_blob" not in rel and "Flutter.framework" not in rel and not rel.endswith((".dylib",".so",".o",".dill",".a"))
  files[rel]={"bytes":f.stat().st_size,"sha256":digest(f.read_bytes())}
assert files["App"]["sha256"]==digest((aot/"App").read_bytes()) and files["App"]["sha256"]!="f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2"
assert json.loads((af/"flutter_assets/NativeAssetsManifest.json").read_text())["native-assets"]=={}
receipt={"engine_revision":"95122026668d749d712dbdb069255e7385e5029f","flutter_version":"3.50.3","dart_version":"3.14.3","fresh_source_aot":True,"stock_flutter_copied":False,"source_sha256":digest((src/"main.dart").read_bytes()),"asset_source_sha256":digest((src/"shader-probe-asset.txt").read_bytes()),"app_aot_sha256":files["App"]["sha256"],"generated_app_object_sha256":digest((aot/"app.o").read_bytes()),"generated_kernel_dill_sha256":digest((aot/"app.dill").read_bytes()),"files":files,"actual_marker_checks":markers,"compiler_manifest":json.loads((aot/"compiler-manifest.json").read_text()),"actual_gpu_runtime_verified":False}
(w/"fresh-aot-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
shutil.copy2(aot/"probe.log",out/"fresh-aot-compiler.log");shutil.copy2(aot/"compiler-manifest.json",out/"fresh-aot-compiler-manifest.json")
print("FRESH_SHADER_PROBE_AOT",receipt["app_aot_sha256"],files["App"]["bytes"],flush=True)
PY
  ;;
*) exit 2;;
esac
