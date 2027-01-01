#!/usr/bin/env bash
set -euo pipefail
tmp="$RUNNER_TEMP"
out="$GITHUB_WORKSPACE/lab-output/typed-modern-ssbo"
work="$tmp/modern-typed-work"
scripts="$GITHUB_WORKSPACE/engine-3503-shader-typed-ssbo"
mkdir -p "$out" "$work"
while read -r name id run head size sha; do
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$out/input-$name.json"
 jq -e --argjson id "$id" --argjson run "$run" --arg head "$head" --argjson size "$size" --arg hash "sha256:$sha" '.id==$id and .workflow_run.id==$run and .workflow_run.head_sha==$head and .size_in_bytes==$size and .digest==$hash and .expired==false' "$out/input-$name.json"
 timeout 90s gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$tmp/$name.zip"
 echo "$sha  $tmp/$name.zip" | sha256sum -c
 unzip -q "$tmp/$name.zip" -d "$tmp/$name"
done <<'PINS'
shaders 18292081518 52874006116 e2b47bc8bb75abf9411abd7021309f29397497c2 1081358 3c67986e74ad28bb05a8c4fc194d11aee3508b7775987d81d4552d73f74ac24b
modern 18329339364 52964832475 570af04e7f12c9accf50e88d8470b7899adfbc23 562699 578637936d554c08c9cdc718687145445481f36cc1f23159db8f18dd90133009
fixtures 18328014412 52964089421 1ef7baaff874651510cb7318226a7c954eebbdf0 554909 347eec3a8fcbf3155e7e56460ffd34c16dce78c120fc27ddec97312977186a09
conical 18329721441 52964400677 8974397da597caa40c03022f92f6f96e00308c9d 488946 4a1937a2c2a3bcf05357d9737057126e1de22d23a57bd56998a9e20112abde4c
typed-vertex 18380607353 53087655387 d30dde533c8bd0059f9222248b8102f2a340dfad 81398 2dce7ccde0d366636fd4fb507fe6a323eb984c5e298f78b1220594b8ff8b4aa0
independent 18380710207 53085331483 6819b83c20e67168f0a3882541576f58871508b1 62475 4d906a2f434160318f22ec64e883e48ad190624e0e5e0741dca0c08fdc13b1e7
PINS
unset GH_TOKEN GITHUB_TOKEN
if ! command -v spirv-val; then timeout 90s sudo apt-get install -y --no-install-recommends spirv-tools; fi
for x in llvm-dis-20 llvm-dis-19 llvm-dis-18 llvm-dis; do if command -v "$x"; then export AIR_DIS="$(command -v "$x")"; break; fi; done
test -n "$AIR_DIS"
fetch_pin() {
 git init -q "$1"; timeout 2m git -C "$1" fetch --depth 1 "$2" "$3"; git -C "$1" checkout --detach FETCH_HEAD
 test "$(git -C "$1" rev-parse HEAD)" = "$3"
}
fetch_pin "$work/converter" https://github.com/xenios-jp/spirv2air.git b8075d8e5ed43f5f0f4c2554629226daffb13370
fetch_pin "$work/headers" https://github.com/KhronosGroup/SPIRV-Headers.git ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e
cd "$work/converter"
echo "08aeafd39be176e599e94d65170770a18628ee7ccfd794696d964a5ff30ccec4  $tmp/modern/host-entrypoint-port.patch" | sha256sum -c
git apply "$tmp/modern/host-entrypoint-port.patch"
git diff --check
cp LICENSE "$out/converter-LICENSE.txt";cp "$work/headers/LICENSE" "$out/spirv-headers-LICENSE.txt"
cp src/spirv2air/translate.cpp "$tmp/baseline-modern-translate.cpp"
python3 "$scripts/patch.py" src/spirv2air/translate.cpp
diff -u "$tmp/baseline-modern-translate.cpp" src/spirv2air/translate.cpp > "$out/typed-source-only.patch" || test "$?" = 1
git diff --check
timeout --kill-after=15s 3m g++ -O1 -std=c++17 -Isrc -Isrc/airbc -Isrc/spirv2air -I"$work/headers/include" src/metallib/metallib.cpp src/airbc/airbc.cpp src/spirv2air/{translate,mem2reg,scalarize,cse,instsimplify,simplifycfg,jumpthread,cleanup,branchfold}.cpp tools/spirv2air_cli.cpp -lcrypto -o "$work/spirv2air_cli" 2>&1 | tee "$out/compiler-build.log"
cp "$tmp/modern/partial-writer.cpp" "$work/writer.cpp"
python3 - "$work/writer.cpp" "$work/pair-writer.cpp" <<'PY'
import pathlib,sys
p,q=map(pathlib.Path,sys.argv[1:]);s=p.read_text();assert s.count("if(inputs.size()!=5)return 4;")==1
q.write_text(s.replace("if(inputs.size()!=5)return 4;","if(inputs.size()!=2)return 4;"))
PY
g++ -O1 -std=c++17 -Isrc/metallib "$work/writer.cpp" src/metallib/metallib.cpp -lcrypto -o "$work/writer"
g++ -O1 -std=c++17 -Isrc/metallib "$work/pair-writer.cpp" src/metallib/metallib.cpp -lcrypto -o "$work/pair-writer"
python3 "$scripts/typed-modern.py" "$tmp" "$out" "$work"

# Independent validator unchanged; old/new actual pair, with matched typed
# vertex to isolate the fragment failure. Do not weaken strict validator.
src="$tmp/modern-independent"
fetch_pin "$src" https://github.com/steelbrain/metal2vulkan.git 1273da017d3c735e3e6041a058029a5c9190a8bc
test "$(git hash-object "$src/LICENSE")" = 901f4f84be924ce533c04ea044bdf7c168b78c65
cp "$src/LICENSE" "$out/independent-LICENSE"
rustup toolchain install 1.98.0 --profile minimal
cd "$src"
test "$(git hash-object .cargo/config.toml)" = a1c475ee4192c59f23046bf99eab8f080548cf6c
mv .cargo/config.toml "$out/omitted-workspace-host-config.toml"
echo "8b67588dac52d2aad8bfd8dff3a7b2e0f2b9db6760bb9a66ff8a4324c8a4bd76  $tmp/independent/Cargo.lock" | sha256sum -c
cp "$tmp/independent/Cargo.lock" Cargo.lock
timeout --kill-after=10s 5m cargo +1.98.0 build --locked -j 2 -p metal2vulkan --features cli 2>&1 | tee "$out/independent-build.log"
python3 "$scripts/independent.py" "$tmp" "$out" "$src/target/debug/metal2vulkan"
