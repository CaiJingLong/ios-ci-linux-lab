// Self-owned native test provider ONLY; never compiled into iPhoneOS bridge or SDK-linked output.
private final class LocalBinding<Value> {
    let get: () -> Value
    let set: (Value) -> Void
    init(_ get: @escaping () -> Value, _ set: @escaping (Value) -> Void) { self.get = get; self.set = set }
}
@_silgen_name("lab_translation_prepare_binding_source")
func localPrepare<Value>(_ get: @escaping () -> Value, _ set: @escaping (Value) -> Void, _ meta: UnsafeMutablePointer<UnsafeRawPointer?>) -> UnsafeMutableRawPointer? {
    precondition(Value.self == Bool.self)
    let value = Unmanaged.passRetained(LocalBinding(get, set)).toOpaque()
    meta.pointee = UnsafeRawPointer(value)
    return value
}
@_silgen_name("lab_translation_destroy_binding")
func localDestroy(_ meta: UnsafeRawPointer, _ value: UnsafeMutableRawPointer) {
    precondition(meta == UnsafeRawPointer(value))
    Unmanaged<LocalBinding<Bool>>.fromOpaque(value).release()
}
private final class LocalHost {
    let binding: LocalBinding<Bool>
    init(_ binding: LocalBinding<Bool>) { self.binding = binding }
}
@_silgen_name("lab_translation_make_host_source")
func localMakeHost(_ value: UnsafeRawPointer, _ text: String, _ hasRect: Bool, _ x: Double, _ y: Double, _ width: Double, _ height: Double) -> UnsafeMutableRawPointer? {
    precondition(Array(text.utf16) == [65, 0, 0xD83D, 0xDE00])
    precondition(hasRect && x == 1 && y == 2 && width == 3 && height == 4)
    let binding = Unmanaged<LocalBinding<Bool>>.fromOpaque(value).takeUnretainedValue()
    precondition(binding.get())
    binding.set(true)
    return Unmanaged.passRetained(LocalHost(binding)).toOpaque()
}
private final class State {
    var retainCount = 0
    var releaseCount = 0
    var dismissCount = 0
}
@main struct Test {
    static func main() {
        let state = State()
        let context = Unmanaged.passUnretained(state).toOpaque()
        let retain: RetainContext = { ptr in
            let s = Unmanaged<State>.fromOpaque(ptr!)
            s.takeUnretainedValue().retainCount += 1
            _ = s.retain()
            return ptr
        }
        let release: ContextAction = { ptr in
            let s = Unmanaged<State>.fromOpaque(ptr!)
            s.takeUnretainedValue().releaseCount += 1
            s.release()
        }
        let dismiss: ContextAction = { ptr in Unmanaged<State>.fromOpaque(ptr!).takeUnretainedValue().dismissCount += 1 }
        let chars: [UInt16] = [65, 0, 0xD83D, 0xDE00]
        let wrong = createHost(nil, -1, false, 0, 0, 0, 0, context, retain, release, dismiss)
        precondition(wrong == nil && state.retainCount == 0)
        let hostPtr = chars.withUnsafeBufferPointer { createHost($0.baseAddress, $0.count, true, 1, 2, 3, 4, context, retain, release, dismiss) }!
        precondition(state.retainCount == 1 && state.releaseCount == 0 && state.dismissCount == 0)
        do {
            let host = Unmanaged<LocalHost>.fromOpaque(hostPtr).takeUnretainedValue()
            precondition(host.binding.get())
            host.binding.set(false)
            precondition(state.dismissCount == 1)
        }
        Unmanaged<LocalHost>.fromOpaque(hostPtr).release()
        precondition(state.releaseCount == 1)
        print("SOURCE_BRIDGE_NATIVE_CONTROL_UTF16_NUL_AND_NONBMP_PASSED RETAIN=1 RELEASE=1 DISMISS=1 INVALID_INPUT_REJECTED")
    }
}
