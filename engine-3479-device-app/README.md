# Old Flutter 3.47.9 device probe

This lane deliberately keeps the old release separate from 3.50.3. The exact retained native production Flutter framework and strict diagnostics are verified before a newly compiled ARM64 iPhoneOS Runner is linked. Old native Runner preflight has passed on Linux using the public compatibility declaration profile, with 15 actual two-level imports and zero static unresolved symbols. The public UIKit UIApplicationMain metadata is independently observed in the public Aidoku v0.4 app (no executable bytes copied to the probe).

A separate matched old Dart compiler is currently being built from public source (run 53180687544). No App AOT or IPA is claimed, and no dispatch workflow is enabled until that compiler artifact is verified. The probe is unsigned, not confirmed installable or physical-device runnable.
