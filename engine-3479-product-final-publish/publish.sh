#!/usr/bin/env bash
set -euo pipefail
test "$GITHUB_REPOSITORY" = CaiJingLong/ios-ci-linux-lab
work="$RUNNER_TEMP/product-final-publish-$KIND"
out="$GITHUB_WORKSPACE/lab-output/product-final-publication-$KIND"
case "$KIND" in
 framework) tag=lab-engine-v3.47.9-pure-linux-product-framework-r2; dir=framework-release; count=8 ;;
 ipa) tag=lab-engine-v3.47.9-pure-linux-product-device-app-r2; dir=ipa-release; count=13 ;;
 cabi) tag=lab-engine-v3.47.9-pure-linux-product-cabi-overlay-r1; dir=cabi-overlay-release; count=7 ;;
 *) exit 2 ;;
esac
branch=engine-3479-product-final-candidates-r2
pin=fc0a2aff4840bce50777a78caaa5c7935a2262d4
mkdir -p "$work/payload" "$out"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18448188516" > "$out/source-artifact.json"
jq -e '.id==18448188516 and .workflow_run.id==53255109934 and .workflow_run.head_sha=="fc0a2aff4840bce50777a78caaa5c7935a2262d4" and .expired==false and .size_in_bytes==14307898 and .digest=="sha256:504fcf29b16973ba00b84a9fd4ecb4561bbdb74fae08ac816f878c42c81c9b28"' "$out/source-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18448188516/zip" > "$work/candidate.zip"
echo "504fcf29b16973ba00b84a9fd4ecb4561bbdb74fae08ac816f878c42c81c9b28  $work/candidate.zip" | sha256sum -c
unzip -tq "$work/candidate.zip"
unzip -q "$work/candidate.zip" -d "$work/payload"
test "$(sha256sum "$work/payload/publication-candidate-manifest.json" | cut -d' ' -f1)" = fc1a74675f602552bcc4652aac835f23e862a9851be65ad2b40a3eb3a7eb5893
(cd "$work/payload/$dir"; sha256sum -c SHA256SUMS)
python3 - "$work/payload" "$dir" "$tag" "$count" "$out/verified-upload-manifest.json" <<'PY'
import pathlib,json,sys,hashlib,re
P=pathlib.Path
base=P(sys.argv[1]);dirname,tag,num=sys.argv[2:5];out=P(sys.argv[5]);p=base/dirname
m=json.loads((base/'publication-candidate-manifest.json').read_text());assert m['no_publication']==True and len(m['packages'])==3
pack=[r for r in m['packages'] if r['directory']==dirname and r['proposed_tag']==tag];assert len(pack)==1
a=pack[0]['assets'];assert len(a)==int(num) and len({r['name'] for r in a})==int(num) and {f.name for f in p.iterdir()}=={r['name'] for r in a}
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
    --data-binary @"$work/payload/$dir/$name" "$upload?name=$name" > "$out/asset-metadata/$name.json"
  jq -e --arg name "$name" --argjson size "$size" --arg digest "sha256:$digest" '.name==$name and .size==$size and .digest==$digest and .state=="uploaded"' "$out/asset-metadata/$name.json"
  id=$(jq -er '.id|numbers' "$out/asset-metadata/$name.json")
  curl --fail-with-body -sSL --max-time 300 -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/assets/$id" > "$work/readback/$name"
  echo "$digest  $work/readback/$name" | sha256sum -c
  test "$(stat -c %s "$work/readback/$name")" = "$size"
done < <(jq -r '.[]|[.name,.bytes,.sha256]|@tsv' "$out/verified-upload-manifest.json")
gh api "repos/$GITHUB_REPOSITORY/releases/$release_id" > "$out/draft-ready.json"
jq -e --arg tag "$tag" --arg branch "$branch" --arg pin "$pin" --argjson count "$count" '.tag_name==$tag and .draft==true and .prerelease==true and (.target_commitish==$branch or .target_commitish==$pin) and (.assets|length)==$count' "$out/draft-ready.json"
gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/$branch" > "$out/target-ref-ready.json"
jq -e --arg pin "$pin" '.object.sha==$pin and .object.type=="commit"' "$out/target-ref-ready.json"
# Publish only the verified existing draft. Force nonlatest prerelease.
gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$release_id" -F draft=false -F prerelease=true -f make_latest=false > "$out/published-release.json"
jq -e --arg tag "$tag" --argjson rid "$release_id" --argjson count "$count" '.id==$rid and .tag_name==$tag and .draft==false and .prerelease==true and .published_at!=null and (.assets|length)==$count' "$out/published-release.json"
gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" > "$out/published-tag.json"
jq -e --arg pin "$pin" '.object.type=="commit" and .object.sha==$pin' "$out/published-tag.json"
# Anonymous uncached REST metadata and tag verification; do not use GH_TOKEN.
nonce="$(date +%s%N)"
curl --fail-with-body -sSL --max-time 90 -H "Accept: application/vnd.github+json" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/tags/$tag?cachebust=$nonce" > "$out/public-release.json"
jq -e --arg tag "$tag" --argjson rid "$release_id" --argjson count "$count" '.tag_name==$tag and .id==$rid and .draft==false and .prerelease==true and (.assets|length)==$count' "$out/public-release.json"
curl --fail-with-body -sSL --max-time 90 -H "Accept: application/vnd.github+json" "https://api.github.com/repos/$GITHUB_REPOSITORY/git/ref/tags/$tag?cachebust=$nonce" > "$out/public-tag.json"
jq -e --arg pin "$pin" '.object.type=="commit" and .object.sha==$pin' "$out/public-tag.json"
status=$(curl -sSL --max-time 90 -o "$out/public-latest.json" -w '%{http_code}' "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/latest?cachebust=$nonce")
case "$status" in
 200) jq -e --arg tag "$tag" '.tag_name!=$tag' "$out/public-latest.json" ;;
 404) jq -e '.message=="Not Found"' "$out/public-latest.json" ;;
 *) exit 1 ;;
esac
# Anonymous GitHub release download verification: no GH_TOKEN authorization.
mkdir -p "$work/public-download"
while read -r name size digest; do
  curl --fail-with-body -sSL --max-time 300 "https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/$name?cachebust=$nonce" > "$work/public-download/$name"
  echo "$digest  $work/public-download/$name" | sha256sum -c
  test "$(stat -c %s "$work/public-download/$name")" = "$size"
done < <(jq -r '.[]|[.name,.bytes,.sha256]|@tsv' "$out/verified-upload-manifest.json")
printf '%s\n' "All $count public downloads verified, exact producer $pin; release $release_id" > "$out/public-readback-success.txt"
