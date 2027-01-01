// Original synthetic model; not a replacement for any system framework.
public protocol Surface {
  associatedtype Body: Surface
  var body: Body { get }
  static func _make(_ surface: Self) -> Int
}
public struct Leaf: Surface {
  private let value: Int
  public init(_ value: Int) { self.value = value }
  public var body: Leaf { self }
  public static func _make(_ surface: Leaf) -> Int { surface.value }
}
public func wrap<S: Surface>(_ surface: S) -> some Surface { surface }
public func render<S: Surface>(_ surface: S) -> Int { S._make(surface) }

@frozen public struct Frozen {
  public var visible: Int
  @usableFromInline internal var hidden: Int
  public init(_ visible: Int) {
    self.visible = visible
    self.hidden = 73
  }
}
public func providerFrozenSize() -> Int { MemoryLayout<Frozen>.size }
