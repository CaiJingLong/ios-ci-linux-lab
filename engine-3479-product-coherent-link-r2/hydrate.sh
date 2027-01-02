#!/usr/bin/env bash
set -euo pipefail
work="$RUNNER_TEMP/product-link-artifacts"
mkdir -p "$work"
while read -r id n digest run head; do
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$work/$id.json"
 jq -e --argjson id "$id" --argjson n "$n" --arg h "$digest" --argjson run "$run" --arg head "$head" '.id==$id and .size_in_bytes==$n and .digest==$h and .workflow_run.id==$run and .workflow_run.head_sha==$head and .expired==false' "$work/$id.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$work/$id.zip"
 echo "${digest#sha256:}  $work/$id.zip" | sha256sum -c
 test "$(stat -c %s "$work/$id.zip")" = "$n"
 unzip -tq "$work/$id.zip"
done < <(jq -r '.[]|[.id,.size,.digest,.run,.head]|@tsv' engine-3479-product-coherent-link-r2/inputs.json)
