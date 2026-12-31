#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
group=dart-io-public-file-socket3
work="${RUNNER_TEMP:?}/engine-dart-io-public-file-socket3"
out="$root/lab-output/engine-dart-io-public-file-socket3"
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
cmp "$out/TargetConditionals.original.h" "$RUNNER_TEMP/dart-old/TargetConditionals.original.h"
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
cmp "$out/TargetConditionals.device.h" "$RUNNER_TEMP/dart-old/TargetConditionals.device.h"
python3 "$helper/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$RUNNER_TEMP/dart-old/public-headers.patch"
test "$(git -C "$root" hash-object scripts/adapt-dart-device-headers.py)" = 652727d64113f32cf0f316db0235c3c8b6bb7a43
python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
cmp "$out/dart-public-headers.patch" "$RUNNER_TEMP/dart-old/dart-public-headers.patch"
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
echo "PHASE exact-public-XNU-body-replay"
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
    # Exact historical Dart AOT source overlay, no new edits to Dart IO.
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    dartdir="$src/flutter/third_party/dart"
    test "$(git -C "$dartdir" rev-parse HEAD)" = "$dart"
    test "$(git -C "$root" hash-object patches/dart-runtime-ios-port.patch)" = 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
    cmp "$root/patches/dart-runtime-ios-port.patch" "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch"
    git -C "$dartdir" apply --check "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch"
    git -C "$dartdir" apply "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch"
    git -C "$dartdir" diff --name-only > "$out/dart-overlay-changed-files.txt"
    test -z "$(grep '^runtime/bin/' "$out/dart-overlay-changed-files.txt" || true)"
    cp "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch" "$out/dart-runtime-ios-port.patch"
    printf 'engine %s\ndart %s\n' "$rev" "$dart" > "$out/source-revision.txt"
    "$work/gn" desc out/ios_release "//flutter/third_party/dart/runtime/bin:common_embedder_dart_io" --script-executable="$(command -v python3)" > "$out/gn-description.txt"
    "$work/gn" desc out/ios_release "//flutter/third_party/dart/runtime/bin:common_embedder_dart_io" deps --all --script-executable="$(command -v python3)" > "$out/gn-dependencies.txt"
    cp "$dartdir/runtime/bin/BUILD.gn" "$out/source-set.BUILD.gn"
    cp flutter/build/secondary/flutter/third_party/libcxx/config/__config_site "$out/libcxx.__config_site"
    grep -F '#define _LIBCPP_ABI_NAMESPACE __fl' "$out/libcxx.__config_site"
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/third_party\/dart\/runtime\/bin\// && $1 ~ /\/(common_embedder_dart_io|libdart_builtin)\.[^/]+\.o$/ {print $1}' | sort -u > "$out/all-generated-group-device-targets.txt"
    # Pin actual public Apple XNU source texts; no SDK or image download.
    evidence="$out/public-xnu-source-evidence"
    mkdir -p "$evidence"
    while read -r file blob; do
      mkdir -p "$evidence/$(dirname "$file")"
      curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$file" -o "$evidence/$file"
      test "$(git hash-object "$evidence/$file")" = "$blob"
      sha256sum "$evidence/$file"
    done <<'PUBLIC'
bsd/sys/syslimits.h 2953c2f5c60748e8eacb7b70fd03c658902121f1
bsd/sys/stat.h 23b01a1fe3f447d30b3ff023f3d623e97e665a8d
bsd/sys/_types/_u_int.h 161b3baf14192e3b90c355409581d89dd83f1457
bsd/sys/_types/_s_ifmt.h 1139cb25b76e22215df0f6b98905a85f2f76015f
bsd/netinet6/in6.h b9f255f5e925d517a9228769058a8e16d2e021d5
bsd/sys/socket.h 2dcc0c0bde60a4776c310dd406affdeca2d3b23b
bsd/sys/ttycom.h da2afe5069eae9f85416887b59ffb97bca8f3659
bsd/sys/ioccom.h f9d23260e300cdf39ea874db89969877068483dc
bsd/sys/_types.h 5aa02f270135bca45af4d073df9ca7279091ef6e
bsd/arm/_types.h 51cc23c7cf756e56652cdcf3c0149e22329f10dd
PUBLIC
    python3 "$root/engine-dart-io-public-file-socket3/public-headers.py" "$sdk" "$evidence" "$out"
    extra="$out/public-file-socket-evidence"
    mkdir -p "$extra"
    while read -r repo pin file blob dest; do
      mkdir -p "$extra/$(dirname "$dest")"
      curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/$repo/$pin/$file" -o "$extra/$dest"
      test "$(git hash-object "$extra/$dest")" = "$blob"
      sha256sum "$extra/$dest"
    done <<'PUBLIC_NEXT'
apple-oss-distributions/copyfile f4dd71b87416a556494aaefec8df22e8780d6f88 copyfile.h 1e98a995190e2b207dc64f04fb50c4e3f084bf79 copyfile-166.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/ioctl.h b5482799a6c13be3d1b7b025a6efb8806cb61807 new/ioctl.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/filio.h 27257d82cc4656f0aa88dc4a41258110aac44b00 new/filio.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/socket.h 39fb2f9916d6a01f1c6df63e70a7fe1b7578d7f3 old/socket.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/_types/_iovec_t.h f89c7306f2000b99c9ba7427003cae75b71ea87f old/iovec.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/fcntl.h 67c657679f328103751e19e95932f3d5b6b26db2 old/fcntl.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/cdefs.h 84d5aecf9a5e7651c52c44928df1f9c145776bc7 old/cdefs.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/_param.h a11527191954f37c7721ed75e05eae1bfd74ec27 old/arm-param.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/_types.h 44575038a90992ab4960f58baf8d497dd3ae3263 old/arm-types.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/fcntl.h 0fceed9045da36a4295fd318715b8bd06212164a new/fcntl.h
apple-oss-distributions/Libc dbde50970329ace8793fca2b63d708d280c33d88 include/utime.h 106e494940b9ad03d9749cfab0fa09d6d2f9e322 utime-1507.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/mman.h c40ffd34a63b1c690afd386c8cd30a7c06bda9f9 new/mman.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/mman.h 4ec0f06f3c14f66aa59ffd1ca085b1d39712ce70 old/mman.h
PUBLIC_NEXT
    python3 "$root/engine-dart-io-public-file-socket3/public-next.py" "$sdk" "$evidence" "$extra" "$out"
    # Exact original Dart TUs stay unchanged; no other production source is compiled.
    python3 "$root/engine-dart-io-public-file-socket3/package.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/coverage" "$group" "$root" "$sdk"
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
