// Self-authored public API consumer; not Flutter class replacement.
// Three construction styles; identical public modifiers, binding callbacks and UIKit host configuration.
import Foundation
import SwiftUI
import Translation
import UIKit

@available(iOS 17.4, *)
@MainActor private func source(_ rect: CGRect?) -> Anchor<CGRect>.Source {
  if let rect { return .rect(rect) }
  return .bounds
}

#if ORIGINAL
@available(iOS 17.4, *)
private struct ReferenceView: View {
  let text: String
  let rect: CGRect?
  let dismissed: () -> Void
  var body: some View {
    Color.clear
      .frame(maxWidth: .infinity, maxHeight: .infinity)
      .allowsHitTesting(false)
      .translationPresentation(
        isPresented: Binding(get: { true }, set: { shown in if !shown { dismissed() } }),
        text: text,
        attachmentAnchor: .rect(source(rect)))
  }
}
#endif

@available(iOS 17.4, *)
@MainActor public func makeReferenceController(
  text: String, rect: CGRect?, dismissed: @escaping () -> Void
) -> UIViewController {
  #if ORIGINAL
  let root = ReferenceView(text: text, rect: rect, dismissed: dismissed)
  #else
  let content = Color.clear
    .frame(maxWidth: .infinity, maxHeight: .infinity)
    .allowsHitTesting(false)
    .translationPresentation(
      isPresented: Binding(get: { true }, set: { shown in if !shown { dismissed() } }),
      text: text,
      attachmentAnchor: .rect(source(rect)))
  #if ERASED
  let root = AnyView(content)
  #else
  let root = content
  #endif
  #endif
  let controller = UIHostingController(rootView: root)
  controller.view.backgroundColor = .clear
  return controller
}
