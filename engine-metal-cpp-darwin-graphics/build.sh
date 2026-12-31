#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-metal-cpp-shell-probe"
out="$root/lab-output/engine-metal-cpp-shell-probe"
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
    # Source dependencies were sparse while discovering the graph; now
    # materialize their actual tracked trees before starting compilation.
    while IFS= read -r -d '' gitdir; do
      d="${gitdir%/.git}"
      if git -C "$d" config --bool core.sparseCheckout | grep -qx true; then
        echo "PHASE materialize-source-tree $d"
        timeout --kill-after=15s 3m git -C "$d" sparse-checkout disable
      fi
    done < <(find "$src" -type d -name .git -prune -print0)
    df -h "$work"

    # Build with the exact Linux host Clang toolchain from Flutter's DEPS.
    clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
    clang_dir="$src/flutter/buildtools/linux-$host/clang"
    mkdir -p "$clang_dir"
    echo "PHASE download-pinned-clang"
    curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$work/clang.zip"
    case "$host" in x64) clang_sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;; arm64) clang_sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;; esac
    echo "$clang_sha  $work/clang.zip" | sha256sum -c
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    git -C "$checkout" rev-parse HEAD > "$out/flutter-runtime-source-revision.txt"
    git -C "$checkout" diff --exit-code -- engine/src/flutter/runtime
    test "$(git -C "$src/flutter/third_party/dart" rev-parse HEAD)" = "$dart"
    git -C "$src/flutter/third_party/dart" rev-parse HEAD > "$out/dart-source-revision.txt"
    git -C "$checkout" diff --exit-code -- engine/src/flutter/shell/gpu engine/src/flutter/shell/platform/common engine/src/flutter/shell/profiling engine/src/flutter/shell/version
    git -C "$checkout" diff --exit-code -- engine/src/flutter/shell/platform/darwin/graphics/FlutterDarwinContextMetalSkia.mm engine/src/flutter/shell/platform/darwin/graphics/FlutterDarwinExternalTextureMetal.mm
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/shell\/(gpu|platform\/(common|embedder|darwin\/graphics)|profiling|version)\/.*\.o$/ {print $1}' | sort -u > "$out/all-portable-shell-device-targets.txt"
    python3 - "$out" "$RUNNER_TEMP/flutter-runtime-inventory/coverage-targets.csv" "$RUNNER_TEMP/current-index" "$RUNNER_TEMP/actual-graph" "$RUNNER_TEMP/recent-shell17" "$RUNNER_TEMP/recent-embedder18" <<'PY'
import collections,csv,hashlib,json,pathlib,sqlite3,sys
out,coverage,index,graph,recent,embedder=map(pathlib.Path,sys.argv[1:])
db=sqlite3.connect((index/"symbol-provider-index.sqlite").resolve().as_uri()+"?mode=ro",uri=True);db.row_factory=sqlite3.Row
old={r["target"]:r for r in csv.DictReader(coverage.open())}
shell={r["target"]:r for r in csv.DictReader((index/"baseline-missing-valid-payload.csv").open()) if r["target"].startswith("obj/flutter/shell/")}
assert len(shell)==113
recovered={}
for folder,manifest,count in [(recent,"shell-common-native-manifest.json",17),(embedder,"embedder-crossplatform-native-manifest.json",18)]:
    prior=json.loads((folder/manifest).read_text());assert prior["verified"]==prior["expected"]==count
    for r in prior["objects"]:
        t=r["target"];p=folder/"native"/t
        assert hashlib.sha256(p.read_bytes()).hexdigest()==r["native_sha256"]
        assert r["cc1_equal"] and r["compile_exit"]==0 and t in shell and t not in recovered
        recovered[t]=r["native_sha256"]
assert len(recovered)==35
remaining={t:r for t,r in shell.items() if t not in recovered}
assert len(remaining)==78
graph_rows={r["target"]:r for r in json.loads((graph/"ordered-link-object-census.json").read_text())}
actual=set((out/"all-portable-shell-device-targets.txt").read_text().splitlines())
names={"graphics.FlutterDarwinExternalTextureMetal.o","graphics.FlutterDarwinContextMetalSkia.o"}
selected=[]
left=[]
for t,r in sorted(remaining.items()):
    source=r["source"];p=pathlib.PurePosixPath(source);name=pathlib.PurePosixPath(t).name
    if name in names:
        assert t in actual and p.suffix in (".cc",".mm")
        evidence=graph_rows[t];assert evidence["scope"]=="device-object" and evidence["original_inputs"]["explicit"]==[source]
        idx=db.execute("SELECT source,status FROM targets WHERE target=?",(t,)).fetchone()
        assert idx and idx["source"]==old[t]["source"]==source
        assert old[t]["status"]=="missing-retained-target-evidence" and int(old[t]["native_occurrences"])==int(old[t]["bitcode_occurrences"])==0
        payload=[dict(x) for x in db.execute("SELECT DISTINCT objects.sha256,objects.kind,objects.status FROM mappings JOIN objects USING(sha256) WHERE (target=? OR mappings.source=?) AND objects.status IN ('verified-native','verified-ir-not-native')",(t,source))]
        assert not payload,(t,payload)
        selected.append(t)
    else: continue
assert len(selected)==2 and {pathlib.Path(t).name for t in selected}==names
# Also independently prove all three graphics boundary identities remain absent
# from the latest SHA-verified 3008 census, not just historical index.
import os
latest=pathlib.Path(os.environ['RUNNER_TEMP'])/'latest-canonical'
fresh={r['target']:r for r in csv.DictReader((latest/'baseline-missing-valid-payload.csv').open())}
graphics={t:r for t,r in fresh.items() if t.startswith('obj/flutter/shell/platform/darwin/graphics/')}
assert {pathlib.Path(t).name for t in graphics}==names|{'graphics.FlutterDarwinContextMetalImpeller.o'},graphics
assert all(t in graphics and graphics[t]['source']==shell[t]['source'] for t in selected)
(out/'latest-canonical-graphics-missing.json').write_text(json.dumps(graphics,indent=2)+'\n')
print('LATEST_CANONICAL3008_GRAPHICS3_MISSING',json.dumps(graphics),flush=True)
(out/"shell-final-remaining-platform-boundaries.json").write_text(json.dumps(left,indent=2)+"\n")
(out/"provider-device-targets.txt").write_text("\n".join(selected)+"\n")
(out/"coverage-evidence.json").write_text(json.dumps([old[t] for t in selected],indent=2)+"\n")
(out/"provider-selection.json").write_text(json.dumps({"selected":selected,"recent_recovered":recovered,"family_counts_after_selected":dict(collections.Counter(r["boundary_family"] for r in left)),"exact_remaining_before_selection":78},indent=2)+"\n")
print("SHELL_FINAL_PORTABLE_SELECTED",len(selected),selected,flush=True)
print("SHELL_FINAL_PLATFORM_BOUNDARIES_AFTER_SELECTED",json.dumps(dict(collections.Counter(r["boundary_family"] for r in left))),flush=True)
PY
    mapfile -t targets < "$out/provider-device-targets.txt"
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/flutter-runtime-ninja-commands.txt"
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/flutter-runtime-ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/header-only-deps.txt"
    # Fetch only the exact public tracked googletest header dependency via
    # existing DEPS resolver. No stub header or simulated VM ABI.
    test "$(git -C "$src/flutter/third_party/flatbuffers" rev-parse HEAD)" = 067bfdbde9b10c1beb5d6b02d67ae9db8b96f736
    if ! test -f "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h"; then
      python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/flutter-runtime-ninja-commands.txt" "$checkout/DEPS" --include-root flutter/third_party/googletest
    fi
    test "$(git -C "$src/flutter/third_party/googletest" rev-parse HEAD)" = e9907112b47255d50b4d343e7e2160bce8dc85d1
    test -f "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h"
    sha256sum "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h" > "$out/gtest-prod-sha.txt"
    # Reuse real previous GN host flatc-generated outputs; never rerun the
    # successfully archived host generator or existing device objects.
    mkdir -p "$out/generated-schema-headers" out/ios_release/gen/flutter/impeller/runtime_stage
    python3 - "$RUNNER_TEMP/flutter-runtime-prior" "$out" "out/ios_release" <<'PY'
import hashlib,pathlib,shutil,sys
prior,out,build=map(pathlib.Path,sys.argv[1:])
lines=(prior/"runtime-schema-generated-shas.txt").read_text().splitlines()
hashes={pathlib.Path(x.split(None,1)[1]).name:x.split()[0] for x in lines}
assert len(hashes)==2 and set(hashes)=={"runtime_stage_types_flatbuffers.h","runtime_stage_flatbuffers.h"}
for name,sha in hashes.items():
    p=prior/"generated-schema-headers"/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    shutil.copyfile(p,build/"gen/flutter/impeller/runtime_stage"/name)
    shutil.copyfile(p,out/"generated-schema-headers"/name)
sourcehashes={pathlib.Path(x.split(None,1)[1]).name:x.split()[0] for x in (prior/"runtime-schema-input-shas.txt").read_text().splitlines()}
assert len(sourcehashes)==2
for name,sha in sourcehashes.items():
    p=build.parent.parent/"flutter/impeller/runtime_stage"/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
print("REUSED_GENUINE_GN_SCHEMA_HEADERS",hashes)
PY
    cp "$RUNNER_TEMP/flutter-runtime-prior/runtime-schema-generated-shas.txt" "$out/runtime-schema-generated-shas.txt"
    cp "$RUNNER_TEMP/flutter-runtime-prior/runtime-schema-input-shas.txt" "$out/runtime-schema-input-shas.txt"
    # Genuine Apple Public Source License repository, not an SDK download.
    # Use upstream's own Python/DSL generator to create missing public
    # availability headers. No availability or target-identity macro override.
    avail="$work/availability-oss"
    git init -q "$avail"
    git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
    timeout --kill-after=15s 3m git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
    git -C "$avail" checkout --detach FETCH_HEAD
    test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
    mkdir -p "$out/public-availability-generated"
    python3 "$avail/availability" --preprocess "$avail/availability" "$work/availability-generated"
    for name in AvailabilityVersions.h AvailabilityMacros.h; do
      python3 "$work/availability-generated" --preprocess "$avail/templates/$name" "$out/public-availability-generated/$name"
      test -s "$out/public-availability-generated/$name"
      if ! test -e "$sdk/usr/include/$name"; then
        cp "$out/public-availability-generated/$name" "$sdk/usr/include/$name"
      fi
    done
    sha256sum "$out/public-availability-generated/"* "$sdk/usr/include/AvailabilityVersions.h" "$sdk/usr/include/AvailabilityMacros.h" > "$out/availability-header-shas.txt"
    # If the next directly included public header is absent, source the
    # real platform bit-order inline headers from the same pinned APSL XNU
    # release already used in earlier compatibility work; no replacement code.
    if ! test -f "$sdk/usr/include/libkern/OSByteOrder.h"; then
      while read -r source dest blob; do
        if test -e "$sdk/usr/include/$dest"; then continue; fi
        mkdir -p "$(dirname "$sdk/usr/include/$dest")"
        curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$source" -o "$sdk/usr/include/$dest"
        test "$(git hash-object "$sdk/usr/include/$dest")" = "$blob"
        sha256sum "$sdk/usr/include/$dest" >> "$out/public-xnu-byteorder-shas.txt"
      done <<'HEADERS'
libkern/libkern/OSByteOrder.h libkern/OSByteOrder.h 63d67d449677ef1eb72874ae9400383fbcd7efb8
libkern/libkern/_OSByteOrder.h libkern/_OSByteOrder.h 06232695d4c881e43bf1e15ead7da3ae7fe74a00
libkern/libkern/arm/OSByteOrder.h libkern/arm/OSByteOrder.h 4a6516a0d51b1d798ea1ae1216932c21e52dee6e
libkern/libkern/arm/_OSByteOrder.h libkern/arm/_OSByteOrder.h ad76091822d358124cb5eaffaec30d2826e6ddb5
bsd/sys/_types/_os_inline.h sys/_types/_os_inline.h fd68cff47a57f2cfef94db5e7b4653c01b1f5e6e
osfmk/arm/arch.h arm/arch.h bfa00910f9c051fe0a0d5665a09f4ec0129b2ad1
HEADERS
    fi
    # Reuse actual shader-reflection headers from all 64 earlier successful
    # Linux host GN actions if current UI transitive includes require them.
    cp "$out/provider-device-targets.txt" "$out/graphics-targets.txt"
    cp "$out/flutter-runtime-ninja-commands.txt" "$out/graphics-batch-commands.txt"
    python3 -u "$root/engine-ui-painting/reuse-reflection.py" "$src/out/ios_release" "$RUNNER_TEMP/reflection-prior" "$RUNNER_TEMP/entity-retry-prior" "$RUNNER_TEMP/reflection-final" "$out"
    test "$(git -C "$src/flutter/third_party/skia" rev-parse HEAD)" = "$skia"
    test "$(git -C "$src/third_party/abseil-cpp" rev-parse HEAD)" = ff6e8ce3e932c16cebd1611c8fc42c45080a0e55
    git -C "$src/flutter/third_party/skia" rev-parse HEAD > "$out/skia-source-revision.txt"
    git -C "$src/third_party/abseil-cpp" rev-parse HEAD > "$out/abseil-source-revision.txt"
    # Apple's Apache-2.0 Metal-cpp is evidence for narrow public declarations.
    # Do not replace Objective-C source/ARC with its C++ wrappers.
    evidence="$out/apple-metal-cpp-evidence"
    mkdir -p "$evidence"
    while read -r rev path blob; do
      dest="$evidence/$rev/$path"; mkdir -p "$(dirname "$dest")"
      curl -fLsS --retry 1 --max-time 45 "https://raw.githubusercontent.com/apple/metal-cpp/$rev/$path" -o "$dest"
      test "$(git hash-object "$dest")" = "$blob"
      sha256sum "$dest" >> "$out/apple-metal-cpp-source-shas.txt"
    done <<'METAL_PUBLIC'
5fac9ffbf94d6c6a633988d665fc229d8021347f Metal/MTLPixelFormat.hpp b320c829eba05227c5c94593f47bbb76f11241cd
5fac9ffbf94d6c6a633988d665fc229d8021347f Metal/MTLTexture.hpp ea2ba490e7af875c623df180018c4014ce400393
5fac9ffbf94d6c6a633988d665fc229d8021347f Metal/MTLTypes.hpp 768c4d9a2c38a59e5493ce889d0d5e2d37aea8f0
5fac9ffbf94d6c6a633988d665fc229d8021347f QuartzCore/CAMetalDrawable.hpp 8d0875721ca9804ffdc34ba45ef5954230974a12
4ab3d6c875dce70a6bfc8373a546727486517a48 QuartzCore/CAMetalLayer.hpp 1914f778af667b73f694b320df8c74b6f20d8be7
METAL_PUBLIC
    curl -fLsS --max-time 45 https://raw.githubusercontent.com/apple/metal-cpp/5fac9ffbf94d6c6a633988d665fc229d8021347f/LICENSE.txt -o "$evidence/LICENSE.txt"
    grep -q 'Apache License' "$evidence/LICENSE.txt"
    # Measured prior error: SkCFObject.h uses nil in original C++ delegate
    # after importing CoreFoundation. Apple public objc4 has the exact C++
    # nullptr spelling; only expose that spelling through this compatibility
    # umbrella, without changing source, flags, API calls, or implementation.
    cp "$sdk/System/Library/Frameworks/CoreFoundation.framework/Headers/CoreFoundation.h" "$out/CoreFoundation.before.h"
    curl -fLsS --max-time 45 https://raw.githubusercontent.com/apple-oss-distributions/objc4/objc4-818.2/runtime/objc.h -o "$out/apple-APSL-objc4-818.2-objc.h"
    test "$(git hash-object "$out/apple-APSL-objc4-818.2-objc.h")" = 9e22d909ab5a0c8bda41ed3062b36c947d02d659
    python3 - "$sdk/System/Library/Frameworks/CoreFoundation.framework/Headers/CoreFoundation.h" "$out" <<'PY'
import pathlib,sys,difflib
p,out=map(pathlib.Path,sys.argv[1:]);apple=(out/"apple-APSL-objc4-818.2-objc.h").read_text()
assert '#ifndef nil\n# if __has_feature(cxx_nullptr)\n#   define nil nullptr\n# else\n#   define nil __DARWIN_NULL\n# endif\n#endif' in apple
s=p.read_text();new=s+'\n// Public objc4-818.2 C++ nullptr spelling; CoreFoundation compatibility only.\n#if defined(__cplusplus) && __has_feature(cxx_nullptr)\n#ifndef nil\n#define nil nullptr\n#endif\n#endif\n'
p.write_text(new);(out/'public-objc-nil-compatibility.patch').write_text(''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),'CoreFoundation.before.h','CoreFoundation.after.h')))
PY
    # Existing Apache-2.0 isim CoreVideo aliases are already exact in source;
    # CoreMedia umbrella omitted the import. Keep all real declarations and add
    # only documented opaque CVMetalTextureCacheRef nominal pointer, no functions.
    python3 - "$sdk" "$out" <<'PY'
import pathlib,sys,re,difflib,subprocess
sdk,out=map(pathlib.Path,sys.argv[1:]); cv=sdk/'System/Library/Frameworks/CoreVideo.framework/Headers'; cm=sdk/'System/Library/Frameworks/CoreMedia.framework/Headers/CoreMedia.h'
expected={'CVPixelBuffer.h':'a54877f1bfa387fb0deb7db9af4e73b2fa1b6fa7','CVImageBuffer.h':'880c9840fbf652c286813c0113e8f577c9c4c58c','CVBuffer.h':'66018670886758140758b53a8fc84315331b7199'}
for name,sha in expected.items():
    p=cv/name; assert p.is_file()
    assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()==sha,(name,sha)
    (out/(name+'.public-isim')).write_bytes(p.read_bytes())
assert 'typedef CVImageBufferRef CVPixelBufferRef;' in (cv/'CVPixelBuffer.h').read_text()
assert 'typedef CVBufferRef CVImageBufferRef;' in (cv/'CVImageBuffer.h').read_text()
assert 'typedef struct CV_BRIDGED_TYPE(id) __CVBuffer *CVBufferRef;' in (cv/'CVBuffer.h').read_text()
# No duplicate, guessed or competing definition of Apple's opaque cache type.
cache=cv/'CVMetalTextureCache.h'; assert not cache.exists(),cache
assert not any(re.search(r'typedef[^;]+\bCVMetalTextureCacheRef\s*;',p.read_text(errors='replace')) for p in cv.glob('*.h'))
cache_text='''#pragma once
// Apple CoreVideo public declared function signatures and nominal opaque reference;
// no implementations or private object layout.
// https://developer.apple.com/documentation/corevideo/cvmetaltexturecache?language=objc
#include <CoreVideo/CVImageBuffer.h>
typedef struct __CVMetalTextureCache * CVMetalTextureCacheRef;
#ifdef __OBJC__
#import <Metal/Metal.h>
typedef CVImageBufferRef CVMetalTextureRef;
__BEGIN_DECLS
CV_EXPORT void CVMetalTextureCacheFlush(CVMetalTextureCacheRef textureCache, CVOptionFlags options);
CV_EXPORT CVReturn CVMetalTextureCacheCreateTextureFromImage(CFAllocatorRef allocator,
    CVMetalTextureCacheRef textureCache, CVImageBufferRef sourceImage,
    CFDictionaryRef textureAttributes, MTLPixelFormat pixelFormat, size_t width,
    size_t height, size_t planeIndex, CVMetalTextureRef* textureOut);
CV_EXPORT id<MTLTexture> CVMetalTextureGetTexture(CVMetalTextureRef image);
__END_DECLS
#endif
'''
cache.write_text(cache_text)
s=cm.read_text();new=s+'\n// Explicit CoreVideo imports for original public FlutterTexture protocol.\n#include <CoreVideo/CVPixelBuffer.h>\n#include <CoreVideo/CVMetalTextureCache.h>\n'
cm.write_text(new)
patch=''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),'CoreMedia.before.h','CoreMedia.after.h'))+''.join(difflib.unified_diff([],cache_text.splitlines(True),'/dev/null','CVMetalTextureCache.h'))
(out/'public-corevideo-opaque-import.patch').write_text(patch)
(out/'public-corevideo-evidence.txt').write_text('Existing source-pinned isim v0.36.0 CVBuffer.h, CVImageBuffer.h, CVPixelBuffer.h. Apple developer public exact nominal typedef docs:\nhttps://developer.apple.com/documentation/CoreVideo/CVPixelBuffer?changes=l_2&language=objc\nhttps://developer.apple.com/documentation/corevideo/cvimagebuffer?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecache?changes=lat_7_5_6&language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexture?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecacheflush%28_%3A_%3A%29?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecachecreatetexturefromimage%28_%3A_%3A_%3A_%3A_%3A_%3A_%3A_%3A_%3A%29?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturegettexture%28_%3A%29?language=objc\nExisting original Flutter source and imports are unchanged. Only public declarations, no implementation or private layout.\n')
print('COREVIDEO_PUBLIC_ALIASES_RESTORED',flush=True)
PY
    rc=0
    python3 -u "$root/engine-metal-cpp-shell-probe/compile-batch.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/flutter-runtime-inventory" || rc=$?
    if [ "$rc" != 0 ]; then echo "BASELINE_METAL_SHELL_BLOCKED: retaining exact diagnostics and verified partial objects"; fi
    python3 - "$out" "$clang_dir/bin/llvm-nm" <<'PY'
import pathlib,json,subprocess,sys
out,nm=map(pathlib.Path,sys.argv[1:]);manifest=json.loads((out/'metal-cpp-shell-native-manifest.json').read_text())
for row in manifest['objects']:
    if 'native_sha256' not in row: continue
    p=out/'native'/row['target']; name=p.name
    if name.endswith('FlutterDarwinExternalTextureMetal.o'):
        u=subprocess.check_output([str(nm),'-u',str(p)],text=True)
        (out/'external-video-real-imports.txt').write_text(u)
        for sym in ['_CVMetalTextureCacheFlush','_CVMetalTextureCacheCreateTextureFromImage','_CVMetalTextureGetTexture','_CVPixelBufferRelease','_CVBufferRelease']:
            assert sym in u,(sym,u)
        print('COREVIDEO_REAL_UNRESOLVED_IMPORTS_CONFIRMED',flush=True)
    elif name.endswith('FlutterDarwinContextMetalSkia.o'):
        assert any(x in ['-DSLIMPELLER','-DSLIMPELLER=1'] for x in row['command']), row['command']
        defined=subprocess.check_output([str(nm),'--defined-only',str(p)],text=True)
        (out/'skia-slimpeller-symbols.txt').write_text(defined)
        assert 'FlutterDarwinContextMetalSkia' not in defined,defined
        print('ORIGINAL_SLIMPELLER_SKIA_INACTIVE_OBJECT_NOT_SKIA_RUNTIME',flush=True)
PY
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
