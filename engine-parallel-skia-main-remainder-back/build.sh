#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
group=skia-core-remainder-back100
work="${RUNNER_TEMP:?}/engine-parallel-skia-main-remainder-back"
out="$root/lab-output/engine-parallel-skia-main-remainder-back"
mkdir -p "$work" "$out"
helper="$work/pinned-helper"
helper_rev=8d9332dd849456ececc4b8ab550db859e9383554
while read -r path sha; do
  mkdir -p "$helper/$(dirname "$path")"
  git -C "$root" show "$helper_rev:$path" > "$helper/$path"
  test "$(git hash-object "$helper/$path")" = "$sha"
done <<'LIST'
scripts/adapt-engine-device-headers.py a6fc52d069dfdaa24a88057636627f08b488744a
scripts/adapt-metal-device-headers.py e1b178387149ab19771ecf86f1efbc4462592b17
scripts/gn-port-fetch-deps.py c7571866b6f3127fa677b940a1d4c19cd7c3db30
patches/flutter-engine-linux-host-gn.patch ad5d2e9ec62fa0539562c76979aba6712b685673
LIST
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
dart=a1c36d80a694895d4174b7229251261d7d524d2d
skia=0e5d8d1be81b22f5529a41cf4810dd89b63527ba
gn_rev=81b24e01531ecf0eff12ec9359a555ec3944ec4e
case "$(uname -m)" in
  x86_64) host=x64; cipd=linux-amd64; gn_sha=cd330cb4f4e0d8e5c82ca3a583798ea5337fd01308952dbe227c9dd8bc51d854 ;;
  aarch64) host=arm64; cipd=linux-arm64; gn_sha=778da809d9fdf636ffe3d2572cfa3590782a12a175f3374e303aec77cb339a32 ;;
  *) exit 2 ;;
esac
echo "PHASE prepare-host-tools"
timeout --kill-after=15s 5m sudo apt-get update -qq
timeout --kill-after=15s 5m sudo apt-get install -y --no-install-recommends clang-20 llvm-20 lld-20 ninja-build
export PATH="/usr/lib/llvm-20/bin:$PATH"
export NINJA_STATUS='[%f/%t %es] '
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
echo "PHASE fetch-engine"
timeout --kill-after=15s 5m git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
timeout --kill-after=15s 5m git -C "$checkout" sparse-checkout set engine/src engine/scripts bin/internal
timeout --kill-after=15s 5m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
hash="$("$checkout"/bin/internal/content_aware_hash.sh)"
echo "engine=$rev content_hash=$hash dart=$dart skia=$skia" | tee "$out/versions.txt"
src="$checkout/engine/src"
curl -fLsS --retry 2 --max-time 120 "https://chrome-infra-packages.appspot.com/dl/gn/gn/$cipd/+/git_revision:$gn_rev" -o "$work/gn.zip"
echo "$gn_sha  $work/gn.zip" | sha256sum -c
unzip -p "$work/gn.zip" gn > "$work/gn"
chmod +x "$work/gn"
"$work/gn" --version | tee -a "$out/versions.txt"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
# The path is genuine but only contains compatibility headers, not Apple's
# SDK/Swift modules or library stubs. Correct device preprocessor identity.
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
cmp "$out/TargetConditionals.original.h" "$RUNNER_TEMP/skia-old/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    import re
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s)
    assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
cmp "$out/TargetConditionals.device.h" "$RUNNER_TEMP/skia-old/TargetConditionals.device.h"
python3 "$helper/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$RUNNER_TEMP/skia-old/public-headers.patch"
test "$(git -C "$root" hash-object scripts/adapt-skia-device-headers.py)" = ee6feded8ece9a42bed7c8f9bb4ad4127474927f
python3 "$root/scripts/adapt-skia-device-headers.py" "$sdk" "$out/skia-public-headers.patch"
cmp "$out/skia-public-headers.patch" "$RUNNER_TEMP/skia-old/skia-public-headers.patch"
for p in TargetConditionals.original.h TargetConditionals.device.h public-headers.patch skia-public-headers.patch; do
  cmp "$out/$p" "$RUNNER_TEMP/skia-paint-algorithms-prior/$p"
done
args="target_os=\"ios\" target_cpu=\"arm64\" dart_target_arch=\"arm64\" is_debug=false flutter_runtime_mode=\"release\" use_ios_simulator=false ios_use_simulator=false buildtools_path=\"//flutter/buildtools\" enable_unittests=false is_clang=true use_rbe=false ios_sdk_path=\"$sdk\" engine_version=\"$rev\" content_hash=\"$hash\" skia_version=\"$skia\" dart_version=\"$dart\" shell_enable_metal=true skia_use_metal=true shell_enable_gl=false skia_use_gl=false slimpeller=true skia_enable_ganesh=false skia_enable_graphite=false skia_gl_standard=\"gles\""
cd "$src"
probe() {
  local name="$1"; shift; local rc=0
  echo "PROBE_START $name at $(date -u +%FT%TZ)"
  "$@" 2>&1 | tee "$out/$name.log" || rc=$?
  printf '%s\n' "$rc" > "$out/$name.exit"
  echo "PROBE $name exit=$rc"
}
# Control: exact upstream code, same arguments as the patched experiment.
probe vanilla "$work/gn" gen out/vanilla --script-executable="$(command -v python3)" --check --args="$args"
patch="$helper/patches/flutter-engine-linux-host-gn.patch"
git -C "$checkout" apply --check --directory=engine/src "$patch"
git -C "$checkout" apply --directory=engine/src "$patch"
cp "$patch" "$out/applied.patch"
git -C "$checkout" diff --stat
# No fake gclient files: these are the two exact pinned Flutter DEPS defaults.
python3 - "$checkout/DEPS" <<'PY'
import ast,sys
t=ast.parse(open(sys.argv[1]).read())
a={n.targets[0].id:n.value for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
v={k.value:x.value for k,x in zip(a['vars'].keys,a['vars'].values) if isinstance(k,ast.Constant) and isinstance(x,ast.Constant)}
assert ast.literal_eval(a['gclient_gn_args'])==['checkout_llvm','build_devtools_from_sources']
assert v['checkout_llvm'] is False and v['build_devtools_from_sources'] is False
PY
# Install the exact upstream Linux host sysroot (not an Apple target SDK).
echo "PHASE install-upstream-linux-sysroot"
timeout --kill-after=15s 5m python3 "$src/build/linux/sysroot_scripts/install-sysroot.py" --arch="$host"
for i in $(seq 1 35); do
  df -h "$work"
  probe "gn-$i" "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args"
  if [ "$(cat "$out/gn-$i.exit")" = 0 ]; then
    echo FULL_GN_GRAPH_GENERATED > "$out/status.txt"
    cp out/ios_release/args.gn "$out/actual-args.gn"
    "$work/gn" desc out/ios_release //flutter/shell/platform/darwin/ios:flutter_framework deps --all --script-executable="$(command -v python3)" > "$out/framework-dependencies.txt"
    grep -n -m1 '^build flutter_framework:' out/ios_release/build.ninja | tee "$out/ninja-target.txt"
    # Source dependencies were sparse while discovering the graph; now
    # materialize their actual tracked trees before starting compilation.
    while IFS= read -r -d '' gitdir; do
      d="${gitdir%/.git}"
      if git -C "$d" config --bool core.sparseCheckout | grep -qx true; then
        echo "PHASE materialize-source-tree $d"
        timeout --kill-after=15s 3m git -C "$d" sparse-checkout disable
      fi
    done < <(find "$src" -type d -name .git -prune -print0)
    df -h "$work"

    # Build with the exact Linux host Clang toolchain from Flutter's DEPS.
    clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
    clang_dir="$src/flutter/buildtools/linux-$host/clang"
    mkdir -p "$clang_dir"
    echo "PHASE download-pinned-clang"
    curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$work/clang.zip"
    case "$host" in x64) expected=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3;; arm64) expected=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861;; esac
    echo "$expected  $work/clang.zip" | sha256sum -c
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    # Fetch only actual pinned dependencies for the libcxx source set.
    for pair in "libcxx bd557f6f764d1e40b62528a13b124ce740624f8f" "libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726" "llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa"; do
      read -r dir sha <<< "$pair"
      path="$src/flutter/third_party/$dir"
      upstream="$dir"; if [ "$dir" = llvm_libc ]; then upstream=libc; fi
      if [ ! -d "$path/.git" ]; then
        mkdir -p "$path"
        git -C "$path" init -q
        git -C "$path" -c protocol.version=2 fetch --depth 1 "https://llvm.googlesource.com/llvm-project/$upstream" "$sha"
        git -C "$path" checkout --detach FETCH_HEAD
      fi
      test "$(git -C "$path" rev-parse HEAD)" = "$sha"
      printf '%s %s\n' "$dir" "$sha" >> "$out/runtime-source-revisions.txt"
    done
    # Exact prior Skia public-header profile + genuine nullptr source overlay.
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    ski="$src/flutter/third_party/skia";test "$(git -C "$ski" rev-parse HEAD)" = "$skia"
    test "$(git -C "$root" hash-object patches/skia-cf-nullptr.patch)" = 97ce3be6e9c11172538b9aaf2dae0f50daced444
    cmp "$root/patches/skia-cf-nullptr.patch" "$RUNNER_TEMP/skia-old/skia-cf-nullptr.patch"
    git -C "$ski" apply --check "$RUNNER_TEMP/skia-old/skia-cf-nullptr.patch"
    git -C "$ski" apply "$RUNNER_TEMP/skia-old/skia-cf-nullptr.patch"
    git -C "$ski" diff --name-only > "$out/skia-overlay-changed-files.txt"
    cp "$RUNNER_TEMP/skia-old/skia-cf-nullptr.patch" "$out/skia-cf-nullptr.patch"
    printf 'engine %s\nskia %s\n' "$rev" "$skia" > "$out/source-revision.txt"
    # Genuine exact Flutter DEPS header inputs only; no other libraries built.
    for pair in "harfbuzz 49844c32a7a3f6be371355a1213c952a3f4a44e7 https://flutter.googlesource.com/third_party/harfbuzz" "freetype2 db7276fd53cda30c7f0fcd6b11e2e8f43b4b5e82 https://flutter.googlesource.com/third_party/freetype2" "icu 5aa526207171ecadf31597f0980a7b7ad8872f33 https://chromium.googlesource.com/chromium/deps/icu.git" "expat 8e49998f003d693213b538ef765814c7d21abada https://chromium.googlesource.com/external/github.com/libexpat/libexpat.git" "libjpeg-turbo/src 0fb821f3b2e570b2783a94ccd9a2fb1f4916ae9f https://flutter.googlesource.com/third_party/libjpeg-turbo" "libpng ced6b6c0c1e24716423a417b399d3c7d4623890d https://flutter.googlesource.com/third_party/libpng" "libwebp ca332209cb5567c9b249c86788cb2dbf8847e760 https://chromium.googlesource.com/webm/libwebp.git" "wuffs 600cd96cf47788ee3a74b6028b035c9fd6a61 https://skia.googlesource.com/external/github.com/google/wuffs-mirror-release-c.git" "zlib 7eda07b1e067ef3fd7eea0419c88b5af45c9a776 https://chromium.googlesource.com/chromium/src/third_party/zlib.git"; do
      read -r dir dep upstream <<< "$pair"
      path="$src/flutter/third_party/$dir"
      if [ ! -d "$path/.git" ]; then
        mkdir -p "$path"
        git -C "$path" init -q
        if [ "$dir" = wuffs ]; then
          git -C "$path" remote add origin "$upstream"
          if ! git -C "$path" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$dep"; then
            if ! git -C "$path" -c protocol.version=2 fetch --depth 1 https://github.com/google/wuffs-mirror-release-c.git "$dep"; then
              printf 'Pinned Wuffs source %s unavailable on exact public mirrors; no substitute.\n' "$dep" | tee "$out/wuffs-source-unavailable.txt"
              continue
            fi
          fi
        else
          git -C "$path" -c protocol.version=2 fetch --depth 1 "$upstream" "$dep"
        fi
        git -C "$path" checkout --detach FETCH_HEAD
      fi
      type="$(git -C "$path" cat-file -t "$dep")"
      case "$type" in commit|tag) ;; *) exit 2;; esac
      peeled="$(git -C "$path" rev-parse "$dep^{commit}")"
      test "$(git -C "$path" rev-parse HEAD)" = "$peeled"
      if [ "$type" = tag ]; then git -C "$path" cat-file -p "$dep" > "$out/${dir//\//-}-pinned-tag.txt"; fi
      printf '%s %s %s %s\n' "$dir" "$dep" "$type" "$peeled" >> "$out/source-revision.txt"
    done
    cp flutter/build/secondary/flutter/third_party/libcxx/config/__config_site "$out/libcxx.__config_site"
    grep -F '#define _LIBCPP_ABI_NAMESPACE __fl' "$out/libcxx.__config_site"
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/third_party\/skia\// && $1 ~ /\.o$/ {print $1}' | sort -u > "$out/all-generated-group-device-targets.txt"
    python3 "$root/engine-parallel-skia-main-remainder-back/package.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/coverage" "$group" "$root" "$sdk" "$work/gn"
    exit 0
  fi
  # Resolve only actual missing GN input repositories, using exact DEPS URLs
  # and revisions, with a bounded count. Don't download arbitrary URLs or
  # fabricate missing generated headers/toolchain files.
  if ! python3 "$helper/scripts/gn-port-fetch-deps.py" "$src" "$out/gn-$i.log" "$checkout/DEPS" | tee "$out/fetch-$i.log"; then
    echo "FULL_ENGINE_GN_BLOCKED at iteration $i" | tee "$out/status.txt"
    exit 1
  fi
  gclient="$src/flutter/third_party/dart/build/config/gclient_args.gni"
  if [ -d "$(dirname "$gclient")" ] && [ ! -e "$gclient" ]; then
    printf '# Generated from pinned Flutter DEPS defaults.\ncheckout_llvm = false\nbuild_devtools_from_sources = false\n' > "$gclient"
    cp "$gclient" "$out/gclient_args.gni"
  fi
done
echo "FULL_ENGINE_GN_BLOCKED: dependency resolution iteration limit reached" | tee "$out/status.txt"
exit 1
