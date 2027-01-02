# Local iPhone acceptance: use PRODUCT r2 candidates, retain r1 as historical controls

## 3.50.3 pure Linux PRODUCT Native r2 — published 2027-01-02 18:08 UTC+8

**Preferred current candidate**: all Engine objects were generated on Linux (zero Mac Engine objects), full strict link and separate AOT feature gates passed, all924/924 actual Xcode27.1 SDK provider/strength checks passed. Both IPA files remain unsigned. Actual iPhone first-frame/Metal/runtime/Translation UI are not established. The source-derived controller is not stock; strong-import availability on earlier OS is not proven. Compare Hybrid r2 below if diagnosing a real failure.

### Ordinary pure-Linux app (test first)

[Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-product-device-app-r2) · [IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-product-device-app-r2/PureLinuxFlutter-PRODUCT-native-unsigned.ipa) · [matching signing helper](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-product-device-app-r2/sign-device-app.sh) · [README](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-product-device-app-r2/README-RELEASE.md).

In a fresh directory manually verify the selected Apple Development certificate and actual iPhone UDID are covered by a valid development profile as described below. Only local credentials. Do not overwrite an important app or upload the profile/private keys.

```sh
printf '%s  %s\n' accc5d15eeee67b4d3293680905a44c7d1f52b48483d506877479d22d5a32ca6 PureLinuxFlutter-PRODUCT-native-unsigned.ipa | shasum -a 256 -c
printf '%s  %s\n' dff3bfa584c843bf108b51b705770a705961aa4118e684a04fe3a00d1dd3d71f sign-device-app.sh | shasum -a 256 -c
unzip PureLinuxFlutter-PRODUCT-native-unsigned.ipa -d probe
BUNDLE_ID='your.registered.pure.test.id'
PROFILE='/path/dev.mobileprovision'
CERT_SHA1='YOUR_40_HEX_LOCAL_DEVELOPMENT_IDENTITY'
DEVICE_ID='YOUR_DEVICECTL_DEVICE_ID'
bash sign-device-app.sh probe/Payload/HybridFlutter.app "$PROFILE" "$CERT_SHA1" "$BUNDLE_ID"
xcrun devicectl device install app --device "$DEVICE_ID" probe/Payload/HybridFlutter.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

Actual ordinary Runner UUID `4C4C4430-5555-3144-A124-F15AD6F2ADC9`, Flutter `4C4C44D7-5555-3144-A117-CBA8D10E189F`, App AOT `4E625F26-D364-571B-7FBF-2A7B99702B84`. First frame, fixture text, touch counter 0→2 and resume, actual Metal errors or crash logs. These are distinct from the older and Hybrid UUIDs.

### Optional independent pure-Linux Translation probe

[Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-product-translation-probe-r2) · [IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-product-translation-probe-r2/PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa) · [its own matching helper](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-product-translation-probe-r2/sign-device-app.sh) · [README](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-product-translation-probe-r2/README-RELEASE.md). Use separate directory and registered bundle ID. The same helper filename has a different checksum.

```sh
printf '%s  %s\n' be7f08566a3487eaf528c3b3f9c269a12f2db68d9581ad8eaf9e9cb9e748082c PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa | shasum -a 256 -c
printf '%s  %s\n' 33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb sign-device-app.sh | shasum -a 256 -c
unzip PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa -d translation-probe
BUNDLE_ID='your.registered.pure.translation.test.id'
PROFILE='/path/translation-dev.mobileprovision'
bash sign-device-app.sh translation-probe/Payload/HybridFlutter.app "$PROFILE" "$CERT_SHA1" "$BUNDLE_ID"
xcrun devicectl device install app --device "$DEVICE_ID" translation-probe/Payload/HybridFlutter.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

Same Runner/Flutter UUIDs, separate AOT `A2734A8F-718A-3382-37E8-050C6DC21B02`. Check real system sheet opening, actual dismiss and reopen, touch counter; a responsive counter does NOT prove host removal because stock disables host hit testing. Diagnostic containment/weak-release checks separate; actual translation language availability/conversion and iPad anchor/selected-text geometry separate. Stock Dart default menu does not map Translate; do not treat its absence as regression. Physical results not yet recorded.

**2027-01-02 13:42 UTC+8 — 3.47.9 corrected PRODUCT r2 is ready for local signing and physical acceptance.** [Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-product-device-app-r2), [unsigned IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-product-device-app-r2/OldFlutterEngineProbe-product-unsigned-r2.ipa), [signing helper](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-product-device-app-r2/sign-old3479-product-device-app.sh), [README](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-product-device-app-r2/README-SIGN-AND-TEST.md). Verified publication, exact complete Framework strict link and full linked AOT default feature-path match. Only Flutter Engine executable changed compared to r1 IPA; Runner/App AOT are identical. No physical device or GPU result is claimed. The unsigned r2 package requires your development signing and a profile covering your certificate, bundle ID and iPhone. Do not use r1 for physical acceptance. 3.50.3 hybrid r1 remains blocked by its historical snapshot mismatch; a separate corrected r2 is now documented below.

### Current r2 test procedure (Mac/Xcode, your local credentials only)

Download the r2 IPA and helper into a new directory. Use a valid unexpired development provision with your registered test bundle ID and actual iPhone UDID. Enable Developer Mode and pair the iPhone; never upload a certificate, private key, signed app, device identifier or provisioning profile to the repository.

```sh
printf '%s  %s\n' 6d0c42942cf5c146dd082883d58f7c7ea717ddaaf6744f2efa0f024fb85c7351 OldFlutterEngineProbe-product-unsigned-r2.ipa | shasum -a 256 -c
printf '%s  %s\n' 0e12ce0b1a601808675358d6e3c681821fb1acf3c327817ecef3924e2a0c844e sign-old3479-product-device-app.sh | shasum -a 256 -c
security find-identity -v -p codesigning
xcrun devicectl list devices
BUNDLE_ID='your.registered.bundle.id'
PROFILE='/path/to/development.mobileprovision'
CERT_SHA1='YOUR_40_HEX_LOCAL_DEVELOPMENT_IDENTITY'
IPHONE_UDID='YOUR_PROVISIONED_IPHONE_UDID'
DEVICE_ID='YOUR_DEVICECTL_DEVICE_ID'
bash sign-old3479-product-device-app.sh OldFlutterEngineProbe-product-unsigned-r2.ipa "$PROFILE" "$CERT_SHA1" ./signed-product "$BUNDLE_ID" "$IPHONE_UDID"
xcrun devicectl device install app --device "$DEVICE_ID" ./signed-product/Payload/OldFlutterEngineProbe.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

The helper requires an output directory that does not exist, validates exact IPA/Runner/Engine/App AOT hashes, certificate and provision, and signs nested frameworks before the app. Record actual process startup and first Flutter frame: **Flutter 3.47.9**, **Linux-built iOS Engine**, dark background and rounded blue-purple-orange gradient. Confirm asset text `Flutter 3.47.9 Linux-built Engine: exact old release asset.`, tap counter 0→2 and background/foreground (counter persists if process survives). Record Metal library/pipeline errors and real rendering behavior; collect exact version/model and sanitized crash/console logs on failure. No App Store submission or production use. If first frame fails, the separate optional same-pin official Framework control below can isolate whether failure belongs to the experimental Engine. It is not a prerequisite or a publishable stock asset.

## 3.50.3 Hybrid PRODUCT Native r2 — published 2027-01-02 14:44 UTC+8

Choose the ordinary app for first-frame/assets/counter/resume/Metal testing. The independent Translation app is optional and tests the real Mac-compiled Translation feature within this otherwise Linux-built Hybrid. Both unsigned r2 candidates passed their **own** exact full AOT feature-path diagnostic. Strong-provider static SDK checks were 966/967: the only unconfirmed strong import is the shared official CGFloat metadata descriptor from libswiftCoreGraphics; actual source driver at min15 emits weak old-provider, at min27 strong libswiftCoreFoundation. No fake alias/weakening, no physical runtime result yet. The current old r1 is historical and statically incompatible. Use the corrected r2 only.

### Ordinary 3.50.3 Hybrid r2

[Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-hybrid-product-device-app-r2) · [IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-product-device-app-r2/HybridFlutter-PRODUCT-native-hybrid-unsigned.ipa) · [matching signing helper](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-product-device-app-r2/sign-device-app.sh) · [README](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-product-device-app-r2/README-RELEASE.md).

In a fresh directory with the matching tag's IPA and helper, use the exact user-controlled signing credentials. Manually verify that certificate and actual device UDID are in its valid profile per the preflight in the historical section below (the helper does not itself independently verify the precise selected cert/UDID). Use a registered bundle ID, not the example unless actually registered. No signing profile/key uploaded. 

```sh
printf '%s  %s\n' 7dbdfc58177b7d2ed3935cb3e137e4e34e33703c42167c3c7c30e79aae49e0fb HybridFlutter-PRODUCT-native-hybrid-unsigned.ipa | shasum -a 256 -c
printf '%s  %s\n' dff3bfa584c843bf108b51b705770a705961aa4118e684a04fe3a00d1dd3d71f sign-device-app.sh | shasum -a 256 -c
unzip HybridFlutter-PRODUCT-native-hybrid-unsigned.ipa -d probe
BUNDLE_ID='your.registered.hybrid.test.id'
PROFILE='/path/dev.mobileprovision'
CERT_SHA1='YOUR_40_HEX_LOCAL_DEVELOPMENT_IDENTITY'
DEVICE_ID='YOUR_DEVICECTL_DEVICE_ID'
bash sign-device-app.sh probe/Payload/HybridFlutter.app "$PROFILE" "$CERT_SHA1" "$BUNDLE_ID"
xcrun devicectl device install app --device "$DEVICE_ID" probe/Payload/HybridFlutter.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

Actual ordinary unsigned UUIDs: Runner `4C4C4430-5555-3144-A124-F15AD6F2ADC9`, Engine `4C4C44D0-5555-3144-A155-0D47C56C04DC`, App AOT `4E625F26-D364-571B-7FBF-2A7B99702B84`. First frame: Flutter built on Linux / iOS ARM64 release / device, bundled fixture text, counter 0→2 and resume; native/GPU logs if failure.

### Optional separate Translation-specific r2

[Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-hybrid-product-translation-probe-r2) · [IPA](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-product-translation-probe-r2/HybridTranslationProbe-PRODUCT-native-hybrid-unsigned.ipa) · [its own signing helper](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-product-translation-probe-r2/sign-device-app.sh) · [README](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-product-translation-probe-r2/README-RELEASE.md).

Download in a **separate directory**; both releases use a helper named sign-device-app.sh with different SHA-256. Use a different registered test bundle ID and matching development profile/device, manually verify certificate and UDID coverage. Do not reuse ordinary helper or overwrite a useful app.

```sh
printf '%s  %s\n' 99757ce6b0e31f684cf4b4e1807b776cc99792463fa84975cc180a1e5ef5bb5f HybridTranslationProbe-PRODUCT-native-hybrid-unsigned.ipa | shasum -a 256 -c
printf '%s  %s\n' 33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb sign-device-app.sh | shasum -a 256 -c
unzip HybridTranslationProbe-PRODUCT-native-hybrid-unsigned.ipa -d translation-probe
BUNDLE_ID='your.registered.translation.test.id'
PROFILE='/path/translation-dev.mobileprovision'
bash sign-device-app.sh translation-probe/Payload/HybridFlutter.app "$PROFILE" "$CERT_SHA1" "$BUNDLE_ID"
xcrun devicectl device install app --device "$DEVICE_ID" translation-probe/Payload/HybridFlutter.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

Actual UUIDs: Runner and Flutter same as ordinary above; separate App AOT `A2734A8F-718A-3382-37E8-050C6DC21B02`. Verify real system translation sheet opens, closing returns control, reopen succeeds, taps/counter remain responsive; negative empty-string behavior separately. Actual language availability/network model download and translation content are separate from sheet/callback behavior; iPad popover requires separate physical device. No third install required from ordinary test.

---

## Historical r1 controls and prior procedure (not current acceptance instructions)

**2027-01-02 12:22 UTC+8 — IMPORTANT static acceptance correction:** [official-vs-lab differential audit](docs/engine-comparison/README.md) directly compared both published Frameworks against exact version-matched official ARM64 iPhoneOS release and UUID-matched dSYM. Both existing IPA controls statically FAIL the Dart snapshot configuration check: actual ARM64 FeaturesString instructions load `release` and call AddString while actual App AOT snapshots require `product` ([3.47.9 proof](docs/engine-comparison/3.47.9/methods/snapshot-mode.json), [3.50.3 proof](docs/engine-comparison/3.50.3/methods/snapshot-mode.json)). Existing Frameworks are strict-link successes but not runtime-ready; defer signing/physical tests until corrected PRODUCT candidates. Both also contain a measured MTLB framing divergence (130/130 old,128/128 current shader metadata record length words; extra ENDT), both corrected source-derived framing-only strict relinks subsequently succeeded, but neither resolves the PRODUCT mismatch or supplies a corrected IPA. Original artifacts/notes are unchanged as historical controls; no physical failure observed. Current pure-Linux Translation ABI remains separate.

Updated 2027-01-02 (UTC+8). This is a documentation correction and local procedure, not a new Engine build or verified iPhone result. Preserve the original unsigned files and their published checksums. The published signing readmes are historical immutable attachments; use this page as the current guide instead of an expiring Actions ZIP.

## 1. Historical controls only — do not sign/install for acceptance

| Candidate | Intended test | Original IPA SHA-256 |
|---|---|---|
| [3.47.9 pure Linux r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-device-app-r1) | First frame, asset, input, GPU; complete selected source profile built on Linux | `95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4` |
| [3.50.3 hybrid v3 r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-hybrid-device-app-r1) | Current Engine with one actual Mac-compiled Translation TU; not pure Linux | `229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346` |

The links below identify immutable historical controls for reproducibility only. **Do not execute the r1 signing/install commands as device acceptance.** Wait for a coherent PRODUCT Framework and matching AOT IPA passing the exact snapshot feature gate. Do not mix versions or overwrite the clean IPA. The r1 assets remain byte-identical; no signing secrets are included.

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

## 3. Historical old 3.47.9 signing recipe (do not run against r1 for acceptance)

Use a fresh output directory; the helper refuses to overwrite it. Keep exactly the same `BUNDLE_ID` from signing through launch. It can be the default `com.example.ioscilinuxlab.old3479` only if your own profile covers it.

```sh
printf '%s  %s\n' 95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4 OldFlutterEngineProbe-unsigned.ipa | shasum -a 256 -c
bash sign-old3479-device-app.sh OldFlutterEngineProbe-unsigned.ipa "$PROFILE" "$CERT_SHA1" signed-old3479 "$BUNDLE_ID" "$IPHONE_UDID"
xcrun devicectl device install app --device "$DEVICE_ID" signed-old3479/Payload/OldFlutterEngineProbe.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

The helper also prints the actual signed bundle ID and corresponding install/launch commands. A custom bundle ID must **not** be followed by launching the original default ID, which can create a misleading failure or launch the wrong app. Verify the unsigned IPA first; signatures alter the file bytes normally.

## 4. Historical 3.50.3 hybrid signing recipe (do not run against r1 for acceptance)

Choose a separate covered test bundle ID, profile, and fresh output directory. The hybrid helper modifies the extracted app in place, not its original IPA. Use the same chosen bundle ID for the launch.

```sh
printf '%s  %s\n' 229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346 HybridFlutter-unsigned.ipa | shasum -a 256 -c
unzip -q HybridFlutter-unsigned.ipa -d unsigned-hybrid-v3
bash sign-device-app.sh unsigned-hybrid-v3/Payload/HybridFlutter.app "$PROFILE" "$CERT_SHA1" "$BUNDLE_ID"
xcrun devicectl device install app --device "$DEVICE_ID" unsigned-hybrid-v3/Payload/HybridFlutter.app
xcrun devicectl device process launch --device "$DEVICE_ID" --console "$BUNDLE_ID"
```

## 5. Separate acceptance gates

After a corrected PRODUCT candidate is published and has passed the exact static gate, record (1) checksum, (2) development signing and installation, (3) actual native launch/crash, (4) candidate-specific first visible Flutter frame, (5) bundled asset content, (6) tap counter, (7) background/foreground resume, and (8) observed Metal rendering or shader/pipeline errors. For the two published r1 IPAs, the first-frame expectations are different:

| Candidate | First visible screen | Exact successful asset text | Interaction |
|---|---|---|---|
| [3.47.9 pure Linux r1 source](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/6697b84e792f511c0a95dcf1ad262796a919116e/engine-3479-device-app/app/lib/main.dart) | `Flutter 3.47.9`, `Linux-built iOS Engine`; dark background and rounded blue–purple–orange gradient | `Flutter 3.47.9 Linux-built Engine: exact old release asset.` | Tap the `Tap counter: 0` box twice; expect `Tap counter: 2`. |
| [3.50.3 hybrid v3 r1 source](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/354daed1b31bb0edaa13691742cb11054ad99606/engine-3503-hybrid-device-app/main.dart) | `Flutter built on Linux`, `iOS ARM64 release / device`; dark-blue background and solid blue button. **There is no gradient in this app.** | `Asset loaded: Original fixture for the Linux Flutter iOS compatibility lab.` | Tap `Tap to increment` twice; expect `Counter: 2`. |

Background/foreground each app, then confirm the screen returns and the counter remains at 2 when the same app process survives. Record an unexpected restart or termination separately. A screenshot after two taps and resume is useful; record the phone model/OS and redact private information in any failure logs. These are independent smoke tests with different Engine/Dart versions, AOT, scenes and assets, not a controlled shader comparison. The old visible gradient exercises that scene only, not all Metal pipelines. The hybrid r1 app has no explicit Translation invocation; its counter/asset test does not test Translation. Use a separate feature-specific test if needed.

Only if actual rendering or shader-load evidence needs isolation, the [standalone Engine/GPU verifier Release](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-device-verifier-r1) provides a separate native app (no Flutter.framework) with a Metal compute positive control and actual buffer readback, runtime compilation of a source vertex shader, and separate historical Scion library/function admission. It is not a required third install, and a Scion rejection applies to that particular historical candidate rather than the libraries embedded in the two Flutter apps. Likewise, a positive control alone does not prove Flutter rendering. A successful install or SDK link is not evidence of first frame, GPU or all Swift behavior. The lab has not yet confirmed a real device runtime.

The older attachment readmes refer to transient Actions staging or hardcoded sample IDs; the Release downloads and commands above supersede those instructions without modifying any r1 asset, tag or hash.

## 6. If a physical device crashes: match each exact binary image

**Current r2 actual unsigned IPA readback (2027-01-02):** exact 6,417,266-byte IPA SHA-256 `6d0c42942cf5c146dd082883d58f7c7ea717ddaaf6744f2efa0f024fb85c7351`, ZIP CRC and actual single LC_UUID per ARM64 Mach-O independently verified. The Runner and App are byte-identical to r1 before signing; the new Engine has a distinct UUID.

| Candidate | Image inside app bundle | UUID |
|---|---|---|
| 3.47.9 pure Linux PRODUCT r2 | `Runner` | `4C4C4487-5555-3144-A134-B5783258752A` |
| 3.47.9 pure Linux PRODUCT r2 | `Frameworks/Flutter.framework/Flutter` | `4C4C442F-5555-3144-A1B1-E7A85333DCC8` |
| 3.47.9 pure Linux PRODUCT r2 | `Frameworks/App.framework/App` | `FB62D0B6-EB32-8FDC-34DB-14A231C31947` |

### Optional same-pin official Framework control — only if needed

The r2 helper intentionally rejects modified IPA/Engine bytes before signing; **never bypass or loosen its integrity gate**. If a first-frame failure needs isolation, start with the unchanged r2 IPA and legitimate profile using the normal helper. Work on a separate local copy of its signed `.app`, capture the app's entitlements before making changes, and replace the entire Flutter.framework in the copy only with a locally obtained and independently SHA/UUID-verified **same-pin** official device ARM64 framework (Flutter 3.47.9 Engine `89c39edfdfae2949f6806e4a315c0c08522238b7`; verify original archive and member hashes in the version comparison config). Do not mix versions, copy simulator/extension-safe Frameworks, remove required resources, upload the stock binary, or alter historical Releases. Preserve Runner/App original pre-sign hashes and the same local registered bundle ID, profile, certificate and target device; do not share a signed app or its entitlements. Re-sign the replacement framework using the same local development identity, re-sign the parent app using the saved entitlements, and run `codesign --verify --deep --strict --verbose=2` before installing. Record official control hash/UUID separately and test sequentially; it will replace the same test bundle on-device. It is not a Linux-produced candidate and does not prove Linux Engine behavior.

### Historical r1 UUIDs (for old crash receipts only)

The published unsigned IPAs were independently downloaded again on 2027-01-02; both SHA-256 checks in Section 1 and both ZIP CRC checks passed. Parsed their actual 64-bit Mach-O load commands: all six images are arm64, with the following `LC_UUID` values. These identify the original unsigned release images, not a new build or a symbol archive.

| Candidate | Image inside app bundle | UUID |
|---|---|---|
| 3.47.9 pure Linux r1 | `Runner` | `4C4C4487-5555-3144-A134-B5783258752A` |
| 3.47.9 pure Linux r1 | `Frameworks/Flutter.framework/Flutter` | `4C4C443D-5555-3144-A18B-561336E3EAC2` |
| 3.47.9 pure Linux r1 | `Frameworks/App.framework/App` | `FB62D0B6-EB32-8FDC-34DB-14A231C31947` |
| 3.50.3 hybrid v3 r1 | `Runner` | `4C4C4430-5555-3144-A124-F15AD6F2ADC9` |
| 3.50.3 hybrid v3 r1 | `Frameworks/Flutter.framework/Flutter` | `4C4C4484-5555-3144-A113-2E94AF641BE8` |
| 3.50.3 hybrid v3 r1 | `Frameworks/App.framework/App` | `4E625F26-D364-571B-7FBF-2A7B99702B84` |

Retain the exact signed app locally. On the Mac, set `APP` to its extracted bundle path and verify each actual image with:

```sh
for image in Runner Frameworks/Flutter.framework/Flutter Frameworks/App.framework/App; do
  xcrun dwarfdump --uuid "$APP/$image"
done
```

If a launch/render failure produces an `.ips`, preserve the redacted report, candidate tag, stage of failure, OS and device model. For each relevant frame, record its `imageIndex` and `imageOffset`, plus the corresponding entry's UUID, architecture and load base from `usedImages`; do not match every frame against Runner. For a matching local binary or dSYM, check UUID and architecture before symbolication. A link map or matching binary may permit function-level diagnosis, while source-line resolution requires appropriate debug information. See Apple's [symbolication guidance](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/) and [JSON crash report format](https://developer.apple.com/documentation/xcode/interpreting-the-json-format-of-a-crash-report).

The older Release-only native relink [run 53189283791](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53189283791) changed the Engine UUID solely by changing 1,798 N_OSO debug object paths and derived metadata, despite identical measured code/data. Do not use a replay or LTO dSYM for the original r1 IPA based on a matching version or code hash alone. No matching complete dSYM bundle has been verified for either published IPA. No crash or physical-device test has yet been observed.
