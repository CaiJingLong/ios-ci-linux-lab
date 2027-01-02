#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
case "$PRODUCT_SHARD" in
 0) pin=879ff98aa9bcdf49c9b341cc0827e89b5bb21d16; dir=engine-3479-native-darwin65 ;;
 1) pin=1d1d65c7fe10a247b7902a361321fc055150bb6d; dir=engine-3479-dart-io-residual8 ;;
 2) pin=ac4565245ee1c7c19ba2098472beae6ecf24bb5c; dir=engine-3479-product-aot-closure ;;
 *) exit 2 ;;
esac
git -C "$root" fetch --depth 1 origin "$pin"
test "$(git -C "$root" rev-parse FETCH_HEAD)" = "$pin"
git -C "$root" archive "$pin" | tar xf - -C "$root"
python3 - "$root/$dir/build.sh" "$root/engine-3479-product-cabi-r1/active-build.sh" "$dir" "$PRODUCT_SHARD" <<'PY'
import pathlib,sys,re
src,dst,dirname,i=sys.argv[1:];s=pathlib.Path(src).read_text()
a=f'out="$root/lab-output/{dirname}'+('-$PRODUCT_SHARD' if i=='2' else '')+'"'
assert s.count(a)==1;s=s.replace(a,'out="$root/lab-output/engine-3479-product-cabi-r1-$PRODUCT_SHARD"')
pattern=r'^python3 "\$root/'+re.escape(dirname)+r'/compile\.py"[^\n]*$'
assert len(re.findall(pattern,s,re.M))==1
new='''python3 "$root/engine-3479-product-cabi-r1/patch-cabi.py" "$sdk" "$out" "$PRODUCT_SHARD"
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -Werror -c "$out/cabi-public-evidence/abi-fixture.cpp" -o "$out/cabi-public-evidence/abi-fixture.o"
"$clang_dir/bin/llvm-nm" --extern-only --format=posix "$out/cabi-public-evidence/abi-fixture.o" > "$out/cabi-public-evidence/abi-fixture.symbols"
case "$PRODUCT_SHARD" in
 0) grep -q '^_open U' "$out/cabi-public-evidence/abi-fixture.symbols"; ! grep -q '__Z4open' "$out/cabi-public-evidence/abi-fixture.symbols" ;;
 1) grep -q '^_utimes U' "$out/cabi-public-evidence/abi-fixture.symbols"; ! grep -q '__Z6utimes' "$out/cabi-public-evidence/abi-fixture.symbols" ;;
 2) grep -q '^_gettimeofday U' "$out/cabi-public-evidence/abi-fixture.symbols"; ! grep -q '__Z12gettimeofday' "$out/cabi-public-evidence/abi-fixture.symbols" ;;
esac
python3 "$root/engine-3479-product-cabi-r1/compile.py" "$build" "$out" "$RUNNER_TEMP/engine-3479-product-plan" "$clang_dir/bin" "$PRODUCT_SHARD"'''
s=re.sub(pattern,lambda m:new,s,flags=re.M);pathlib.Path(dst).write_text(s)
PY
bash "$root/engine-3479-product-cabi-r1/active-build.sh"
