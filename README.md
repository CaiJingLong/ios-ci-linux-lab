# iOS CI Linux Lab

Independent research repository for iOS-compatible CI on GitHub-hosted Linux runners. This is not a production build or release pipeline.

The experiment reports runner capacity, compiles a small original Objective-C native image test as an iOS-simulator-targeted Mach-O using the open-source [isim](https://github.com/kolabs-dev/isim) SDK, and runs it headlessly under isim's own runtime. The checks are intended to catch real compile and behavioral failures without claiming Apple Xcode or Simulator equivalence.

- No Apple proprietary SDK, macOS image, provisioning profile, signing credential, or production project code.
- No macOS runner, remote Mac, or KVM is used for this experiment.
- The result is an independent compatibility check, not a substitute for Apple Xcode build, Apple Simulator, physical-device validation, signing or App Store publication.
- The Linux job runs on push to main and manual dispatch only, without secrets, and with a read-only token.
- Proof CI is deliberately omitted from this first experiment: actual tests run on every job.

## Success criteria

1. Linux host capability information is recorded.
2. The version-pinned isim release archive is verified against its recorded SHA-256 digest.
3. A fresh native Objective-C program compiles to a Mach-O executable targeting the iOS simulator.
4. The actual program runs successfully, checks Foundation Unicode-string behavior and CoreGraphics bitmap pixel values, and emits a unique success marker.

Future experiments should test Swift, SwiftPM, third-party native APIs, and a representative Flutter plugin separately. A green result here does not imply those work.

## Second experiment: SwiftUI Xcode-project smoke

Generate an Xcode-compatible project from isim's template and compile original SwiftUI and UIKit image code using Swift 6.2.4. Run an XCTest for a UIKit PNG round-trip and a headless XCUITest-style launch assertion. This also uses only the open-source compatibility SDK and Linux. Results are separate from the Objective-C smoke test.

## Third experiment: Flutter native-plugin compile and link

A small original Objective-C FlutterPlugin implements a method channel and uses UIKit image rendering. Compile and link the plugin against the official Flutter 3.50.4 simulator Flutter.framework (engine revision 9cd60c2018612c4602571f959abc20236181c996) and isim's self-authored SDK. This checks the actual native plugin API and Mach-O linking, but does not execute the Flutter engine, Dart code, CocoaPods, SwiftPM, or a full Flutter app. No Apple SDK or signing materials are downloaded or redistributed.

## Parallel Flutter probes

Separate workflows independently check the official Flutter Dart iOS debug asset bundle, native Runner compilation/linking, actual Flutter engine dynamic loading, and plugin compilation/linking. The header-layout adapter only forwards a missing split header to an existing isim umbrella header (no fake APIs). Failures are preserved as failures. A successful asset build alone or a linked Mach-O alone is not a running Flutter app. The individual results guide the later integrated .app experiment.

The first Flutter plugin attempt exposed a missing split UserNotifications header. A subsequent adapted attempt identified missing transitive CoreVideo declarations, legacy notification pointer names, extension-availability macro and sys/cdefs.h. The next header-only adapter forwards existing headers, declares opaque pointer names only, and supplies a matching Clang availability annotation. It does not implement the old notification APIs or claim runtime support. These are experimental, explicitly documented compatibility changes; actual engine loading is checked separately.

## Integrated debug app assembly

The original Flutter Dart app is compiled by the official Flutter 3.50.4 Linux CLI targeting iOS. The genuine native Runner and plugin are compiled and linked to the official Flutter simulator framework, with a debug App.framework marker and real kernel/assets. The resulting unsigned .app tarball is a Linux-built **experimental simulator bundle**, not an Apple SDK build or an App Store artifact. A build result does not imply that the engine can actually load or a screen can render. The separately tested runtime must prove that. The known zero-length VM snapshot is compared byte-for-byte to Flutter's own host SDK artifact rather than falsely failing on file length.
