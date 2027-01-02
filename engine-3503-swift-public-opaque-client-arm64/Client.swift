import LabOpaquePublic
private var callbacks = 0
@inline(never) private func trial() -> UInt64 {
  let seed=makeSeed(41)
  let content=decorate(seed,transform:{ value in
    callbacks+=1
    return value*2+3
  })
  let host=Hosting(root:content)
  return host.read()
}
@main struct Main {
  static func main() {
    precondition(lifecycleCounts()==0)
    let result=trial()
    precondition(result==85)
    precondition(callbacks==1)
    precondition(lifecycleCounts()==101)
    print("VALUE=85 CALLBACK=1 CREATED=1 DESTROYED=1")
  }
}
