#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
case "$PRODUCT_SHARD" in
  0) dir=engine-3479-dart-io-residual8; pin=1d1d65c7fe10a247b7902a361321fc055150bb6d ;;
  1) dir=engine-3479-dart-process-thread2; pin=90408ed0351194b19955a4275f2401418b76590f ;;
  2) dir=engine-3479-dart-security1; pin=c1a8b8b74f0f070c2e5e475bc469c63d229e6e40 ;;
  *) exit 2 ;;
esac
# Fetch the exact historical successful source adapter commit, not payload.
git -C "$root" fetch --depth 1 origin "$pin"
test "$(git -C "$root" rev-parse FETCH_HEAD)" = "$pin"
git -C "$root" archive "$pin" "$dir" | tar xf - -C "$root"
python3 - "$root/$dir/build.sh" "$root/engine-3479-product-nonvm-retry/active-build.sh" "$dir" <<'PY'
import pathlib,sys
src,dst,dirname=sys.argv[1:]
s=pathlib.Path(src).read_text()
old=f'out="$root/lab-output/{dirname}"'
new='out="$root/lab-output/engine-3479-product-nonvm-retry-$PRODUCT_SHARD"'
assert s.count(old)==1
s=s.replace(old,new)
old=f'python3 "$root/{dirname}/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"'
new='python3 "$root/engine-3479-product-nonvm-retry/compile.py" "$build" "$out" "$RUNNER_TEMP/engine-3479-product-plan" "$clang_dir/bin" "$PRODUCT_SHARD"'
assert s.count(old)==1
s=s.replace(old,new)
pathlib.Path(dst).write_text(s)
PY
bash "$root/engine-3479-product-nonvm-retry/active-build.sh"
