#!/usr/bin/env bash
set -euo pipefail
report="$(realpath "$1")"
mkdir -p "$report"
work="$(mktemp -d)"
cd "$work"
unset SDKROOT DEVELOPER_DIR
export IPHONEOS_DEPLOYMENT_TARGET=15.0 GOTOOLCHAIN=local
uname -a | tee "$report/host.txt"
go version | tee "$report/go-version.txt" || true
rustc --version --verbose | tee "$report/rust-version.txt" || true
clang --version | head -2 | tee "$report/clang-version.txt" || true
probe() {
  local name="$1"; shift
  set +e
  "$@" >"$report/$name.log" 2>&1
  local code=$?
  set -e
  printf '%s\n' "$code" >"$report/$name.exit"
  printf '\nPROBE %s EXIT %s\n' "$name" "$code"
  sed -n '1,25p' "$report/$name.log"
}

cat > probe.rs <<'RS'
#[no_mangle]
pub extern "C" fn rust_probe_add(x: i64, y: i64) -> i64 {
    x.wrapping_add(y)
}
RS
if command -v rustup >/dev/null && command -v rustc >/dev/null; then
  probe rust_target_install rustup target add aarch64-apple-ios
  if [ "$(cat "$report/rust_target_install.exit")" = 0 ]; then
    probe rust_object rustc --edition=2021 --target aarch64-apple-ios --crate-type=lib --emit=obj -C panic=abort probe.rs -o "$report/rust-probe.o"
    probe rust_staticlib rustc --edition=2021 --target aarch64-apple-ios --crate-type=staticlib -C panic=abort --print native-static-libs probe.rs -o "$report/librust_probe.a"
    probe rust_cdylib rustc --edition=2021 --target aarch64-apple-ios --crate-type=cdylib -C panic=abort probe.rs -o "$report/librust_probe.dylib"
  fi
else
  echo "Rust toolchain unavailable on this runner" >"$report/rust-unavailable.txt"
fi

mkdir -p goprobe/pure goprobe/puremain goprobe/cabi
cd goprobe
cat > go.mod <<'MOD'
module example.invalid/ios-cross-probe
go 1.20
MOD
cat > pure/pure.go <<'GO'
package pure
func Add(x int64, y int64) int64 { return x + y }
GO
cat > puremain/main.go <<'GO'
package main
func main() {}
GO
cat > cabi/main.go <<'GO'
package main
import "C"
//export GoProbeAdd
func GoProbeAdd(x C.longlong, y C.longlong) C.longlong { return x + y }
func main() {}
GO
if command -v go >/dev/null; then
  probe go_package env GOOS=ios GOARCH=arm64 CGO_ENABLED=0 go build -o "$report/go-package.a" ./pure
  probe go_nocgo_executable env GOOS=ios GOARCH=arm64 CGO_ENABLED=0 go build -o "$report/go-nocgo-executable" ./puremain
  probe go_carchive env GOOS=ios GOARCH=arm64 CGO_ENABLED=1 CC="clang -target arm64-apple-ios15.0" go build -buildmode=c-archive -o "$report/libgo_probe.a" ./cabi
  if [ -f "$report/go-package.a" ]; then
    go tool pack t "$report/go-package.a" | tee "$report/go-package-members.txt"
  fi
else
  echo "Go toolchain unavailable on this runner" >"$report/go-unavailable.txt"
fi

python3 - "$report" <<'PY'
import json,pathlib,struct,sys
r=pathlib.Path(sys.argv[1])
result={"scope":"No Apple SDK: object/static library/executable diagnostic only; no real iPhone runtime test.",
        "exit_status":{p.stem:int(p.read_text().strip()) for p in r.glob("*.exit")}}
p=r/"rust-probe.o"
if p.exists():
    with p.open("rb") as f:
        h=f.read(32)
        assert len(h)==32 and struct.unpack_from("<II",h)==(0xfeedfacf,0x0100000c), "Not native ARM64 Mach-O"
        assert struct.unpack_from("<I",h,12)[0]==1, "Not MH_OBJECT"
        n,l=struct.unpack_from("<II",h,16)
        b=f.read(l)
    pos=0;platforms=set()
    for _ in range(n):
        cmd,size=struct.unpack_from("<II",b,pos)
        assert size>=8 and pos+size<=len(b)
        if cmd==0x32:
            platforms.add(struct.unpack_from("<I",b,pos+8)[0])
        pos+=size
    assert platforms=={2}, ("Not physical iOS target",platforms)
    result["rust_object"]="Verified ARM64 iPhoneOS MH_OBJECT, LC_BUILD_VERSION platform 2"
for filename in ["librust_probe.a","go-package.a","libgo_probe.a"]:
    p=r/filename
    if p.exists():
        with p.open("rb") as f:
            magic=f.read(8)
        result[filename]={"ar_archive_magic":magic==b"!<arch>\n","bytes":p.stat().st_size}
(r/"outcomes.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result,indent=2))
PY
