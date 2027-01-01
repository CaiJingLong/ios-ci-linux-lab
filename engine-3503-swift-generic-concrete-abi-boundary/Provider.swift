// Self-owned synthetic Swift library; not an Apple framework or provider.
public final class Token {
  public let score: UInt64
  public init(_ score: UInt64) { self.score = score }
}

@frozen public struct FrozenSample {
  @usableFromInline internal let token: Token
  @usableFromInline internal let stamp: UInt64
  public init(_ score: UInt64, _ stamp: UInt64) {
    self.token=Token(score)
    self.stamp=stamp
  }
}

public struct ResilientSample {
  private let token: Token
  private let stamp: UInt64
  public init(_ score: UInt64, _ stamp: UInt64) {
    self.token=Token(score)
    self.stamp=stamp
  }
  @inline(never) fileprivate func sum() -> UInt64 { token.score + stamp }
}

@inline(never) public func frozenCopy(_ value: FrozenSample) -> FrozenSample { value }
@inline(never) public func frozenUse(_ value: FrozenSample) -> UInt64 { value.token.score + value.stamp }
@inline(never) public func resilientCopy(_ value: ResilientSample) -> ResilientSample { value }
@inline(never) public func resilientUse(_ value: ResilientSample) -> UInt64 { value.sum() }

// Generic subject, but concrete frozen or resilient operand.
@inline(never) public func genericConcrete<S>(_ subject: S, binding: FrozenSample) -> UInt64 {
  frozenUse(binding)
}
@inline(never) public func genericResilient<S>(_ subject: S, binding: ResilientSample) -> UInt64 {
  resilientUse(binding)
}
// Genuine generic value parameter, passed with its own type metadata.
@inline(never) public func genericAll<S,B>(_ subject: S, binding: B, reader: (B) -> UInt64) -> UInt64 {
  reader(binding)
}
