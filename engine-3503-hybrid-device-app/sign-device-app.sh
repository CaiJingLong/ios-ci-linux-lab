#!/usr/bin/env bash
# Run on your own Mac with Xcode and a valid development provisioning profile.
# No credentials or profiles go to GitHub. This uses ordinary Apple signing.
set -euo pipefail
if [ "$#" -ne 4 ]; then
  echo "Usage: bash sign-device-app.sh /path/HybridShaderProbe.app /path/development.mobileprovision 'Apple Development: ...' your.registered.bundle.id" >&2
  exit 2
fi
app="$1"; profile="$2"; identity="$3"; bundle="$4"
test -d "$app/Frameworks/Flutter.framework"
test -d "$app/Frameworks/App.framework"
test -x "$app/Runner"
test -f "$profile"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
security cms -D -i "$profile" > "$tmp/profile.plist"
python3 - "$app" "$tmp/profile.plist" "$tmp/entitlements.plist" "$bundle" <<'PY'
import datetime, pathlib, plistlib, sys
app = pathlib.Path(sys.argv[1]); profile=plistlib.load(open(sys.argv[2],'rb')); out=sys.argv[3]; bundle=sys.argv[4]
assert profile.get('ProvisionedDevices'), 'Use a development profile including the target iPhone'
assert profile['ExpirationDate'] > datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None), 'Profile expired'
ent=profile['Entitlements']; pattern=ent['application-identifier']
prefix=pattern.split('.',1)[0]
actual=prefix+'.'+bundle
assert actual==pattern or (pattern.endswith('.*') and actual.startswith(pattern[:-1])), 'Bundle ID not covered by provisioning profile'
assert ent.get('get-task-allow'), 'Use an Apple Development provisioning profile'
new={'application-identifier':actual,'com.apple.developer.team-identifier':ent['com.apple.developer.team-identifier'],'get-task-allow':True}
plistlib.dump(new,open(out,'wb'))
p=app/'Info.plist'
info=plistlib.load(p.open('rb')); info['CFBundleIdentifier']=bundle; plistlib.dump(info,p.open('wb'))
PY
cp "$profile" "$app/embedded.mobileprovision"
codesign --force --sign "$identity" --timestamp=none "$app/Frameworks/Flutter.framework"
codesign --force --sign "$identity" --timestamp=none "$app/Frameworks/App.framework"
codesign --force --sign "$identity" --timestamp=none --generate-entitlement-der \
  --entitlements "$tmp/entitlements.plist" "$app"
codesign --verify --deep --strict --verbose=2 "$app"
echo "Install: xcrun devicectl device install app --device DEVICE_ID \"$app\""
echo "Launch:  xcrun devicectl device process launch --device DEVICE_ID $bundle"
