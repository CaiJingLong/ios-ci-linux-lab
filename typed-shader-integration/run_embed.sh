#!/usr/bin/env bash
# Local runner entry, no workflow or network action until manually authorized.
set -euo pipefail
test "$#" -eq 3
base="$(realpath "$1")"
producer="$(realpath "$2")"
pins="$(realpath "$3")"
root="$GITHUB_WORKSPACE"
scripts="$root/typed-shader-integration"
work="$RUNNER_TEMP/typed-shader-embed"
out="$root/lab-output/typed-shader-embed"
test ! -e "$work"
test ! -e "$out"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
test "$(uname -m)" = x86_64
rev=95122026668d749d712dbdb069255e7385e5029f
# Gate all real producer outputs before downloading compiler/tooling. No
# generated source or group files exist if any original entry is absent.
python3 "$scripts/admit_groups.py" "$base" "$producer" "$pins" "$work/admitted"
(cd "$work/admitted"; sha256sum -c "$scripts/expected-admission.sha256")
src="$work/source/engine/src"
mkdir -p "$src/out/ios_release/gen" "$src/out/ios_release/shaders"
# Unmodified public original generator and exact pinned libc++ config.
while read -r path blob;do
 mkdir -p "$src/$(dirname "$path")"
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/$path" -o "$src/$path"
 test "$(git hash-object "$src/$path")" = "$blob"
 printf '%s %s %s\n' "$rev" "$path" "$blob" >> "$out/public-source-pins.txt"
done <<'PINS'
flutter/impeller/tools/xxd.py 53e1dfc56a73e0b990189325f08a09e4783f4fd9
flutter/impeller/tools/embed_blob.gni 49c9f15a5c8af374d095c6289db0b7b39d2d979a
flutter/impeller/tools/shaders_mtl.gni 0364d8cae91df16872175b004848cf5a13332710
flutter/build/secondary/flutter/third_party/libcxx/config/__config_site f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
PINS
unset GH_TOKEN GITHUB_TOKEN
fetch_dep(){
 local name="$1" sha="$2" upstream="$3" p="$src/flutter/third_party/$1"
 mkdir -p "$p";git -C "$p" init -q
 timeout 4m git -C "$p" -c protocol.version=2 fetch --depth 1 "https://llvm.googlesource.com/llvm-project/$upstream" "$sha"
 git -C "$p" checkout --detach FETCH_HEAD
 test "$(git -C "$p" rev-parse HEAD)" = "$sha"
 printf '%s %s\n' "$name" "$sha" > "$work/dependency-$name.txt"
}
fetch_dep libcxx bd557f6f764d1e40b62528a13b124ce740624f8f libcxx & p1=$!
fetch_dep libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726 libcxxabi & p2=$!
fetch_dep llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa libc & p3=$!
wait "$p1";wait "$p2";wait "$p3";cat "$work"/dependency-*.txt > "$out/runtime-source-revisions.txt"
echo "PHASE pinned compatible declarations and original Clang"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/91b69f91fb93e1cc790208fe3d2e1d3c08aa192a/scripts/adapt-engine-device-headers.py" -o "$work/adapt-engine-device-headers.py"
test "$(git hash-object "$work/adapt-engine-device-headers.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$work/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
clang="$src/flutter/buildtools/linux-x64/clang";mkdir -p "$clang"
curl -fLsS --retry 2 --max-time 600 'https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987' -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang"
"$clang/bin/clang" --version

# The three exact original generated blob slots are disjoint; only these compile.
for group in Entity Modern Framebuffer; do
  python3 "$scripts/embed_group.py" "$base" "$work/admitted" "$work" "$src/out/ios_release" "$clang/bin" "$out/$group" "$group"
done
