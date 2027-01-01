#!/usr/bin/env bash
set -euo pipefail
test "$GITHUB_REPOSITORY" = CaiJingLong/ios-ci-linux-lab
tag=lab-engine-v3.47.9-pure-linux-aot-r1
app_head=6697b84e792f511c0a95dcf1ad262796a919116e
root="$RUNNER_TEMP/old3479-aot-release";assets="$root/assets";proof="$GITHUB_WORKSPACE/lab-output/old3479-aot-release";mkdir -p "$assets" "$proof"
exec > >(tee "$proof/release.log") 2>&1
if gh release view "$tag" --repo "$GITHUB_REPOSITORY" >/dev/null 2>&1;then echo "Release already exists: $tag";exit 2;fi
if gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" >/dev/null 2>&1;then echo "Tag already exists: $tag";exit 2;fi
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18417629869" > "$root/aot-artifact.json"
jq -e '.id==18417629869 and .workflow_run.id==53183331544 and .workflow_run.head_sha=="6697b84e792f511c0a95dcf1ad262796a919116e" and .size_in_bytes==6280024 and .digest=="sha256:06337b29449e737eb4718860a94362923c354c37094d2ecf30be099c8c89b9a7" and .expired==false' "$root/aot-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18417629869/zip" > "$root/aot.zip"
echo "06337b29449e737eb4718860a94362923c354c37094d2ecf30be099c8c89b9a7  $root/aot.zip" | sha256sum -c
# Reuse already independently verified public notice bundle, no second recipe/rebuild.
curl -fLsS --retry 3 --max-time 120 "https://github.com/$GITHUB_REPOSITORY/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/THIRD-PARTY-NOTICES.zip" -o "$assets/THIRD-PARTY-NOTICES.zip"
test "$(stat -c '%s' "$assets/THIRD-PARTY-NOTICES.zip")" = 140462
echo "ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4  $assets/THIRD-PARTY-NOTICES.zip" | sha256sum -c
python3 "$GITHUB_WORKSPACE/engine-3479-aot-stage-release/prepare.py" "$root" "$assets"
cp "$GITHUB_WORKSPACE/engine-3479-aot-stage-release/RELEASE-NOTES.md" "$assets/README-AOT-STAGE.md"
cd "$assets";sha256sum -- * > "$root/SHA256SUMS";cp "$root/SHA256SUMS" SHA256SUMS;sha256sum -c SHA256SUMS
# Draft only until independent readback from GitHub release storage succeeds.
gh release create "$tag" --repo "$GITHUB_REPOSITORY" --target "$app_head" --draft --prerelease --latest=false --title "Flutter 3.47.9 Linux-built iOS App AOT reusable stage" --notes-file "$GITHUB_WORKSPACE/engine-3479-aot-stage-release/RELEASE-NOTES.md"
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
cp "$assets/SHA256SUMS" "$assets/AOT-PROVENANCE.json" "$proof/"
printf 'VERIFIED_PUBLIC_OLD3479_AOT_PRERELEASE https://github.com/%s/releases/tag/%s\n' "$GITHUB_REPOSITORY" "$tag"
