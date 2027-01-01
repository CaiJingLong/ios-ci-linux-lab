import 'package:flutter/widgets.dart';
import 'package:flutter/services.dart';

void main() => runApp(const Lab());
class Lab extends StatefulWidget {
  const Lab({super.key});
  @override
  State<Lab> createState() => _LabState();
}
class _LabState extends State<Lab> {
  int count = 0;
  String asset = 'Loading bundled asset...';
  @override
  void initState() {
    super.initState();
    rootBundle.loadString('assets/lab.txt').then((value) {
      if (mounted) setState(() => asset = 'Asset loaded: ${value.trim()}');
    }, onError: (Object e) {
      if (mounted) setState(() => asset = 'Asset failed: $e');
    });
  }
  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: ColoredBox(
      color: const Color(0xff122538),
      child: Center(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const Text('Flutter built on Linux', style: TextStyle(color: Color(0xffffffff), fontSize: 26)),
          const SizedBox(height: 12),
          const Text('iOS ARM64 release / device', style: TextStyle(color: Color(0xff9fdffb), fontSize: 17)),
          const SizedBox(height: 18),
          Text(asset, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xffffffff), fontSize: 14)),
          const SizedBox(height: 24),
          Text('Counter: $count', style: const TextStyle(color: Color(0xffffffff), fontSize: 32)),
          const SizedBox(height: 12),
          GestureDetector(
            onTap: () => setState(() => count++),
            child: const ColoredBox(color: Color(0xff206e9b), child: Padding(
              padding: EdgeInsets.symmetric(horizontal: 32, vertical: 16),
              child: Text('Tap to increment', style: TextStyle(color: Color(0xffffffff), fontSize: 18)),
            )),
          ),
        ]),
      ),
    ),
  );
}
