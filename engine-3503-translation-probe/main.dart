import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

void main() => runApp(const TranslationProbe());

class TranslationProbe extends StatefulWidget {
  const TranslationProbe({super.key});
  @override
  State<TranslationProbe> createState() => _TranslationProbeState();
}

class _TranslationProbeState extends State<TranslationProbe> {
  int calls = 0;
  int taps = 0;
  bool sending = false;
  String state = 'Ready: no translation requested';
  String asset = 'Reading asset...';
  @override
  void initState() {
    super.initState();
    rootBundle.loadString('assets/lab.txt').then((value) {
      if (mounted) setState(() => asset = value.trim());
    }, onError: (Object e) {
      if (mounted) setState(() => asset = 'Asset error: $e');
    });
  }

  Future<void> translate(String term) async {
    if (sending) return;
    setState(() {
      sending = true;
      calls++;
      state = term.isEmpty ? 'Invoking empty term' : 'Invoking: $term';
    });
    try {
      await SystemChannels.platform.invokeMethod<void>('Translate.invoke', term);
      if (mounted) setState(() => state = 'Call returned: observe the native UI separately');
    } catch (e) {
      if (mounted) setState(() => state = 'Call failed: $e');
    } finally {
      if (mounted) setState(() => sending = false);
    }
  }

  Widget button(String label, VoidCallback onTap) => Semantics(
    button: true,
    child: GestureDetector(
      onTap: onTap,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 6),
        padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 15),
        color: const Color(0xff206e9b),
        child: Text(label, textAlign: TextAlign.center,
          style: const TextStyle(color: Color(0xffffffff), fontSize: 18)),
      ),
    ),
  );

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: ColoredBox(
      color: const Color(0xff122538),
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const Text('Hybrid Translation probe',
              textAlign: TextAlign.center,
              style: TextStyle(color: Color(0xffffffff), fontSize: 25)),
            const SizedBox(height: 12),
            Text(asset, textAlign: TextAlign.center,
              style: const TextStyle(color: Color(0xffffffff), fontSize: 13)),
            const SizedBox(height: 16),
            button('Translate: Hello, how are you?', () => translate('Hello, how are you?')),
            button('Translate: Buenos dias', () => translate('Buenos dias')),
            button('Empty term (negative control)', () => translate('')),
            button('Tap after dismiss: $taps', () => setState(() => taps++)),
            const SizedBox(height: 12),
            Text('Requests: $calls\n$state', textAlign: TextAlign.center,
              style: const TextStyle(color: Color(0xffffffff), fontSize: 16)),
          ]),
        ),
      ),
    ),
  );
}
