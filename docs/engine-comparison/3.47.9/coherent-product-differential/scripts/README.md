# Reproduce without downloading reference into Git

Run in a clean scratch directory, never commit reference binary/dSYM or generated payloads. Python 3.12, pip install lief==0.17.1 pyelftools==0.32.
```sh
curl -fL 'https://storage.googleapis.com/flutter_infra_release/flutter/89c39edfdfae2949f6806e4a315c0c08522238b7/ios-release/artifacts.zip' -o official.zip
printf '%s  %s\n' 74ae4aafa7dcef5a96d0a7bddd727fb8c2bf73617d45cb01440c5820952cbf43 official.zip | sha256sum -c -
unzip -p official.zip Flutter.xcframework/ios-arm64/Flutter.framework/Flutter > official
unzip -p official.zip extension_safe/Flutter.xcframework/ios-arm64/Flutter.framework/Flutter > official_ext
unzip -p official.zip Flutter.xcframework/ios-arm64/dSYMs/Flutter.framework.dSYM/Contents/Resources/DWARF/Flutter > official.dwarf
unzip -p official.zip Flutter.xcframework/ios-arm64/dSYMs/Flutter.framework.dSYM/Contents/Resources/Relocations/aarch64/Flutter.yml > official-reloc.yml
# Obtain artifact 18447848141 from run 53254020897 via authorized GitHub Actions API or artifact download.
# Name ZIP candidate.zip; confirm its exact SHA and extract actual dylib.
printf '%s  %s\n' 7becfa4bf9b459b98b566176c92de48dd40c79b00128323dc64d36643fe39d37 candidate.zip | sha256sum -c -
unzip -p candidate.zip coherent-product-native.dylib > candidate
printf '%s  %s\n' 7a0ec59704ff455ed056fb935dc6ed07a24f14cd3ec19d9a506661de285dfad3 candidate | sha256sum -c -
python path/to/scripts/basic.py
python path/to/scripts/objc.py
python path/to/scripts/dsym.py
python path/to/scripts/shaders.py
python path/to/scripts/dwarf_attrs.py
```
Expected exact hashes of large regenerated lists in index.json. The scripts generate all common, missing and candidate-only lists; official-only lists, actual source attribution, ObjC and shader comparison are persisted. No target runtime test.
