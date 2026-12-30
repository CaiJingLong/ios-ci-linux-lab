// Standalone Dart VM acceptance fixture. No dart:ui, Flutter, plugins, or IO.
@pragma('vm:entry-point')
int probeResult() {
  final values = <int>[8, 13, 21];
  return values.fold(0, (a, b) => a + b);
}

void main() {
  if (probeResult() != 42) {
    throw StateError('unexpected Dart runtime result');
  }
}
