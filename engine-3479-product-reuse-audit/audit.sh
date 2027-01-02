#!/usr/bin/env bash
set -euo pipefail
work="$RUNNER_TEMP/product-reuse-audit"
out="$GITHUB_WORKSPACE/lab-output/product-reuse-audit"
mkdir -p "$work" "$out"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446345175" | jq -e '.id==18446345175 and .workflow_run.id==53248317688 and .workflow_run.head_sha=="db73f7580af80e596a78a3d8f4a3d2d42401a1cc" and .digest=="sha256:16f2554e1f6e006f1af91ef144abf3fa53d99eff7468ac464889ceb4e2b1e595" and .size_in_bytes==1449757 and .expired==false'
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446345175/zip" > "$work/product-graph.zip"
echo "16f2554e1f6e006f1af91ef144abf3fa53d99eff7468ac464889ceb4e2b1e595  $work/product-graph.zip" | sha256sum -c
base=https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-build-cache-r1
while read -r f size digest; do
 curl -fLsS --max-time 300 "$base/$f" -o "$work/$f"
 test "$(stat -c %s "$work/$f")" = "$size"
 echo "$digest  $work/$f" | sha256sum -c
done <<'OLD'
PROVENANCE.json 820546 56483a505940c8d4326409179189ab17cc2f1e18290306c1acef5543483a9004
snapshot-receipt.json 735984 6c1216db28daa08de3b975ad238f796554daaaf6e64e66b33966dcc39959a855
old3479-verified-stage.tar.zst 209861294 1f7b1194d2e787910a4b62a6302c7f7ba2a3b46025d681fc1111c7721e16d126
final-native-overlays-and-link-receipts.zip 1780075 4f9bb9e78c9e9fab15d2ac37507ace7cb69c93f5571fdc8343ac138b60ef8c59
OLD
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 180 git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin 89c39edfdfae2949f6806e4a315c0c08522238b7
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter/shell/platform/darwin
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = 89c39edfdfae2949f6806e4a315c0c08522238b7
python3 "$GITHUB_WORKSPACE/engine-3479-product-reuse-audit/audit.py" "$work" "$out" "$checkout/engine/src"
