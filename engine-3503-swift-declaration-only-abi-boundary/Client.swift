import LabABI
struct Content: Surface {
  var body: Leaf { Leaf(42) }
  static func _make(_ surface: Content) -> Int { Leaf._make(surface.body) }
}
let opaque = wrap(Content())
precondition(render(opaque) == 42)
print("GENUINE_GENERIC_OPAQUE_WITNESS=42")
