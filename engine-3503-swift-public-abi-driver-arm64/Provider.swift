// Own synthetic provider: both public opaque returns hide their actual nominal types.
private enum Lifecycle {
  static var made: UInt64 = 0
  static var destroyed: UInt64 = 0
}
private final class PayloadToken {
  let payload: UInt64
  init(_ value: UInt64) { payload=value; Lifecycle.made += 1 }
  deinit { Lifecycle.destroyed += 1 }
}
public protocol Node {
  var value: UInt64 { get }
}
private struct HiddenSeed: Node {
  let token: PayloadToken
  var value: UInt64 { token.payload }
}
private struct HiddenLayer<Root: Node>: Node {
  let root: Root
  let transform: (UInt64) -> UInt64
  var value: UInt64 { transform(root.value) }
}
@inline(never) public func makeSeed(_ value: UInt64) -> some Node {
  HiddenSeed(token:PayloadToken(value))
}
@inline(never) public func decorate<Root: Node>(_ root: Root, transform: @escaping (UInt64) -> UInt64) -> some Node {
  HiddenLayer(root:root,transform:transform)
}
public final class Hosting<Content: Node> {
  private let content: Content
  public init(root: Content) { content=root }
  @inline(never) public func read() -> UInt64 { content.value }
}
@inline(never) public func lifecycleCounts() -> UInt64 {
  Lifecycle.made*100+Lifecycle.destroyed
}
