#!/usr/bin/env bash
set -euo pipefail
s="$GITHUB_WORKSPACE/engine-3503-translation-linux-public-abi-core"
in="$GITHUB_WORKSPACE/lab-input/translation-linux-public-abi-core"
out="$GITHUB_WORKSPACE/lab-output/translation-linux-public-abi-core-mac-link"
w="$RUNNER_TEMP/translation-linux-public-abi-core-mac-link"
mkdir -p "$out" "$w"
trap 'ec=$?; if [[ $ec != 0 ]]; then python3 - "$w" "$out" "$ec" <<PY
import pathlib,sys,json,re
w,out=map(pathlib.Path,sys.argv[1:3]); f=w/"link.log";rows=f.read_text(errors="replace").splitlines() if f.is_file() else []
(out/"failure.json").write_text(json.dumps({"exit":int(sys.argv[3]),"link_diagnostics":[re.sub(r"/(?:Applications|Users)/[^ ]+","<runner-path>",x)[:500] for x in rows[-30:]],"no_sdk_or_dylib_uploaded":True},indent=2))
PY
fi; exit $ec' EXIT
cp "$in/expression.o" "$in/allocator.o" "$in/linux-object-facts.json" "$w/"
python3 - "$w" <<'PYVERIFY'
import pathlib,sys,json,hashlib
w=pathlib.Path(sys.argv[1]); x=json.loads((w/'linux-object-facts.json').read_text())
for r in x['files']:
    assert hashlib.sha256((w/r['name']).read_bytes()).hexdigest()==r['sha256'],r['name']
print("ORIGINAL_LINUX_OBJECT_HASHES_VERIFIED")
PYVERIFY
python3 "$s/verify_macho.py" "$w" linux
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > "$out/toolchain.txt"
xcrun --sdk iphoneos --show-sdk-version >> "$out/toolchain.txt"
# Actual official SDK strict linker verification; no source compilation or Apple object substitution.
"$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library "$w/expression.o" "$w/allocator.o" -lswiftCore -framework SwiftUI -Xlinker -weak_framework -Xlinker _Translation_SwiftUI -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker @rpath/LinuxPublicTranslationProbe.dylib -o "$w/validated.dylib" > "$w/link.log" 2>&1
xcrun nm -m -u "$w/validated.dylib" > "$w/linked-undefined.txt"
python3 "$s/verify_macho.py" "$w" mac
cp "$w/mac-link-facts.json" "$out/"
