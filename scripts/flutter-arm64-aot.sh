#!/usr/bin/env bash
set -euo pipefail
# Exact match to currently attested xcross_gen_snapshot Flutter 3.50.3.
# The 3.50.4 engine must NOT be mixed with this compiler's Dart revision.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="${RUNNER_TEMP:-/tmp}/arm64-aot-probe"
mkdir -p "$tmp"
version=3.50.3
engine=95122026668d749d712dbdb069255e7385e5029f
case "$(uname -m)" in
  x86_64) host=x64; zip_sha=0631ad376865bfcea6c801d7bde89d50e335c435e992798ac2736fb0ee32aa14; exe_sha=74d300a4c872ab6959624f0b5b458373f43f23af6dab1f3a852828c62aa09ef3 ;;
  aarch64) host=arm64; zip_sha=8573b639c4a450158e9b6e6f68ccd0405fab036186aa013c6b25a06607c7fb61; exe_sha=aaec613c8a01b71f95f54656ce65a816549fb25dd4442ca7bc5f8636ecfaa1b8 ;;
  *) exit 2 ;;
esac
asset="gen_snapshot-release-linux-$host.zip"
url="https://github.com/arxdeus/xcross_gen_snapshot/releases/download/$version"
out="$root/lab-output/arm64-aot-$host"
mkdir -p "$out"
exec > >(tee -a "$out/probe.log") 2>&1
case "${1:-}" in
  verify)
    # No third-party executable is run in the step where GH_TOKEN is set.
    curl -fLsS --retry 2 --max-time 120 "$url/manifest.json" -o "$tmp/manifest.json"
    curl -fLsS --retry 2 --max-time 120 "$url/$asset" -o "$tmp/$asset"
    echo "d83878eb3ad8ef2ed3d6ee69c9f425b88a10d768380370d6259b8cfe1e9e2fca  $tmp/manifest.json" | sha256sum --check
    echo "$zip_sha  $tmp/$asset" | sha256sum --check
    python3 - "$tmp/manifest.json" "$asset" "$zip_sha" "$exe_sha" "$engine" <<'PY'
import json, sys
m=json.load(open(sys.argv[1])); item=m['assets'][sys.argv[2]]
assert m['flutter']=='3.50.3' and m['engine']==sys.argv[5]
assert item['sha256']==sys.argv[3] and item['executable_sha256']==sys.argv[4]
print("Compiler manifest matches pinned engine:",m['engine'])
PY
    gh attestation verify "$tmp/$asset" --repo arxdeus/xcross_gen_snapshot
    # Extract only the one independently hash-pinned executable.
    unzip -p "$tmp/$asset" gen_snapshot > "$tmp/gen_snapshot"
    echo "$exe_sha  $tmp/gen_snapshot" | sha256sum --check
    chmod 755 "$tmp/gen_snapshot"
    cp "$tmp/manifest.json" "$out/compiler-manifest.json"
    file "$tmp/gen_snapshot"
    echo PINNED_AOT_COMPILER_ATTESTATION_VERIFIED
    ;;
  build)
    # This step receives no GH_TOKEN or credentials.
    unset GH_TOKEN GITHUB_TOKEN
    test -x "$tmp/gen_snapshot"
    echo "$exe_sha  $tmp/gen_snapshot" | sha256sum --check
    if [ "$host" = x64 ]; then
      curl -fLsS --retry 2 --max-time 600 'https://storage.googleapis.com/flutter_infra_release/releases/stable/linux/flutter_linux_3.50.3-stable.tar.xz' -o "$tmp/flutter.tar.xz"
      echo "2e33e549e2dc61593bad95296ca55da2bae072c2d84e9c010d80a982037364ce  $tmp/flutter.tar.xz" | sha256sum --check
      tar -xJf "$tmp/flutter.tar.xz" -C "$tmp"
    else
      # The official release index lists x64 archive only. Bootstrap official
      # source checkout with Flutter's own Linux arm64 host artifacts.
      git clone --depth 1 --branch "$version" https://github.com/flutter/flutter.git "$tmp/flutter"
      test "$(git -C "$tmp/flutter" rev-parse HEAD)" = 493b58a7f990b9f69491a0116208c713946ece77
    fi
    export CI=true FLUTTER_SUPPRESS_ANALYTICS=true FLUTTER_ROOT="$tmp/flutter"
    export PATH="$FLUTTER_ROOT/bin:$PATH"
    test "$(cat "$FLUTTER_ROOT/bin/internal/engine.version")" = "$engine"
    flutter --version
    if [ "$host" = arm64 ]; then
      flutter precache --universal
    fi
    file "$FLUTTER_ROOT/bin/cache/dart-sdk/bin/dart"
    file "$tmp/gen_snapshot"
    "$tmp/gen_snapshot" --version
    mkdir -p "$tmp/project"
    cp -a "$root/flutter-app/." "$tmp/project/"
    cd "$tmp/project"
    flutter pub get
    # Flutter's actual release frontend: tree-shaken whole-program kernel
    # targeting iOS, not Android arm64 nor host Linux.
    sdk="$FLUTTER_ROOT/bin/cache/artifacts/engine/common/flutter_patched_sdk_product"
    frontend="$FLUTTER_ROOT/bin/cache/artifacts/engine/linux-$host/frontend_server_aot.dart.snapshot"
    # Flutter's official 3.50.3 linux-arm64 engine artifact ships an x86-64
    # frontend snapshot (verified from its archive). The matching official
    # ARM Dart SDK contains the native ELF aarch64 frontend. Use that
    # exact-version native compiler instead of emulation or mismatched SDKs.
    if [ "$host" = arm64 ]; then
      file "$frontend"
      frontend="$FLUTTER_ROOT/bin/cache/dart-sdk/bin/snapshots/frontend_server_aot.dart.snapshot"
      file "$frontend" | grep -F 'ARM aarch64'
    else
      if [ ! -s "$frontend" ]; then
        frontend="$FLUTTER_ROOT/bin/cache/dart-sdk/bin/snapshots/frontend_server_aot.dart.snapshot"
      fi
      file "$frontend" | grep -F 'x86-64'
    fi
    test -s "$frontend"
    test -s "$sdk/platform_strong.dill"
    "$FLUTTER_ROOT/bin/cache/dart-sdk/bin/dartaotruntime" "$frontend" \
      --sdk-root "$sdk/" --target=flutter --no-print-incremental-dependencies \
      -Ddart.vm.profile=false -Ddart.vm.product=true \
      --delete-tostring-package-uri=dart:ui --delete-tostring-package-uri=package:flutter \
      --aot --tfa --target-os ios --packages .dart_tool/package_config.json \
      --output-dill "$out/app.dill" --verbosity=error lib/main.dart
    test -s "$out/app.dill"
    echo FLUTTER_IOS_RELEASE_KERNEL_COMPILED
    cd "$out"
    "$tmp/gen_snapshot" --deterministic --snapshot_kind=app-aot-macho-dylib \
      --macho=App --macho-object=app.o --macho-min-os-version=15.0 \
      --macho-rpath=@executable_path/Frameworks,@loader_path/Frameworks \
      --macho-install-name=@rpath/App.framework/App app.dill
    test -s App && test -s app.o
    file App app.o
    python3 - <<'PY'
import struct
for name, expected in [('App', 6), ('app.o', 1)]:
    b=open(name,'rb').read()
    assert struct.unpack_from('<II', b, 0)==(0xfeedfacf,0x0100000c), (name,'not arm64')
    assert struct.unpack_from('<I', b, 12)[0]==expected, name
    ncmd=struct.unpack_from('<I', b, 16)[0]
    off=32; platforms=set(); symtab=None
    for _ in range(ncmd):
        cmd,size=struct.unpack_from('<II', b, off)
        assert size>=8
        if cmd==0x32: platforms.add(struct.unpack_from('<I',b,off+8)[0])
        if cmd==0x2: symtab=struct.unpack_from('<IIII',b,off+8)
        off += size
    # The dynamic library must be for iOS DEVICE (2), not simulator (7),
    # and provide actual defined exported Dart AOT snapshot symbols.
    if name=='App':
        assert platforms=={2}, platforms
        assert symtab is not None, 'No Mach-O symbol table'
        symoff,nsyms,stroff,strsize=symtab
        strings=b[stroff:stroff+strsize]
        # Exact Dart 3.14.3 SDK API uses unified data/text snapshots.
        # https://github.com/dart-lang/sdk/blob/a1c36d80a694895d4174b7229251261d7d524d2d/runtime/include/dart_api.h#L3792-L3809
        expected={'_kDartSnapshotData', '_kDartSnapshotText'}
        found={}
        for i in range(nsyms):
            strx,kind,sect,desc,value=struct.unpack_from('<IBBHQ',b,symoff+16*i)
            if not (0<=strx<len(strings)): continue
            end=strings.find(b'\0',strx)
            symbol=strings[strx:end].decode(errors='replace')
            if symbol in expected and kind & 0x0e == 0x0e and kind & 1 and sect and value:
                found[symbol]=hex(value)
        print('Defined external Dart AOT snapshot symbols in LC_SYMTAB:',found)
    print(name,'verified ARM64 Mach-O; LC_BUILD_VERSION platforms:',platforms)
PY
    sha256sum App app.o app.dill
    ls -lh App app.o app.dill
    # Use LLVM's export-trie reader; not every Mach-O stores exports as
    # regular LC_SYMTAB entries. Require the exact current embedding API.
    objdump=$(command -v llvm-objdump || command -v llvm-objdump-18 || true)
    if [ -z "$objdump" ]; then
      sudo apt-get update -qq
      sudo apt-get install -y --no-install-recommends llvm
      objdump=$(command -v llvm-objdump)
    fi
    "$objdump" --macho --exports-trie App | tee exports.txt
    for symbol in _kDartSnapshotData _kDartSnapshotText; do
      grep -E "(^|[[:space:]])$symbol([[:space:]]|$)" exports.txt
    done
    echo UNIFIED_DART_AOT_DYNAMIC_EXPORTS_VERIFIED
    echo FLUTTER_IOS_DEVICE_ARM64_AOT_COMPILED
    ;;
  *) exit 2 ;;
esac
