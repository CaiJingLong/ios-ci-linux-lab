#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-objc-port"
out="$root/lab-output/swift-objc-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
case "$(uname -m)" in
  x86_64) host=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
  aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
cd "$work"
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo "$sha  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
# Compile the real device object with headers only. Keep simulator binaries and
# SDK metadata out of the device sysroot, rather than suppressing the warning.
mkdir -p "$work/device-headers"
tar -xzf isim.tar.gz -C "$work/device-headers" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1])
lines=p.read_text().splitlines()
for name,value in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    indices=[i for i,line in enumerate(lines) if line in (f"#define {name} 0",f"#define {name} 1")]
    assert len(indices)==1,name
    lines[indices[0]]=f"#define {name} {value}"
p.write_text("\n".join(lines)+"\n")
PY
port="$root/swift-objc-port"
"$work/clang/bin/clang" -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Werror -c "$port/FlutterConnectionCollection.m" -o "$out/FlutterConnectionCollection.o"
"$work/clang/bin/llvm-objdump" --macho --private-headers "$out/FlutterConnectionCollection.o" | tee "$out/device-load-commands.txt"
grep -E 'platform[[:space:]]+ios' "$out/device-load-commands.txt"
echo SWIFT_CONNECTION_COLLECTION_OBJC_DEVICE_OBJECT_VERIFIED
if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version
  "$isim" cc -fobjc-arc -Wall -Werror "$port/FlutterConnectionCollection.m" "$port/test_connection_collection.m" -framework Foundation -o "$work/ConnectionCollectionTest"
  timeout 90s "$isim" run "$work/ConnectionCollectionTest" --headless | tee "$out/compatibility-tests.log"
  grep -Fxq CONNECTION_COLLECTION_COMPATIBILITY_TEST_PASS "$out/compatibility-tests.log"
fi
