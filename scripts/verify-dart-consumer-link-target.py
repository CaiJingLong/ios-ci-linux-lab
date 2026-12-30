#!/usr/bin/env python3
"""Assert the real generated Clang link command selects physical arm64 iOS."""
import pathlib
import re
import shlex
import subprocess
import sys

build, compiler, commands, output = map(pathlib.Path, sys.argv[1:])
matches = []
for line in commands.read_text().splitlines():
    if "lab_dart_aot_consumer" not in line or " -o " not in line:
        continue
    argv = shlex.split(line)
    if argv[0] != str(compiler) or "-o" not in argv:
        continue
    if argv[argv.index("-o") + 1] in ("./lab_dart_aot_consumer", "lab_dart_aot_consumer"):
        matches.append(argv)
if len(matches) != 1:
    raise SystemExit(f"Expected one genuine generated consumer link command, got {len(matches)}")
argv = matches[0]
targets = []
for i, token in enumerate(argv):
    if token in ("-target", "--target"):
        targets.append(argv[i+1])
    elif token.startswith(("-target=", "--target=")):
        targets.append(token.split("=", 1)[1])
if len(targets) != 1 or not re.fullmatch(r"arm64-apple-ios[0-9]+(?:\.[0-9]+)*", targets[0]):
    raise SystemExit(f"Wrong or ambiguous device target: {targets}")
expanded = subprocess.run([argv[0], "-###", *argv[1:]], cwd=build, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
output.write_text(expanded.stdout)
print(expanded.stdout, end="")
expanded.check_returncode()
if not re.search(r'-platform_version"?\s+"?ios"?\s+"?[0-9]', expanded.stdout):
    raise SystemExit("Clang driver did not select the real iOS linker platform")
if re.search(r'-platform_version"?\s+"?(macos|ios-simulator)\b', expanded.stdout):
    raise SystemExit("Wrong macOS/simulator linker platform")
print("GENUINE_GN_LINK_DRIVER_PLATFORM_IOS_OK")
