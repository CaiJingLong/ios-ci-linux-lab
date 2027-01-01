#!/usr/bin/env bash
set -euo pipefail
repo="$GITHUB_WORKSPACE/engine-3479-framework-package"; work="$RUNNER_TEMP/older-framework-package"; proofs="$work/consumer-proof"; package="$work/package-out"; delivery="$GITHUB_WORKSPACE/lab-output/old-framework-delivery"; failure="$GITHUB_WORKSPACE/lab-output/old-framework-failure"
mkdir -p "$work/clang" "$proofs" "$package" "$delivery" "$failure"
exec > >(tee "$failure/probe.log") 2>&1
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18417144622" > "$failure/strict-artifact.json"
jq -e '.id==18417144622 and .workflow_run.id==53179276082 and .workflow_run.head_sha=="bb147286618c240a9131707092fa45257552949c" and .size_in_bytes==14663935 and .digest=="sha256:be394ac8b50ec85db76b63d73597648debeff546bc52d6c23d997e597b56bb6f" and .expired==false' "$failure/strict-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18417144622/zip" > "$work/strict.zip"
echo 'be394ac8b50ec85db76b63d73597648debeff546bc52d6c23d997e597b56bb6f  '"$work/strict.zip" | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
# Exact original source inputs (no official release member downloaded).
python3 "$repo/prepare.py" "$work/old-source-inputs"
cp "$work/old-source-inputs/manifest.json" "$failure/"
curl -fLsS --retry 2 --max-time 400 'https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93' -o "$work/clang.zip" &
p1=$!
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz" &
p2=$!
wait "$p1";wait "$p2"
echo '2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  '"$work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$work/clang"
"$work/clang/bin/clang" --version
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  '"$work/isim.tar.gz" | sha256sum -c
# Extract only public compatibility declaration headers and modulemaps.
python3 - "$work/isim.tar.gz" "$work/device" <<'PY'
import pathlib,sys,tarfile
p=pathlib.Path(sys.argv[2]).resolve();p.mkdir()
with tarfile.open(sys.argv[1]) as z:
 selected=[m for m in z.getmembers() if m.isfile() and ('/sdk/usr/include/' in m.name or ('/sdk/System/Library/Frameworks/' in m.name and ('/Headers/' in m.name or '/Modules/' in m.name)))]
 assert selected
 for m in selected:
  x=p/m.name;assert x.resolve().is_relative_to(p);x.parent.mkdir(parents=True,exist_ok=True);x.write_bytes(z.extractfile(m).read())
PY
sdk="$work/device/isim-0.36.0-linux-x86_64/sdk"
bash "$repo/prepare-compat.sh" "$work/compat-work" "$sdk" "$proofs"
python3 "$repo/compile-consumer.py" "$work/old-source-inputs" "$proofs" "$work/compat-work" "$sdk" "$work/clang/bin" || { cp -a "$proofs" "$failure/consumer"; exit 1; }
python3 "$repo/gate.py" "$work/strict.zip" "$work/old-source-inputs" "$proofs" "$package" "$work/clang/bin" || { cp -a "$proofs" "$failure/consumer"; for f in "$package"/*.log "$package"/*.json; do test ! -f "$f" || cp "$f" "$failure/"; done; exit 1; }
# Retain one package tar only, plus exact gate receipt/consumer proof. No duplicate raw stage or prior artifacts.
cp "$package/flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz" "$delivery/"
cp "$package/old-framework-package-receipt.json" "$package/PublicConsumer.diagnostic.dylib" "$package"/actual-old-public-consumer-strict-link.{argv.json,log} "$delivery/"
cp "$work/old-source-inputs/manifest.json" "$delivery/source-input-manifest.json"
cp "$proofs"/{header-consumer-compile-receipt.json,PublicConsumer.m,PublicConsumer.o,PublicConsumer.undefined.txt,PublicConsumer.compile.log,FlutterUmbrellaImport.m,FlutterUmbrellaImport.o,FlutterUmbrellaImport.compile.log,compatibility-declaration-imports.patch,public-headers.patch,compiler-version.txt} "$delivery/"
cp "$failure/strict-artifact.json" "$delivery/"
cp -r "$package/consumer-observed-interfaces" "$delivery/"
