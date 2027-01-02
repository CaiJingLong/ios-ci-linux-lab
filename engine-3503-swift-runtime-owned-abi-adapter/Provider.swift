// Self-owned synthetic provider. No Apple modules/types/SDK.
private enum Lifecycle {
  static var created: UInt64 = 0
  static var destroyed: UInt64 = 0
}
public final class Token {
  public let score: UInt64
  public init(_ x: UInt64) { score=x; Lifecycle.created += 1 }
  deinit { Lifecycle.destroyed += 1 }
}
@frozen public struct FrozenValue {
  @usableFromInline internal let token: Token
  @usableFromInline internal let stamp: UInt64
  public init(_ score: UInt64, _ stamp: UInt64) { self.token=Token(score); self.stamp=stamp }
}
@inline(never) public func makeFrozen(_ score: UInt64, _ stamp: UInt64) -> FrozenValue { FrozenValue(score,stamp) }
@inline(never) public func copyFrozen(_ x: FrozenValue) -> FrozenValue { x }
@inline(never) public func readFrozen(_ x: FrozenValue) -> UInt64 { x.token.score + x.stamp }
@inline(never) public func lifecycleCounts() -> UInt64 { 100*Lifecycle.created+Lifecycle.destroyed }
