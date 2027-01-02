#!/usr/bin/env bash
set -euo pipefail
work="$RUNNER_TEMP/stage-notice"
out="$GITHUB_WORKSPACE/lab-output/product-stage-notices"
mkdir -p "$work" "$out"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446945393" > "$work/meta.json"
jq -e '.id==18446945393 and .workflow_run.id==53250282902 and .workflow_run.head_sha=="dd9fe2ce77ed1aaf90863146e89761c015dd4898" and .digest=="sha256:b561124363be3126c6d2cc26f08c1a32b035642a5e8fdee5727a5f4b5f0c3883" and .size_in_bytes==133324268 and .expired==false' "$work/meta.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446945393/zip" > "$work/stage.zip"
echo "b561124363be3126c6d2cc26f08c1a32b035642a5e8fdee5727a5f4b5f0c3883  $work/stage.zip" | sha256sum -c
unzip -tq "$work/stage.zip"
unzip -q "$work/stage.zip" -d "$work/payload"
(cd "$work/payload"; sha256sum -c SHA256SUMS)
python3 "$GITHUB_WORKSPACE/engine-3479-product-stage-notices/pack.py" "$work/payload" "$out" "$GITHUB_WORKSPACE"
