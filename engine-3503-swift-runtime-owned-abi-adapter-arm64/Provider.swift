// Self-owned synthetic provider; not Apple SwiftUI, Binding or Translation.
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
  @usableFromInline internal let stamp: UInt64
  @usableFromInline internal let token: Token
  @usableFromInline internal let flag: Bool
  public init(_ score: UInt64, _ stamp: UInt64, _ flag: Bool) {
    self.stamp=stamp; self.token=Token(score); self.flag=flag
  }
}
public protocol Subject { var seed: UInt64 { get } }
public protocol ResultValue { var output: UInt64 { get } }
private struct ResultImpl: ResultValue { let output: UInt64 }
@inline(never) public func makeFrozen(_ score: UInt64, _ stamp: UInt64, _ flag: Bool) -> FrozenValue { FrozenValue(score,stamp,flag) }
@inline(never) public func copyFrozen(_ x: FrozenValue) -> FrozenValue { x }
@inline(never) public func readFrozen(_ x: FrozenValue) -> UInt64 { x.flag ? x.token.score+x.stamp : 0 }
@inline(never) public func lifecycleCounts() -> UInt64 { 100*Lifecycle.created+Lifecycle.destroyed }
@inline(never) public func validateProviderLayout() -> Bool {
  MemoryLayout<FrozenValue>.size==17 && MemoryLayout<FrozenValue>.stride==24
    && MemoryLayout<FrozenValue>.alignment==8 && MemoryLayout<FrozenValue>.offset(of: \.stamp)==0
    && MemoryLayout<FrozenValue>.offset(of: \.token)==8 && MemoryLayout<FrozenValue>.offset(of: \.flag)==16
}
public extension Subject {
  @inline(never) func evaluateOpaque(_ binding: FrozenValue, bias: UInt64, transform: ((UInt64) -> UInt64)?) -> some ResultValue {
    let base=readFrozen(binding)+seed+bias
    return ResultImpl(output: transform?(base) ?? base)
  }
}
