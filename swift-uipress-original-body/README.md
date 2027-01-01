# Actual Flutter 3.50.3 UIPressProxy Swift original body
This independent Linux lane reuses the verified source-built ordinary iOS SwiftCore
module from artifact 18332821458 and pinned public Swift compiler/objc4/isim
compatibility header sources. It uses the exact upstream UIPressProxy.swift blob
b3c81d3171a4cc9ad0f7df1d293973c77623ae11 with only the UIKit module import
substituted by a narrow Clang module exposing documented ObjC public declarations.
No UIKit/Foundation Swift module or implementation is fabricated or copied.
The real public types are Objective-C identity and NSInteger-backed enums; explicit
Swift import names are the documented UIPress.Phase, UIEvent.EventType and TimeInterval.
No system library or binary is built or embedded as a fake provider.
The isim compatibility profile omits Swift UI actor annotations; exact Apple
concurrency checking and physical runtime are **not** claimed.

This is a bounded modified source-port candidate, not canonical original GN
credit, and must separately validate the native class/metaclass and selectors,
compiler IR, generated Objective-C consumer and negative typecheck. If the
compiler or consumer fails, record the precise barrier; do not reuse failed output.
No Translation, full link, device runtime, full bridge compatibility, or GPU claim.
