import LabOpaqueAdapter
@inline(never) func trial() -> UInt64 {
  let a=makeFrozen(17,25)
  let b=copyFrozen(a)
  return readFrozen(a)+readFrozen(b)
}
@main struct Main {
  static func main() {
    precondition(lifecycleCounts()==0)
    let answer=trial()
    let lifecycle=lifecycleCounts()
    precondition(answer==84)
    precondition(lifecycle==101)
    print("VALUE=84 CREATED=1 DESTROYED=1")
  }
}
