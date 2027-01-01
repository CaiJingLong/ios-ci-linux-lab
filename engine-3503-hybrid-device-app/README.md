# Optional iPhoneOS graphics probe (Flutter 3.50.3 hybrid typed Shader v2)

This diagnostic APP keeps the exact **same** previously delivered v2 engine binary (SHA256 a7695fc2d035c63f936609b28cc5e7f1e072daefa9850bc61f32cb1f8491b90a) and byte-identical native Runner, but compiles a new Dart AOT program from source using Linux and the exact same pinned Flutter/Dart engine snapshot compiler. No stock engine is copied. This is **separate** from the earlier first-test app. Do not replace the first test until its result is recorded.

The new app intentionally tests:
- **Diagonal 1025-stop gradient** on an irregular convex path (not a simple rectangle). Pinned engine source routes this pattern away from horizontal/vertical fast gradients and toward LinearGradientSSBOFill when the Metal device reports SSBO capability. Expected continuous colors: red → yellow → green → blue → violet. Tap the repaint button to reverse gradient; colors should reverse with no missing areas. The end point is inside the polygon, so high stop indices are visible.
- **Color Dodge and Screen blends** over an opaque blue-gray background in fixed clipped isolated bounds. Both inner patches should be brighter than the destination. Reference solid swatches beneath use approximate CPU per-channel opaque blend values (#818092 and #A08890). Compare by eye, not strict pixel equality: color management, half precision and device output can differ. The pinned real engine chooses framebuffer blend on supported Metal (Apple2 family), otherwise separate advanced texture blend pipeline; the app cannot prove the runtime path until tested.
- Visible asset label, tap/repaint, foreground/background.

**Unsigned diagnostic, not App Store or production-ready.** Static source/ABI/strict link evidence is not physical device launch, Apple GPU pipeline, exact color or runtime proof. The hybrid framework still includes Mac-compiled Translation only and other explicit source profiles; no Apple SDK on Linux. If app crashes or goes black, capture actual device console/crash report. Do not claim a path from visual appearance alone.

## On your Mac
1. Unzip the Actions artifact and run `shasum -a 256 -c SHA256SUMS`. `tar -xzf HybridShaderProbe.app.tar.gz` preserves executable modes. The unsigned IPA is convenience only, not directly installable.
2. Use a development provisioning profile covering your iPhone UDID and your own registered bundle ID; choose a distinct valid bundle ID if keeping first-test APP installed.
3. `bash sign-device-app.sh ./HybridShaderProbe.app "/path/development.mobileprovision" "Apple Development: YOUR NAME (TEAMID)" your.registered.probe.bundle.id`.
4. `xcrun devicectl list devices`; `xcrun devicectl device install app --device DEVICE_ID ./HybridShaderProbe.app`; `xcrun devicectl device process launch --device DEVICE_ID --console your.registered.probe.bundle.id`.
5. Record native launch, first Flutter frame, gradient colors/reversal, both blend regions, asset, tap, background/foreground separately. After signing, hashes can change normally; preserve original unsigned receipt. Use `codesign --verify --deep --strict --verbose=2 HybridShaderProbe.app` and keep signing materials private.

`graphics-source-paths.json` records the exact pinned public source blobs and intended path, while `unsigned-hybrid-device-app-proof.json` describes final engine, native Runner, new Dart AOT and archives. Neither claims physical GPU validation.
