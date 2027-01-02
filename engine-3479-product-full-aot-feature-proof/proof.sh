#!/usr/bin/env bash
set -euo pipefail
work="$RUNNER_TEMP/old-product-full-features"
out="$GITHUB_WORKSPACE/lab-output/old-product-full-aot-features"
mkdir -p "$work" "$out"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18447848141" > "$out/candidate-identity.json"
jq -e '.id==18447848141 and .workflow_run.id==53254020897 and .workflow_run.head_sha=="7ff6006aa001704a5e9646a83b21280d743d4786" and .digest=="sha256:7becfa4bf9b459b98b566176c92de48dd40c79b00128323dc64d36643fe39d37" and .size_in_bytes==12389633 and .expired==false' "$out/candidate-identity.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18447848141/zip" > "$work/candidate.zip"
echo "7becfa4bf9b459b98b566176c92de48dd40c79b00128323dc64d36643fe39d37  $work/candidate.zip" | sha256sum -c
curl -fLsS --max-time 300 https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/OldFlutterEngineProbe-unsigned.ipa -o "$work/old-app.ipa"
echo "95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4  $work/old-app.ipa" | sha256sum -c
test "$(stat -c %s "$work/old-app.ipa")" = 6730038
curl -fLsS --max-time 90 https://raw.githubusercontent.com/dart-lang/sdk/416e33b0ffaef062a60ec966bb8c82ed2b83f128/runtime/vm/snapshot.h -o "$out/pinned-snapshot.h"
echo "fe945a25c8bd5ae32cb7b2d61a0ee19b2fc69e6751d29b9ea97be092bf3c11a0  $out/pinned-snapshot.h" | sha256sum -c
test "$(git hash-object "$out/pinned-snapshot.h")" = 0a49f100bb219c05ba5abae06b351dbd855a9a81
wheel=unicorn-2.1.4-cp37-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
curl -fLsS --max-time 120 "https://files.pythonhosted.org/packages/e7/df/ded5e3684c2d7600b30cc8a7530277b8cb36644a1a9d34cade7ebb45604c/$wheel" -o "$work/$wheel"
echo "9d6e6dea140560de4ebd8446661f7ef84a357d428c14a3ef09dacd306ec8c239  $work/$wheel" | sha256sum -c
test "$(stat -c %s "$work/$wheel")" = 16436886
python3 -m pip install --disable-pip-version-check --no-deps --target "$work/emulator" "$work/$wheel"
PYTHONPATH="$work/emulator" python3 engine-3479-product-full-aot-feature-proof/proof.py "$work" "$out"
