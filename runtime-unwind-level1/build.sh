#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/llvm-unwind-level1"
out="$root/lab-output/llvm-unwind-level1"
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
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
mkdir -p "$work/device-headers"
tar -xzf isim.tar.gz -C "$work/device-headers" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);lines=p.read_text().splitlines()
for name,value in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    indices=[i for i,line in enumerate(lines) if line in (f"#define {name} 0",f"#define {name} 1")]
    assert len(indices)==1,name
    lines[indices[0]]=f"#define {name} {value}"
p.write_text("\n".join(lines)+"\n")
PY

case "$host" in linux-amd64) matrix_host=x64;; linux-arm64) matrix_host=arm;; esac
python3 "$root/runtime-unwind-level1/inventory.py" "$root" "$out" "$work/clang/bin" "$matrix_host"
llvm_rev=07d67299a15ce03b053736e2d31a668ee0576987
while read -r name sha; do
  mkdir -p "llvm/$(dirname "$name")"
  curl -fLsS --retry 2 --max-time 90 "https://raw.githubusercontent.com/llvm/llvm-project/$llvm_rev/$name" -o "llvm/$name"
  test "$(git hash-object "llvm/$name")" = "$sha"
  printf '%s %s\n' "$sha" "$name" >> "$out/llvm-source-blobs.txt"
done <<'LIST'
libunwind/src/UnwindLevel1.c 834fdae6a76d3e28bde5ece20c45f367a47b1f12
libunwind/src/UnwindLevel1-gcc-ext.c 1764499b304f1ac4ed665829d7cc47793ebf9766
libunwind/src/libunwind.cpp 0b9d56ec805bca92f0ed4b93be549c8cf982e809
libunwind/src/AddressSpace.hpp 3711189f57b1d115c82811b18017b56d74284e2c
libunwind/src/UnwindCursor.hpp ad110359e26d2e7e87c06dcc91060db8b42c033c
libunwind/src/UnwindRegistersRestore.S 37e8156408cf2fac4ceeadb1ce28b5d91c7ea26c
libunwind/src/UnwindRegistersSave.S 37acbf3c693220877d6dec17c637bb9344600e3c
libunwind/src/CMakeLists.txt a9d9a2ef089d6ce98e114bd305b77a65b9d1264a
libunwind/CMakeLists.txt 93a3a0b74c8766e66fc8572b8f64e437553113b6
libunwind/src/config.h f017403fa2234f7234e784eefeafe8eae6b1a59b
libunwind/include/libunwind.h 6c2dfe58e53bf1f97bca6c78dacb47cc3676b8dc
libunwind/include/__libunwind_config.h 0c7aed13375a140bc221b7ddea09355dc2f5a036
libunwind/include/unwind.h 93a9d92f327d362c5c003b77f4212b75507c42eb
libunwind/include/unwind_itanium.h 860ad36cdf14e2e06cd6fe2f77b9070434240434
libunwind/include/unwind_arm_ehabi.h 68e02e47602d60de9f9d33267e270cb5f73fc5aa
libunwind/src/libunwind_ext.h 8acf2212d1eae32433764070421727d73b07e372
libunwind/src/shadow_stack_unwind.h b00ca2c9327c74cc40f678cb4db3b56ed18dc405
libunwind/LICENSE.TXT 1e3120621caeb62648745a42f7a9a25d1e2731ab
libunwind/src/assembly.h 84c9d526f1d7594e456b5a31c11adff57f79551a
LIST
cp llvm/libunwind/LICENSE.TXT "$out/LICENSE.txt"
printf '%s\n' "$llvm_rev" > "$out/llvm-revision.txt"
rev=95122026668d749d712dbdb069255e7385e5029f
curl -fLsS --retry 2 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/build/config/compiler/BUILD.gn" -o "$out/flutter-compiler.BUILD.gn"
test "$(git hash-object "$out/flutter-compiler.BUILD.gn")" = ad938db237976849b61a57a7dcc7a6634420380d
curl -fLsS --retry 2 "https://raw.githubusercontent.com/flutter/flutter/$rev/DEPS" -o "$out/Flutter.DEPS"
test "$(git hash-object "$out/Flutter.DEPS")" = 6694f93f0829a3afe37c75346d935b647bd39b99
grep -B6 -A3 -- '--unwindlib=libunwind' "$out/flutter-compiler.BUILD.gn" > "$out/actual-gn-unwind-config.txt"
grep -F 'clang_version' "$out/Flutter.DEPS" >> "$out/actual-gn-unwind-config.txt"
grep -F '_dyld_find_unwind_sections' llvm/libunwind/src/AddressSpace.hpp > "$out/private-loader-boundary.txt"
grep -F '_dyld_register_func_for_remove_image' llvm/libunwind/src/UnwindCursor.hpp >> "$out/private-loader-boundary.txt"
curl -fLsS --retry 2 https://raw.githubusercontent.com/apple-oss-distributions/dyld/fd8d0c4d52320ebf64db34f3cb280310d905c5ae/include/mach-o/dyld_priv.h -o dyld_priv.h
test "$(git hash-object dyld_priv.h)" = dc5c6323eb3a9dcefec5bca30ff48dc968f9fd38
grep -F 'extern bool _dyld_find_unwind_sections' dyld_priv.h >> "$out/private-loader-boundary.txt"
printf '%s\n' 'Apple OSS dyld fd8d0c4d52320ebf64db34f3cb280310d905c5ae:include/mach-o/dyld_priv.h dc5c6323eb3a9dcefec5bca30ff48dc968f9fd38. Not a public SDK interface; not compiled.' >> "$out/private-loader-boundary.txt"
cat "$out/actual-gn-unwind-config.txt" "$out/private-loader-boundary.txt"
# The standalone C translation unit uses public source APIs. No CMake bypass:
# record upstream CMake flags and explicitly compile just this individual TU.
grep -F 'COMPILE_FLAGS "-std=c99 -fexceptions"' llvm/libunwind/src/CMakeLists.txt
grep -A3 -F 'if (NOT LIBUNWIND_ENABLE_CROSS_UNWINDING)' llvm/libunwind/CMakeLists.txt
clang="$work/clang/bin/clang"; nm="$work/clang/bin/llvm-nm"
device=(-target arm64-apple-ios15.0 -isysroot "$sdk" -I "$work/llvm/libunwind/include" -I "$work/llvm/libunwind/src" -D_LIBUNWIND_IS_NATIVE_ONLY -D_DEBUG -std=c99 -fexceptions -O2 -Wall -Werror)
"$clang" "${device[@]}" -c "$root/runtime-unwind-level1/abi.c" -o "$out/unwind-abi.o"
"$clang" "${device[@]}" -c llvm/libunwind/src/UnwindLevel1.c -o "$out/UnwindLevel1.o"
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

verify_object "$out/unwind-abi.o"
verify_object "$out/UnwindLevel1.o"
python3 - "$out" "$nm" <<'PY'
import pathlib,subprocess,sys
p=pathlib.Path(sys.argv[1]); nm=sys.argv[2]
expected=set((p/"normal-actual-unwind-symbols.txt").read_text().splitlines())
defs=subprocess.check_output([nm,"--extern-only","--defined-only","--format=posix",str(p/"UnwindLevel1.o")],text=True)
symbols={x.split()[0] for x in defs.splitlines() if x.strip()}
assert expected<=symbols,(expected-symbols)
(p/"exact-8-definitions.txt").write_text("\n".join(sorted(expected))+"\n")
print("LEVEL1_EXACT_EIGHT_NATIVE_DEFINITIONS_VERIFIED",flush=True)
PY
"$nm" --undefined-only "$out/UnwindLevel1.o" | tee "$out/level1-undefined.txt"
# A strict isolated linker control intentionally has no platform runtime.
# Private dyld loader, context stepping, and register restore are NOT supplied.
rc=0
"$work/clang/bin/ld64.lld" -dylib -arch arm64 -platform_version ios 15.0 15.0 -undefined error --error-limit=0 -o "$out/level1-not-complete.dylib" "$out/UnwindLevel1.o" > "$out/strict-level1-link.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$out/strict-level1-link.exit"
cat "$out/strict-level1-link.log"
test "$rc" != 0
grep -q 'undefined symbol:' "$out/strict-level1-link.log"
echo LEVEL1_NATIVE_OBJECT_ONLY_PRIVATE_SYSTEM_RUNTIME_NOT_REPLACED
(
cd "$out"
find . -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
cat SHA256SUMS
)
