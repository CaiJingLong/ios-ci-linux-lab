#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/compiler-rt-device-division"
out="$root/lab-output/compiler-rt-device-division"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
case "$(uname -m)" in
  x86_64) host=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
  aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo "$sha  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang
rm clang.zip

python3 "$root/runtime-device-division/inventory.py" "$work/clang/bin/llvm-nm" "$root" "$out"
mkdir -p "$out/flutter-gn" crt
rev=95122026668d749d712dbdb069255e7385e5029f
while read -r path sha; do
  dest="$out/flutter-gn/$path"
  mkdir -p "$(dirname "$dest")"
  curl -fLsS --retry 2 --max-time 90 "https://raw.githubusercontent.com/flutter/flutter/$rev/$path" -o "$dest"
  test "$(git hash-object "$dest")" = "$sha"
  printf '%s %s\n' "$sha" "$path" >> "$out/flutter-gn-source-blobs.txt"
done <<'LIST'
DEPS 6694f93f0829a3afe37c75346d935b647bd39b99
engine/src/flutter/build/secondary/flutter/third_party/libcxx/BUILD.gn 51abaf3a3ee7a03265261089530959b1d1d5a8a1
engine/src/flutter/build/secondary/flutter/third_party/libcxxabi/BUILD.gn 7fbe512f0d902507f67755003dbb1e653bf8e4f1
engine/src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
engine/src/build/config/compiler/BUILD.gn ad938db237976849b61a57a7dcc7a6634420380d
engine/src/build/config/BUILDCONFIG.gn a6c8100d434bb323489055fcfee3f553ec13a57a
LIST
grep -F '#define _LIBCPP_ABI_NAMESPACE __fl' "$out/flutter-gn/engine/src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site"
grep -F 'use_flutter_cxx = is_clang && (is_linux || is_android || is_mac || is_ios)' "$out/flutter-gn/engine/src/build/config/BUILDCONFIG.gn"
llvm_rev=07d67299a15ce03b053736e2d31a668ee0576987
while read -r name sha; do
  curl -fLsS --retry 2 --max-time 90 "https://raw.githubusercontent.com/llvm/llvm-project/$llvm_rev/compiler-rt/lib/builtins/$name" -o "crt/$name"
  test "$(git hash-object "crt/$name")" = "$sha"
  printf '%s %s\n' "$sha" "$name" >> "$out/compiler-rt-source-blobs.txt"
done <<'LIST'
udivti3.c 4c82040b88cb57d04114cc9ba4a37e8c5c8e825e
umodti3.c 8cc5cb6b88f784a407896b0a802006c4a951abcf
udivmodti4.c 6ce213fd5f2a44def30e7a8fa7329e6617a96e58
int_lib.h 629c3065da6a0e48e5423f07c141fcb2fbe612eb
int_types.h 6411507efdc8719718611b5f96b5c83bb72b1580
int_util.h c372c2edc637137d28926ad9af948f31766907ba
int_endianness.h 291c6b58c8ed9ed2ff2cc970bbfc0b486cc338ec
LIST
curl -fLsS --retry 2 --max-time 90 "https://raw.githubusercontent.com/llvm/llvm-project/$llvm_rev/compiler-rt/LICENSE.TXT" -o "$out/COMPILER-RT-LICENSE.txt"
test "$(git hash-object "$out/COMPILER-RT-LICENSE.txt")" = 5a79a1b9d5cb0af9a779751f07033e44ca3b14d8
printf '%s\n' "$llvm_rev" > "$out/compiler-rt-revision.txt"
clang="$work/clang/bin/clang"
ar="$work/clang/bin/llvm-ar"
nm="$work/clang/bin/llvm-nm"
mkdir -p empty-sysroot
device=(-target arm64-apple-ios15.0 -isysroot "$work/empty-sysroot" -ffreestanding -fno-stack-protector -fvisibility=hidden -O2 -fno-lto -Wall -Werror)
"$clang" --version
verify_object() {
  local obj="$1"
  "$work/clang/bin/llvm-objdump" --macho --private-headers "$obj" > "$obj.load-commands.txt"
  "$work/clang/bin/llvm-nm" "$obj" > "$obj.symbols.txt"
  python3 - "$obj" <<'PY'
import pathlib,struct,sys
b=pathlib.Path(sys.argv[1]).read_bytes()
assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==1
pos=32; platforms=[]
for _ in range(struct.unpack_from('<I',b,16)[0]):
    cmd,size=struct.unpack_from('<II',b,pos)
    assert size>=8 and pos+size<=len(b)
    if cmd==0x32: platforms.append(struct.unpack_from('<II',b,pos+8))
    pos+=size
assert platforms==[(2,0x000f0000)],platforms
print('NATIVE_IPHONEOS_OBJECT_VERIFIED',pathlib.Path(sys.argv[1]).name)
PY
}

for name in udivti3 umodti3 udivmodti4; do
  "$clang" "${device[@]}" -c "crt/$name.c" -o "$out/$name.o"
  verify_object "$out/$name.o"
  grep -Fq "___$name" "$out/$name.o.symbols.txt"
done
"$ar" --format=darwin rcsD "$out/libFlutterCompilerRTDivision.a" "$out/udivti3.o" "$out/umodti3.o" "$out/udivmodti4.o"
"$ar" t "$out/libFlutterCompilerRTDivision.a"
"$nm" "$out/libFlutterCompilerRTDivision.a" | tee "$out/archive-symbols.txt"
"$clang" "${device[@]}" -c "$root/runtime-device-division/consumer.c" -o "$out/consumer.o"
verify_object "$out/consumer.o"
grep -Eq 'U ___udivti3$' "$out/consumer.o.symbols.txt"
grep -Eq 'U ___umodti3$' "$out/consumer.o.symbols.txt"
"$work/clang/bin/ld64.lld" -dylib -arch arm64 -platform_version ios 15.0 15.0 -install_name @rpath/libDivisionConsumer.dylib -undefined error -o "$out/libDivisionConsumer.dylib" "$out/consumer.o" "$out/libFlutterCompilerRTDivision.a" > "$out/strict-link.log" 2>&1 || {
  rc=$?
  echo "$rc" > "$out/strict-link.exit"
  cat "$out/strict-link.log"
  exit "$rc"
}
echo 0 > "$out/strict-link.exit"
"$work/clang/bin/llvm-objdump" --macho --private-headers "$out/libDivisionConsumer.dylib" > "$out/strict-link-load-commands.txt"
"$nm" --undefined-only "$out/libDivisionConsumer.dylib" > "$out/strict-link-undefined.txt"
test ! -s "$out/strict-link-undefined.txt"
echo COMPILER_RT_NATIVE_STRICT_LINK_ZERO_UNDEFINED
python3 "$root/runtime-device-division/test_division.py"
"$clang" -O2 -fno-builtin -Wall -Werror crt/udivti3.c crt/umodti3.c crt/udivmodti4.c test_division.c -o test_division
./test_division | tee "$out/host-regression-tests.txt"
(
cd "$out"
find . -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
cat SHA256SUMS
)
