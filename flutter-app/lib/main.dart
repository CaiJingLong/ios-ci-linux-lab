import 'package:flutter/widgets.dart';
import 'package:flutter/services.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const Directionality(
    textDirection: TextDirection.ltr,
    child: Center(child: Text('Flutter Linux iOS lab')),
  ));
  WidgetsBinding.instance.addPostFrameCallback((_) async {
    try {
      final dims = await const MethodChannel('ios_ci_linux_lab')
          .invokeMapMethod<String, num>('imageDimensions');
      if (dims?['width'] == 12 && dims?['height'] == 8) {
        debugPrint('FLUTTER_DART_METHODCHANNEL_PASS');
      } else {
        debugPrint('FLUTTER_DART_METHODCHANNEL_FAIL: $dims');
      }
    } catch (e) {
      debugPrint('FLUTTER_DART_METHODCHANNEL_FAIL: $e');
    }
  });
}
