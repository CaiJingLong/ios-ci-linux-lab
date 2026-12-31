#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-framebuffer-generated-payload-object"
out="$root/lab-output/framebuffer-generated-payload-object"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
test "$(uname -m)" = x86_64
fetch_art(){
 local id="$1" sha="$2" run="$3" file="$4"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$out/input-$id.json"
 jq -e --arg sha "sha256:$sha" --argjson id "$id" --argjson run "$run" '.id==$id and .expired==false and .digest==$sha and .workflow_run.id==$run' "$out/input-$id.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$file"
 echo "$sha  $file" | sha256sum -c
}
echo "PHASE verified genuine 2/2 framebuffer library and original target identity"
fetch_art 18329193235 a7a983e262d388f0f547b5caeb1003cda6544ad3bb732e1bc3513896142de708 52965618362 "$work/framebuffer.zip"
fetch_art 18328778246 8ac2845f917dc0d3edf4b762629bf144df66e4f6b83a9559d57632d37670da80 52964163967 "$work/canonical.zip"
fetch_art 18323794482 911ab2a48fc2a51f5612cb5573fb1b5334c0049c40fabd11a0234547f1b1615e 52953775653 "$work/header-proof.zip"
# Independent original complete Ninja plan retained before any modern candidate.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18207972764" > "$out/input-18207972764.json"
jq -e '.id==18207972764 and .expired==false and .digest=="sha256:a68df66c3484d93b52749047bace7bb0c7ab61748c41b0118ac4f85732df5374"' "$out/input-18207972764.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18207972764/zip" > "$work/plan.zip"
echo "a68df66c3484d93b52749047bace7bb0c7ab61748c41b0118ac4f85732df5374  $work/plan.zip" | sha256sum -c
unzip -p "$work/plan.zip" ninja-commands.txt > "$work/ninja-commands.txt"
unzip -p "$work/canonical.zip" symbol-provider-index.sqlite > "$work/canonical.sqlite"
unzip -p "$work/canonical.zip" link-required-map.json > "$work/link-required-map.json"
unzip -p "$work/header-proof.zip" exact-shader-declaration-header-proof.json > "$out/prior-header-proof.json"
unzip -p "$work/header-proof.zip" exact-declaration-only-headers/framebuffer_blend_shaders.h > "$out/prior-framebuffer_blend_shaders.h"
echo "a66eb6bc8d4ec7b8ec9a6f4e1e31a55166a7c293564e5f6a62549d9df02fb5d1  $out/prior-framebuffer_blend_shaders.h" | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
echo "PHASE exact pinned public Flutter generator and headers"
src="$work/source/engine/src";mkdir -p "$src/out/ios_release/gen" "$src/out/ios_release/shaders"
while read -r path blob;do
 mkdir -p "$src/$(dirname "$path")"
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/$path" -o "$src/$path"
 test "$(git hash-object "$src/$path")" = "$blob"
 printf '%s %s %s\n' "$rev" "$path" "$blob" >> "$out/public-source-pins.txt"
done <<'PINS'
flutter/impeller/tools/xxd.py 53e1dfc56a73e0b990189325f08a09e4783f4fd9
flutter/impeller/tools/embed_blob.gni 49c9f15a5c8af374d095c6289db0b7b39d2d979a
flutter/impeller/tools/shaders_mtl.gni 0364d8cae91df16872175b004848cf5a13332710
flutter/impeller/entity/BUILD.gn d39b60a7035b041f81bbaa47c7b5fc0c62a13dfb
flutter/build/secondary/flutter/third_party/libcxx/config/__config_site f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
flutter/LICENSE c6823b81eb845db89cee59cbbc7ee0b0b63d86ec
PINS
mkdir -p "$out/public-source"
cp "$src/flutter/impeller/tools/"{xxd.py,embed_blob.gni,shaders_mtl.gni} "$src/flutter/impeller/entity/BUILD.gn" "$src/flutter/LICENSE" "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site" "$out/public-source/"
fetch_dep(){
 local name="$1" sha="$2" upstream="$3" p="$src/flutter/third_party/$1"
 mkdir -p "$p";git -C "$p" init -q
 timeout 4m git -C "$p" -c protocol.version=2 fetch --depth 1 "https://llvm.googlesource.com/llvm-project/$upstream" "$sha"
 git -C "$p" checkout --detach FETCH_HEAD
 test "$(git -C "$p" rev-parse HEAD)" = "$sha"
 printf '%s %s\n' "$name" "$sha" > "$work/dependency-$name.txt"
}
fetch_dep libcxx bd557f6f764d1e40b62528a13b124ce740624f8f libcxx & p1=$!
fetch_dep libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726 libcxxabi & p2=$!
fetch_dep llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa libc & p3=$!
wait "$p1";wait "$p2";wait "$p3";cat "$work"/dependency-*.txt > "$out/runtime-source-revisions.txt"
echo "PHASE pinned compatible declarations and original Clang"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/91b69f91fb93e1cc790208fe3d2e1d3c08aa192a/scripts/adapt-engine-device-headers.py" -o "$work/adapt-engine-device-headers.py"
test "$(git hash-object "$work/adapt-engine-device-headers.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$work/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
clang="$src/flutter/buildtools/linux-x64/clang";mkdir -p "$clang"
curl -fLsS --retry 2 --max-time 600 'https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987' -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang"
"$clang/bin/clang" --version
python3 "$root/engine-framebuffer-generated-payload-object/compile.py" "$work" "$src/out/ios_release" "$clang/bin" "$out"
