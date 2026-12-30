#!/usr/bin/env bash
set -euo pipefail
tool="$1"
out="$2"
archive="$out/libimpeller_metal_native_stage.a"
if [ -x "$tool/ld64.lld" ]; then
    linker="$tool/ld64.lld"
elif command -v ld64.lld >/dev/null; then
    linker="$(command -v ld64.lld)"
else
    echo "No Mach-O linker available" | tee "$out/strict-link.log"
    exit 1
fi
"$linker" --version | tee "$out/linker-version.txt"
sha256sum "$linker" > "$out/linker-sha256.txt"
cmd=("$linker" -arch arm64 -platform_version ios 15.0 15.0 -dylib -undefined error -force_load "$archive" -o "$out/strict-linked-metal.dylib")
printf '%q ' "${cmd[@]}" | tee "$out/strict-link-command.txt"
echo
set +e
"${cmd[@]}" > "$out/strict-link.log" 2>&1
rc=$?
set -e
cat "$out/strict-link.log"
echo "$rc" > "$out/strict-link.exit"
if [ "$rc" = 0 ]; then
    python3 - "$out/strict-linked-metal.dylib" <<'PY'
import struct,sys
b=open(sys.argv[1],"rb").read()
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from("<I",b,12)[0]==6
off=32
platforms=set()
for _ in range(struct.unpack_from("<I",b,16)[0]):
  cmd,size=struct.unpack_from("<II",b,off)
  if cmd==0x32: platforms.add(struct.unpack_from("<I",b,off+8)[0])
  off+=size
assert platforms=={2}
PY
    sha256sum "$out/strict-linked-metal.dylib" > "$out/strict-linked-metal.sha256"
fi
echo "STRICT_LINK_EXIT $rc"
exit "$rc"
