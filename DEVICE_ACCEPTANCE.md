# Local iPhone acceptance: use the immutable r1 IPA releases

Updated 2027-01-02 (UTC+8). This is a documentation correction and local procedure, not a new Engine build or verified iPhone result. Preserve the original unsigned files and their published checksums. The published signing readmes are historical immutable attachments; use this page as the current guide instead of an expiring Actions ZIP.

## 1. Choose the exact candidate

| Candidate | Intended test | Original IPA SHA-256 |
|---|---|---|
| [3.47.9 pure Linux r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-device-app-r1) | First frame, asset, input, GPU; complete selected source profile built on Linux | `95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4` |
| [3.50.3 hybrid v3 r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-hybrid-device-app-r1) | Current Engine with one actual Mac-compiled Translation TU; not pure Linux | `229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346` |

Download the IPA and its matching signing script directly from the named Release. Do not mix versions or overwrite the clean IPA. The r1 assets remain byte-identical; no signing secrets are included.

- Old: [IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/OldFlutterEngineProbe-unsigned.ipa), [sign-old3479-device-app.sh](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/sign-old3479-device-app.sh).
- Hybrid: [IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-device-app-r1/HybridFlutter-unsigned.ipa), [sign-device-app.sh](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-device-app-r1/sign-device-app.sh).

## 2. Local development signing only

Use a Mac with an Xcode version supporting your actual iPhone OS, a valid Apple Development identity (including its local private key), a development profile covering that identity, your registered bundle ID and target iPhone UDID. Enable Developer Mode and trust/pair the phone. Pick distinct bundle IDs if keeping both candidates installed. A provisioning UDID is not necessarily the same identifier shown by devicectl: identify the same target device in Xcode/Device Hub and in devicectl separately.

If you do not have a development profile, Apple supports Xcode **Personal Team** for testing on your own device without a paid developer membership. Provisioning profiles expire after seven days, with limits on registered IDs and devices. See [Apple Developer account overview](https://developer.apple.com/help/account/basics/about-your-developer-account/) and [running on a physical device](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices).

Practical fallback to try locally: in Xcode create a disposable empty iOS App with no extra capabilities, assign your Personal Team, enable automatic signing, choose a unique test bundle ID and run it on the intended iPhone. Use its generated `embedded.mobileprovision` from the built .app and the matching local Apple Development identity for the corresponding probe below. The probe intentionally replaces that disposable app if the same bundle ID is used; do not use an important application's ID. This is a suggested way to obtain your own valid development profile; the laboratory has not exercised this sequence with a real private certificate or physical device. A Personal Team does not authorize App Store distribution. Renew and sign again after expiration. Do not upload profiles, private keys, UDIDs or personal credentials.

In the directory containing the chosen release downloads, set these local variables (replace placeholders before running):

```sh
BUNDLE_ID='your.registered.test.bundle.id'
PROFILE='/path/to/development.mobileprovision'
CERT_SHA1='YOUR_40_HEX_LOCAL_DEVELOPMENT_IDENTITY'
IPHONE_UDID='YOUR_PROVISIONED_IPHONE_UDID'
DEVICE_ID='YOUR_DEVICECTL_DEVICE_ID'
security find-identity -v -p codesigning
xcrun devicectl list devices
```

Check that the selected development certificate and actual iPhone are covered by the profile. The old helper performs both checks before signing. The hybrid helper confirms a development profile and bundle coverage, but does not itself independently check the precise device and certificate, so verify those locally first (no secret outputs):

```sh
security cms -D -i "$PROFILE" | python3 -c '
import hashlib, plistlib, sys
p = plistlib.loads(sys.stdin.buffer.read())
cert, udid = sys.argv[1:]
assert cert.lower() in {hashlib.sha1(c).hexdigest() for c in p["DeveloperCertificates"]}, "Certificate not covered"
assert udid.lower() in {d.lower() for d in p["ProvisionedDevices"]}, "Target iPhone not covered"
print("Development certificate and target iPhone coverage: OK")
' "$CERT_SHA1" "$IPHONE_UDID"
```

## 3. Old 3.47.9 pure-Linux test

Use a fresh output directory; the helper refuses to overwrite it. Keep exactly the same `BUNDLE_ID` from signing through launch. It can be the default `com.example.ioscilinuxlab.old3479` only if your own profile covers it.

```sh
printf '%s  %s\n' 95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4 OldFlutterEngineProbe-unsigned.ipa | shasum -a 256 -c
bash sign-old3479-device-app.sh OldFlutterEngineProbe-unsigned.ipa "$PROFILE" "$CERT_SHA1" signed-old3479 "$BUNDLE_ID" "$IPHONE_UDID"
xcrun devicectl device install app --device "$DEVICE_ID" signed-old3479/Payload/OldFlutterEngineProbe.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

The helper also prints the actual signed bundle ID and corresponding install/launch commands. A custom bundle ID must **not** be followed by launching the original default ID, which can create a misleading failure or launch the wrong app. Verify the unsigned IPA first; signatures alter the file bytes normally.

## 4. Current 3.50.3 hybrid test

Choose a separate covered test bundle ID, profile, and fresh output directory. The hybrid helper modifies the extracted app in place, not its original IPA. Use the same chosen bundle ID for the launch.

```sh
printf '%s  %s\n' 229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346 HybridFlutter-unsigned.ipa | shasum -a 256 -c
unzip -q HybridFlutter-unsigned.ipa -d unsigned-hybrid-v3
bash sign-device-app.sh unsigned-hybrid-v3/Payload/HybridFlutter.app "$PROFILE" "$CERT_SHA1" "$BUNDLE_ID"
xcrun devicectl device install app --device "$DEVICE_ID" unsigned-hybrid-v3/Payload/HybridFlutter.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

## 5. Separate acceptance gates

Record (1) checksum, (2) development signing and installation, (3) actual native launch/crash, (4) candidate-specific first visible Flutter frame, (5) bundled asset content, (6) tap counter, (7) background/foreground resume, and (8) observed Metal rendering or shader/pipeline errors. For the two published r1 IPAs, the first-frame expectations are different:

| Candidate | First visible screen | Exact successful asset text | Interaction |
|---|---|---|---|
| [3.47.9 pure Linux r1 source](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/6697b84e792f511c0a95dcf1ad262796a919116e/engine-3479-device-app/app/lib/main.dart) | `Flutter 3.47.9`, `Linux-built iOS Engine`; dark background and rounded blue–purple–orange gradient | `Flutter 3.47.9 Linux-built Engine: exact old release asset.` | Tap the `Tap counter: 0` box twice; expect `Tap counter: 2`. |
| [3.50.3 hybrid v3 r1 source](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/354daed1b31bb0edaa13691742cb11054ad99606/engine-3503-hybrid-device-app/main.dart) | `Flutter built on Linux`, `iOS ARM64 release / device`; dark-blue background and solid blue button. **There is no gradient in this app.** | `Asset loaded: Original fixture for the Linux Flutter iOS compatibility lab.` | Tap `Tap to increment` twice; expect `Counter: 2`. |

Background/foreground each app, then confirm the screen returns and the counter remains at 2 when the same app process survives. Record an unexpected restart or termination separately. A screenshot after two taps and resume is useful; record the phone model/OS and redact private information in any failure logs. These are independent smoke tests with different Engine/Dart versions, AOT, scenes and assets, not a controlled shader comparison. The old visible gradient exercises that scene only, not all Metal pipelines. The hybrid r1 app has no explicit Translation invocation; its counter/asset test does not test Translation. Use a separate feature-specific test if needed.

Only if actual rendering or shader-load evidence needs isolation, the [standalone Engine/GPU verifier Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-device-verifier-r1) provides a separate native app (no Flutter.framework) with a Metal compute positive control and actual buffer readback, runtime compilation of a source vertex shader, and separate historical Scion library/function admission. It is not a required third install, and a Scion rejection applies to that particular historical candidate rather than the libraries embedded in the two Flutter apps. Likewise, a positive control alone does not prove Flutter rendering. A successful install or SDK link is not evidence of first frame, GPU or all Swift behavior. The lab has not yet confirmed a real device runtime.

The older attachment readmes refer to transient Actions staging or hardcoded sample IDs; the Release downloads and commands above supersede those instructions without modifying any r1 asset, tag or hash.
