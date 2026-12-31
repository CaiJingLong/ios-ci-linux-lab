#!/usr/bin/env bash
set -euo pipefail
out="$PWD/lab-output/embedded-swift-ios18"; mkdir -p "$out/objs"
rev=95122026668d749d712dbdb069255e7385e5029f
tmp="$RUNNER_TEMP/embedded-swift-ios18"; mkdir -p "$tmp/sdk" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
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

# Reuse prior exact source slices and source files; no repeat of successful host/bare-metal compiles.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18289159685/zip" > "$tmp/prior.zip"
echo "66635e3373b379299c63787e834a798dee9951a889a491f01c50311e4ab12587  $tmp/prior.zip" | sha256sum -c
mkdir -p "$tmp/prior"
unzip -q "$tmp/prior.zip" -d "$tmp/prior"
cd "$tmp/prior"
sha256sum -c source-sha256.txt
while read -r expected path; do
  test "$expected" = "$(git hash-object "source/${path##*/}")"
done < source-manifest.verified
diff -u source-manifest.expected source-manifest.verified
cp source-manifest.verified "$out/source-manifest.verified"
cp source-sha256.txt "$out/source-sha256.txt"
cat host-tests.log > "$out/prior-host-tests.log"
cd "$out"
mkdir -p original-checks
printf 'source\tembedded_exit\n' > original-targets.tsv
for p in "$tmp/prior/source/"*.swift; do
 name="${p##*/}"
 set +e
 timeout 30s "$swiftc" -target arm64-apple-ios18.0 -parse-as-library -enable-experimental-feature Embedded -wmo -typecheck "$p" > "original-checks/$name.log" 2>&1
 rc=$?
 set -e
 echo "$name $rc"
 head -6 "original-checks/$name.log"
 printf '%s\t%s\n' "$name" "$rc" >> original-targets.tsv
done
# Objective-C bridge negative control independent of any absent UIKit/SDK module.
cat > ObjCControl.swift <<'SWIFT'
@objc(FlutterEmbeddedControl) class FlutterEmbeddedControl {}
SWIFT
set +e
"$swiftc" -target arm64-apple-ios18.0 -parse-as-library -enable-experimental-feature Embedded -wmo -typecheck ObjCControl.swift > objc-control.log 2>&1
rc=$?
set -e
echo "$rc" > objc-control.exit
cat objc-control.log
"$swiftc" -target arm64-apple-ios18.0 -print-target-info > ios18-target-info.json 2> ios18-target-info.stderr
printf 'target\tmode\tslice\texit\n' > compile-results.tsv
# Real iPhoneOS target, min iOS18 required by official embedded module.
for mode in embedded conventional; do
  extra=()
  if [[ "$mode" == embedded ]]; then extra=(-enable-experimental-feature Embedded -wmo); fi
  for slice in VSyncSlice AccessibilitySlice Combined; do
    sources=("$tmp/prior/probes/$slice.swift")
    if [[ "$slice" == Combined ]]; then
      sources=("$tmp/prior/probes/VSyncSlice.swift" "$tmp/prior/probes/AccessibilitySlice.swift")
      if [[ "$mode" == conventional ]]; then continue; fi
    fi
    stem="arm64-apple-ios18.0-$mode-$slice"
    set +e
    timeout 60s "$swiftc" -v -O -parse-as-library -target arm64-apple-ios18.0 "${extra[@]}" -module-name "$slice" -emit-object "${sources[@]}" -o "objs/$stem.o" > "objs/$stem.log" 2>&1
    rc=$?
    set -e
    printf '%s\t%s\t%s\t%s\n' arm64-apple-ios18.0 "$mode" "$slice" "$rc" >> compile-results.tsv
    echo "$stem $rc"
    if [[ "$rc" == 0 ]]; then
      test -s "objs/$stem.o"; file "objs/$stem.o"
    else
      rm -f "objs/$stem.o"; tail -6 "objs/$stem.log"
    fi
  done
done
python3 - <<'PY'
from pathlib import Path
import struct, hashlib, json
outputs=[]
for p in sorted(Path('objs').glob('*.o')):
 b=p.read_bytes(); assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b)
 assert cpu==0x100000c and ft==1
 m={'file':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'format':'Mach-O ARM64 MH_OBJECT',
    'versions':[],'undefined':[],'external_definitions':[],'weak_definitions':[],'strong_definitions':[]}
 off=32;tables=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if cmd==0x32:m['versions'].append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,off+8))
  off+=z
 assert off==32+sz and len(tables)==1
 symoff,nsyms,stroff,strsize=tables[0]
 for i in range(nsyms):
  strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,symoff+i*16)
  if ntype&0xe0 or not ntype&1:continue
  name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
  if ntype&0xe==0:m['undefined'].append(name)
  elif ntype&0xe in (2,0xe):
   m['external_definitions'].append(name)
   m['weak_definitions' if ndesc&0x80 else 'strong_definitions'].append(name)
 m['genuine_platform2_min18']=any(v[0]==2 and v[1]==0x120000 for v in m['versions'])
 if '-embedded-' in p.name:assert m['genuine_platform2_min18'],m
 outputs.append(m)
single=[m for m in outputs if not m['file'].endswith('-Combined.o')]
dups=sorted(set(single[0]['strong_definitions'])&set(single[1]['strong_definitions'])) if len(single)==2 else []
summary={'objects':outputs,'repeated_strong_definitions_between_single_probes':dups,
 'objc_control_exit':Path('objc-control.exit').read_text().strip(),
 'original_swift_typecheck':Path('original-targets.tsv').read_text(),
 'compile_results':Path('compile-results.tsv').read_text(),
 'note':'iOS18 target profile differs from original min15. All outputs are isolated source slices, no original GN outputs, no link or device execution.'}
Path('summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('IOS18_EMBEDDED_REAL_RESULTS',json.dumps({'objects':[{k:m[k] for k in ('file','bytes','sha256','versions','undefined','genuine_platform2_min18')} for m in outputs], 'strong_duplicate_count':len(dups),'objc_control_exit':summary['objc_control_exit'],'original_swift_typecheck':summary['original_swift_typecheck'],'compile_results':summary['compile_results']}))
PY
