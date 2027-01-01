#!/usr/bin/env bash
set -euo pipefail
w="$RUNNER_TEMP/hybrid-framework-gate"; o="$GITHUB_WORKSPACE/lab-output/engine-3503-hybrid-framework-gate";mkdir -p "$w" "$o"
exec > >(tee "$o/probe.log") 2>&1
fetch_art() {
 local id="$1" run="$2" size="$3" head="$4" hash="$5" name="$6"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$o/$name-artifact.json"
 jq -e --argjson id "$id" --argjson run "$run" --argjson size "$size" --arg head "$head" --arg digest "sha256:$hash" '.id==$id and .workflow_run.id==$run and .size_in_bytes==$size and .workflow_run.head_sha==$head and .digest==$digest and .expired==false' "$o/$name-artifact.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$w/$name.zip"
 echo "$hash  $w/$name.zip" | sha256sum -c
}
fetch_art 18380166338 53085166721 12122399 3a2ed787a5f1d1fe6ce7a8b2df40c295144033fa 379f170e378ab135c73d1b362c210ec291ad74dcd115da741e8c0c8874700145 candidate
fetch_art 18379682995 53085166721 4349560 3a2ed787a5f1d1fe6ce7a8b2df40c295144033fa 3773fbc468fd693bce3ed65a6cbc0a12d9933a502818d07454e9e4524cb8944c diagnostic
fetch_art 18335261027 52977216181 526449 0e1c31d823a3dc98d2d09859b09236aa619cce5d 5077d775c4eb3ca6766b4112e82963185044b5ef3a9f50507d6c5a184a5802dc package
fetch_art 18334948484 52977545472 2209 f1c9ed6d24c06b8c77d6afd3c04da72f77a3a305 81e0827824feadb3b51a4b145db80773c453293d30c98af99372de9350fbf920 readback
fetch_art 18335389157 52979538345 21556 0ade685ca75f22b191168bddb77ec176397392e7 2113cd15e90dc3628c125fc23495a3e837c45fd028542de3dd90839a6a19bad8 umbrella
fetch_art 18379199117 53085884757 12124663 cd93c430e29bfc0f3712fc03ec628492e434a1e5 d685c8aae19291d7aabdf3018c006ea48b075bd53f5f356f27debbe21d949a1c corrected-candidate
fetch_art 18380780043 53085884757 4359060 cd93c430e29bfc0f3712fc03ec628492e434a1e5 895bed475ca16ead5e6f9b4b045057b7e6ae1396fbd656a9df9df0a0d107c9cf corrected-diagnostic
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

# Reuse the successful prior public declaration profile, not a changed Flutter header.
python3 - "$sdk" "$w/umbrella.zip" <<'PY'
import pathlib,sys,zipfile,hashlib
sdk=pathlib.Path(sys.argv[1]);z=zipfile.ZipFile(sys.argv[2]);fw=sdk/"System/Library/Frameworks"
un=fw/"UserNotifications.framework/Headers";umbrella=un/"UserNotifications.h";split=un/"UNUserNotificationCenter.h"
assert not split.exists()
assert umbrella.read_bytes()==z.read("existing-UserNotifications-umbrella.h")
assert hashlib.sha256(umbrella.read_bytes()).hexdigest()==z.read("existing-UserNotifications-umbrella-sha.txt").decode().strip()
split.write_text("#pragma once\n#import <UserNotifications/UserNotifications.h>\n")
p=fw/"UIKit.framework/Headers/UIKit.h";p.write_text(p.read_text()+"\n#import <CoreVideo/CoreVideo.h>\n@class UIUserNotificationSettings, UILocalNotification;\n#ifndef NS_EXTENSION_UNAVAILABLE_IOS\n#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))\n#endif\n")
p=fw/"CoreMedia.framework/Headers/CoreMedia.h";p.write_text(p.read_text()+"\n#include <CoreVideo/CVPixelBuffer.h>\n")
PY
test "$(git hash-object "$GITHUB_WORKSPACE/hybrid-framework-gate/prior_assemble.py")" = d0a78f1a61fdeaf6ee9d58b4774e9f83d9ab0477
mkdir "$w/baseline" "$w/corrected" "$o/baseline" "$o/corrected"
for item in package readback umbrella; do
  ln -s "$w/$item.zip" "$w/baseline/$item.zip"
  ln -s "$w/$item.zip" "$w/corrected/$item.zip"
done
for item in candidate diagnostic; do
  ln -s "$w/$item.zip" "$w/baseline/$item.zip"
  ln -s "$w/corrected-$item.zip" "$w/corrected/$item.zip"
done
python3 -B "$GITHUB_WORKSPACE/hybrid-framework-gate/gate.py" "$w/baseline" "$o/baseline" "$sdk" "$clang/bin" baseline
python3 -B "$GITHUB_WORKSPACE/hybrid-framework-gate/gate.py" "$w/corrected" "$o/corrected" "$sdk" "$clang/bin" corrected "$o/baseline"
