#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
out="$GITHUB_WORKSPACE/lab-output/engine-3503-translation-mac"
work="$RUNNER_TEMP/translation-mac-only"
mkdir -p "$out" "$work"
pin=95122026668d749d712dbdb069255e7385e5029f
source_rel=engine/src/flutter/shell/platform/darwin/ios/framework/Source/TranslateViewController.swift
src="$work/TranslateViewController.swift"
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$pin/$source_rel" -o "$src"
test "$(git hash-object "$src")" = 5ff136c945ce321288096f07a7b1a796327bbf15
echo "e10082e1e4b397e725a5c5d68c77737535e0ce578313981030f93aff45a06c7a  $src" | shasum -a 256 -c
cp "$src" "$out/"
# No source patch, only a single self-contained source from the original nine-file Swift action.
# Real historical graph artifact 18246390530 (verified by root before dispatch):
# bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75
# source_set InternalFlutterSwift, target arm64-apple-ios15.0, Swift5, -Osize -g.
# Original wrapper f28416274ba3ae6445e7f2289bf745d30e8a948a also uses -parse-as-library,
# -enable-batch-mode, -incremental, -experimental-emit-module-separately, -disable-cmo.
# The other sibling sources and unused custom ObjC bridging header are deliberately not
# compiled/imported; the SDK and target module names are real, not compatibility stubs.
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
{
  uname -a
  xcodebuild -version
  xcrun --sdk iphoneos --show-sdk-version
  xcrun --sdk iphoneos --show-sdk-build-version
  "$swift" --version
  xcrun --sdk iphoneos --find clang
} | tee "$out/toolchain.txt"
target=arm64-apple-ios15.0
common=(-sdk "$sdk" -target "$target" -swift-version 5 -Osize -g -parse-as-library -module-name InternalFlutterSwift -disable-cmo -enable-batch-mode -experimental-emit-module-separately)
# Explicit internal access is needed for this private ObjC bridge. It is a header-generation
# option, not a change to the actual Swift source or its availability guards.
cmd=("$swift" "${common[@]}" -Xfrontend -emit-clang-header-min-access -Xfrontend internal -emit-object -o "$out/TranslateViewController.o" -emit-module -emit-module-path "$work/InternalFlutterSwift.swiftmodule" -emit-objc-header -emit-objc-header-path "$work/InternalFlutterSwift.h" "$src")
printf '%q ' "${cmd[@]}" > "$out/compile-command.txt"; printf '\n' >> "$out/compile-command.txt"
"${cmd[@]}" -driver-print-jobs > "$out/driver-jobs.txt"
"${cmd[@]}" 2>&1 | tee "$out/compile.log"
test -s "$out/TranslateViewController.o"
test -s "$work/InternalFlutterSwift.h"
# Record only the source-derived ObjC class declaration, not Apple SDK or compiler modules.
python3 - "$work/InternalFlutterSwift.h" "$out/bridge-interface.txt" <<'PY'
from pathlib import Path
import sys, re
header = Path(sys.argv[1]).read_text()
m = re.search(r'(?ms)^@interface FlutterTranslateViewController\s*:[^\n]*\n.*?^@end', header)
assert m, "Expected genuine FlutterTranslateViewController interface missing"
assert "UIViewController" in m[0] and "initWithTerm:" in m[0] and "popoverSourceRect:" in m[0], m[0]
lines = header[:m.start()].splitlines()
preamble = '\n'.join(lines[-8:])
Path(sys.argv[2]).write_text(preamble+'\n'+m[0]+'\n')
PY
# Exercise both genuine selectors exactly as used in FlutterPlatformPlugin.mm, guarded at iOS17.4.
cat > "$work/bridge-consumer.m" <<'OBJC'
#import <UIKit/UIKit.h>
#import "InternalFlutterSwift.h"
void TranslationBridgeConsumer(NSString *term, CGRect rect, UIViewController *parent) {
  if (@available(iOS 17.4, *)) {
    FlutterTranslateViewController *first = [[FlutterTranslateViewController alloc] initWithTerm:term];
    FlutterTranslateViewController *second = [[FlutterTranslateViewController alloc] initWithTerm:term popoverSourceRect:rect];
    first.view.frame = parent.view.bounds;
    [parent addChildViewController:second];
    [second didMoveToParentViewController:parent];
  }
}
OBJC
xcrun --sdk iphoneos clang -target "$target" -isysroot "$sdk" -fobjc-arc -fmodules -Werror -fsyntax-only "$work/bridge-consumer.m" 2>&1 | tee "$out/bridge-consumer.log"
echo 'Actual generated internal ObjC interface, both selectors and UIViewController inheritance compile against real SDK; guarded at iOS17.4.' >> "$out/bridge-consumer.log"
obj="$out/TranslateViewController.o"
file "$obj" | tee "$out/native-file.txt"
xcrun nm -m "$obj" > "$out/native-nm-m.txt"
xcrun nm -u "$obj" > "$out/native-nm-u.txt"
xcrun otool -l "$obj" > "$out/native-otool-l.txt"
python3 engine-3503-translation-mac/macho.py "$obj" "$out/native-macho.json" object
# Link JUST the native Translation object locally with the real SDK and normal strict undefined
# policy. This is provider/import evidence for Linux integration, not a Flutter build.
# No system SDK/module, copied stock engine, test dylib, or other source object is uploaded.
dylib="$work/translation-provider-proof.dylib"
link=("$swift" -sdk "$sdk" -target "$target" -emit-library "$obj" -Xlinker -install_name -Xlinker @rpath/translation-provider-proof.dylib -Xlinker -undefined -Xlinker error -o "$dylib")
printf '%q ' "${link[@]}" > "$out/strict-link-command.txt"; printf '\n' >> "$out/strict-link-command.txt"
"${link[@]}" 2>&1 | tee "$out/strict-link.log"
test -s "$dylib"
xcrun otool -L "$dylib" > "$out/strict-link-dylibs.txt"
xcrun otool -l "$dylib" > "$out/strict-link-load-commands.txt"
xcrun nm -m -u "$dylib" > "$out/strict-link-nm-imports.txt"
if xcrun dyld_info -imports "$dylib" > "$out/strict-link-dyld-imports.txt" 2> "$out/strict-link-dyld-info.stderr"; then
  echo "dyld_info import table available" >> "$out/strict-link.log"
else
  echo "dyld_info unavailable; nlist ordinal+load commands retained" >> "$out/strict-link.log"
fi
python3 engine-3503-translation-mac/macho.py "$dylib" "$out/strict-link-macho.json" dylib
python3 - "$out" "$source_rel" <<'PY'
import json, pathlib, hashlib, sys
out=pathlib.Path(sys.argv[1]); native=json.loads((out/'native-macho.json').read_text()); linked=json.loads((out/'strict-link-macho.json').read_text())
receipt={
 'profile':'hybrid Mac-built original single Translation TU; other engine inputs intended Linux-built',
 'engine_pin':'95122026668d749d712dbdb069255e7385e5029f',
 'source_path':sys.argv[2], 'source_blob_sha1':'5ff136c945ce321288096f07a7b1a796327bbf15',
 'source_sha256':hashlib.sha256((out/'TranslateViewController.swift').read_bytes()).hexdigest(),
 'historical_graph_artifact_id':18246390530, 'historical_graph_sha256':'bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75',
 'historical_native_target':'obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/TranslateViewController.o',
 'historical_module':'InternalFlutterSwift','historical_flags':['-target','arm64-apple-ios15.0','-swift-version','5','-Osize','-g'],
 'modified_profile':True,'canonical_original_batch_credit':0,'reason':'single TU uses native Apple SDK and drops original sibling/batch and unused bridge inputs; same source/module/name/target flags',
 'native_object_sha256':native['sha256'],'native_object_size':native['size'],
 'device_platform':native['platform'],'minimum_ios':native['minos'],
 'native_object_externals':len(native['defined_external']),'native_object_imports':len(native['undefined_external']),
 'strict_isolated_sdk_link_success':True,'strict_isolated_link_imports':len(linked['undefined_external']),
 'generated_bridge_consumer_success':True,'sdk_files_uploaded':False,'full_flutter_engine_built':False,'device_runtime_tested':False
}
(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
PY
# Explicitly restricted artifact directory; native source object plus public-source evidence only.
( cd "$out"; shasum -a 256 ./* > "$work/SHA256SUMS" )
cp "$work/SHA256SUMS" "$out/"
