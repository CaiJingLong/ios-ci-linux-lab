# OldFlutterEngineProbe PRODUCT corrected, unsigned iPhone research IPA

This IPA is intentionally unsigned for deployment. Only its Flutter.framework/Flutter executable was replaced by the exact coherent PRODUCT native candidate. The original Runner, App AOT snapshot and assets remain byte-identical, and all four actual Runner Flutter framework imports are exported by the new engine. A bounded actual linked ARM64 feature-function diagnostic matched all ten App AOT feature tokens. No real device/GPU/runtime or new Apple SDK test yet.

On your Mac, obtain an Apple Development identity and valid development mobileprovision profile covering your actual iPhone 16 and registered bundle ID. Use the exact hash-checking helper:

```bash
security find-identity -v -p codesigning
xcrun devicectl list devices
BUNDLE_ID='your.registered.bundle.id'
bash sign-old3479-product-device-app.sh OldFlutterEngineProbe-product-unsigned-r2.ipa development.mobileprovision CERT_SHA1 ./signed-product "$BUNDLE_ID" IPHONE_UDID
xcrun devicectl device install app --device DEVICE_ID ./signed-product/Payload/OldFlutterEngineProbe.app
xcrun devicectl device process launch --device DEVICE_ID --console "$BUNDLE_ID"
```

Select your actual certificate SHA1, registered bundle ID and iPhone identifiers. The helper validates IPA and native code identity, validates certificate/profile/device coverage and signs nested frameworks and then the app. Keep the original unsigned IPA. Test native startup, Flutter first frame, bundled asset text, interactive counter, background/resume, actual Metal/GPU output and capture launch/crash log; report each independently. A successful static/diagnostic feature gate is not a proof that all physical code paths work. Do not use this research build for production or App Store distribution.
