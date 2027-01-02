#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
case "$PRODUCT_SHARD" in
 0) pin=5c201c96aeb109a3a7dfcd4ed90d0e5b9730952f; dir=engine-3479-native-darwin-last11; oldart=18414895982 ;;
 1) pin=a8d952f74c37f495854e98acef900c58b34c68f0; dir=engine-3479-native-darwin-swift-consumers15; oldart=18412854047 ;;
 2) pin=2234633eea868a74b6a8fc21ea18b0b88fe8d9d2; dir=engine-3479-native-darwin-retry41; oldart=18412949213 ;;
 3) pin=ffbd115c93a0c00687835b2821206e17f160287e; dir=engine-3479-geometry-availability-repair; oldart=18417165389 ;;
 4) pin=4066a68aa3a841129290877af572bb83235ce392; dir=engine-3479-native-embedder-retry5; oldart=18413427111 ;;
 *) exit 2 ;;
esac
# Fetch exact old successful source profile, not selected object contents.
git -C "$root" fetch --depth 1 origin "$pin"
test "$(git -C "$root" rev-parse FETCH_HEAD)" = "$pin"
git -C "$root" archive "$pin" | tar xf - -C "$root"
python3 - "$root/$dir/build.sh" "$root/engine-3479-product-affected-retry/active-build.sh" "$dir" "$PRODUCT_SHARD" <<'PY'
import pathlib,sys,re
src,dst,dirname,i=sys.argv[1:];s=pathlib.Path(src).read_text()
a=f'out="$root/lab-output/{dirname}"';assert s.count(a)==1
s=s.replace(a,'out="$root/lab-output/engine-3479-product-affected-retry-$PRODUCT_SHARD"')
if i!='3':
 pattern=r'^python3 "\$root/'+re.escape(dirname)+r'/compile\.py"[^\n]*$'
 assert len(re.findall(pattern,s,re.M))==1
 s=re.sub(pattern,'python3 "$root/engine-3479-product-affected-retry/compile.py" "$build" "$out" "$RUNNER_TEMP/engine-3479-product-plan" "$clang_dir/bin" "$PRODUCT_SHARD"',s,flags=re.M)
else:
 # Geometry overlay actual old compile compares exact selected five source
 # controls then true public-source header repairs. Actual new GN argv byte
 # identity is separately verified before this existing recipe runs.
 assert 'shell_rc=0' in s
 s=s.replace('shell_rc=0','python3 "$root/engine-3479-product-affected-retry/graph-gate.py" "$RUNNER_TEMP/engine-3479-product-plan" "$out"\nshell_rc=0')
 # Preserve actual corrected output depfiles. All are original compiler files.
 s+='\nmkdir -p "$out/geometry-actual-depfiles"\nfind "$build/obj/flutter/shell/platform/darwin" -name "*.o.d" -exec cp --parents {} "$out/geometry-actual-depfiles" \\;\n'
pathlib.Path(dst).write_text(s)
PY
bash "$root/engine-3479-product-affected-retry/active-build.sh"
