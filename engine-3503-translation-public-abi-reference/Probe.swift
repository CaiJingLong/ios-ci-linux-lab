// Self-authored public API consumer; not Flutter Translation replacement.
import SwiftUI
import Translation
import UIKit

@_cdecl("reference_binding_size")
public func bindingSizeReference() -> Int { MemoryLayout<Binding<Bool>>.size }
@_cdecl("reference_binding_stride")
public func bindingStrideReference() -> Int { MemoryLayout<Binding<Bool>>.stride }
@_cdecl("reference_binding_alignment")
public func bindingAlignmentReference() -> Int { MemoryLayout<Binding<Bool>>.alignment }

@inline(never)
public func bindingIdentityReference(_ value: Binding<Bool>) -> Binding<Bool> { value }
@inline(never)
public func bindingFactoryReference() -> Binding<Bool> {
  Binding(get: { true }, set: { _ in })
}
@available(iOS 17.4, *)
public struct ReferenceView: View {
  public let text: String
  public let sourceRect: CGRect?
  public init(text: String, sourceRect: CGRect?) {
    self.text = text
    self.sourceRect = sourceRect
  }
  private var anchorSource: Anchor<CGRect>.Source {
    if let rect = sourceRect { return .rect(rect) }
    return .bounds
  }
  public var body: some View {
    Color.clear
      .frame(maxWidth: .infinity, maxHeight: .infinity)
      .allowsHitTesting(false)
      .translationPresentation(
        isPresented: Binding(get: { true }, set: { _ in }),
        text: text, attachmentAnchor: .rect(anchorSource))
  }
}
@available(iOS 17.4, *)
@MainActor public func hostingReference(_ sample: ReferenceView) -> UIViewController {
  UIHostingController(rootView: sample)
}
