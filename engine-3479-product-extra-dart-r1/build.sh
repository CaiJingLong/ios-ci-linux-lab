#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
pin=879ff98aa9bcdf49c9b341cc0827e89b5bb21d16
git -C "$root" fetch --depth 1 origin "$pin"
test "$(git -C "$root" rev-parse FETCH_HEAD)" = "$pin"
git -C "$root" archive "$pin" engine-3479-native-darwin65 engine-3479-native-embedder-gpu34 engine-3479-native-shell-ui-resume engine-3479-flutter-runtime-native | tar xf - -C "$root"
python3 - "$root/engine-3479-native-darwin65/build.sh" "$root/engine-3479-product-extra-dart-r1/active-build.sh" <<'PY'
import pathlib,sys
src,dst=sys.argv[1:]
s=pathlib.Path(src).read_text()
old='out="$root/lab-output/engine-3479-native-darwin65"'
new='out="$root/lab-output/engine-3479-product-extra-dart-r1-$PRODUCT_SHARD"'
assert s.count(old)==1
s=s.replace(old,new)
old='python3 "$root/engine-3479-native-darwin65/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" "$RUNNER_TEMP/older-ledger.zip"'
new='python3 "$root/engine-3479-product-extra-dart-r1/compile.py" "$build" "$out" "$RUNNER_TEMP/engine-3479-product-plan" "$clang_dir/bin" "$PRODUCT_SHARD"'
assert s.count(old)==1
s=s.replace(old,new)
# No inherited native object or previous compile credit. Old generated header
# hydration and profile patch provenance are retained; corrected actual
# dependency files are then measured by each real compile.
pathlib.Path(dst).write_text(s)
PY
bash "$root/engine-3479-product-extra-dart-r1/active-build.sh"
