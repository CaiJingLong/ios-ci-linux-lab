#!/usr/bin/env bash
# Build an unsigned, genuine iPhoneOS app entirely on Linux. No Apple SDK,
# no simulator frameworks, no proprietary system libraries, no signing keys.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="${RUNNER_TEMP:?}/device-bundle"
stage="$tmp/stage"
aot_tmp="$RUNNER_TEMP/arm64-aot-probe"
out="$root/lab-output/device-app"
mkdir -p "$stage/scripts" "$stage/flutter-app/lib" "$out"
cp "$root/scripts/flutter-arm64-aot.sh" "$stage/scripts/"
cp -a "$root/flutter-app/." "$stage/flutter-app/"
cat > "$stage/flutter-app/lib/main.dart" <<'DART'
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
DART
case "${1:-}" in
verify)
  bash "$stage/scripts/flutter-arm64-aot.sh" verify
  exit 0
  ;;
build) ;;
*) exit 2 ;;
esac
unset GH_TOKEN GITHUB_TOKEN
exec > >(tee "$out/device-build.log") 2>&1
case "$(uname -m)" in
  x86_64) host=x64 ;;
  aarch64) host=arm64 ;;
  *) exit 2 ;;
esac
bash "$stage/scripts/flutter-arm64-aot.sh" build
app="$tmp/Payload/LinuxFlutter.app"
mkdir -p "$app/Frameworks/App.framework"
cp "$stage/lab-output/arm64-aot-$host/App" "$app/Frameworks/App.framework/App"
export FLUTTER_ROOT="$aot_tmp/flutter" PATH="$aot_tmp/flutter/bin:$PATH"
cd "$aot_tmp/project"
# The release bundle target copies assets separately from Dart AOT.
flutter build bundle --release --target-platform=ios --no-tree-shake-icons \
  --asset-dir="$app/Frameworks/App.framework/flutter_assets"
assets="$app/Frameworks/App.framework/flutter_assets"
test -s "$assets/AssetManifest.bin"
cmp "$stage/flutter-app/assets/lab.txt" "$assets/assets/lab.txt"
test ! -e "$assets/kernel_blob.bin"
cd "$root"

# Official engine from exactly the same Flutter/Dart revision as AOT.
engine=95122026668d749d712dbdb069255e7385e5029f
curl -fLsS --retry 2 --max-time 300 \
  "https://storage.googleapis.com/flutter_infra_release/flutter/$engine/ios-release/artifacts.zip" \
  -o "$tmp/engine.zip"
echo "5abf16a0a11c722414637b7e0bf448c4bb81cbe648f041786b99a4eec9ce1bed  $tmp/engine.zip" | sha256sum --check
unzip -q "$tmp/engine.zip" 'Flutter.xcframework/ios-arm64/Flutter.framework/*' -d "$tmp/engine"
cp -a "$tmp/engine/Flutter.xcframework/ios-arm64/Flutter.framework" "$app/Frameworks/"
# Flutter's normal embed step removes development headers and module metadata.
rm -rf "$app/Frameworks/Flutter.framework/Headers" "$app/Frameworks/Flutter.framework/Modules" \
  "$app/Frameworks/Flutter.framework/_CodeSignature"

# The declarations below are our own minimal ABI declarations for public UIKit,
# Foundation and Flutter embedding API. They do not implement system functions
# and are not an Apple SDK. Actual UIKit/Foundation/Objective-C live on iPhone.
cat > "$tmp/Runner.m" <<'OBJC'
typedef _Bool BOOL;
#define nil ((id)0)
__attribute__((objc_root_class))
@interface NSObject
+ (instancetype)alloc;
+ (Class)class;
- (void)release;
@end
@class NSString, UIWindowScene, UIScene, UISceneSession, UISceneConnectionOptions;
@interface UIWindow : NSObject
- (instancetype)initWithWindowScene:(UIWindowScene*)scene;
- (void)setRootViewController:(id)controller;
- (void)makeKeyAndVisible;
@end
@interface FlutterViewController : NSObject
- (instancetype)initWithProject:(id)project nibName:(NSString*)nib bundle:(id)bundle;
@end
@interface FlutterAppDelegate : NSObject
@end
@interface FlutterSceneDelegate : NSObject
- (void)setWindow:(UIWindow*)window;
- (void)scene:(UIScene*)scene willConnectToSession:(UISceneSession*)session options:(UISceneConnectionOptions*)options;
@end
extern NSString *NSStringFromClass(Class cls);
extern int UIApplicationMain(int argc, char *argv[], NSString *principalClassName, NSString *delegateClassName);

@interface LabSceneDelegate : FlutterSceneDelegate
@end
@implementation LabSceneDelegate
- (void)scene:(UIScene*)scene willConnectToSession:(UISceneSession*)session options:(UISceneConnectionOptions*)options {
  UIWindow *window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene*)scene];
  FlutterViewController *controller = [[FlutterViewController alloc] initWithProject:nil nibName:nil bundle:nil];
  [window setRootViewController:controller];
  [controller release];
  [self setWindow:window];
  [window makeKeyAndVisible];
  [window release];
  [super scene:scene willConnectToSession:session options:options];
}
@end
int main(int argc, char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc, argv, nil, NSStringFromClass([FlutterAppDelegate class]));
  }
}
OBJC

# TAPI link interfaces contain import names only. No fake function bodies,
# no dynamic_lookup, no ignored undefined symbols, no system dylibs bundled.
sys="$tmp/imports"
mkdir -p "$sys/usr/lib" "$sys/System/Library/Frameworks/UIKit.framework" "$sys/System/Library/Frameworks/Foundation.framework"
cat > "$sys/usr/lib/libSystem.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /usr/lib/libSystem.B.dylib
exports:
  - targets: [ arm64-ios ]
    symbols: [ dyld_stub_binder ]
...
TBD
cat > "$sys/usr/lib/libobjc.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /usr/lib/libobjc.A.dylib
exports:
  - targets: [ arm64-ios ]
    symbols: [ _objc_alloc, _objc_msgSend, _objc_msgSendSuper2, _objc_autoreleasePoolPush, _objc_autoreleasePoolPop, __objc_empty_cache, ___objc_personality_v0, _objc_retain, _objc_release ]
    objc-classes: [ NSObject ]
...
TBD
cat > "$sys/System/Library/Frameworks/UIKit.framework/UIKit.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /System/Library/Frameworks/UIKit.framework/UIKit
exports:
  - targets: [ arm64-ios ]
    symbols: [ _UIApplicationMain ]
    objc-classes: [ UIWindow ]
...
TBD
cat > "$sys/System/Library/Frameworks/Foundation.framework/Foundation.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /System/Library/Frameworks/Foundation.framework/Foundation
exports:
  - targets: [ arm64-ios ]
    symbols: [ _NSStringFromClass ]
...
TBD

clang -target arm64-apple-ios15.0 -fno-objc-arc -fno-stack-protector -Wall -Werror \
  -c "$tmp/Runner.m" -o "$tmp/Runner.o"
llvm-nm -u "$tmp/Runner.o"
ld64.lld -arch arm64 -platform_version ios 15.0 15.0 -syslibroot "$sys" \
  -F"$sys/System/Library/Frameworks" -F"$app/Frameworks" -L"$sys/usr/lib" \
  -framework UIKit -framework Foundation -framework Flutter -lobjc -lSystem \
  -rpath @executable_path/Frameworks -e _main -o "$app/Runner" "$tmp/Runner.o"

python3 - "$app" <<'PY'
import pathlib, plistlib, sys
app = pathlib.Path(sys.argv[1])
common = dict(CFBundleName='LinuxFlutter', CFBundleIdentifier='com.example.ioscilinuxlab',
              CFBundleExecutable='Runner', CFBundlePackageType='APPL',
              CFBundleVersion='1', CFBundleShortVersionString='1.0.0',
              CFBundleInfoDictionaryVersion='6.0', CFBundleSupportedPlatforms=['iPhoneOS'],
              MinimumOSVersion='15.0')
common.update(CFBundleDisplayName='Linux Flutter', LSRequiresIPhoneOS=True,
              UIDeviceFamily=[1, 2], UILaunchScreen={},
              UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'],
              UIApplicationSceneManifest={
                  'UIApplicationSupportsMultipleScenes': False,
                  'UISceneConfigurations': {'UIWindowSceneSessionRoleApplication': [
                      {'UISceneConfigurationName': 'Flutter Scene',
                       'UISceneDelegateClassName': 'LabSceneDelegate'}]}})
(app/'Info.plist').write_bytes(plistlib.dumps(common))
framework=dict(CFBundleName='App', CFBundleIdentifier='com.example.ioscilinuxlab.app',
               CFBundleExecutable='App', CFBundlePackageType='FMWK',
               CFBundleVersion='1', CFBundleShortVersionString='1.0',
               CFBundleInfoDictionaryVersion='6.0', CFBundleSupportedPlatforms=['iPhoneOS'],
               MinimumOSVersion='15.0')
(app/'Frameworks/App.framework/Info.plist').write_bytes(plistlib.dumps(framework))
PY
chmod 755 "$app/Runner" "$app/Frameworks/App.framework/App" "$app/Frameworks/Flutter.framework/Flutter"
# Verify every executable's real device architecture/platform, including the
# compiled native Runner (MH_EXECUTE) and real AOT/engine dylibs (MH_DYLIB).
python3 - "$app" <<'PY'
import pathlib, struct, sys
app=pathlib.Path(sys.argv[1])
for rel, kind in [('Runner',2),('Frameworks/App.framework/App',6),('Frameworks/Flutter.framework/Flutter',6)]:
    p=app/rel; b=p.read_bytes()
    assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c),rel
    assert struct.unpack_from('<I',b,12)[0]==kind,rel
    off=32; platforms=set()
    for i in range(struct.unpack_from('<I',b,16)[0]):
        cmd,size=struct.unpack_from('<II',b,off)
        assert size>=8
        if cmd==0x32: platforms.add(struct.unpack_from('<I',b,off+8)[0])
        if cmd==0x25: platforms.add(2) # historical LC_VERSION_MIN_IPHONEOS
        off+=size
    assert platforms=={2}, (rel,platforms)
    print('iPhoneOS ARM64 verified:',rel)
PY
llvm-objdump --macho --dylibs-used "$app/Runner" | tee "$out/runner-imports.txt"
grep -F '@rpath/Flutter.framework/Flutter' "$out/runner-imports.txt"
llvm-objdump --macho --private-headers "$app/Runner" > "$out/runner-load-commands.txt"
llvm-objdump --macho --exports-trie "$app/Frameworks/App.framework/App" > "$out/aot-exports.txt"
grep -F _kDartSnapshotText "$out/aot-exports.txt"
grep -F _kDartSnapshotData "$out/aot-exports.txt"
# A real native executable, matching official Flutter engine, release AOT,
# and assets. Signing/provisioning and launch must be verified on the user's
# device; do not claim a runtime result from the Linux build.
tar -czf "$out/LinuxFlutter.app.tar.gz" -C "$tmp/Payload" LinuxFlutter.app
(cd "$tmp" && zip -qry "$out/LinuxFlutter-unsigned.ipa" Payload)
(cd "$out" && sha256sum LinuxFlutter.app.tar.gz LinuxFlutter-unsigned.ipa > SHA256SUMS)
cp "$root/scripts/sign-device-app.sh" "$out/"
echo LINUX_IOS_DEVICE_APP_BUNDLE_CREATED_UNSIGNED
