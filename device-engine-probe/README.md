# Standalone source-engine verifier for iPhone 16 / iOS 27.0.1

This Linux-built native iPhoneOS ARM64 app intentionally has **no prebuilt Flutter.framework**. It embeds an actual source-built FlutterHourFormat component from engine revision `95122026668d749d712dbdb069255e7385e5029f`, plus one paired source-derived MSL / Scion MTLB from the same source commit. System code is resolved on the actual device using public ABI import metadata. Linux CI proves compilation and package architecture only. It cannot run iPhone UI, Metal or Foundation.

1. Download and unzip the Actions artifact. Verify `shasum -a 256 -c SHA256SUMS` in that directory.
2. Extract `.app` from `EngineSourceProbe.app.tar.gz` with `tar -xzf EngineSourceProbe.app.tar.gz`.
3. On your Mac, use a valid Apple Development signing identity and development provisioning profile, registered bundle ID, and iPhone UDID. The device must be paired and have Developer Mode enabled. No keys or profiles go into GitHub:
   ```sh
   bash sign-engine-source-probe.sh ./EngineSourceProbe.app /path/development.mobileprovision 'Apple Development: ...' your.registered.bundle.id
   xcrun devicectl list devices
   xcrun devicectl device install app --device DEVICE_ID ./EngineSourceProbe.app
   xcrun devicectl device process launch --device DEVICE_ID your.registered.bundle.id
   ```
   Do not install the unsigned IPA directly.
4. Open Engine Probe. It displays actual device/OS, real load/class-method result for FlutterHourFormat, the independent MSL compute positive control (including an actual GPU buffer value), Apple Metal runtime compilation of `solid_fill.vert` MSL, and actual Scion MTLB load/function comparison. Copy its selectable text or send a screenshot. A rejected candidate is a real failure for that candidate on that device. If the app fails to launch, provide device crash diagnostics; do not infer an engine component passed.
5. Optional repeat: switch iPhone Settings → General → Date & Time → 24-Hour Time, terminate/relaunch this app, compare the two actual results. It compares `FlutterHourFormat.isAlwaysUse24HourFormat` to the same public current-locale Foundation setting independently; the setting may be affected by region.

Loading a Scion MTLB and creating function objects does not prove the candidate renders correct pixels; the positive control is independent. This app does NOT verify full Impeller rendering, Flutter.framework, Dart runtime, or App Store compatibility. No Apple SDK, Apple sign service, macOS runner or fake system implementation in Linux CI.
