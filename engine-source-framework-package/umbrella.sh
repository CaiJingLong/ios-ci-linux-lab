#!/usr/bin/env bash
set -euo pipefail
w="$RUNNER_TEMP/flutter-umbrella"; o="$GITHUB_WORKSPACE/lab-output/flutter-umbrella"; mkdir -p "$w" "$o"
exec > >(tee "$o/probe.log") 2>&1
fetch_art() {
 local id="$1" run="$2" hash="$3" name="$4"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$o/$name-artifact.json"
 jq -e --argjson id "$id" --argjson run "$run" --arg digest "sha256:$hash" '.id==$id and .workflow_run.id==$run and .digest==$digest' "$o/$name-artifact.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$w/$name.zip"
 echo "$hash  $w/$name.zip" | sha256sum -c
}
fetch_art 18335261027 52977216181 5077d775c4eb3ca6766b4112e82963185044b5ef3a9f50507d6c5a184a5802dc package
fetch_art 18293510875 52876076194 739c15b5bf5c12c8428685854015b9c40f8865ff07f67fa30471bf702ecc024e historical
fetch_art 18246390530 52762726541 bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75 link-graph
fetch_art 18334209126 52978864439 c584df468e2a9f33c70abb2b2ba8109641a491fede2a108b52a973cf5d65c498 prior
unset GH_TOKEN GITHUB_TOKEN
clang="$w/source/engine/src/flutter/buildtools/linux-x64/clang";mkdir -p "$clang"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o "$w/clang.zip" &
p1=$!
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$w/isim.tar.gz" &
p2=$!
wait "$p1";wait "$p2"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $w/clang.zip" | sha256sum -c
unzip -q "$w/clang.zip" -d "$clang"; rm "$w/clang.zip"
"$clang/bin/clang" --version | tee "$o/compiler-version.txt"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $w/isim.tar.gz" | sha256sum -c
# Public compatibility declarations only, no framework/system runtime binaries.
python3 - "$w/isim.tar.gz" "$w" <<'PY'
import pathlib,sys,tarfile
p=pathlib.Path(sys.argv[2])
with tarfile.open(sys.argv[1]) as z:
 selected=[m for m in z.getmembers() if m.isfile() and ('/sdk/usr/include/' in m.name or ('/sdk/System/Library/Frameworks/' in m.name and ('/Headers/' in m.name or '/Modules/' in m.name)))]
 assert selected
 for m in selected:
  x=p/m.name; assert x.resolve().is_relative_to(p.resolve()); x.parent.mkdir(parents=True,exist_ok=True); x.write_bytes(z.extractfile(m).read())
PY
rm "$w/isim.tar.gz"
sdk="$w/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/91b69f91fb93e1cc790208fe3d2e1d3c08aa192a/scripts/adapt-engine-device-headers.py" -o "$w/adapter.py"
test "$(git hash-object "$w/adapter.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$w/adapter.py" "$sdk" "$o/public-headers.patch"
# Restore same previously verified declaration-only public notification/profile
# inputs; unchanged original Flutter headers from package artifact.
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/71669559e317cf3e13c5375fe97d4f4b50ec2de7/engine-scene-lifecycle-exact/UNUserNotificationCenter.h" -o "$w/UNUserNotificationCenter.h"
test "$(git hash-object "$w/UNUserNotificationCenter.h")" = 7be6d576923114c89d0a75dd030328f7d450cfb3
p="$sdk/System/Library/Frameworks/UserNotifications.framework/Headers";mkdir -p "$p"
test ! -e "$p/UNUserNotificationCenter.h"; cp "$w/UNUserNotificationCenter.h" "$p/"
python3 "$GITHUB_WORKSPACE/engine-source-framework-package/umbrella.py" "$w" "$o" "$sdk" "$clang/bin"
