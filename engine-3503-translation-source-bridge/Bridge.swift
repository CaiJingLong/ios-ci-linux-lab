// Own Swift source. Actual native String and escaping generic callbacks, not Apple declarations.
public typealias RetainContext = @convention(c) (UnsafeMutableRawPointer?) -> UnsafeMutableRawPointer?
public typealias ContextAction = @convention(c) (UnsafeMutableRawPointer?) -> Void

private final class CallbackOwner {
    let context: UnsafeMutableRawPointer?
    let dismiss: ContextAction
    let release: ContextAction
    init(_ context: UnsafeMutableRawPointer?, _ retain: RetainContext, _ release: ContextAction, _ dismiss: ContextAction) {
        self.context = retain(context)
        self.release = release
        self.dismiss = dismiss
    }
    deinit { release(context) }
    func invoke() { dismiss(context) }
}

@_silgen_name("lab_translation_prepare_binding_source")
private func prepare<Value>(_ get: @escaping () -> Value, _ set: @escaping (Value) -> Void, _ meta: UnsafeMutablePointer<UnsafeRawPointer?>) -> UnsafeMutableRawPointer?

@_silgen_name("lab_translation_make_host_source")
private func makeHost(_ value: UnsafeRawPointer, _ text: String, _ hasRect: Bool, _ x: Double, _ y: Double, _ width: Double, _ height: Double) -> UnsafeMutableRawPointer?

@_silgen_name("lab_translation_destroy_binding")
private func destroy(_ meta: UnsafeRawPointer, _ value: UnsafeMutableRawPointer)

@_cdecl("lab_translation_host_from_utf16")
public func createHost(_ chars: UnsafePointer<UInt16>?, _ count: Int, _ hasRect: Bool, _ x: Double, _ y: Double, _ width: Double, _ height: Double, _ context: UnsafeMutableRawPointer?, _ retain: RetainContext, _ release: ContextAction, _ dismiss: ContextAction) -> UnsafeMutableRawPointer? {
    guard count >= 0, chars != nil || count == 0 else { return nil }
    let text = String(decoding: UnsafeBufferPointer(start: chars, count: count), as: UTF16.self)
    let owner = CallbackOwner(context, retain, release, dismiss)
    let getter: () -> Bool = { true }
    let setter: (Bool) -> Void = { shown in if !shown { owner.invoke() } }
    var meta: UnsafeRawPointer? = nil
    guard let value = prepare(getter, setter, &meta), let metadata = meta else { return nil }
    defer { destroy(metadata, value) }
    return makeHost(value, text, hasRect, x, y, width, height)
}
