#!/usr/bin/env python3
"""Compile actual generated GN Metal object commands in isolation.

The upstream Ninja target is blocked by Apple's offline compute.metallib
tool. This experiment executes only the original device Clang compile
commands for native source files, never the shader action, never fake
generated headers, and never treats individual objects as a linked backend.
"""
import concurrent.futures
import json
import pathlib
import shlex
import subprocess
import sys

build, compiler_dir, targets_file, output = map(pathlib.Path, sys.argv[1:5])
build = build.resolve()
compiler_dir = compiler_dir.absolute()
output = output.resolve()
expected_root = (build.parent.parent / "flutter/impeller").resolve()
targets = [x.strip() for x in targets_file.read_text().splitlines() if x.strip()]
assert targets
allowed_dir = (build / "obj/flutter/impeller").resolve()

def compile_target(target):
    dest = (build / target).resolve()
    assert dest.is_relative_to(allowed_dir) and dest.suffix == ".o", target
    commands = subprocess.check_output(["ninja", "-C", str(build), "-t", "commands", target], text=True)
    exact = []
    for line in commands.splitlines():
        try:
            argv = shlex.split(line)
        except ValueError:
            continue
        if not argv or "-o" not in argv or "-c" not in argv:
            continue
        if pathlib.Path(argv[0]).absolute() not in (compiler_dir / "clang", compiler_dir / "clang++"):
            continue
        if (build / argv[argv.index("-o") + 1]).resolve() != dest:
            continue
        source = (build / argv[argv.index("-c") + 1]).resolve()
        assert source.is_relative_to(expected_root) and source.parent==expected_root/"renderer" and source.name in ("blit_command.cc","blit_pass.cc","capabilities.cc","command.cc","command_buffer.cc","command_buffer_scheduling_receipt.cc","command_queue.cc","compute_pass.cc","context.cc","render_pass.cc","render_target.cc","sampler_library.cc","snapshot.cc","surface.cc","texture_util.cc","vertex_buffer_builder.cc"), source
        assert "-target" in argv and argv[argv.index("-target") + 1] == "arm64-apple-ios15.0", target
        exact.append((argv, source))
    if len(exact) != 1:
        return {"target": target, "status": "no unique direct toolchain command", "matches": len(exact)}
    argv, source = exact[0]
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run(argv, cwd=build, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
        return {"target": target, "source": str(source.relative_to(expected_root)), "command": argv,
                "status": "compiled" if result.returncode == 0 and dest.is_file() else "compile failed",
                "returncode": result.returncode, "diagnostic": result.stdout}
    except subprocess.TimeoutExpired as e:
        return {"target": target, "source": str(source.relative_to(expected_root)), "status": "compile timeout",
                "diagnostic": str(e.stdout or "")}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(compile_target, targets))
(output / "metal-direct-compile-results.json").write_text(json.dumps(results, indent=2) + "\n")
for r in results:
    print(r["status"], r["target"], flush=True)
    if r["status"] != "compiled":
        print(r.get("diagnostic", ""), flush=True)
count = sum(r["status"] == "compiled" for r in results)
print(f"IMPELLER_RENDERER_REST_DIRECT_OBJECTS {count} / {len(targets)}", flush=True)
sys.exit(0 if count == len(targets) else 1)
