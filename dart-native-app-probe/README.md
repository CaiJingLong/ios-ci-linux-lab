# Native Dart source VM acceptance probe (experimental)

This experiment **does not contain Flutter.framework**. The actual Dart AOT runtime target and native object closure were compiled from the pinned Flutter/Dart source on Linux. The standalone Dart AOT test program uses the matching Dart 3.14.3 and is expected to return the integer 42 when the actual source VM executes it.

The final **local Xcode link** below is a separate fallback using the user's legitimate installed Xcode device SDK and libc++. It is not a claim that the Linux-only final link succeeded; the local link may expose ABI or missing-symbol errors. The native VM has not run on a physical device. This path lets a maintainer test the Linux-produced native objects without recompiling their sources on a macOS runner.

## Download the three exact artifacts

Use the x86 Linux variants together:

1. [534/534 genuine ARM64 iPhoneOS Mach-O objects](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52682043679/artifacts/18212677178) — unzip to `native`. The inner `dart-aot-native-device-objects.tar.gz` SHA256 is `3111ac55a24a5107cd31e1f57610ce8c8dc8a2ddfbbc94ee726b959e3332ad62`.
2. [Pure Dart snapshot](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52679836358/artifacts/18210079314) — unzip to `snapshot`. `PureDartSnapshot` SHA256 is `1092f739338eb6ce958c73da1892b8f77a14653e7d4dad55a4671414b0e64d8e`.
3. [Linux-built app shell and actual Dart API consumer objects](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52682485396/artifacts/18211284110) — unzip to `shell`.

Both Linux architectures independently passed equivalent artifacts. Minimum device deployment target is iOS 15.0, not a simulator. Do not copy any Apple SDK or signing material into this public repository.

## Link-only test on your Mac

From the directory containing the three extracted folders:

```bash
shasum -a 256 native/dart-aot-native-device-objects.tar.gz snapshot/PureDartSnapshot
(cd shell && shasum -a 256 -c SHA256SUMS)
bash shell/link-dart-probe-on-mac.sh \
  native/dart-aot-native-device-objects.tar.gz \
  shell snapshot/PureDartSnapshot NativeDartProbe.app
```

The link script checks every native object SHA, uses the actual installed iPhoneOS SDK and default system libc++, and performs an ordinary fully resolved link. No undefined-symbol workaround is enabled. If the link fails, send the `NativeDartProbe.app.link.log` (no credentials); the result is a real link blocker.

Only if link succeeds:

```bash
security find-identity -v -p codesigning
xcrun devicectl list devices
bash shell/sign-dart-probe.sh NativeDartProbe.app \
  /path/to/development.mobileprovision \
  'Apple Development: YOUR NAME (TEAM)' your.registered.bundle.id
xcrun devicectl device install app --device DEVICE_ID NativeDartProbe.app
xcrun devicectl device process launch --device DEVICE_ID your.registered.bundle.id
```

Use an ordinary development provisioning profile covering the iPhone, enable Developer Mode, pair/unlock the device, and use a registered bundle identifier. The signing helper checks the profile and signs the snapshot framework before the app.

A passing device screen must explicitly say `PASS: source VM returned 42 and cleaned up` with result status 0; a successful link/installation alone does not count. If the app fails or crashes, send a screenshot and device console/crash log. The VM API error stage is printed to the console. There is no prebuilt official Flutter engine in this acceptance probe.
