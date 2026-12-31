#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/swift-vsync-artifact-closure"
out="$root/lab-output/swift-vsync-artifact-closure"
mkdir -p "$work" "$out"
cd "$work"
exec > >(tee "$out/probe.log") 2>&1
# Artifacts are exact verified already-compiled payloads. No source checkout or compilation.
while read -r label id run head zipsha; do
  gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$out/$label.metadata.json"
  jq -e --argjson id "$id" --argjson run "$run" --arg head "$head" --arg digest "sha256:$zipsha" \
    '.id==$id and .expired==false and .workflow_run.id==$run and .workflow_run.head_sha==$head and .digest==$digest' \
    "$out/$label.metadata.json" >/dev/null
  gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$work/$label.zip"
  echo "$zipsha  $work/$label.zip" | sha256sum -c
done <<'INPUTS'
consumer 18321752101 52945843625 08b656978d754c7cd5caf92dc73ebc07f55ea82b 558598cae44851b52168a533832ff3c873186deb1260af86cf986cc6acc975fc
vsync 18321461422 52945213667 27470462ffb42ac9a8a11ec36edb617317991637 456fe21698e11e3bad4d11f55ffe6c404989af3d7eebeb1b59041733733203c9
display 18217613834 52697679635 419b100072a9194ac1e396c62bd7cbb69e849c2a 13be6b391a89e0145ff2442105b9e3ba55c008168009c24276fec37f4fe3ac48
taskrunner 18293620719 52876249423 91b69f91fb93e1cc790208fe3d2e1d3c08aa192a 5bebc53b23040c43b9b37efd0396bbb0c6fa6b9af360fd4633e7bd631e28a2a8
tracing 18292187753 52875326796 7eeb767f40716a9d6f0ef736dacd0a2ac25c5686 1dff99476700f5c0f69d544228db346f5260ba9c166f7cec8e1a1aed224558a3
INPUTS
test "$(uname -m)" = x86_64
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo '6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  clang.zip' | sha256sum -c
unzip -q clang.zip -d clang
rm clang.zip
"$work/clang/bin/ld64.lld" --version | tee "$out/linker-version.txt"
python3 "$root/swift-vsync-artifact-closure/audit.py" "$work" "$out"
