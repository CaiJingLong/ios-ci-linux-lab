#!/usr/bin/env bash
set -euo pipefail
out="$PWD/lab-output/embedded-swift"; mkdir -p "$out/source" "$out/probes"
rev=95122026668d749d712dbdb069255e7385e5029f
tmp="$RUNNER_TEMP/embedded-swift"; mkdir -p "$tmp/sdk" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
printf '%s\n' "$rev" > "$out/engine-revision.txt"
uname -a | tee "$out/host.txt"
# Only public Swift.org Linux compiler; no Apple platform SDK is downloaded.
version=6.4.3
tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"
url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"
cd "$tmp"
curl -fSL --retry 2 --max-time 240 "$url" -o "$tarname"
curl -fSL --retry 2 --max-time 60 "$url.sig" -o "$tarname.sig"
# The documented swift.org key URL returned HTML on the runner. Use the
# project's documented Ubuntu keyserver, pinning its 40-digit fingerprint.
curl -fSL --retry 2 --max-time 60 'https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x52BB7E3DE28A71BE22EC05FFEF80A866B47A981F' -o release.asc
gpg --batch --homedir "$tmp/gnupg" --import release.asc
gpg --homedir "$tmp/gnupg" --with-colons --fingerprint 52BB7E3DE28A71BE22EC05FFEF80A866B47A981F | grep -F '52BB7E3DE28A71BE22EC05FFEF80A866B47A981F'
gpg --batch --homedir "$tmp/gnupg" --status-fd 1 --verify "$tarname.sig" "$tarname" > "$out/toolchain-signature.txt" 2>&1
grep -q '52BB7E3DE28A71BE22EC05FFEF80A866B47A981F' "$out/toolchain-signature.txt"
grep -q 'VALIDSIG' "$out/toolchain-signature.txt"
sha256sum "$tarname" > "$out/toolchain-sha256.txt"
tar -xzf "$tarname" -C "$tmp/sdk" --strip-components=1
swiftc="$tmp/sdk/usr/bin/swiftc"
"$swiftc" --version | tee "$out/swift-version.txt"
find "$tmp/sdk/usr/lib/swift" -type f \( -name '*.swiftmodule' -o -name '*.swiftinterface' -o -name 'libswift_Concurrency.a' \) -printf '%P\n' | sort > "$out/toolchain-modules.txt"
grep -E '/(arm64-apple|aarch64-none-none|aarch64-unknown-none)' "$out/toolchain-modules.txt" || true
cd "$out"
cat > source-manifest.expected <<'MANIFEST'
a4db8d8fab9787121a7b1cae0a4f60edc3d0e99f engine/src/flutter/shell/platform/darwin/common/framework/Source/Logger.swift
de4e7ac5f94d7192df1d7d7d89f236e16458f928 engine/src/flutter/shell/platform/darwin/common/framework/Source/Tracing+TraceScope.swift
de21e82711472d4a568c82cdbfef141b84786774 engine/src/flutter/shell/platform/darwin/ios/framework/Source/AccessibilityFeatures.swift
686bd7d8c278f765ba48854fc7b0e604c38ab3cf engine/src/flutter/shell/platform/darwin/ios/framework/Source/ConnectionCollection.swift
515ea18383b5e5353ead09db581928efdd50b754 engine/src/flutter/shell/platform/darwin/ios/framework/Source/DisplayLinkManager.swift
f21fd8df6b9b5ff8a6780a88e448f98f562f4f4c engine/src/flutter/shell/platform/darwin/ios/framework/Source/KeyboardInsetManager.swift
b1468a44e6636c32e2013e8b62bada12aa2517a6 engine/src/flutter/shell/platform/darwin/ios/framework/Source/LaunchEngine.swift
fea08d6651700adf6813cce7159b318b75e32f1b engine/src/flutter/shell/platform/darwin/ios/framework/Source/SplashScreenManager.swift
5ff136c945ce321288096f07a7b1a796327bbf15 engine/src/flutter/shell/platform/darwin/ios/framework/Source/TranslateViewController.swift
b3c81d3171a4cc9ad0f7df1d293973c77623ae11 engine/src/flutter/shell/platform/darwin/ios/framework/Source/UIPressProxy.swift
ae1aec59ae18d01d2b016662c55d5794813597d7 engine/src/flutter/shell/platform/darwin/ios/framework/Source/VSyncClient.swift
MANIFEST
while read -r expected path; do
  name="${path##*/}"
  curl -fSL --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/$path" -o "source/$name"
  actual="$(git hash-object "source/$name")"
  test "$expected" = "$actual"
  printf '%s %s\n' "$actual" "$path" >> source-manifest.verified
done < source-manifest.expected
# Produce two small auditable source slices. They are not GN outputs.
python3 - <<'PY'
from pathlib import Path
import re
p=Path('source/VSyncClient.swift').read_text()
declaration=re.search(r'^  private static let defaultRefreshRate: Double = 60\.0$',p,re.M).group(0)
math=re.search(r'^    let maxFrameRate = max\(requestedRate, VSyncClient\.defaultRefreshRate\)\n    let minFrameRate = max\(maxFrameRate / 2\.0, VSyncClient\.defaultRefreshRate\)$',p,re.M).group(0)
slice='\n'.join(['// Source: pinned VSyncClient.swift; exact declaration and arithmetic; harness is new.',
 'struct VSyncClient {',declaration,
 '  static func range(_ requestedRate: Double) -> (Double, Double) {',math,
 '    return (minFrameRate, maxFrameRate)','  }','}',
 '@_cdecl("flutter_vsync_probe_min") public func flutter_vsync_probe_min(_ requestedRate: Double) -> Double {',
 '  return VSyncClient.range(requestedRate).0','}',
 '@_cdecl("flutter_vsync_probe_max") public func flutter_vsync_probe_max(_ requestedRate: Double) -> Double {',
 '  return VSyncClient.range(requestedRate).1','}',''])
Path('probes/VSyncSlice.swift').write_text(slice)
p=Path('source/AccessibilityFeatures.swift').read_text()
opt=re.search(r'^struct AccessibilityFeatureFlag: OptionSet \{.*?^\}', p, re.M|re.S).group(0)
Path('probes/AccessibilitySlice.swift').write_text('// Source: pinned AccessibilityFeatures.swift; exact OptionSet; harness is new.\n'+opt+'\n'+'''
@_cdecl("flutter_accessibility_probe") public func flutter_accessibility_probe(_ which: Int32) -> Int32 {
    let flags = AccessibilityFeatureFlag(rawValue: which)
    var result: AccessibilityFeatureFlag = []
    if flags.contains(.accessibleNavigation) { result.insert(.accessibleNavigation) }
    if flags.contains(.reduceMotion) { result.insert(.reduceMotion) }
    if flags.contains(.deterministicCursor) { result.insert(.deterministicCursor) }
    return result.rawValue
}
''')
PY
cat > probes/main.swift <<'SWIFT'
for rate in [-40.0, 0.0, 30.0, 60.0, 90.0, 120.0, 144.0, 240.0] {
    let maxRate = rate < 60.0 ? 60.0 : rate
    let minRate = maxRate / 2.0 < 60.0 ? 60.0 : maxRate / 2.0
    precondition(flutter_vsync_probe_min(rate) == minRate)
    precondition(flutter_vsync_probe_max(rate) == maxRate)
}
for v in Int32(0)..<2048 {
    precondition(flutter_accessibility_probe(v) == (v & ((1 << 0) | (1 << 4) | (1 << 10))))
}
print("HOST_EXACT_SOURCE_SLICE: VSync 16/16 values, Accessibility 2048/2048 combinations")
SWIFT
"$swiftc" -O probes/VSyncSlice.swift probes/AccessibilitySlice.swift probes/main.swift -o "$tmp/host-test" > host-compile.log 2>&1 || { cat host-compile.log; exit 1; }
"$tmp/host-test" | tee host-tests.log
# Prove ordinary iPhoneOS compilation's actual diagnostic boundary on all 11 original sources.
mkdir -p original-checks
printf 'source\texit\n' > original-targets.tsv
for path in source/*.swift; do
  name="${path##*/}"
  echo "Original Swift source typecheck $name (SDK-less arm64 device)"
  set +e
  timeout 30s "$swiftc" -target arm64-apple-ios15.0 -parse-as-library -typecheck "$path" > "original-checks/$name.log" 2>&1
  status=$?
  set -e
  printf '%s\t%s\n' "$name" "$status" >> original-targets.tsv
  head -3 "original-checks/$name.log"
done
mkdir -p target-info objs
printf 'target\tmode\tslice\texit\n' > compile-results.tsv
for target in arm64-apple-ios15.0 arm64-apple-none-macho aarch64-none-none-elf; do
  "$swiftc" -target "$target" -print-target-info > "target-info/$target.json" 2> "target-info/$target.stderr" || true
  for mode in embedded conventional; do
    # The bare-metal target is a control; do not substitute or rewrite platform metadata.
    extra=()
    if [[ "$mode" == embedded ]]; then extra=(-enable-experimental-feature Embedded -wmo); fi
    for slice in VSyncSlice AccessibilitySlice; do
      stem="$target-$mode-$slice"
      echo "Compile $stem"
      set +e
      timeout 60s "$swiftc" -v -O -parse-as-library -target "$target" "${extra[@]}" -module-name "$slice" -emit-object "probes/$slice.swift" -o "objs/$stem.o" > "objs/$stem.log" 2>&1
      status=$?
      set -e
      printf '%s\t%s\t%s\t%s\n' "$target" "$mode" "$slice" "$status" >> compile-results.tsv
      if [[ "$status" == 0 ]]; then
        test -s "objs/$stem.o"
        file "objs/$stem.o"
      else
        rm -f "objs/$stem.o"
        tail -6 "objs/$stem.log"
      fi
    done
  done
done
python3 - <<'PY'
from pathlib import Path
import struct, hashlib, json
outputs=[]
for p in sorted(Path('objs').glob('*.o')):
 b=p.read_bytes()
 m={'file':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 if b[:4] == b'\xcf\xfa\xed\xfe':
  _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b)
  assert cpu == 0x100000c and ft==1, (p,cpu,ft)
  m.update(format='Mach-O ARM64 object',cpu=hex(cpu),filetype=ft,versions=[],undefined=[],external_definitions=[])
  off=32
  tables=[]
  for _ in range(n):
   cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
   if cmd==0x32: m['versions'].append(list(struct.unpack_from('<III',b,off+8)))
   if cmd in [0x24,0x25,0x2f,0x30]: m.setdefault('legacy_version_commands',[]).append([hex(cmd),*struct.unpack_from('<II',b,off+8)])
   if cmd==2: tables.append(struct.unpack_from('<IIII',b,off+8))
   off+=z
  assert off==32+sz and len(tables)==1,(p,off,sz)
  symoff,nsyms,stroff,strsize=tables[0]
  for i in range(nsyms):
   strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,symoff+i*16)
   if ntype & 0xe0 or not ntype & 1:continue
   name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
   if ntype & 0xe==0:m['undefined'].append(name)
   elif ntype & 0xe in (2,0xe):m['external_definitions'].append(name)
  m['genuine_platform2_min15']=any(v[0]==2 and v[1]==0xf0000 for v in m['versions'])
 elif b[:4]==b'\x7fELF':
  machine=struct.unpack_from('<H',b,18)[0];assert machine==183,(p,machine)
  m.update(format='ELF AArch64',genuine_platform2_min15=False)
 else:
  raise Exception(f"Unexpected object: {p}")
 outputs.append(m)
summary={'host_semantics': '16 Vsync results + 2048 Accessibility combinations passed',
         'outputs':outputs,'note':'All output objects are isolated source-slice probes, none is an original GN Swift output or device execution.',
         'original_swift_typecheck':Path('original-targets.tsv').read_text(),
         'compile_results':Path('compile-results.tsv').read_text()}
Path('summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print("SWIFT_EMBEDDED_REAL_RESULTS",json.dumps(summary))
PY
sha256sum source/*.swift probes/*.swift > source-sha256.txt
