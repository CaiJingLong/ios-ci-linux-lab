#!/usr/bin/env bash
set -euo pipefail
work="$RUNNER_TEMP/product-final-candidates"
out="$GITHUB_WORKSPACE/lab-output/product-final-candidates"
mkdir -p "$work" "$out"
while read -r id size sha run head; do
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$work/$id.json"
 jq -e --argjson id "$id" --argjson n "$size" --arg h "sha256:$sha" --argjson run "$run" --arg head "$head" '.id==$id and .size_in_bytes==$n and .digest==$h and .workflow_run.id==$run and .workflow_run.head_sha==$head and .expired==false' "$work/$id.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$work/$id.zip"
 echo "$sha  $work/$id.zip" | sha256sum -c; test "$(stat -c %s "$work/$id.zip")" = "$size"; unzip -tq "$work/$id.zip"
done <<'ARTIFACTS'
18447848141 12389633 7becfa4bf9b459b98b566176c92de48dd40c79b00128323dc64d36643fe39d37 53254020897 7ff6006aa001704a5e9646a83b21280d743d4786
18447878547 7295 07d9d7ee163ee1f4af1bb4c1a7bf7e19436c4e5710f21cd6b07075f04bc276e3 53254463111 d96a6925d5bde7c3ce2b2b9dc40ca3e279653f0d
18447588329 151807 caa61f010d70469db05017d2c0271526fbeda271f1c94c30f8f71d0bc3a43efa 53253703858 a834d8d96aa4758b8ee74d212d802d6feb65ab39
18447527577 932807 054c7cbe018953e4069a915d2ef6e0796da9e0de47d83d63af393b54ce874f9f 53253703858 a834d8d96aa4758b8ee74d212d802d6feb65ab39
18447128225 318190 825850e72408c2c7e4e7399d76c39738901bf225135caab2c8640e14aea74497 53253703858 a834d8d96aa4758b8ee74d212d802d6feb65ab39
ARTIFACTS
while read -r tag file size sha; do
 mkdir -p "$work/$tag"
 curl -fLsS --max-time 180 "https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-$tag/$file" -o "$work/$tag/$file"
 echo "$sha  $work/$tag/$file" | sha256sum -c; test "$(stat -c %s "$work/$tag/$file")" = "$size"
done <<'RELEASES'
framework-r1 THIRD-PARTY-NOTICES.zip 140462 ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4
framework-r1 source-input-manifest.json 25460 39a41969488d87c6a4f778fb1adf327717139cc6a88b108cc8b5c7b97fcb84cd
device-app-r1 OldFlutterEngineProbe-unsigned.ipa 6730038 95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4
device-app-r1 App-NOTICES.Z 98127 2bb684ae8d6e771f59eea2f583fde8d38f2e690c36c0d33802d7535ce453ae9a
device-app-r1 LICENSE 1559 7a209dd1b94cabdb5ea9c6f9164b9546ffa5daaa671e7767d49510db055f5c51
device-app-r1 LICENSE.flutter-source 1519 89519eca6f7b9529b35bdddd623a58c3af06a88c458dbd6531ddb4675acf75a9
device-app-r1 LICENSE.icu-source 27718 e55522d81edc687a341a4411e0776e54ca654e90147f354a90458aaced4116af
device-app-r1 APP-PROVENANCE.json 4719 67ac52edb2c7e64e381019b389489572bf3ab5fab4cd3f9fd8524cee20d4fd7e
device-app-r1 old-unsigned-device-app-proof.json 18232 a54f8e8a5761e623789bef70df8749f2a1ab86594b80ebd5dd4abeca813864c0
device-app-r1 sign-old3479-device-app.sh 3907 d35db647e5d62e92775c1ea9dea696614dde2828ea6693696f8d51bc45399c59
product-dart-aot-r1 product-dart-aot-source-notices.tar.zst 122252 abcae03a4c71f65bf581759061886334e8baf89f3230819ba3b531167f43693f
RELEASES
curl -fLsS --max-time 90 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/APPLE_LICENSE -o "$work/XNU-APPLE_LICENSE"
echo "e5881019d8766c1e88a5fe1dbca4ba40c78011d41fcb18f6e9f50df60182685b  $work/XNU-APPLE_LICENSE" | sha256sum -c
python3 engine-3479-product-final-candidates/prepare.py "$work" "$out" "$GITHUB_WORKSPACE"
