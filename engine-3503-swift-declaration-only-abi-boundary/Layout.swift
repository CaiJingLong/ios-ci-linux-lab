import LabABI
let callerSize = MemoryLayout<Frozen>.size
let providerSize = providerFrozenSize()
print("FROZEN_LAYOUT caller=\(callerSize) provider=\(providerSize)")
if callerSize != providerSize { print("FROZEN_LAYOUT_MISMATCH") }
