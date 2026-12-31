#!/usr/bin/env bash
set -euo pipefail
o="$GITHUB_WORKSPACE/lab-output/swift56-source"; w="$RUNNER_TEMP/swift56-source"; mkdir -p "$o" "$w"
exec > >(tee "$o/probe.log") 2>&1
# Retrieve previously signed official Linux toolchain digest, not Apple SDK material.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458" > "$o/toolchain-proof.json"
jq -e '.id==18332821458 and .workflow_run.id==52970997053 and .digest=="sha256:b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6"' "$o/toolchain-proof.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458/zip" > "$w/toolchain-proof.zip"
echo "b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6  $w/toolchain-proof.zip" | sha256sum -c
unzip -p "$w/toolchain-proof.zip" toolchain-sha256.txt > "$o/toolchain-sha256.txt"
rm "$w/toolchain-proof.zip"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18334365506" > "$o/previous-group-proof.json"
jq -e '.id==18334365506 and .workflow_run.id==52974569625 and .digest=="sha256:ef64b23946ee563bd2dc9f12bc5fc44a393f2b42cf06591a7ef37630bf2c44ef"' "$o/previous-group-proof.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18334365506/zip" > "$w/previous-group.zip"
echo "ef64b23946ee563bd2dc9f12bc5fc44a393f2b42cf06591a7ef37630bf2c44ef  $w/previous-group.zip" | sha256sum -c
mkdir -p "$w/prior"; unzip -q "$w/previous-group.zip" -d "$w/prior"; rm "$w/previous-group.zip"
unset GH_TOKEN GITHUB_TOKEN
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/syslog/69d8586e9a599c304e1b702a9c2830e2f78126d5/libsystem_asl.tproj/include/asl.h -o "$o/public-apple-asl.h"
test "$(git hash-object "$o/public-apple-asl.h")" = 3fb87783ea3b69701aaf551907b6f0f70f4671ef
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/Libc/71bbe350ab79eef58113991d817ccc6165061a64/include/unistd.h -o "$o/public-Apple-Libc-unistd.h"
test "$(git hash-object "$o/public-Apple-Libc-unistd.h")" = c5b71680b8824d8bfc6dc9f6b14aebcc1d9c9693
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/cdefs.h -o "$o/public-xnu-cdefs.h"
test "$(git hash-object "$o/public-xnu-cdefs.h")" = 8b810050fab1aaf227de97edcfd0e55f6ae3fc2b
p=42d026df5b07825070f60134b980a1ec2552dfee
while read -r path name blob; do
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/libpthread/$p/$path" -o "$o/$name"
 test "$(git hash-object "$o/$name")" = "$blob"
done <<'HEADERS'
include/pthread/pthread.h public-apple-pthread.h 5cc8ada7844753fbc53cb9a1b367f902acb0b676
include/pthread/pthread_impl.h public-apple-pthread_impl.h 35d32d30216b423282d98aa481c0b54f8e5d9d0d
include/sys/_pthread/_pthread_types.h public-apple-pthread_types.h 123c31a583181e3014ade7bdb7ad9b9fe91fba81
include/sys/_pthread/_pthread_rwlock_t.h public-apple-pthread_rwlock_t.h 0c61c8964e3aa19c179242f4a26d897310b8b241
HEADERS
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/91b69f91fb93e1cc790208fe3d2e1d3c08aa192a/scripts/adapt-engine-device-headers.py -o "$w/prior-adapter.py"
test "$(git hash-object "$w/prior-adapter.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
fetch() {
  local dest="$1" url="$2" pin="$3"; shift 3
  git init -q "$dest"; git -C "$dest" remote add origin "$url"
  timeout 3m git -C "$dest" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$pin"
  git -C "$dest" sparse-checkout init --cone; git -C "$dest" sparse-checkout set "$@"
  timeout 3m git -C "$dest" checkout --detach FETCH_HEAD
  test "$(git -C "$dest" rev-parse HEAD)" = "$pin"
}
fetch "$w/swift" https://github.com/swiftlang/swift.git 51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2 include stdlib/include stdlib/toolchain stdlib/public lib/Threading &
p1=$!
fetch "$w/llvm" https://github.com/swiftlang/llvm-project.git fb5f84d903a3b4e7aea15cd5666598a46f56c833 libcxx/include libcxx/cmake libcxx/vendor libcxxabi/include llvm/include cmake/Modules &
p2=$!
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$w/isim.tar.gz" &
p3=$!
version=6.4.3; tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"; url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"
curl -fLsS --retry 2 --max-time 300 "$url" -o "$w/$tarname" &
p4=$!
wait "$p1"; wait "$p2"; wait "$p3"; wait "$p4"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $w/isim.tar.gz" | sha256sum -c
tar -xzf "$w/isim.tar.gz" -C "$w" --wildcards '*/sdk/usr/include/*'; rm "$w/isim.tar.gz"
sdk="$w/isim-0.36.0-linux-x86_64/sdk"
test ! -e "$sdk/usr/include/asl.h"
cp "$o/public-apple-asl.h" "$sdk/usr/include/asl.h"
# This is an OSS compatibility declaration set only, never passed as a real Apple SDK.
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]); s=p.read_text()
for name,val in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {val}',s); assert n==1
p.write_text(s)
PY
wanted="$(cut -d' ' -f1 "$o/toolchain-sha256.txt")"; test "${#wanted}" = 64
echo "$wanted  $w/$tarname" | sha256sum -c
mkdir -p "$w/toolchain"; tar -xzf "$w/$tarname" -C "$w/toolchain" --strip-components=1; rm "$w/$tarname"
"$w/toolchain/usr/bin/clang++" --version | tee "$o/compiler-version.txt"
python3 "$GITHUB_WORKSPACE/swift-compatibility56-source/probe.py" "$w" "$o" "$sdk"
