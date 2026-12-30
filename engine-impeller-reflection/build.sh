#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-impeller-reflection-retry-stage"
out="$root/lab-output/engine-impeller-reflection-retry-stage"
focus="${ENGINE_GN_FOCUS:-framework}"
case "$focus" in framework|dart-aot|skia|metal-objects|boringssl) ;; *) exit 2 ;; esac
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
dart=a1c36d80a694895d4174b7229251261d7d524d2d
skia=0e5d8d1be81b22f5529a41cf4810dd89b63527ba
gn_rev=81b24e01531ecf0eff12ec9359a555ec3944ec4e
case "$(uname -m)" in
  x86_64) host=x64; cipd=linux-amd64; gn_sha=cd330cb4f4e0d8e5c82ca3a583798ea5337fd01308952dbe227c9dd8bc51d854 ;;
  aarch64) host=arm64; cipd=linux-arm64; gn_sha=778da809d9fdf636ffe3d2572cfa3590782a12a175f3374e303aec77cb339a32 ;;
  *) exit 2 ;;
esac
echo "PHASE prepare-host-tools"
timeout --kill-after=15s 5m sudo apt-get update -qq
timeout --kill-after=15s 5m sudo apt-get install -y --no-install-recommends clang-20 llvm-20 lld-20 ninja-build
export PATH="/usr/lib/llvm-20/bin:$PATH"
export NINJA_STATUS='[%f/%t %es] '
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
echo "PHASE fetch-engine"
timeout --kill-after=15s 5m git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
timeout --kill-after=15s 5m git -C "$checkout" sparse-checkout set engine/src engine/scripts bin/internal
timeout --kill-after=15s 5m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
hash="$("$checkout"/bin/internal/content_aware_hash.sh)"
echo "engine=$rev content_hash=$hash dart=$dart skia=$skia" | tee "$out/versions.txt"
src="$checkout/engine/src"
curl -fLsS --retry 2 --max-time 120 "https://chrome-infra-packages.appspot.com/dl/gn/gn/$cipd/+/git_revision:$gn_rev" -o "$work/gn.zip"
echo "$gn_sha  $work/gn.zip" | sha256sum -c
unzip -p "$work/gn.zip" gn > "$work/gn"
chmod +x "$work/gn"
"$work/gn" --version | tee -a "$out/versions.txt"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
# The path is genuine but only contains compatibility headers, not Apple's
# SDK/Swift modules or library stubs. Correct device preprocessor identity.
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    import re
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s)
    assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
python3 "$root/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
python3 "$root/scripts/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"

args="target_os=\"ios\" target_cpu=\"arm64\" dart_target_arch=\"arm64\" is_debug=false flutter_runtime_mode=\"release\" use_ios_simulator=false ios_use_simulator=false buildtools_path=\"//flutter/buildtools\" enable_unittests=false is_clang=true use_rbe=false ios_sdk_path=\"$sdk\" engine_version=\"$rev\" content_hash=\"$hash\" skia_version=\"$skia\" dart_version=\"$dart\" shell_enable_metal=true skia_use_metal=true shell_enable_gl=false skia_use_gl=false slimpeller=true skia_enable_ganesh=false skia_enable_graphite=false skia_gl_standard=\"gles\""
cd "$src"
probe() {
  local name="$1"; shift; local rc=0
  echo "PROBE_START $name at $(date -u +%FT%TZ)"
  "$@" 2>&1 | tee "$out/$name.log" || rc=$?
  printf '%s\n' "$rc" > "$out/$name.exit"
  echo "PROBE $name exit=$rc"
}
# Control: exact upstream code, same arguments as the patched experiment.
probe vanilla "$work/gn" gen out/vanilla --script-executable="$(command -v python3)" --check --args="$args"
patch="$root/patches/flutter-engine-linux-host-gn.patch"
git -C "$checkout" apply --check --directory=engine/src "$patch"
git -C "$checkout" apply --directory=engine/src "$patch"
cp "$patch" "$out/applied.patch"
git -C "$checkout" diff --stat
# No fake gclient files: these are the two exact pinned Flutter DEPS defaults.
python3 - "$checkout/DEPS" <<'PY'
import ast,sys
t=ast.parse(open(sys.argv[1]).read())
a={n.targets[0].id:n.value for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
v={k.value:x.value for k,x in zip(a['vars'].keys,a['vars'].values) if isinstance(k,ast.Constant) and isinstance(x,ast.Constant)}
assert ast.literal_eval(a['gclient_gn_args'])==['checkout_llvm','build_devtools_from_sources']
assert v['checkout_llvm'] is False and v['build_devtools_from_sources'] is False
PY
# Install the exact upstream Linux host sysroot (not an Apple target SDK).
echo "PHASE install-upstream-linux-sysroot"
timeout --kill-after=15s 5m python3 "$src/build/linux/sysroot_scripts/install-sysroot.py" --arch="$host"
for i in $(seq 1 35); do
  df -h "$work"
  probe "gn-$i" "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args"
  if [ "$(cat "$out/gn-$i.exit")" = 0 ]; then
    echo FULL_GN_GRAPH_GENERATED > "$out/status.txt"
    cp out/ios_release/args.gn "$out/actual-args.gn"
    "$work/gn" desc out/ios_release //flutter/shell/platform/darwin/ios:flutter_framework deps --all --script-executable="$(command -v python3)" > "$out/framework-dependencies.txt"
    grep -n -m1 '^build flutter_framework:' out/ios_release/build.ninja | tee "$out/ninja-target.txt"
    # Only genuine pinned header dependencies and source tree, no other objects.
    test "$(git -C "$src/flutter/third_party/skia" rev-parse HEAD)" = "$skia"
    test "$(git -C "$src/third_party/abseil-cpp" rev-parse HEAD)" = ff6e8ce3e932c16cebd1611c8fc42c45080a0e55
    for dep in "$src/flutter/third_party/skia" "$src/third_party/abseil-cpp"; do
      timeout --kill-after=15s 3m git -C "$dep" sparse-checkout disable
      git -C "$dep" diff --exit-code
    done
    git -C "$checkout" diff --exit-code -- engine/src/flutter/impeller/display_list engine/src/flutter/impeller/base engine/src/flutter/impeller/tessellator engine/src/flutter/impeller/runtime_stage engine/src/flutter/impeller/skia_conversions
    git -C "$src/flutter/third_party/skia" rev-parse HEAD > "$out/skia-source-revision.txt"
    git -C "$src/third_party/abseil-cpp" rev-parse HEAD > "$out/abseil-source-revision.txt"
    cmp "$out/TargetConditionals.device.h" "$RUNNER_TEMP/tonic-profile/TargetConditionals.device.h"
    cmp "$out/public-headers.patch" "$RUNNER_TEMP/tonic-profile/public-headers.patch"
    cmp "$out/metal-public-headers.patch" "$RUNNER_TEMP/tonic-profile/metal-public-headers.patch"

    # Exact Linux-host Clang pin; use only original generated device commands.
    clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
    clang_dir="$src/flutter/buildtools/linux-$host/clang"
    mkdir -p "$clang_dir"
    curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$work/clang.zip"
    echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/impeller\/(display_list|base|tessellator|runtime_stage|skia_conversions)\/.*\.o$/ {print $1}' | sort -u > "$out/all-graphics-device-targets.txt"
    python3 - "$RUNNER_TEMP/global-index/baseline-missing-valid-payload.csv" "$RUNNER_TEMP/coverage/coverage-targets.csv" "$out" <<'PY'
import collections,csv,hashlib,json,os,pathlib,sys
p,q,out=map(pathlib.Path,sys.argv[1:])
groups={"display_list":12,"base":7,"tessellator":2,"runtime_stage":1,"skia_conversions":1}
candidate=lambda r:any(r["target"].startswith("obj/flutter/impeller/"+k+"/") for k in groups)
missing={r["target"]:r for r in csv.DictReader(p.open()) if candidate(r)}
coverage={r["target"]:r for r in csv.DictReader(q.open()) if r["target"] in missing}
actual=set((out/"all-graphics-device-targets.txt").read_text().splitlines())
counts=collections.Counter("skia_conversions" if "skia_conversions" in pathlib.Path(t).name else t.split("/")[3] for t in missing)
assert len(missing)==len(coverage)==23 and counts==groups and set(missing)==set(coverage) and set(missing)<=actual
assert all(r["status"]=="missing-retained-target-evidence" and int(r["native_occurrences"])==int(r["bitcode_occurrences"])==0 for r in coverage.values())
prior=pathlib.Path(os.environ["RUNNER_TEMP"])/"graphics-prior"
manifest=json.loads((prior/"graphics-native-manifest.json").read_text())
assert manifest["verified"]==14 and manifest["actual_cc1_equal_count"]==23
old={r["target"]:r for r in manifest["objects"] if "native_sha256" in r}
bad={r["target"]:r for r in manifest["objects"] if "native_sha256" not in r}
assert len(old)==14 and len(bad)==9 and set(old)|set(bad)==set(missing) and set(old).isdisjoint(bad)
for t,r in old.items():
    assert hashlib.sha256((prior/"native"/t).read_bytes()).hexdigest()==r["native_sha256"]
    assert hashlib.sha256((prior/"original"/t).read_bytes()).hexdigest()==r["original_sha256"]
assert all("/display_list/" in t and ("advanced_blend.frag.h" in r["error"] or "porter_duff_blend.vert.h" in r["error"]) for t,r in bad.items())
assert hashlib.sha256((prior/manifest["archive_name"]).read_bytes()).hexdigest()==manifest["archive_sha256"]
print("REFLECTION_RETRY_EXACT_TARGETS",len(bad),"UNCHANGED_VERIFIED",len(old),"RETAINED_RECOMPILE_OVERLAP",0)
(out/"graphics-targets.txt").write_text("\n".join(sorted(bad))+"\n")
(out/"coverage-evidence.json").write_text(json.dumps([coverage[t] for t in sorted(bad)],indent=2)+"\n")
(out/"prior-native-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
PY
    # Real GN host-flatc generated schema bytes from earlier runtime artifact.
    # Verify exact original FBS inputs and outputs before copying. Never run
    # offline shader compilation or synthesize a shader/reflection header.
    mkdir -p "$out/generated-schema-headers" out/ios_release/gen/flutter/impeller/runtime_stage
    python3 - "$RUNNER_TEMP/runtime-schema" "$out" "out/ios_release" <<'PY'
import hashlib,pathlib,shutil,sys
prior,out,build=map(pathlib.Path,sys.argv[1:])
lines=(prior/"runtime-schema-generated-shas.txt").read_text().splitlines()
hashes={pathlib.Path(x.split(None,1)[1]).name:x.split()[0] for x in lines}
assert len(hashes)==2 and set(hashes)=={"runtime_stage_types_flatbuffers.h","runtime_stage_flatbuffers.h"}
sourcehashes={pathlib.Path(x.split(None,1)[1]).name:x.split()[0] for x in (prior/"runtime-schema-input-shas.txt").read_text().splitlines()}
assert len(sourcehashes)==2
for name,sha in sourcehashes.items():
    p=build.parent.parent/"flutter/impeller/runtime_stage"/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
for name,sha in hashes.items():
    p=prior/"generated-schema-headers"/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    shutil.copyfile(p,build/"gen/flutter/impeller/runtime_stage"/name)
    shutil.copyfile(p,out/"generated-schema-headers"/name)
print("REUSED_GENUINE_GN_SCHEMA_HEADERS",hashes)
PY
    cp "$RUNNER_TEMP/runtime-schema/runtime-schema-generated-shas.txt" "$out/runtime-schema-generated-shas.txt"
    cp "$RUNNER_TEMP/runtime-schema/runtime-schema-input-shas.txt" "$out/runtime-schema-input-shas.txt"
    mapfile -t targets < "$out/graphics-targets.txt"
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/graphics-batch-commands.txt"
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/graphics-batch-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/header-only-deps.txt"
    # Official matching Linux host impellerc only; never extract an iOS engine,
    # invoke Apple Metal compiler, or run the entity Ninja graph.
    curl -fLsS --retry 2 --max-time 180 "https://storage.googleapis.com/flutter_infra_release/flutter/$rev/linux-x64/artifacts.zip" -o "$work/official-host.zip"
    echo "bd60f5b3f8d6d3e63594e3a2f1346ac45b43ea58005e9d5b1f53bd117f466f16  $work/official-host.zip" | sha256sum -c
    unzip -p "$work/official-host.zip" impellerc > "$work/impellerc"
    echo "6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7  $work/impellerc" | sha256sum -c
    chmod 755 "$work/impellerc"
    file "$work/impellerc" | tee "$out/host-impellerc-file.txt"
    python3 -u "$root/engine-impeller-reflection/generate-reflection.py" "$src/out/ios_release" "$work/impellerc" "$out"
    python3 -u "$root/engine-impeller-reflection/compile-batch.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/coverage"
    exit 0
  fi
  # Resolve only actual missing GN input repositories, using exact DEPS URLs
  # and revisions, with a bounded count. Don't download arbitrary URLs or
  # fabricate missing generated headers/toolchain files.
  if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/gn-$i.log" "$checkout/DEPS" | tee "$out/fetch-$i.log"; then
    echo "FULL_ENGINE_GN_BLOCKED at iteration $i" | tee "$out/status.txt"
    exit 1
  fi
  gclient="$src/flutter/third_party/dart/build/config/gclient_args.gni"
  if [ -d "$(dirname "$gclient")" ] && [ ! -e "$gclient" ]; then
    printf '# Generated from pinned Flutter DEPS defaults.\ncheckout_llvm = false\nbuild_devtools_from_sources = false\n' > "$gclient"
    cp "$gclient" "$out/gclient_args.gni"
  fi
done
echo "FULL_ENGINE_GN_BLOCKED: dependency resolution iteration limit reached" | tee "$out/status.txt"
exit 1
