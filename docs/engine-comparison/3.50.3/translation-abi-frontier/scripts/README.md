# Reproduce official symbolic call path (no stock code reuse)

Use scratch directory and LIEF0.17.1. GCS zip and extracted official reference executable/dSYM never committed or used as link inputs:
```sh
curl -fL 'https://storage.googleapis.com/flutter_infra_release/flutter/95122026668d749d712dbdb069255e7385e5029f/ios-release/artifacts.zip' -o official.zip
printf '%s  %s\n' 5abf16a0a11c722414637b7e0bf448c4bb81cbe648f041786b99a4eec9ce1bed official.zip | sha256sum -c -
unzip -p official.zip Flutter.xcframework/ios-arm64/Flutter.framework/Flutter > official
unzip -p official.zip Flutter.xcframework/ios-arm64/dSYMs/Flutter.framework.dSYM/Contents/Resources/DWARF/Flutter > official.dwarf
python audit_official_translation.py official official.dwarf computed.json
sha256sum computed.json
```
Expected SHA5b9cd77e60ee52036ca3c4993ea35550e50f870c179855c3dac3e8c9ab0b7a90. Script emits only names/addresses/branch target facts. Synthetic and Mac-reference exact source pins in ../history/2027-01-02.md; raw reference Apple compilation outputs remain runner-local.
