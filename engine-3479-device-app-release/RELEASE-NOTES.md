# Flutter 3.47.9 experimental iOS device app (built on Linux)

This is a standalone **unsigned experimental IPA**, not an official Flutter release. It uses the actual Flutter 3.47.9 source-profile Engine linked on Linux (not a stock iOS framework), a matching Dart 3.13.7 source-built Linux cross-target gen_snapshot, newly compiled ARM64 iPhoneOS AOT, and a strict Linux-linked native Runner. No Apple SDK or macOS build of the target Engine/App was used. Static verification passed; physical iPhone launch, first frame, Metal GPU behavior, Dart dlsym and production/App Store eligibility still require testing. The App AOT carries its intrinsic linker ad-hoc signature, which is not Apple Development signing. The IPA has no provisioning profile.

## Download and verify

Download `OldFlutterEngineProbe-unsigned.ipa` directly (6,730,038 bytes, SHA256 `95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4`). `SHA256SUMS`, `APP-PROVENANCE.json`, `old-unsigned-device-app-proof.json`, the complete third-party notices and the local signing helper are separate small assets.

## On your Mac with Xcode

Use an Apple Development certificate you control and an unexpired development provisioning profile containing your actual iPhone UDID and your registered bundle ID. The default experimental identifier is `com.example.ioscilinuxlab.old3479`; if necessary create a registered identifier/profile for your team. Use a distinct ID to avoid overwriting another app. Never upload certificates/private keys or provisioning profiles. Enable Developer Mode, trust/connect the iPhone, and then:

```sh
shasum -a 256 OldFlutterEngineProbe-unsigned.ipa
security find-identity -v -p codesigning
xcrun devicectl list devices
bash sign-old3479-device-app.sh OldFlutterEngineProbe-unsigned.ipa /path/development.mobileprovision CERT_SHA1 signed-old3479 com.example.ioscilinuxlab.old3479 YOUR_IPHONE_UDID
xcrun devicectl device install app --device DEVICE_ID signed-old3479/Payload/OldFlutterEngineProbe.app
xcrun devicectl device process launch --device DEVICE_ID com.example.ioscilinuxlab.old3479
```

Replace the placeholders with your own certificate SHA-1, provisioning profile, and device information. The script verifies original file hashes, profile and certificate coverage, signs both frameworks then the app, and performs deep strict signature verification. It has been syntax-checked but not exercised with a real private signing key.

Test visible text, gradient, bundled asset loading, tap counter, background/resume; if it fails, capture device crash/console logs. Successful install alone is not successful Flutter Engine runtime. Source build provenance: [Engine package](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179891496), [old source compiler](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53180687544), [actual App AOT+assembly](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53183331544).

中文：这是纯 Linux 构建的 Flutter 3.47.9 实验性 iPhone App，不是可直接安装的已签名应用。下载 IPA 和签名脚本，在自己的 Mac 上用开发者证书及包含目标手机的 provisioning profile 签名后安装。真机首帧、GPU 及运行稳定性仍待验证。