# shellcheck shell=bash
# Sourced only by the isolated public laboratory workflows.
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
curl -fLsS --retry 2 --max-time 180 'https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz' -o "$tmp/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $tmp/isim.tar.gz" | sha256sum --check
tar -xzf "$tmp/isim.tar.gz" -C "$tmp"
isim="$(find "$tmp" -type f -path '*/bin/isim' -print -quit)"
test -n "$isim" && test -x "$isim"
sdk="$(cd "$(dirname "$isim")/../sdk" && pwd)"
curl -fLsS --retry 2 --max-time 180 'https://storage.googleapis.com/flutter_infra_release/flutter/9cd60c2018612c4602571f959abc20236181c996/ios/artifacts.zip' -o "$tmp/flutter-ios.zip"
echo "c2fcc82982407f07b8f47b101c4db0b3140e4804bb8e11820801abcd6e14d285  $tmp/flutter-ios.zip" | sha256sum --check
unzip -q "$tmp/flutter-ios.zip" 'Flutter.xcframework/ios-arm64_x86_64-simulator/Flutter.framework/*' -d "$tmp/flutter"
frameworks="$tmp/flutter/Flutter.xcframework/ios-arm64_x86_64-simulator"
test -s "$frameworks/Flutter.framework/Headers/Flutter.h"
export ISIM_DATA="$tmp/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
# isim implements UNUserNotificationCenter in an umbrella header rather than
# Apple's multiple-header layout. Forward the include to existing implemented
# declarations. This is not a fake API, stub or an Apple SDK file.
function adapt_headers() {
  local h="$sdk/System/Library/Frameworks/UserNotifications.framework/Headers"
  grep -q 'interface UNUserNotificationCenter' "$h/UserNotifications.h"
  if [ ! -e "$h/UNUserNotificationCenter.h" ]; then
    printf '#import <UserNotifications/UserNotifications.h>\n' > "$h/UNUserNotificationCenter.h"
  fi
  if [ ! -f "$sdk/usr/include/sys/cdefs.h" ]; then
    test -f "$sdk/usr/include/_isim_cdefs.h"
    printf '#include <_isim_cdefs.h>\n' > "$sdk/usr/include/sys/cdefs.h"
  fi
}
