// Self-authored public API consumer. Returns a genuine Binding loaded from a public pointer.
import SwiftUI
@inline(never)
public func bindingLoadReference(_ p: UnsafePointer<Binding<Bool>>) -> Binding<Bool> {
  p.pointee
}
@_cdecl("binding_reference_size") public func bindingReferenceSize() -> Int { MemoryLayout<Binding<Bool>>.size }
@_cdecl("binding_reference_stride") public func bindingReferenceStride() -> Int { MemoryLayout<Binding<Bool>>.stride }
@_cdecl("binding_reference_alignment") public func bindingReferenceAlignment() -> Int { MemoryLayout<Binding<Bool>>.alignment }
