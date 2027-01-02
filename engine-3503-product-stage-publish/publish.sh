#!/usr/bin/env bash
set -euo pipefail
test "$GITHUB_REPOSITORY" = CaiJingLong/ios-ci-linux-lab
work="$RUNNER_TEMP/product-aot-publish"
out="$GITHUB_WORKSPACE/lab-output/product-stage-publication"
tag=lab-engine-v3.50.3-pure-linux-product-dart-aot-r1
branch=engine-3503-product-dart-stage-package-r1
pin=d6d71405c201c86faa28fbbea8f0a347576d3e22
mkdir -p "$work/payload" "$out"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446412294" > "$out/source-artifact.json"
jq -e '.id==18446412294 and .workflow_run.id==53251333041 and .workflow_run.head_sha=="d6d71405c201c86faa28fbbea8f0a347576d3e22" and .expired==false and .size_in_bytes==110653847 and .digest=="sha256:dafa2a18be135caf54255089b63e76366cec36c5a1d032720ed2ad72269d4ffb"' "$out/source-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446412294/zip" > "$work/candidate.zip"
echo "dafa2a18be135caf54255089b63e76366cec36c5a1d032720ed2ad72269d4ffb  $work/candidate.zip" | sha256sum -c
unzip -tq "$work/candidate.zip"
unzip -q "$work/candidate.zip" -d "$work/payload"
python3 - "$work/payload" "$out/verified-upload-manifest.json" <<'PY'
import pathlib,json,sys,hashlib,re,tarfile,io
p,out=map(pathlib.Path,sys.argv[1:]);sha=lambda b:hashlib.sha256(b).hexdigest()
expected={
 'asset-sha256.json':(348,'dc70c4fa5df02b8855a4a1715dd452c161913f20ff55762d18cffb9b8cacd3ca'),
 'stage-manifest.json':(9847,'15052e8cb87a4bb01337f4693d14ef4574bb4cdfc60d9d819b32a5c9a7113bb6'),
 'flutter3503-product-dart-aot-stage-r1.tar':(110643200,'92f223fc6a0ee32939ab294bbec0ea30604e267e33e7125519ad1f097771f66e')}
assert {f.name for f in p.iterdir()}==set(expected)
a=[]
for n,(size,digest) in expected.items():
 b=(p/n).read_bytes();assert len(b)==size and sha(b)==digest,n
 a.append({'name':n,'bytes':size,'sha256':digest})
m=json.loads((p/'stage-manifest.json').read_text());d=json.loads((p/'asset-sha256.json').read_text())
assert m['stage']=='lab-engine-v3.50.3-pure-linux-product-dart-aot-r1' and m['objects']==495 and m['payloads_changed']==157 and m['actual_licenses']==13 and m['public_declaration_notice_extracts']==23
assert m['source_artifact']==18446980606 and m['no_apple_sdk_stock_binaries_headers']
assert d['manifest_sha256']==expected['stage-manifest.json'][1] and (d['bytes'],d['sha256'])==expected[d['asset']]
with tarfile.open(p/d['asset']) as t:
 assert set(t.getnames())==set(m['files'])|{'stage-manifest.json'} and len(t.getmembers())==50
 for n,v in m['files'].items():
  b=t.extractfile(n).read();assert len(b)==v['bytes'] and sha(b)==v['sha256'],n
 assert sha(t.extractfile('licenses/license-inventory.json').read())==d['license_inventory_sha256']
 inner=t.extractfile('stage/dart-aot-target-objects-and-archives.tar.gz').read()
 assert sha(inner)=='e29a782ad27e9d335e0100c9d557ccaf4b73648049a649ff7e690ac5cf6954b0'
 receipt=json.loads(t.extractfile('stage/product-closure-receipt.json').read())
rows={x['target']:x for x in receipt['all_object_receipts']};arcs={x['path']:x for x in receipt['archives']}
assert len(rows)==495 and len(arcs)==1
with tarfile.open(fileobj=io.BytesIO(inner)) as t:
 assert len(t.getmembers())==501
 for n,v in rows.items():
  b=t.extractfile(n).read();assert len(b)==v['bytes'] and sha(b)==v['product_raw_sha256']
 for n,v in arcs.items():assert sha(t.extractfile(n).read())==v['sha256']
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
jq -e --arg tag "$tag" --arg branch "$branch" --arg pin "$pin" '.tag_name==$tag and .draft==true and .prerelease==true and (.target_commitish==$branch or .target_commitish==$pin) and (.assets|length)==3' "$out/draft-ready.json"
gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/$branch" > "$out/target-ref-ready.json"
jq -e --arg pin "$pin" '.object.sha==$pin and .object.type=="commit"' "$out/target-ref-ready.json"
# Publish only the verified existing draft. Force nonlatest prerelease.
gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$release_id" -F draft=false -F prerelease=true -f make_latest=false > "$out/published-release.json"
jq -e --arg tag "$tag" --argjson rid "$release_id" '.id==$rid and .tag_name==$tag and .draft==false and .prerelease==true and .published_at!=null and (.assets|length)==3' "$out/published-release.json"
gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" > "$out/published-tag.json"
jq -e --arg pin "$pin" '.object.type=="commit" and .object.sha==$pin' "$out/published-tag.json"
# Anonymous GitHub release download verification: no GH_TOKEN authorization.
mkdir -p "$work/public-download"
while read -r name size digest; do
  curl --fail-with-body -sSL --max-time 300 "https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/$name" > "$work/public-download/$name"
  echo "$digest  $work/public-download/$name" | sha256sum -c
  test "$(stat -c %s "$work/public-download/$name")" = "$size"
done < <(jq -r '.[]|[.name,.bytes,.sha256]|@tsv' "$out/verified-upload-manifest.json")
printf '%s\n' "All three public downloads verified, exact producer $pin; release $release_id" > "$out/public-readback-success.txt"
