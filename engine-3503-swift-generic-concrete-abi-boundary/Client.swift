import LabForwarding
@inline(never) func frozenClient(_ value: FrozenSample) -> UInt64 {
  let copy = frozenCopy(value)
  return frozenUse(copy) + genericConcrete(9, binding: copy)
}
@inline(never) func resilientClient(_ value: ResilientSample) -> UInt64 {
  let copy = resilientCopy(value)
  return resilientUse(copy) + genericResilient(9, binding: copy)
}
@inline(never) func genericFrozenClient(_ value: FrozenSample) -> UInt64 {
  genericAll(9, binding: value, reader: frozenUse)
}
@inline(never) func genericResilientClient(_ value: ResilientSample) -> UInt64 {
  genericAll(9, binding: value, reader: resilientUse)
}
@main struct Main {
  static func main() {
    let f=FrozenSample(17,25)
    let r=ResilientSample(16,26)
    precondition(frozenClient(f)==84)
    precondition(resilientClient(r)==84)
    precondition(genericFrozenClient(f)==42)
    precondition(genericResilientClient(r)==42)
    print("GENUINE_FROZEN_DIRECT=84 RESILIENT_INDIRECT=84 GENERIC_FORWARD_FROZEN_AND_RESILIENT=42")
  }
}
