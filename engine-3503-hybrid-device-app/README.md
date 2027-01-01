# Diagnostic unsigned iPhoneOS Flutter app (3.50.3 hybrid, typed Shader v2)
This is a research artifact: Flutter.framework was linked on Linux from the corrected source profile, with only the original Translation object compiled on macOS. The native Runner was newly compiled and strictly re-linked on Linux against that exact framework, with byte-for-byte identity pinned to the previous diagnostic Runner; App.framework was source-generated from the exact same Flutter/Dart revision by the earlier two independent Linux runners. The embedded original Dart program is an interactive text/counter and bundled asset test. No stock Flutter.framework or copied prior Runner is used. This version includes the actual newly linked corrected Entity (57), Modern (5), and Framebuffer (2) generated shader groups, with all 81 typed buffer arguments verified from original field layouts.
 
**Not production or proven to launch.** The native build and package gates are structural and strict-link checks, not device runtime checks. Apple system ABI, Swift bridge behavior, engine initialization, shader/GPU runtime, code signing and app-store eligibility remain unproven. The prior baseline had real typed-pointer ABI size mismatches; this version contains all three revised source-generated shader MTLBs (exact bytes verified inside the actual linked framework). The correction removes the observed ABI issue, not all possible runtime issues; independent strict translator and CPU probes are bounded evidence, not Apple Metal GPU execution. The executable may exit or show a blank screen. A physical device is required to determine the next blocker. Do not distribute as a release framework.

## On your Mac
1. Download the Actions artifact, unzip in a local folder, then `shasum -a 256 -c SHA256SUMS`. Extract `tar -xzf HybridFlutter.app.tar.gz` (preserves executable modes). The unsigned IPA is a convenience archive, not directly installable. The original unsigned checksums change after signing; retain a clean copy.
2. Use Xcode compatible with your iPhone OS, connect and trust the device, enable Developer Mode. Select/create a development provisioning profile covering your own registered bundle ID and the actual iPhone UDID. Keep the profile and signing certificate on your Mac. `security find-identity -v -p codesigning` lists local identities.
3. Run `bash sign-device-app.sh ./HybridFlutter.app "/path/development.mobileprovision" "Apple Development: YOUR NAME (TEAMID)" your.registered.bundle.id`. The helper checks the profile, signs both nested frameworks and the app, then verifies signatures.
4. `xcrun devicectl list devices`, then `xcrun devicectl device install app --device DEVICE_ID ./HybridFlutter.app`. To launch and retain runtime output: `xcrun devicectl device process launch --device DEVICE_ID --console your.registered.bundle.id`.
5. Test initial frame, displayed asset text, counter increment on tap and return after background/foreground. Report each separately, including OS version and any device crash report/log (redact private information). If launch fails, retain exact error and crash stack. The proof JSON records the exact native files, provider contracts and hashes to enable targeted diagnosis.

## Keep v1 and v2 separate for diagnosis
Use a distinct valid registered development bundle identifier for each signed test if you want both apps on the same phone; otherwise using the same bundle identifier replaces the earlier app. The unsigned framework and app proof JSON preserve exact candidate SHA and shader payload hashes. After signing, bytes can change due to normal code signatures; save signed hashes and metadata separately:

```sh
shasum -a 256 HybridFlutter.app/Runner HybridFlutter.app/Frameworks/Flutter.framework/Flutter HybridFlutter.app/Frameworks/App.framework/App
codesign --verify --deep --strict --verbose=2 HybridFlutter.app
codesign -d --verbose=4 HybridFlutter.app
for f in HybridFlutter.app/Runner HybridFlutter.app/Frameworks/Flutter.framework/Flutter HybridFlutter.app/Frameworks/App.framework/App; do xcrun vtool -show-build "$f"; done
```

The app is unsigned and is not a production or App Store-ready build. Never upload your private signing material or provisioning profile to the public repository. If native start succeeds but the Flutter frame does not, capture the actual device console/crash output and report that separately from asset and counter interaction.
