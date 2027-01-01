#!/usr/bin/env bash
set -euo pipefail
test "$GITHUB_REPOSITORY" = CaiJingLong/ios-ci-linux-lab
tag=lab-engine-v3.47.9-pure-linux-device-app-r1
app_head=6697b84e792f511c0a95dcf1ad262796a919116e
helper_head=b38e55d17d8df5eb6829dca9496a2b5d29542a8c
root="$RUNNER_TEMP/old3479-device-app-release"; assets="$root/assets"; proof="$GITHUB_WORKSPACE/lab-output/old3479-device-app-release";mkdir -p "$assets" "$proof"
exec > >(tee "$proof/release.log") 2>&1
# Refuse existing tag/release: no overwrite or deletion.
if gh release view "$tag" --repo "$GITHUB_REPOSITORY" > /dev/null 2>&1; then echo "Release already exists: $tag"; exit 2; fi
if gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" >/dev/null 2>&1; then echo "Tag already exists: $tag";exit 2;fi
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18419156435" > "$root/app-artifact.json"
jq -e '.id==18419156435 and .workflow_run.id==53183331544 and .workflow_run.head_sha=="6697b84e792f511c0a95dcf1ad262796a919116e" and .size_in_bytes==6729401 and .digest=="sha256:d961e3d82282c03f1efe84a4429fa64d267556e4efb0be63ab513a3f5c4066dc" and .expired==false' "$root/app-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18419156435/zip" > "$root/app.zip"
echo "d961e3d82282c03f1efe84a4429fa64d267556e4efb0be63ab513a3f5c4066dc  $root/app.zip" | sha256sum -c
# Exact independently checked public licensing recipe. Download public license text only, not vendor SDK.
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/62e42d7750e39de6bdd2217d04d54b3fed95c4fe/engine-3479-release-preservation/build-notices.py -o "$root/build-notices.py"
echo "41565b3fb2e70a23219fea8c2dfd1e55ba1f2c34e63708792318fcce294ff2ff  $root/build-notices.py" | sha256sum -c
test "$(git hash-object "$root/build-notices.py")" = 0d9b7be14e957bd55465a6ffadd33b0472c56e04
python3 "$root/build-notices.py"
n="$RUNNER_TEMP/old-engine-release-r1/THIRD-PARTY-NOTICES.zip"
test "$(stat -c '%s' "$n")" = 140462
echo "ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4  $n" | sha256sum -c
cp "$n" "$assets/THIRD-PARTY-NOTICES.zip"
helper="$GITHUB_WORKSPACE/engine-3479-device-app"
test "$(git hash-object "$helper/sign-old3479-device-app.sh")" = 8be0cd1eaea3d15adcabc6c0ec487a762e48972f
test "$(git hash-object "$helper/README-SIGN-AND-TEST.md")" = 238d9c961655f0bdc8c50a82954b9e81dff099ab
cp "$helper/sign-old3479-device-app.sh" "$helper/README-SIGN-AND-TEST.md" "$assets/"
python3 "$GITHUB_WORKSPACE/engine-3479-device-app-release/prepare.py" "$root" "$assets"
cd "$assets"; sha256sum -- * > "$root/SHA256SUMS";cp "$root/SHA256SUMS" SHA256SUMS
sha256sum -c SHA256SUMS
# Draft only until independent readback from GitHub release storage succeeds.
gh release create "$tag" --repo "$GITHUB_REPOSITORY" --target "$app_head" --draft --prerelease --latest=false --title "Flutter 3.47.9 Linux-built iOS device probe (unsigned)" --notes-file "$GITHUB_WORKSPACE/engine-3479-device-app-release/RELEASE-NOTES.md"
gh release upload "$tag" --repo "$GITHUB_REPOSITORY" "$assets"/*
gh release view "$tag" --repo "$GITHUB_REPOSITORY" --json tagName,isDraft,isPrerelease,targetCommitish,url,assets > "$proof/draft.json"
jq -e --arg tag "$tag" --arg target "$app_head" '.tagName==$tag and .isDraft==true and .isPrerelease==true and .targetCommitish==$target' "$proof/draft.json"
mkdir "$root/draft-readback"
gh release download "$tag" --repo "$GITHUB_REPOSITORY" --pattern '*' --dir "$root/draft-readback"
(
 cd "$root/draft-readback"; sha256sum -c SHA256SUMS
)
diff -qr "$assets" "$root/draft-readback"
# Publishing verified draft as non-latest experimental prerelease only.
gh release edit "$tag" --repo "$GITHUB_REPOSITORY" --draft=false --prerelease --latest=false
gh release view "$tag" --repo "$GITHUB_REPOSITORY" --json tagName,isDraft,isPrerelease,targetCommitish,url,assets > "$proof/published.json"
jq -e --arg tag "$tag" --arg target "$app_head" '.tagName==$tag and .isDraft==false and .isPrerelease==true and .targetCommitish==$target' "$proof/published.json"
# Public unauthenticated download of each exact asset; no secret/query URL recorded.
mkdir "$root/public-readback"
for p in "$assets"/*;do
 name="${p##*/}"
 curl -fLsS --retry 3 --retry-delay 2 --max-time 120 "https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/$name" -o "$root/public-readback/$name"
 cmp "$p" "$root/public-readback/$name"
done
(cd "$root/public-readback";sha256sum -c SHA256SUMS)
cp "$assets/SHA256SUMS" "$assets/APP-PROVENANCE.json" "$proof/"
printf 'VERIFIED_PUBLIC_OLD3479_APP_PRERELEASE https://github.com/%s/releases/tag/%s\n' "$GITHUB_REPOSITORY" "$tag"
