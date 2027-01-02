#!/usr/bin/env bash
set -euo pipefail
test "$GITHUB_REPOSITORY" = CaiJingLong/ios-ci-linux-lab
work="$RUNNER_TEMP/product-aot-publish"
out="$GITHUB_WORKSPACE/lab-output/product-stage-publication"
tag=lab-engine-v3.47.9-pure-linux-product-dart-aot-r1
branch=engine-3479-product-stage-notices-r1
pin=e401a961bb99a93b14b373bc84cac911f870caf8
mkdir -p "$work/payload" "$out"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18447190486" > "$out/source-artifact.json"
jq -e '.id==18447190486 and .workflow_run.id==53250905984 and .workflow_run.head_sha=="e401a961bb99a93b14b373bc84cac911f870caf8" and .expired==false and .size_in_bytes==133360873 and .digest=="sha256:db285c98f1f507e43799d24f7c756edf94bfeb48dabb81b6ef379f8d70f0b0d7"' "$out/source-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18447190486/zip" > "$work/candidate.zip"
echo "db285c98f1f507e43799d24f7c756edf94bfeb48dabb81b6ef379f8d70f0b0d7  $work/candidate.zip" | sha256sum -c
unzip -tq "$work/candidate.zip"
unzip -q "$work/candidate.zip" -d "$work/payload"
(cd "$work/payload"; sha256sum -c SHA256SUMS)
test "$(sha256sum "$work/payload/release-asset-manifest.json" | cut -d' ' -f1)" = 1067460c78941c95abe1322fb0bf5fec6979d04c9647abd70bab2664ecd70e81
test "$(sha256sum "$work/payload/SHA256SUMS" | cut -d' ' -f1)" = fe6bdccf6f50e83ad9b963472c38511f919a3a118caac4522ef16548f9bc29a4
python3 - "$work/payload" "$out/verified-upload-manifest.json" <<'PY'
import pathlib,json,sys,hashlib,re
p,out=map(pathlib.Path,sys.argv[1:]);m=json.loads((p/'release-asset-manifest.json').read_text())
assert m['proposed_tag']=='lab-engine-v3.47.9-pure-linux-product-dart-aot-r1' and m['published']==False and len(m['assets'])==11
a=m['assets']+[{'name':f,'bytes':(p/f).stat().st_size,'sha256':hashlib.sha256((p/f).read_bytes()).hexdigest()} for f in ['SHA256SUMS','release-asset-manifest.json']]
assert len(a)==13 and len({r['name'] for r in a})==13 and {f.name for f in p.iterdir()}=={r['name'] for r in a}
for r in a:
 assert re.fullmatch(r'[A-Za-z0-9._-]+',r['name']);b=(p/r['name']).read_bytes()
 assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
out.write_text(json.dumps(a,indent=2)+'\n')
PY
# Only an existing owner-created unpublished draft with exact tag is allowed.
# Never create an independent release or broaden permissions.
gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/$branch" > "$out/target-ref-before.json"
jq -e --arg pin "$pin" '.object.type=="commit" and .object.sha==$pin' "$out/target-ref-before.json"
gh api "repos/$GITHUB_REPOSITORY/git/matching-refs/tags/$tag" > "$out/existing-tags.json"
jq -e --arg tag "refs/tags/$tag" 'map(select(.ref==$tag))|length==0' "$out/existing-tags.json"
gh api --paginate "repos/$GITHUB_REPOSITORY/releases?per_page=100" --jq ".[] | select(.tag_name==\"$tag\")" > "$work/matches.jsonl"
jq -s -e --arg target "$branch" --arg pin "$pin" 'length==1 and .[0].draft==true and .[0].prerelease==true and (.[0].target_commitish==$target or .[0].target_commitish==$pin) and .[0].published_at==null' "$work/matches.jsonl"
jq -s '.[0]' "$work/matches.jsonl" > "$out/draft-before.json"
release_id=$(jq -er '.id|numbers' "$out/draft-before.json")
test "$(jq -r '.url' "$out/draft-before.json")" = "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/$release_id"
gh api "repos/$GITHUB_REPOSITORY/releases/$release_id/assets?per_page=100" > "$out/assets-before.json"
# The original owner draft is empty; if unexpectedly populated, do not
# delete, replace, or overwrite anything. Stop for owner review.
jq -e 'length==0' "$out/assets-before.json"
upload=$(jq -er '.upload_url|split("{")[0]' "$out/draft-before.json")
test "$upload" = "https://uploads.github.com/repos/$GITHUB_REPOSITORY/releases/$release_id/assets"
mkdir -p "$work/readback" "$out/asset-metadata"
while read -r name size digest; do
  # Curl has no automatic retry here: a permission error or mismatch stops.
  curl --fail-with-body -sS --max-time 300 -X POST \
    -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
    -H "Content-Type: application/octet-stream" \
    --data-binary @"$work/payload/$name" "$upload?name=$name" > "$out/asset-metadata/$name.json"
  jq -e --arg name "$name" --argjson size "$size" --arg digest "sha256:$digest" '.name==$name and .size==$size and .digest==$digest and .state=="uploaded"' "$out/asset-metadata/$name.json"
  id=$(jq -er '.id|numbers' "$out/asset-metadata/$name.json")
  curl --fail-with-body -sSL --max-time 300 -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/assets/$id" > "$work/readback/$name"
  echo "$digest  $work/readback/$name" | sha256sum -c
  test "$(stat -c %s "$work/readback/$name")" = "$size"
done < <(jq -r '.[]|[.name,.bytes,.sha256]|@tsv' "$out/verified-upload-manifest.json")
gh api "repos/$GITHUB_REPOSITORY/releases/$release_id" > "$out/draft-ready.json"
jq -e --arg tag "$tag" --arg branch "$branch" --arg pin "$pin" '.tag_name==$tag and .draft==true and .prerelease==true and (.target_commitish==$branch or .target_commitish==$pin) and (.assets|length)==13' "$out/draft-ready.json"
gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/$branch" > "$out/target-ref-ready.json"
jq -e --arg pin "$pin" '.object.sha==$pin and .object.type=="commit"' "$out/target-ref-ready.json"
# Publish only the verified existing draft. Force nonlatest prerelease.
gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$release_id" -F draft=false -F prerelease=true -f make_latest=false > "$out/published-release.json"
jq -e --arg tag "$tag" --argjson rid "$release_id" '.id==$rid and .tag_name==$tag and .draft==false and .prerelease==true and .published_at!=null and (.assets|length)==13' "$out/published-release.json"
gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" > "$out/published-tag.json"
jq -e --arg pin "$pin" '.object.type=="commit" and .object.sha==$pin' "$out/published-tag.json"
# Anonymous GitHub release download verification: no GH_TOKEN authorization.
mkdir -p "$work/public-download"
while read -r name size digest; do
  curl --fail-with-body -sSL --max-time 300 "https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/$name" > "$work/public-download/$name"
  echo "$digest  $work/public-download/$name" | sha256sum -c
  test "$(stat -c %s "$work/public-download/$name")" = "$size"
done < <(jq -r '.[]|[.name,.bytes,.sha256]|@tsv' "$out/verified-upload-manifest.json")
printf '%s\n' "All thirteen public downloads verified, exact producer $pin; release $release_id" > "$out/public-readback-success.txt"
