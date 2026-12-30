#!/usr/bin/env bash
# Isolated prototype, not a Swift standard library or a complete Engine build.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-display-link-port"
out="$root/lab-output/swift-display-link-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
revision=95122026668d749d712dbdb069255e7385e5029f
swift_revision=51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2
src="https://raw.githubusercontent.com/flutter/flutter/$revision/engine/src/flutter/shell/platform/darwin/ios/framework/Source"
fetch_source() {
  local name="$1" sha="$2"
  curl -fLsS --retry 2 --max-time 60 "$src/$name" -o "$work/$name"
  test "$(git hash-object "$work/$name")" = "$sha"
  printf '%s %s\n' "$sha" "$name" >> "$out/upstream-git-blob-sha.txt"
}
fetch_source DisplayLinkManager.swift 515ea18383b5e5353ead09db581928efdd50b754
fetch_source DisplayLinkManagerTests.swift 633a730efcd4739e6717a9b9d12a03d11c00f920
fetch_source FlutterViewController.mm dde8e451661a1381a4a19bf2028218aebd86f2ad
fetch_source vsync_waiter_ios.mm 793b7a3b8392e54a5b10a01741a554ed4b40b2fc
printf '%s\n' "$revision" > "$out/flutter-source-revision.txt"
grep -F 'FlutterDisplayLinkManager.shared' FlutterViewController.mm > "$out/actual-objc-call-sites.txt"
grep -E 'FlutterDisplayLinkManager\*|display_link_manager_\.(maxRefreshRateEnabledOnIPhone|displayRefreshRate)' vsync_waiter_ios.mm >> "$out/actual-objc-call-sites.txt"
cat "$out/actual-objc-call-sites.txt"

# Independent evidence: execute the stock open-source Swift 6.4.3 Darwin
# toolchain setup, not a simulated xcrun and not a Swift stdlib build.
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/swiftlang/swift/$swift_revision/Runtimes/cmake/toolchains/Darwin.toolchain.cmake" -o Swift-Darwin.toolchain.cmake
test "$(git hash-object Swift-Darwin.toolchain.cmake)" = 1cc1ddea00f3356e42aeb41e8823707a44ae2333
printf '%s\n' "$swift_revision" > "$out/swift-source-revision.txt"
swift_rc=0
cmake -P Swift-Darwin.toolchain.cmake > "$out/swift-darwin-toolchain.log" 2>&1 || swift_rc=$?
printf '%s\n' "$swift_rc" > "$out/swift-darwin-toolchain.exit"
cat "$out/swift-darwin-toolchain.log"
if test "$swift_rc" -ne 0; then
  grep -Fq 'XCRUN_EXECUTABLE' "$out/swift-darwin-toolchain.log"
  echo 'STOCK_SWIFT_DARWIN_TOOLCHAIN_BLOCKED_AT_XCRUN'
else
  echo 'Stock toolchain setup did not hit the expected xcrun blocker; this is not a Swift stdlib build.'
fi

case "$(uname -m)" in
  x86_64) host=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
  aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo "$sha  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
mkdir -p "$work/device-headers"
tar -xzf isim.tar.gz -C "$work/device-headers" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
# Compatibility SDK headers only: do not put simulator libraries in the
# device sysroot. Explicit physical-device preprocessor identity.
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
lines = p.read_text().splitlines()
for name, value in [('TARGET_OS_SIMULATOR', 0), ('TARGET_IPHONE_SIMULATOR', 0), ('TARGET_CPU_X86_64', 0), ('TARGET_CPU_ARM64', 1), ('TARGET_OS_ISIM', 0)]:
    indices = [i for i, line in enumerate(lines) if line in (f"#define {name} 0", f"#define {name} 1")]
    assert len(indices) == 1, name
    lines[indices[0]] = f"#define {name} {value}"
p.write_text("\n".join(lines) + "\n")
PY
port="$root/swift-display-link-port"
"$work/clang/bin/clang" -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror -c "$port/FlutterDisplayLinkManager.m" -o "$out/FlutterDisplayLinkManager.o"
"$work/clang/bin/llvm-objdump" --macho --private-headers "$out/FlutterDisplayLinkManager.o" | tee "$out/device-load-commands.txt"
"$work/clang/bin/llvm-nm" "$out/FlutterDisplayLinkManager.o" | tee "$out/device-symbols.txt"
grep -Fq '_OBJC_CLASS_$_FlutterDisplayLinkManager' "$out/device-symbols.txt"
python3 - "$out/FlutterDisplayLinkManager.o" <<'PY'
import pathlib, struct, sys
b = pathlib.Path(sys.argv[1]).read_bytes()
magic, cputype = struct.unpack_from('<II', b)
assert (magic, cputype) == (0xfeedfacf, 0x0100000c)
assert struct.unpack_from('<I', b, 12)[0] == 1   # MH_OBJECT, not a linked binary
off = 32
platforms = []
for _ in range(struct.unpack_from('<I', b, 16)[0]):
    cmd, length = struct.unpack_from('<II', b, off)
    assert length >= 8 and off + length <= len(b)
    if cmd == 0x32:
        platform, minos = struct.unpack_from('<II', b, off + 8)
        platforms.append((platform, minos))
    off += length
assert platforms == [(2, 0x000f0000)], platforms  # iPhoneOS, iOS 15.0
print('DISPLAY_LINK_MANAGER_NATIVE_IOS_OBJECT_VERIFIED')
PY
cp "$port/UPSTREAM-LICENSE" "$out/UPSTREAM-LICENSE"
if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version
  "$isim" cc -fobjc-arc -fblocks -Wall -Werror "$port/FlutterDisplayLinkManager.m" "$port/test_display_link_manager.m" -framework Foundation -framework UIKit -o "$work/DisplayLinkManagerTest"
  timeout 90s "$isim" run "$work/DisplayLinkManagerTest" --headless | tee "$out/compatibility-tests.log"
  test "$(grep -c '^PASS:' "$out/compatibility-tests.log")" = 11
  grep -Fxq DISPLAY_LINK_MANAGER_COMPATIBILITY_TEST_PASS "$out/compatibility-tests.log"
else
  echo 'Compatibility runtime is tested on x86_64 only; this ARM host verifies the device object.' | tee "$out/compatibility-tests.log"
fi
(
  cd "$out"
  sha256sum FlutterDisplayLinkManager.o device-load-commands.txt device-symbols.txt upstream-git-blob-sha.txt actual-objc-call-sites.txt flutter-source-revision.txt swift-source-revision.txt swift-darwin-toolchain.log swift-darwin-toolchain.exit compatibility-tests.log UPSTREAM-LICENSE > SHA256SUMS
  cat SHA256SUMS
)
