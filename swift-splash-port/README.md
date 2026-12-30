# SplashScreenManager Objective-C bridge prototype

Exact Flutter engine revision 95122026668d749d712dbdb069255e7385e5029f,
actual production Swift class and FlutterViewController.mm call sites.
Implements storyboard-first, XIB fallback, real NSBundle lookup (no mock
system class), identity semantics, flexible autoresizing, parent bounds,
animated removal with strong capture of old view, and completion ordering.
No production UIKit APIs are shimmed or replaced.

The new device object is ARM64 iPhoneOS (min 15), compiled with the open
compatibility headers only. Compatibility runtime tests use real isim UIKit
on x86, not physical hardware. They cover actual view operations, missing
resources and animation lifecycle; positive Apple binary storyboard/XIB
loading is not verified by the simulator tests. Original Swift emitted header
and native call-site fixture compare Objective-C surface only, not Swift ABI.
No full Engine or device link claim, no previous stage rebuild.
