#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$RUNNER_TEMP/compute-reflection"
out="$root/lab-output/compute-reflection"
mkdir -p "$out" "$work"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/build engine/src/flutter/fml engine/src/flutter/impeller engine/src/flutter/common engine/src/flutter/build engine/src/flutter/third_party engine/src/flutter/third_party/tonic
git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
src="$checkout/engine/src"
printf '%s\n' "$rev" > "$out/source-revision.txt"
# Consume only the independently attested standalone Linux host shader compiler.
# No runtime/engine library is extracted or linked from this public archive.
curl -fLsS --retry 2 --max-time 180 "https://storage.googleapis.com/flutter_infra_release/flutter/$rev/linux-x64/artifacts.zip" -o "$work/host.zip"
echo "bd60f5b3f8d6d3e63594e3a2f1346ac45b43ea58005e9d5b1f53bd117f466f16  $work/host.zip" | sha256sum -c
mkdir -p "$src/out/ios_release/clang_x64"
tool="$src/out/ios_release/clang_x64/impellerc"
unzip -p "$work/host.zip" impellerc > "$tool"
echo "6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7  $tool" | sha256sum -c
chmod +x "$tool"
file "$tool" | tee "$out/host-tool.txt"
sha256sum "$tool" >> "$out/host-tool.txt"
rm "$work/host.zip"
# Same genuine graph and actual source-relative layout, no GN regeneration.
tar -xzf "$RUNNER_TEMP/link-graph/raw-generated-ninja-graph.tar.gz" -C "$src"
# Original exact compatible header profile, not Apple's SDK or target libraries.
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
cmp "$out/TargetConditionals.original.h" "$RUNNER_TEMP/skia-old/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
cmp "$out/TargetConditionals.device.h" "$RUNNER_TEMP/skia-old/TargetConditionals.device.h"
helper="$work/adapt-engine-device-headers.py"
git -C "$root" show 8d9332dd849456ececc4b8ab550db859e9383554:scripts/adapt-engine-device-headers.py > "$helper"
test "$(git -C "$root" hash-object "$helper")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$helper" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$RUNNER_TEMP/skia-old/public-headers.patch"
test "$(git -C "$root" hash-object scripts/adapt-skia-device-headers.py)" = ee6feded8ece9a42bed7c8f9bb4ad4127474927f
python3 "$root/scripts/adapt-skia-device-headers.py" "$sdk" "$out/skia-public-headers.patch"
cmp "$out/skia-public-headers.patch" "$RUNNER_TEMP/skia-old/skia-public-headers.patch"
for pair in "flutter/third_party/libcxx bd557f6f764d1e40b62528a13b124ce740624f8f https://llvm.googlesource.com/llvm-project/libcxx" "flutter/third_party/libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726 https://llvm.googlesource.com/llvm-project/libcxxabi" "third_party/abseil-cpp ff6e8ce3e932c16cebd1611c8fc42c45080a0e55 https://chromium.googlesource.com/chromium/src/third_party/abseil-cpp"; do
  read -r dir sha upstream <<< "$pair"
  path="$src/$dir"
  mkdir -p "$path"
  git -C "$path" init -q
  git -C "$path" fetch --depth 1 "$upstream" "$sha"
  git -C "$path" checkout --detach FETCH_HEAD
  test "$(git -C "$path" rev-parse HEAD)" = "$sha"
  printf '%s %s\n' "$dir" "$sha" >> "$out/deps.txt"
done
clangdir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clangdir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clangdir"
"$clangdir/bin/clang" --version | tee "$out/clang-version.txt"
python3 "$root/engine-parallel-compute-reflection/run.py" "$src/out/ios_release" "$out" "$RUNNER_TEMP/link-graph" "$RUNNER_TEMP/latest-index" "$RUNNER_TEMP/previous-shaders"
