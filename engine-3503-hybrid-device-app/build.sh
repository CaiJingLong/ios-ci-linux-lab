#!/usr/bin/env bash
set -euo pipefail
w="$RUNNER_TEMP/hybrid-device-app"; o="$GITHUB_WORKSPACE/lab-output/engine-3503-hybrid-device-app";mkdir -p "$w" "$o"
exec > >(tee "$o/device-build.log") 2>&1
fetch_art() {
 local id="$1" run="$2" size="$3" head="$4" hash="$5" name="$6"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$o/$name-artifact.json"
 jq -e --argjson id "$id" --argjson run "$run" --argjson size "$size" --arg head "$head" --arg digest "sha256:$hash" '.id==$id and .workflow_run.id==$run and .size_in_bytes==$size and .workflow_run.head_sha==$head and .digest==$digest and .expired==false' "$o/$name-artifact.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$w/$name.zip"
 echo "$hash  $w/$name.zip" | sha256sum -c
}
fetch_art 18203345640 52658913227 11091727 232c119b1a1318d28bd3eca5b437c5feffab5a3e a02140266a9024f3820f3f7dcf7050e4612b07d78df344840b81cc0550ca95c9 prior-x86
fetch_art 18201803937 52658913227 11091991 232c119b1a1318d28bd3eca5b437c5feffab5a3e 4a8415895005131a53f85b24624fbca4de3a18e123a7e3190e95c4006f1d92c4 prior-arm
fetch_art 18415112192 53172830306 6437701 46f1a2a8e2926fa19773b9606367037d76a93b9a 0a1a7872071ed1117abd969be19381163892c2ec89d8d8b2cb3002e1bea9ceca corrected-package
fetch_art 18415126557 53172012619 4397121 487f48fcac1d6879d8effe690114a669d833b66e b4b4aac8b6ce86ff5c8e830a66abd309e612de5b44014084292adb9ace88ca1e corrected-diagnostic
fetch_art 18335389157 52979538345 21556 0ade685ca75f22b191168bddb77ec176397392e7 2113cd15e90dc3628c125fc23495a3e837c45fd028542de3dd90839a6a19bad8 umbrella
fetch_art 18380913942 53090388354 14744126 9c0ce82aeea25dcedf1acc546183f676f3a2bbcf e0538dd931ed26012a1a81e73c97a209aa7a00975aecddbad3d14f7ae240b15d prior-v2-app
unset GH_TOKEN GITHUB_TOKEN

# Only actual metadata is read from the independent open-source iOS app:
# strong UIApplicationMain provider required by the new executable, no
# third-party app executable or assets ever extracted to disk or used in app.
curl -fLsS --retry 2 --max-time 120 https://github.com/Aidoku/Aidoku/releases/download/v0.4/Aidoku.ipa -o "$w/provider-aidoku.zip"
echo "9fe74d90a60ce30d388ab9e95f5e656f5a1cdb98e13e962d74d96bdcaf7a82fb  $w/provider-aidoku.zip" | sha256sum -c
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
python3 -B "$GITHUB_WORKSPACE/engine-3503-hybrid-device-app/device.py" "$w" "$o" "$sdk" "$clang/bin"
