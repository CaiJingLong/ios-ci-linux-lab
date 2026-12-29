#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compat-setup.sh"
adapt_headers
"$isim" cc -Wall -Werror -fblocks -include "$root/flutter-app/compat-headers.h" -F "$frameworks" -c "$root/flutter-plugin/LabPlugin.m" -o "$tmp/LabPlugin.o"
file "$tmp/LabPlugin.o"
echo "FLUTTER_PLUGIN_OBJECT_COMPILED"
"$isim" cc -dynamiclib "$tmp/LabPlugin.o" -F "$frameworks" -framework Flutter -framework UIKit -framework Foundation \
  -install_name @rpath/LabPlugin.dylib -o "$tmp/LabPlugin.dylib"
file "$tmp/LabPlugin.dylib"
"$isim" info "$tmp/LabPlugin.dylib"
echo "FLUTTER_PLUGIN_SIMULATOR_LINKED"
