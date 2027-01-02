# Flutter 3.50.3 hybrid Translation feature probe

This is an unsigned iPhoneOS ARM64 experimental app. The existing hybrid v3 Runner and Flutter.framework runtime bytes are reused from the verified public IPA; only the Dart app AOT, asset bundle and app metadata are rebuilt. The Engine still contains one genuine Mac-compiled SwiftUI Translation source unit; this experiment is NOT a pure Linux Engine or proof of real device behavior.

The exact upstream FlutterPlatformPlugin.mm handles Translate.invoke with a string argument, requires iOS 17.4 or later, and ignores an empty string. The Dart buttons exercise the actual platform channel, not a substitute native UI. A returned call is NOT proof of a visible translation sheet (the method returns immediately). On the iPhone, test:
1. First visible screen and asset.
2. Empty-term control: no sheet, return; tap counter keeps responding.
3. English phrase: native sheet visibly opens, inspect translation/language options, dismiss.
4. Counter responds after dismissal; Spanish phrase opens again; dismiss, then background/foreground and repeat.
5. Record OS/device, screenshots or redacted crash report on failure.
The direct fixed-string probe is intended for iPhone, not the iPad selected-range popover case.

Use the same local signing procedure from DEVICE_ACCEPTANCE.md with a separate registered/provisioned test bundle ID, the included sign-device-app.sh, and the extracted Payload/HybridFlutter.app. Verify SHA256SUMS before unpacking. Do not upload signing data. The probe has no private content. Engine, Runner and original public IPA are not modified.
