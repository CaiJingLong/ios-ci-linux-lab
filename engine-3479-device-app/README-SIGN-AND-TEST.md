# Local iPhone test for exact Flutter 3.47.9 Linux-built diagnostic app

Artifact: https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53183331544/artifacts/18419156435

Unzip the outer GitHub Actions ZIP. The exact payload `OldFlutterEngineProbe-unsigned.ipa` is 6,730,038 bytes, SHA-256 `95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4`. It is not yet signed for installation. A Dart AOT dylib linker ad-hoc signature is not developer signing. No Mac build of the Engine or target App was used.

On your Mac, select your Apple Development signing identity and an unexpired development provisioning profile covering the actual iPhone UDID and the desired registered bundle ID (default `com.example.ioscilinuxlab.old3479`). Do not upload the certificate/private key/profile anywhere. A distinct bundle ID avoids overwriting the other diagnostic app. If an existing profile covers another app, register a distinct bundle identifier/profile instead.

```sh
security find-identity -v -p codesigning
xcrun devicectl list devices
bash sign-old3479-device-app.sh OldFlutterEngineProbe-unsigned.ipa /path/to/development.mobileprovision CERT_SHA1 signed-old3479 com.example.ioscilinuxlab.old3479 YOUR_IPHONE_UDID
xcrun devicectl device install app --device DEVICE_ID signed-old3479/Payload/OldFlutterEngineProbe.app
xcrun devicectl device process launch --device DEVICE_ID com.example.ioscilinuxlab.old3479
```

Enable Developer Mode and trust/connect the phone as requested by Xcode. The helper verifies the original IPA and all three Mach-O hashes, profile/certificate/UDID and bundle coverage, signs frameworks inside-out and verifies all signatures. It was statically checked on Linux, not executed with a real Apple certificate. No signing credentials are embedded. Actual device runtime/GPU and older Mach-O dlsym behavior remain unverified. The probe tests text rendering, gradient, local asset, and tap counter; report display or crash details, not just install success.
