import 'dart:ui' as ui;
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

void main() => runApp(const ShaderProbe());

class ShaderProbe extends StatefulWidget {
  const ShaderProbe({super.key});
  @override
  State<ShaderProbe> createState() => _ShaderProbeState();
}

class _ShaderProbeState extends State<ShaderProbe> {
  int frame = 0;
  String asset = 'Loading probe asset...';

  @override
  void initState() {
    super.initState();
    rootBundle.loadString('assets/lab.txt').then((value) {
      if (mounted) setState(() => asset = value.trim());
    }, onError: (Object error) {
      if (mounted) setState(() => asset = 'asset error: $error');
    });
  }

  static const ink = Color(0xfff5f9fc);
  static const muted = Color(0xffa6c8dd);
  Widget label(String text, {double size = 14, Color color = ink}) =>
      Text(text, style: TextStyle(fontSize: size, color: color));

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: ColoredBox(
      color: const Color(0xff122538),
      child: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              label('Hybrid Engine / Shader Probe', size: 23),
              label('Flutter 3.50.3 • iOS ARM64 • diagnostic', color: muted),
              label(asset, color: muted, size: 12),
              const SizedBox(height: 12),
              label('1. Diagonal 1025-stop path', size: 20),
              label('Red → yellow → green → blue → violet; no blank sections.',
                  color: muted),
              const SizedBox(height: 6),
              AspectRatio(aspectRatio: 320 / 180,
                child: CustomPaint(painter: GradientProbePainter(frame.isOdd))),
              const SizedBox(height: 8),
              label('2. Color Dodge / offscreen bounds', size: 20),
              label('Inside the large panel: the left patch must be brighter than the backdrop. Compare the two lower swatches.',
                  color: muted),
              const SizedBox(height: 6),
              const AspectRatio(aspectRatio: 320 / 180,
                child: CustomPaint(painter: BlendProbePainter())),
              const SizedBox(height: 6),
              label('Dodge overlap ≈ #818092; screen overlap ≈ #A08890. Swatches and blend fields should be approximately alike; color management may vary.', color: muted, size: 12),
              const SizedBox(height: 14),
              GestureDetector(
                onTap: () => setState(() => frame++),
                child: ColoredBox(color: const Color(0xff206e9b),
                  child: Padding(padding: const EdgeInsets.all(12),
                    child: Center(child: label('Tap: reverse gradient / repaint ($frame)', size: 16)))),
              ),
              const SizedBox(height: 12),
              label('Acceptance: first frame, continuous gradient, both overlapping blends, reverse on tap, return from background. GPU path not verified until a physical device runs it.', color: muted, size: 12),
            ],
          ),
        ),
      ),
    ),
  );
}

class GradientProbePainter extends CustomPainter {
  const GradientProbePainter(this.reverse);
  final bool reverse;

  static const anchors = <Color>[
    Color(0xffe53935), Color(0xfffdd835), Color(0xff43a047),
    Color(0xff1e88e5), Color(0xff8e24aa),
  ];

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / 320, size.height / 180);
    canvas.drawRect(const Rect.fromLTWH(0, 0, 320, 180),
        Paint()..color = const Color(0xff0a1924));

    // Irregular convex polygon is intentionally NOT a rectangle, round rect,
    // circle, oval or line; the gradient is diagonal. Both endpoints are
    // inside the coverage, so high runtime array indices are visible.
    final path = Path()
      ..moveTo(10, 28)
      ..lineTo(278, 8)
      ..lineTo(310, 48)
      ..lineTo(302, 164)
      ..lineTo(42, 174)
      ..lineTo(8, 125)
      ..close();
    final colors = List<Color>.generate(1025, (i) {
      final t = (reverse ? 1024 - i : i) / 256.0;
      final index = t.floor();
      if (index == 4) return anchors.last;
      return Color.lerp(anchors[index], anchors[index + 1], t - index)!;
    }, growable: false);
    final stops = List<double>.generate(1025, (i) => i / 1024.0, growable: false);
    final shader = ui.Gradient.linear(
      const Offset(42, 36), const Offset(278, 145), colors, stops, TileMode.clamp);
    canvas.drawPath(path, Paint()..shader = shader);
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant GradientProbePainter oldDelegate) =>
      oldDelegate.reverse != reverse;
}

class BlendProbePainter extends CustomPainter {
  const BlendProbePainter();
  static const background = Color(0xff406080);
  static const source = Color(0xff804020);
  // Opaque-channel arithmetic, expected approximately after device color
  // management and quantization, not a GPU capture or exact sRGB guarantee.
  static const dodgeExpected = Color(0xff818092);
  static const screenExpected = Color(0xffa08890);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / 320, size.height / 180);
    final panel = const Rect.fromLTWH(8, 8, 304, 128);
    canvas.clipRect(const Rect.fromLTWH(0, 0, 320, 180));
    canvas.drawRect(const Rect.fromLTWH(0, 0, 320, 180),
        Paint()..color = const Color(0xff0a1924));

    // Fixed isolated area, explicit opaque destination, partial-coverage
    // source draw. Do not blend across the page or as a full clear pass.
    canvas.save();
    canvas.clipRect(panel);
    canvas.saveLayer(panel, Paint());
    canvas.drawRect(panel, Paint()..color = background);
    canvas.drawRect(const Rect.fromLTWH(28, 26, 112, 88), Paint()
      ..color = source
      ..blendMode = BlendMode.colorDodge);
    canvas.drawRect(const Rect.fromLTWH(178, 26, 112, 88), Paint()
      ..color = source
      ..blendMode = BlendMode.screen);
    canvas.restore();
    canvas.restore();

    // The CPU-computed expected swatches are direct opaque paints, separate
    // from the actual blended panel. Left-to-right dodge, screen.
    canvas.drawRect(const Rect.fromLTWH(28, 143, 112, 26),
        Paint()..color = dodgeExpected);
    canvas.drawRect(const Rect.fromLTWH(178, 143, 112, 26),
        Paint()..color = screenExpected);
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant BlendProbePainter oldDelegate) => false;
}
