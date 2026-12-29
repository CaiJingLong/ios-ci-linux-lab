#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compat-setup.sh"
adapt_headers
"$isim" cc -Wall -Werror -fblocks -include "$root/flutter-app/compat-headers.h" -F "$frameworks" -c "$root/flutter-app/Runner.m" -o "$tmp/Runner.o"
file "$tmp/Runner.o"
echo "FLUTTER_RUNNER_OBJECT_COMPILED"
"$isim" cc "$tmp/Runner.o" -F "$frameworks" -framework Flutter -framework UIKit -framework Foundation -Wl,-rpath,@executable_path/Frameworks -o "$tmp/Runner"
file "$tmp/Runner"
"$isim" info "$tmp/Runner"
echo "FLUTTER_RUNNER_LINKED"
