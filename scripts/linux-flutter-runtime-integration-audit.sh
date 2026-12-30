#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
out="$root/lab-output/flutter-runtime-integration"
tmp="$RUNNER_TEMP/runtime-integration"
mkdir -p "$out" "$tmp/clang" "$tmp/fixture-headers"
case "$(uname -m)" in
  x86_64) cipd=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
  aarch64) cipd=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o "$tmp/clang.zip"
echo "$sha  $tmp/clang.zip" | sha256sum -c
unzip -q "$tmp/clang.zip" -d "$tmp/clang"
"$tmp/clang/bin/clang" --version > "$out/clang-version.txt"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$tmp/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $tmp/isim.tar.gz" | sha256sum -c
tar -xzf "$tmp/isim.tar.gz" -C "$tmp" --wildcards '*/sdk/usr/include/*'
sdk="$tmp/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,re,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s)
    assert n==1,name
p.write_text(s)
PY
# Exact public original API declarations, no recreated header/type layout.
while read -r repo rev path dest blob; do
  mkdir -p "$(dirname "$tmp/fixture-headers/$dest")"
  curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/$repo/$rev/$path" -o "$tmp/fixture-headers/$dest"
  test "$(git hash-object "$tmp/fixture-headers/$dest")" = "$blob"
  sha256sum "$tmp/fixture-headers/$dest" >> "$out/fixture-headers-sha.txt"
done <<'HEADERS'
flutter/flutter 95122026668d749d712dbdb069255e7385e5029f engine/src/flutter/runtime/dart_vm_initializer.h flutter/runtime/dart_vm_initializer.h 9889d2402ce404bb8210835320e48688d86ceea4
dart-lang/sdk a1c36d80a694895d4174b7229251261d7d524d2d runtime/include/dart_api.h third_party/dart/runtime/include/dart_api.h c32600494bd17f5945beb889d71def3086c66872
dart-lang/sdk a1c36d80a694895d4174b7229251261d7d524d2d runtime/include/dart_tools_api.h third_party/dart/runtime/include/dart_tools_api.h 6fa9d4e7fb0aa37e4cc68a367f1751890e26272f
HEADERS
"$tmp/clang/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -I"$tmp/fixture-headers" -nostdinc++ -std=c++20 -O2 -fno-exceptions -fno-rtti -fvisibility=hidden -Werror -c "$root/scripts/flutter-runtime-integration-fixture.cc" -o "$out/fixture.o"
"$tmp/clang/bin/llvm-objdump" --macho --private-headers "$out/fixture.o" > "$out/fixture-macho.txt"
python3 "$root/scripts/audit-flutter-runtime-integration.py" "$tmp/clang/bin" "$out" "$RUNNER_TEMP/runtime" "$RUNNER_TEMP/tonic" "$RUNNER_TEMP/dart" "$RUNNER_TEMP/active"
