#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compat-setup.sh"
source "$root/scripts/flutter-dart-common.sh"
adapt_headers
install_flutter "$tmp"
app="$tmp/LabFlutter.app"
mkdir -p "$app/Frameworks/App.framework" "$root/lab-output"
compile_dart_assets "$app/Frameworks/App.framework/flutter_assets" "$tmp/dart-project"

# Compile real Objective-C plugin and Runner against actual official Flutter headers.
"$isim" cc -Wall -Werror -fblocks -include "$root/flutter-app/compat-headers.h" -F "$frameworks" \
  -c "$root/flutter-plugin/LabPlugin.m" -o "$tmp/LabPlugin.o"
"$isim" cc -Wall -Werror -fblocks -DLAB_WITH_PLUGIN -include "$root/flutter-app/compat-headers.h" -F "$frameworks" \
  -c "$root/flutter-app/Runner.m" -o "$tmp/Runner.o"
"$isim" cc "$tmp/Runner.o" "$tmp/LabPlugin.o" -F "$frameworks" -framework Flutter -framework UIKit -framework Foundation \
   -Wl,-rpath,@executable_path/Frameworks -o "$app/Runner"

# Flutter's official debug iOS build also uses a trivial App.framework stub.
# Here the actual debug Dart code is the separately built kernel_blob.bin.
printf 'const int debug_app_bundle_marker = 1;\n' > "$tmp/debug_app_stub.m"
"$isim" cc "$tmp/debug_app_stub.m" -dynamiclib -install_name @rpath/App.framework/App \
  -o "$app/Frameworks/App.framework/App"
cp "$root/flutter-app/AppFrameworkInfo.plist" "$app/Frameworks/App.framework/Info.plist"
cp "$root/flutter-app/RunnerInfo.plist" "$app/Info.plist"
cp -a "$frameworks/Flutter.framework" "$app/Frameworks/"
# Use the unchanged official simulator x86_64 slice, since isim loads thin Mach-O.
llvm-lipo "$frameworks/Flutter.framework/Flutter" -thin x86_64 -output "$tmp/Flutter-thin"
mv "$tmp/Flutter-thin" "$app/Frameworks/Flutter.framework/Flutter"
chmod +x "$app/Frameworks/Flutter.framework/Flutter"

for binary in "$app/Runner" "$app/Frameworks/App.framework/App" "$app/Frameworks/Flutter.framework/Flutter"; do
  test -s "$binary"
  file "$binary"
  "$isim" info "$binary"
done
llvm-nm "$app/Runner" | grep 'RegisterLabPlugin' > "$tmp/plugin-symbol.txt"
cat "$tmp/plugin-symbol.txt"
test -s "$app/Frameworks/App.framework/flutter_assets/kernel_blob.bin"
cmp "$root/flutter-app/assets/lab.txt" "$app/Frameworks/App.framework/flutter_assets/assets/lab.txt"
python3 - "$app" <<'PY'
import pathlib, plistlib, sys
app = pathlib.Path(sys.argv[1])
for p in (app, app / 'Frameworks/App.framework', app / 'Frameworks/Flutter.framework'):
    d = plistlib.loads((p / 'Info.plist').read_bytes())
    exe = p / d['CFBundleExecutable']
    assert exe.is_file() and exe.stat().st_size > 0, exe
    print('BUNDLE VERIFIED:', exe.relative_to(app))
PY
tar -czf "$root/lab-output/LabFlutter.app.tar.gz" -C "$tmp" LabFlutter.app
ls -lh "$root/lab-output/LabFlutter.app.tar.gz"
sha256sum "$root/lab-output/LabFlutter.app.tar.gz"
echo FLUTTER_DEBUG_APP_BUNDLE_COMPILED_ON_LINUX
