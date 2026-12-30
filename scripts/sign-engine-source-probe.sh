#!/usr/bin/env bash
# Run on YOUR Mac with Xcode & valid development certificate/profile.
# No GitHub secrets; no privilege bypass. Sign normally then use devicectl.
set -euo pipefail
if [ "$#" -ne 4 ]; then
  echo "Usage: bash sign-engine-source-probe.sh /path/EngineSourceProbe.app /path/development.mobileprovision 'Apple Development: ...' your.registered.bundle.id" >&2
  exit 2
fi
app="$1"; profile="$2"; identity="$3"; bundle="$4"
test -d "$app/Frameworks/FlutterHourFormatProbe.framework"
test -f "$profile"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
security cms -D -i "$profile" > "$tmp/profile.plist"
python3 - "$app" "$tmp/profile.plist" "$tmp/entitlements.plist" "$bundle" <<'PY'
import datetime,pathlib,plistlib,sys
app=pathlib.Path(sys.argv[1]);profile=plistlib.load(open(sys.argv[2],'rb'));out=sys.argv[3];bundle=sys.argv[4]
assert profile.get('ProvisionedDevices'),'Use development profile including iPhone UDID'
assert profile['ExpirationDate']>datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None),'Profile expired'
ent=profile['Entitlements']; pattern=ent['application-identifier'];prefix=pattern.split('.',1)[0]
actual=prefix+'.'+bundle
assert actual==pattern or pattern.endswith('.*') and actual.startswith(pattern[:-1]),'Bundle ID not covered by profile'
assert ent.get('get-task-allow'),'Use Apple development provisioning profile'
plistlib.dump({'application-identifier':actual,'com.apple.developer.team-identifier':ent['com.apple.developer.team-identifier'],
               'get-task-allow':True},open(out,'wb'))
p=app/'Info.plist';info=plistlib.load(p.open('rb'));info['CFBundleIdentifier']=bundle;plistlib.dump(info,p.open('wb'))
PY
cp "$profile" "$app/embedded.mobileprovision"
codesign --force --sign "$identity" --timestamp=none "$app/Frameworks/FlutterHourFormatProbe.framework"
codesign --force --sign "$identity" --timestamp=none --generate-entitlement-der --entitlements "$tmp/entitlements.plist" "$app"
codesign --verify --deep --strict --verbose=2 "$app"
echo "Install: xcrun devicectl device install app --device DEVICE_ID \"$app\""
echo "Launch:  xcrun devicectl device process launch --device DEVICE_ID $bundle"
