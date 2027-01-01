#!/usr/bin/env bash
# Local Mac only. For this exact diagnostic IPA, not production distribution.
set -euo pipefail
if [ "$#" -lt 4 ] || [ "$#" -gt 6 ]; then
  echo "Usage: bash sign-old3479-device-app.sh IPA DEVELOPMENT.mobileprovision CERT_SHA1 NEW_OUTPUT_DIR [REGISTERED_BUNDLE_ID] [PROVISIONED_IPHONE_UDID]" >&2
  exit 2
fi
ipa="$1"; profile="$2"; identity="$3"; output="$4"
bundle="${5:-com.example.ioscilinuxlab.old3479}"; udid="${6:-}"
test "$(uname -s)" = Darwin
test -f "$ipa"; test -f "$profile"; test ! -e "$output"
printf '%s  %s\n' 95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4 "$ipa" | shasum -a 256 -c
[[ "$identity" =~ ^[[:xdigit:]]{40}$ ]] || { echo 'Use the 40-character SHA1 of an Apple Development identity from security find-identity -v -p codesigning' >&2; exit 2; }
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
security cms -D -i "$profile" > "$tmp/profile.plist"
python3 - "$tmp/profile.plist" "$tmp/entitlements.plist" "$bundle" "$identity" "$udid" <<'PY'
import datetime,hashlib,plistlib,re,sys
profile=plistlib.load(open(sys.argv[1],'rb')); out,bundle,identity,udid=sys.argv[2:]
assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*',bundle), 'Invalid registered bundle ID'
assert profile.get('ProvisionedDevices'), 'Development profile must include target iPhone'
if udid: assert udid.lower() in {u.lower() for u in profile['ProvisionedDevices']}, 'Target iPhone UDID not covered'
exp=profile['ExpirationDate']
if exp.tzinfo is None:exp=exp.replace(tzinfo=datetime.timezone.utc)
assert exp>datetime.datetime.now(datetime.timezone.utc), 'Profile expired'
assert identity.lower() in {hashlib.sha1(c).hexdigest() for c in profile['DeveloperCertificates']}, 'Selected development certificate not in profile'
ent=profile['Entitlements']; pattern=ent['application-identifier']
prefix=pattern.split('.',1)[0];actual=prefix+'.'+bundle
assert actual==pattern or (pattern.endswith('.*') and actual.startswith(pattern[:-1])), 'Bundle ID not covered'
assert ent.get('get-task-allow') is True, 'Use development provisioning profile'
assert ent.get('com.apple.developer.team-identifier'), 'Missing development team'
new={'application-identifier':actual,'com.apple.developer.team-identifier':ent['com.apple.developer.team-identifier'],'get-task-allow':True}
plistlib.dump(new,open(out,'wb'))
PY
mkdir "$output"; unzip -q "$ipa" -d "$output"
app="$output/Payload/OldFlutterEngineProbe.app"
test -x "$app/Runner"
printf '%s  %s\n' f6fc567eccdd51ef5fa8c28937e9210ab93d522429a609dc047c865611df1d19 "$app/Runner" | shasum -a 256 -c
printf '%s  %s\n' cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c "$app/Frameworks/Flutter.framework/Flutter" | shasum -a 256 -c
printf '%s  %s\n' 98b92e924ec6d850ab020fa0fbe716cb159ef02066478f55599d87c365662a38 "$app/Frameworks/App.framework/App" | shasum -a 256 -c
python3 - "$app/Info.plist" "$bundle" <<'PY'
import plistlib,sys
p=sys.argv[1]; m=plistlib.load(open(p,'rb'))
assert m['CFBundleIdentifier']=='com.example.ioscilinuxlab.old3479'
m['CFBundleIdentifier']=sys.argv[2];plistlib.dump(m,open(p,'wb'))
PY
cp "$profile" "$app/embedded.mobileprovision"
# Replaces Dart's intrinsic linker ad-hoc signature as well as signing
# the genuinely Linux-built Flutter.framework; sign the app last.
codesign --force --sign "$identity" --timestamp=none "$app/Frameworks/Flutter.framework"
codesign --force --sign "$identity" --timestamp=none "$app/Frameworks/App.framework"
codesign --force --sign "$identity" --timestamp=none --generate-entitlement-der --entitlements "$tmp/entitlements.plist" "$app"
codesign --verify --deep --strict --verbose=2 "$app"
printf 'Signed app: %s\nBundle ID: %s\n' "$app" "$bundle"
printf 'List device: xcrun devicectl list devices\n'
printf 'Install: xcrun devicectl device install app --device DEVICE_ID %q\n' "$app"
printf 'Launch: xcrun devicectl device process launch --device DEVICE_ID %q\n' "$bundle"
