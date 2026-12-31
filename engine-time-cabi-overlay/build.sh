#!/usr/bin/env bash
set -euo pipefail
lane="${1:?dart, boringssl or tonic}"
case "$lane" in dart|boringssl|tonic);;*)exit 2;;esac
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-time-cabi-$lane"
out="$root/lab-output/engine-time-cabi-$lane"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
dart=a1c36d80a694895d4174b7229251261d7d524d2d
bssl=c7eb007fd10627f1abb41a3e368b85e24cd20af9
test "$(uname -m)" = x86_64
fetch_art() {
  local id="$1" sha="$2" path="$3"
  gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$out/input-$id.json"
  jq -e --arg sha "sha256:$sha" --argjson id "$id" '.id==$id and .expired==false and .digest==$sha' "$out/input-$id.json"
  gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$path"
  echo "$sha  $path" | sha256sum -c
}
echo "PHASE exact previous selected $lane payload and historical source command"
mkdir -p "$work/old"
if [ "$lane" = dart ]; then
  fetch_art 18322647255 6d1d7a5fdbac44c368a9b7e8b3eb092b95ec050b539f88114015993b007acf23 "$work/previous.zip"
  unzip -q "$work/previous.zip" -d "$work/old"
elif [ "$lane" = tonic ]; then
  fetch_art 18233163950 da8c802a9b93c0067497994e443d73cf46c9b3c905b69698082b92f227eed388 "$work/previous.zip"
  unzip -q "$work/previous.zip" -d "$work/old"
else
  fetch_art 18218616062 9eba63d68927db782631f9d9e9fe38515ea64c7a4255860adfff2634924f06bb "$work/previous-raw.zip"
  unzip -p "$work/previous-raw.zip" boringssl-device-source-objects.tar.gz > "$work/old-raw.tar.gz"
  echo "d59da78005d88496404d1bb097580decb56c24c73a137e0e46880fd082961380  $work/old-raw.tar.gz" | sha256sum -c
  target=obj/flutter/third_party/boringssl/src/ssl/boringssl.ssl_lib.o
  mkdir -p "$work/old/raw" "$work/old/native"
  tar -xzf "$work/old-raw.tar.gz" -C "$work/old/raw" "$target" boringssl-source-stage-manifest.json ninja-commands.txt
  fetch_art 18219910114 159e9d1ad5894afb91f7c8423bb7f0ce6aaa5eb9fa19c041a9666078f124a675 "$work/previous-native.zip"
  unzip -p "$work/previous-native.zip" boringssl-native-device-objects.tar.gz > "$work/old-native.tar.gz"
  tar -xzf "$work/old-native.tar.gz" -C "$work/old/native" "$target" native-device-object-manifest.json
fi
unset GH_TOKEN GITHUB_TOKEN
echo "PHASE exact public source dependencies and compiler"
checkout="$work/source";git init -q "$checkout";git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 4m git -C "$checkout" -c protocol.version=2 fetch --filter=blob:none --depth 1 origin "$rev"
git -C "$checkout" sparse-checkout init --cone;git -C "$checkout" sparse-checkout set engine/src/flutter
timeout 3m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
src="$checkout/engine/src";mkdir -p "$src/out/ios_release/gen"
echo "$rev" > "$out/engine-source-revision.txt"
fetch_dep(){
  local path="$1" pin="$2" remote="$3" p="$src/flutter/third_party/$1"
  shift 3
  mkdir -p "$p";git -C "$p" init -q
  git -C "$p" remote add origin "$remote"
  if [ "$#" -gt 0 ]; then
    timeout 4m git -C "$p" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$pin"
    git -C "$p" sparse-checkout init --cone;git -C "$p" sparse-checkout set "$@"
  else
    timeout 4m git -C "$p" -c protocol.version=2 fetch --depth 1 origin "$pin"
  fi
  timeout 3m git -C "$p" checkout --detach FETCH_HEAD
  test "$(git -C "$p" rev-parse HEAD)" = "$pin"
  printf '%s %s\n' "$path" "$pin" > "$work/pin-${path//\//-}.txt"
}
fetch_dep libcxx bd557f6f764d1e40b62528a13b124ce740624f8f https://llvm.googlesource.com/llvm-project/libcxx &
p1=$!
fetch_dep libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726 https://llvm.googlesource.com/llvm-project/libcxxabi &
p2=$!
fetch_dep llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa https://llvm.googlesource.com/llvm-project/libc &
p3=$!
case "$lane" in
  dart) fetch_dep dart "$dart" https://github.com/dart-lang/sdk.git runtime & p4=$!;;
  tonic) p4="";;
  boringssl) fetch_dep boringssl/src "$bssl" https://github.com/google/boringssl.git & p4=$!;;
esac
wait "$p1";wait "$p2";wait "$p3";if [ -n "$p4" ];then wait "$p4";fi
cat "$work"/pin-*.txt > "$out/runtime-source-revisions.txt"
if [ "$lane" = dart ]; then
  test "$(git hash-object "$work/old/dart-runtime-ios-port.patch")" = 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
  git -C "$src/flutter/third_party/dart" apply --check "$work/old/dart-runtime-ios-port.patch"
  git -C "$src/flutter/third_party/dart" apply "$work/old/dart-runtime-ios-port.patch"
  git -C "$src/flutter/third_party/dart" diff --name-only > "$out/dart-overlay-changed-files.txt"
  test -z "$(grep '^runtime/bin/' "$out/dart-overlay-changed-files.txt" || true)"
fi
clang="$src/flutter/buildtools/linux-x64/clang";mkdir -p "$clang"
curl -fLsS --retry 2 --max-time 600 'https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987' -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang"
"$clang/bin/clang" --version
echo "PHASE reconstruct prior verified compatibility profile"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for n,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,count=re.subn(r'(?m)^#define '+n+r' [01]$',f'#define {n} {v}',s);assert count==1,n
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
helper="$work/pinned-helper";mkdir -p "$helper"
download_helper(){
  local pin="$1" script="$2" blob="$3"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/$pin/scripts/$script" -o "$helper/$script"
  test "$(git hash-object "$helper/$script")" = "$blob"
}
download_helper c34e9d9501aebcc5b36db88fe86b286372e8a65a adapt-engine-device-headers.py a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$helper/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
if [ "$lane" = dart ]; then
  cmp "$out/TargetConditionals.original.h" "$work/old/TargetConditionals.original.h"
  cmp "$out/TargetConditionals.device.h" "$work/old/TargetConditionals.device.h"
  cmp "$out/public-headers.patch" "$work/old/public-headers.patch"
  download_helper 6e1e39f4f585499f1c458a69deb72b367beb550e adapt-dart-device-headers.py 652727d64113f32cf0f316db0235c3c8b6bb7a43
  python3 "$helper/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
  cmp "$out/dart-public-headers.patch" "$work/old/dart-public-headers.patch"
  python3 "$root/engine-dart-io-public-file-socket3/public-headers.py" "$sdk" "$work/old/public-xnu-source-evidence" "$out"
  cmp "$out/public-xnu-constant-profile.patch" "$work/old/public-xnu-constant-profile.patch"
  python3 "$root/engine-dart-io-public-file-socket3/public-next.py" "$sdk" "$work/old/public-xnu-source-evidence" "$work/old/public-file-socket-evidence" "$out"
  cmp "$out/public-next-file-socket-profile.patch" "$work/old/public-next-file-socket-profile.patch"
elif [ "$lane" = tonic ]; then
  cmp "$out/TargetConditionals.original.h" "$work/old/TargetConditionals.original.h"
  cmp "$out/TargetConditionals.device.h" "$work/old/TargetConditionals.device.h"
  cmp "$out/public-headers.patch" "$work/old/public-headers.patch"
  download_helper 2caf8d2d763781415a7fe00eeca4203c70def91a adapt-metal-device-headers.py e1b178387149ab19771ecf86f1efbc4462592b17
  python3 "$helper/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"
  cmp "$out/metal-public-headers.patch" "$work/old/metal-public-headers.patch"
else
  download_helper c34e9d9501aebcc5b36db88fe86b286372e8a65a adapt-boringssl-device-headers.py 03eecca0c0094eb9d4de137da030c4a3e7131719
  python3 "$helper/adapt-boringssl-device-headers.py" "$sdk" "$out/boringssl-public-headers.patch"
fi
echo "PHASE public XNU declaration and ABI evidence"
evidence="$out/public-source-evidence";mkdir -p "$evidence"
while read -r repo pin path blob; do
  mkdir -p "$evidence/$(dirname "$path")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/$repo/$pin/$path" -o "$evidence/$path"
  test "$(git hash-object "$evidence/$path")" = "$blob"
  printf '%s %s %s %s\n' "$repo" "$pin" "$path" "$blob" >> "$out/public-source-pins.txt"
done <<'PINS'
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/time.h cf5e3d39a20fe64623ae71fff6871e6d64709156
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/cdefs.h 8b810050fab1aaf227de97edcfd0e55f6ae3fc2b
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/_types/_timeval.h 1b9a000a6be78efe2f68b326051010994af8cdb2
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/_types.h 5aa02f270135bca45af4d073df9ca7279091ef6e
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/arm/_types.h 51cc23c7cf756e56652cdcf3c0149e22329f10dd
apple-oss-distributions/Libc 71bbe350ab79eef58113991d817ccc6165061a64 include/_stdlib.h 4745c3154f9d7241101fb7b21631b1c05c7377bf
PINS
python3 "$root/engine-time-cabi-overlay/compile.py" "$lane" "$work" "$src/out/ios_release" "$clang/bin" "$out" "$sdk" "$evidence" "$root/engine-time-cabi-overlay"
