import 'package:flutter/widgets.dart';
import 'package:flutter/services.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const Directionality(
    textDirection: TextDirection.ltr,
    child: OldEngineProbe(),
  ));
}

class OldEngineProbe extends StatefulWidget {
  const OldEngineProbe({super.key});
  @override
  State<OldEngineProbe> createState() => _OldEngineProbeState();
}

class _OldEngineProbeState extends State<OldEngineProbe> {
  int count = 0;
  String asset = 'Reading bundled asset...';
  @override
  void initState() {
    super.initState();
    rootBundle.loadString('assets/lab.txt').then((value) {
      if (mounted) setState(() => asset = value.trim());
    }, onError: (Object e) {
      if (mounted) setState(() => asset = 'Asset failed: $e');
    });
  }

  @override
  Widget build(BuildContext context) => ColoredBox(
    color: const Color(0xff101b29),
    child: SafeArea(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Text('Flutter 3.47.9', style: TextStyle(
            color: Color(0xffeaf5ff), fontSize: 30)),
          const Text('Linux-built iOS Engine', style: TextStyle(
            color: Color(0xffb5d2ed), fontSize: 18)),
          const SizedBox(height: 24),
          Container(width: 260, height: 90, decoration: const BoxDecoration(
            borderRadius: BorderRadius.all(Radius.circular(22)),
            gradient: LinearGradient(colors: [
              Color(0xff2b8ed4), Color(0xff8b53dc), Color(0xfff0a44a)
            ]))),
          const SizedBox(height: 20),
          Padding(padding: const EdgeInsets.all(20),
            child: Text(asset, textAlign: TextAlign.center,
              style: const TextStyle(color: Color(0xffd0e0f0), fontSize: 16))),
          GestureDetector(
            onTap: () => setState(() => count++),
            child: Container(
              color: const Color(0xff275d8a),
              padding: const EdgeInsets.all(18),
              child: Text('Tap counter: $count',
                style: const TextStyle(color: Color(0xffffffff), fontSize: 20)),
            ),
          ),
        ],
      ),
    ),
  );
}
