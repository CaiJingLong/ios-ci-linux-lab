# Translation component contracts

| Component | Actual observed dependency | Status |
|---|---|---|
| UIKit | ObjC wrapper, two initializers, child host constraints/removal, actual availability guard | Source public; actual generic host still depends on SwiftUI |
| Binding<Bool> | size17, stride24, align8; swiftcc direct triple i64,ptr,i1; generic factory sret, four closure pointers | Numeric ABI measured, no Apple storage-field or ownership contract inferred |
| View protocol | Body associated type, body witness, _makeView/_makeViewList/_viewListCount; actual default thunks | Need authentic declaration requirement ordering, metadata/witness table and ABI; no substitute |
| Frame / hit testing | -Onone public View.frame and View.allowsHitTesting; -Osize underlying generic chain | Some inlined implementation avoided; underlying metadata/conformance remains |
| Translation | public modifier swiftcc, indirect result, concrete Binding triple, generic metadata/witness/Swiftself; opaque descriptor QOMQ, weak link | Real provider call ABI measured; opaque type identity and witnesses still require legitimate type contract |
| Swift ownership | Self-owned x86 toy adapter completed actual ARC and value control | Mechanism only, no Apple ARC inference |
| Deployment | official class iOS17.4 availability, min15; weak overlay and descriptor | Keep weak loads/references and actual feature fallback |

Actual official path addresses in methods/official-translation-callmap.json, not linked/machine-code reuse. Public API docs: [Binding](https://developer.apple.com/documentation/swiftui/binding), [View](https://developer.apple.com/documentation/swiftui/view), [translationPresentation](https://developer.apple.com/documentation/swiftui/view/translationpresentation(ispresented:text:attachmentanchor:arrowedge:replacementaction:)), [UIHostingController](https://developer.apple.com/documentation/swiftui/uihostingcontroller). Compiler ABI references [TypeLayout](https://github.com/swiftlang/swift/blob/main/docs/ABI/TypeLayout.rst), [GenericSignature](https://github.com/swiftlang/swift/blob/main/docs/ABI/GenericSignature.md), [Library evolution](https://www.swift.org/blog/library-evolution/). Public source-compatible SwiftUI alternatives are not the real provider ABI.

Onone exact four new imports:
- UIHostingController allocating rootView initializer (tcfC)
- View.allowsHitTesting
- View.frame
- Color metadata (VN)
Two absent from stock Osize: _FlexFrameLayout initializer and nonallocating UIHostingController initializer (tcfc). Full exact names in the facts JSON.
