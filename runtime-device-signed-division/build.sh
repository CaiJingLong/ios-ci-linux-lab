#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/compiler-rt-signed-division"
out="$root/lab-output/compiler-rt-signed-division"
prior="$RUNNER_TEMP/prior-unsigned"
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


clang="$work/clang/bin/clang"; ar="$work/clang/bin/llvm-ar"; nm="$work/clang/bin/llvm-nm"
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


(
  cd "$prior"
  echo 'b25e12b727d7d83a22121138c0a2aff28156986b5eac0e164ddb1a6691acf691  libFlutterCompilerRTDivision.a' | sha256sum -c
  echo '62fe6ffb1e5ee249c9764e93f353abfa2f278162c1b27d2c2a7ff47253ab0578  udivmodti4.o' | sha256sum -c
  echo 'f028b61119de6a0c3d6665ac92faffe491c7fcf8547f19bef25fddfb9520cfdf  udivti3.o' | sha256sum -c
  echo '0add5b2426a31cff4d402df48b8a5cad05c40151cfb9c5cd15d59f66f3220f5d  umodti3.o' | sha256sum -c
)
for name in udivti3 umodti3 udivmodti4; do
  "$ar" p "$prior/libFlutterCompilerRTDivision.a" "$name.o" > "$out/$name.o"
  cmp "$out/$name.o" "$prior/$name.o"
  verify_object "$out/$name.o"
done
echo REUSED_3_UNSIGNED_NATIVE_NO_REBUILD
mkdir -p crt empty-sysroot
llvm_rev=07d67299a15ce03b053736e2d31a668ee0576987
while read -r name sha; do
  curl -fLsS --retry 2 --max-time 90 "https://raw.githubusercontent.com/llvm/llvm-project/$llvm_rev/compiler-rt/lib/builtins/$name" -o "crt/$name"
  test "$(git hash-object "crt/$name")" = "$sha"
  printf '%s %s\n' "$sha" "$name" >> "$out/compiler-rt-source-blobs.txt"
done <<'LIST'
divti3.c 80f2130b590e290ac4abbd3243e726fc9a001295
int_div_impl.inc dc1f97cbeae537728dc0b9fe119a43d5db122d5e
int_lib.h 629c3065da6a0e48e5423f07c141fcb2fbe612eb
int_types.h 6411507efdc8719718611b5f96b5c83bb72b1580
int_util.h c372c2edc637137d28926ad9af948f31766907ba
int_endianness.h 291c6b58c8ed9ed2ff2cc970bbfc0b486cc338ec
LIST
cp "$prior/COMPILER-RT-LICENSE.txt" "$out/COMPILER-RT-LICENSE.txt"
printf '%s\n' "$llvm_rev" > "$out/compiler-rt-revision.txt"
device=(-target arm64-apple-ios15.0 -isysroot "$work/empty-sysroot" -ffreestanding -fno-stack-protector -fvisibility=hidden -O2 -fno-lto -Wall -Werror)
"$clang" "${device[@]}" -c crt/divti3.c -o "$out/divti3.o"
verify_object "$out/divti3.o"
grep -Eq 'T ___divti3$' "$out/divti3.o.symbols.txt"
grep -Eq 'U ___udivmodti4$' "$out/divti3.o.symbols.txt"
"$ar" --format=darwin rcsD "$out/libFlutterCompilerRTDivisionCompleteSubset.a" "$out/udivti3.o" "$out/umodti3.o" "$out/udivmodti4.o" "$out/divti3.o"
for name in udivti3 umodti3 udivmodti4 divti3; do
  "$ar" p "$out/libFlutterCompilerRTDivisionCompleteSubset.a" "$name.o" > member.o
  cmp member.o "$out/$name.o"
done
"$clang" "${device[@]}" -c "$root/runtime-device-signed-division/consumer.c" -o "$out/signed-consumer.o"
verify_object "$out/signed-consumer.o"
grep -Eq 'U ___divti3$' "$out/signed-consumer.o.symbols.txt"
"$work/clang/bin/ld64.lld" -dylib -arch arm64 -platform_version ios 15.0 15.0 -install_name @rpath/libSignedConsumer.dylib -undefined error -o "$out/libSignedConsumer.dylib" "$out/signed-consumer.o" "$out/libFlutterCompilerRTDivisionCompleteSubset.a"
"$nm" --undefined-only "$out/libSignedConsumer.dylib" > "$out/strict-link-undefined.txt"
test ! -s "$out/strict-link-undefined.txt"
echo SIGNED_DIVISION_NATIVE_STRICT_LINK_ZERO_UNDEFINED
# Host-only semantics for the newly built signed algorithm, using the host's
# ordinary compiler runtime to satisfy its unsigned dependency. It is NOT used
# for native iPhoneOS objects, whose exact unsigned inputs are reused above.
python3 "$root/runtime-device-signed-division/test.py"
"$clang" -O2 -fno-builtin -Wall -Werror crt/divti3.c test_signed.c -o test_signed
./test_signed | tee "$out/host-semantic.txt"
(
cd "$out"
find . -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
cat SHA256SUMS
)
