#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3479-device-app"; profile="$GITHUB_WORKSPACE/engine-3479-framework-package"
w="$RUNNER_TEMP/old-device-app"; out="$GITHUB_WORKSPACE/lab-output/old-device-app"; failure="$GITHUB_WORKSPACE/lab-output/old-device-app-failure"; mkdir -p "$w" "$out" "$failure"
exec > >(tee "$failure/build.log") 2>&1
fetch() { local id="$1" run="$2" size="$3" head="$4" hash="$5" name="$6"; 
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$out/$name-artifact.json"
 jq -e --argjson id "$id" --argjson run "$run" --argjson size "$size" --arg head "$head" --arg digest "sha256:$hash" '.id==$id and .workflow_run.id==$run and .size_in_bytes==$size and .workflow_run.head_sha==$head and .digest==$digest and .expired==false' "$out/$name-artifact.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$w/$name.zip"
 echo "$hash  $w/$name.zip" | sha256sum -c
}
# Compiler-lock.json intentionally absent while its source build is underway.
# Only actual independently readback-verified artifact metadata may enable this.
test -s "$src/compiler-lock.json"
read -r aid run bytes head digest exe_sha exe_bytes < <(jq -er '[.artifact_id,.run_id,.zip_bytes,.head,.zip_sha256,.compiler_sha256,.compiler_bytes]|@tsv' "$src/compiler-lock.json")
test "$run" = 53180687544
test "$head" = fcbe292808fae4e47170931daa95c03207d38d27
fetch "$aid" "$run" "$bytes" "$head" "$digest" compiler
fetch 18417656616 53179891496 5750784 5c6b789aa80d6c480e3a9c86ac7a5ad512deebd7 01ee9444770595d2318a76a1ce623ade7c9d84007c6a725a515d9762fff13f8c framework
fetch 18417144622 53179276082 14663935 bb147286618c240a9131707092fa45257552949c be394ac8b50ec85db76b63d73597648debeff546bc52d6c23d997e597b56bb6f strict
unset GH_TOKEN GITHUB_TOKEN
python3 - "$w" "$exe_sha" "$exe_bytes" "$out" <<'PY'
import pathlib,sys,zipfile,json,hashlib
w,out=pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[4])
with zipfile.ZipFile(w/'compiler.zip') as z:
 assert z.testzip() is None
 rec=json.loads(z.read('source-built-compiler-receipt.json'))
 assert rec['engine_revision']=='89c39edfdfae2949f6806e4a315c0c08522238b7' and rec['dart_revision']=='416e33b0ffaef062a60ec966bb8c82ed2b83f128' and rec['flutter_version']=='3.47.9' and rec['dart_version']=='3.13.7'
 assert rec['actual_source_build'] and rec['actual_target_profile']=='ios-arm64-release' and rec['actual_compiler_exposes_macho_dylib_snapshot_kind'] and not rec['stock_engine_used'] and not rec['apple_sdk_used']
 x=z.read('compiler/gen_snapshot');assert len(x)==int(sys.argv[3])==rec['compiler_native_host_executable_bytes'] and hashlib.sha256(x).hexdigest()==sys.argv[2]==rec['compiler_native_host_executable_sha256']
 assert x[:4]==b'\x7fELF' and int.from_bytes(x[18:20],'little')==62
 (w/'gen_snapshot').write_bytes(x);(w/'gen_snapshot').chmod(0o755)
 (out/'source-built-compiler-receipt.json').write_bytes(z.read('source-built-compiler-receipt.json'))
PY
"$w/gen_snapshot" --version |& tee "$out/gen-snapshot-version.txt"
grep -F 3.13.7 "$out/gen-snapshot-version.txt"
# Exact host Flutter SDK only; never use stock iOS App or Flutter.framework.
curl -fLsS --retry 2 --max-time 900 https://storage.googleapis.com/flutter_infra_release/releases/stable/linux/flutter_linux_3.47.9-stable.tar.xz -o "$w/flutter.tar.xz"
echo "25ed8c3c29d51a7353f2a944310b478af8214920639524b19c50a19e6c044c5a  $w/flutter.tar.xz" | sha256sum -c
tar -xJf "$w/flutter.tar.xz" -C "$w"; rm "$w/flutter.tar.xz"
export CI=true FLUTTER_SUPPRESS_ANALYTICS=true FLUTTER_ROOT="$w/flutter"
export PATH="$FLUTTER_ROOT/bin:$PATH"
test "$(cat "$FLUTTER_ROOT/bin/internal/engine.version")" = 89c39edfdfae2949f6806e4a315c0c08522238b7
test "$(git -C "$FLUTTER_ROOT" rev-parse HEAD)" = c197ca5199e9ee5661e865596c9c07294dfab51c
flutter --version --machine | tee "$out/host-flutter-version.json"
jq -e '.frameworkVersion=="3.47.9" and .engineRevision=="89c39edfdfae2949f6806e4a315c0c08522238b7" and .dartSdkVersion=="3.13.7"' "$out/host-flutter-version.json"
cp -a "$src/app" "$w/project"; cd "$w/project"
flutter pub get
sdk="$FLUTTER_ROOT/bin/cache/artifacts/engine/common/flutter_patched_sdk_product"
frontend="$FLUTTER_ROOT/bin/cache/artifacts/engine/linux-x64/frontend_server_aot.dart.snapshot"
test -s "$frontend" || frontend="$FLUTTER_ROOT/bin/cache/dart-sdk/bin/snapshots/frontend_server_aot.dart.snapshot"
file "$frontend" | grep -F x86-64
test -s "$sdk/platform_strong.dill"
sha256sum "$frontend" "$sdk/platform_strong.dill" > "$out/frontend-input-hashes.txt"
"$FLUTTER_ROOT/bin/cache/dart-sdk/bin/dartaotruntime" "$frontend" --sdk-root "$sdk/" --target=flutter --no-print-incremental-dependencies -Ddart.vm.profile=false -Ddart.vm.product=true --delete-tostring-package-uri=dart:ui --delete-tostring-package-uri=package:flutter --aot --tfa --target-os ios --packages .dart_tool/package_config.json --output-dill "$w/app.dill" --verbosity=error lib/main.dart
test -s "$w/app.dill"
mkdir -p "$w/App.framework"; cd "$w"
"$w/gen_snapshot" --deterministic --snapshot_kind=app-aot-macho-dylib --macho="$w/App.framework/App" --macho-object="$w/app.o" --macho-min-os-version=15.0 --macho-rpath=@executable_path/Frameworks,@loader_path/Frameworks --macho-install-name=@rpath/App.framework/App "$w/app.dill"
test -s "$w/App.framework/App" && test -s "$w/app.o"
file "$w/App.framework/App" "$w/app.o"; sha256sum "$w/App.framework/App" "$w/app.o" "$w/app.dill" > "$out/aot-file-hashes.txt"
cd "$w/project"
flutter build bundle --release --target-platform=ios --no-tree-shake-icons --asset-dir="$w/App.framework/flutter_assets"
test -s "$w/App.framework/flutter_assets/AssetManifest.bin"
# Persist independently reusable real AOT output before final native Runner/package gate.
aot="$GITHUB_WORKSPACE/lab-output/old-aot-stage";mkdir -p "$aot"
tar -czf "$aot/old-3479-source-AOT-stage.tar.gz" -C "$w" App.framework app.o app.dill
sha256sum "$aot/old-3479-source-AOT-stage.tar.gz" > "$aot/SHA256SUMS"
cp "$out"/{compiler-artifact.json,source-built-compiler-receipt.json,aot-file-hashes.txt,frontend-input-hashes.txt,host-flutter-version.json} "$aot/"
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/dart-lang/sdk/416e33b0ffaef062a60ec966bb8c82ed2b83f128/runtime/vm/mach_o.cc -o "$w/old-macho.cc"
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/dart-lang/sdk/416e33b0ffaef062a60ec966bb8c82ed2b83f128/runtime/include/dart_api.h -o "$w/old-dart-api.h"
python3 "$src/aot_gate.py" "$w" "$out" || { test ! -f "$out/old-aot-native-measurement.json" || cp "$out/old-aot-native-measurement.json" "$aot/"; exit 1; }
cp "$out/old-aot-native-measurement.json" "$aot/"
# Reuse exact old source-profile declarations; never extract SDK/runtime dylibs.
cd "$w"
curl -fLsS --retry 2 --max-time 400 'https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93' -o "$w/clang.zip" &
p1=$!
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$w/isim.tar.gz" &
p2=$!
curl -fLsS --retry 2 --max-time 120 https://github.com/Aidoku/Aidoku/releases/download/v0.4/Aidoku.ipa -o "$w/provider-aidoku.ipa" &
p3=$!
wait "$p1";wait "$p2";wait "$p3"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $w/clang.zip" | sha256sum -c
mkdir "$w/clang";unzip -q "$w/clang.zip" -d "$w/clang"; rm "$w/clang.zip"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $w/isim.tar.gz" | sha256sum -c
python3 - "$w/isim.tar.gz" "$w/device" <<'PY'
import pathlib,sys,tarfile
p=pathlib.Path(sys.argv[2]).resolve();p.mkdir()
with tarfile.open(sys.argv[1]) as z:
 selected=[m for m in z.getmembers() if m.isfile() and ('/sdk/usr/include/' in m.name or ('/sdk/System/Library/Frameworks/' in m.name and ('/Headers/' in m.name or '/Modules/' in m.name)))]
 assert selected
 for m in selected:
  x=p/m.name;assert x.resolve().is_relative_to(p);x.parent.mkdir(parents=True,exist_ok=True);x.write_bytes(z.extractfile(m).read())
PY
sdk="$w/device/isim-0.36.0-linux-x86_64/sdk"
bash "$profile/prepare-compat.sh" "$w/compat-work" "$sdk" "$out"
python3 "$src/compat.py" "$sdk"
python3 "$src/runner.py" "$w" "$out" "$sdk" "$w/clang/bin"
python3 "$src/package.py" "$w" "$out" "$w/clang/bin"
