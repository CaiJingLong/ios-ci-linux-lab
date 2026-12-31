#!/usr/bin/env bash
# Local signing only. Select the same real iPhone that will install the app.
set -euo pipefail
if [ "$#" -ne 5 ]; then
 echo "Usage: bash sign-air-render-verifier.sh /path/AIRRenderVerifier.app /path/development.mobileprovision 'Apple Development: ...' your.registered.bundle.id DEVICE_SELECTOR" >&2
 exit 2
fi
app="$1"; profile="$2"; identity="$3"; bundle="$4"; device="$5"
here="$(cd "$(dirname "$0")" && pwd)"
test -f "$app/AIRManifest.plist"
test -f "$app/LegacyManifest.plist"
test -f "$profile"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# Query details of exactly the chosen paired device before modifying the app.
xcrun devicectl device info details --device "$device" --json-output "$tmp/device.json"
security cms -D -i "$profile" > "$tmp/profile.plist"
python3 "$here/validate-device-profile.py" --device-json "$tmp/device.json" --profile-plist "$tmp/profile.plist" --bundle "$bundle" --entitlements "$tmp/entitlements.plist" --udid-output "$tmp/udid.txt"
udid="$(cat "$tmp/udid.txt")"
python3 - "$app" "$bundle" <<'PY'
import pathlib,plistlib,sys
p=pathlib.Path(sys.argv[1])/"Info.plist";info=plistlib.loads(p.read_bytes())
info["CFBundleIdentifier"]=sys.argv[2];p.write_bytes(plistlib.dumps(info))
PY
cp "$profile" "$app/embedded.mobileprovision"
codesign --force --sign "$identity" --timestamp=none --generate-entitlement-der --entitlements "$tmp/entitlements.plist" "$app"
codesign --verify --deep --strict --verbose=2 "$app"
printf 'Install (same verified device): xcrun devicectl device install app --device %q %q\n' "$udid" "$app"
printf 'Launch (same verified device): xcrun devicectl device process launch --device %q %q\n' "$udid" "$bundle"
