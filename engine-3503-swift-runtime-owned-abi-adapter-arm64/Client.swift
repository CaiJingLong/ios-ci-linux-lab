import LabOpaqueAdapter
private struct ActualSubject: Subject { let seed: UInt64 }
private var callbackHits = 0
@inline(never) private func resultFor<S: Subject>(_ subject: S, _ value: FrozenValue) -> UInt64 {
  let opaque=subject.evaluateOpaque(value,bias:7,transform:{ input in
    callbackHits += 1
    return input+2
  })
  return opaque.output
}
@inline(never) private func trial() -> UInt64 {
  let a=makeFrozen(17,25,true)
  let b=copyFrozen(a)
  return readFrozen(a)+readFrozen(b)+resultFor(ActualSubject(seed:5),b)
}
@main struct Main {
  static func main() {
    precondition(lifecycleCounts()==0)
    precondition(validateProviderLayout())
    precondition(MemoryLayout<FrozenValue>.size==17)
    precondition(MemoryLayout<FrozenValue>.stride==24)
    precondition(MemoryLayout<FrozenValue>.alignment==8)
    let answer=trial()
    let lifecycle=lifecycleCounts()
    precondition(answer==140)
    precondition(callbackHits==1)
    precondition(lifecycle==101)
    print("LAYOUT=17/24/8 VALUE=140 CALLBACK=1 CREATED=1 DESTROYED=1")
  }
}
