#!/usr/bin/env bash
set -euo pipefail
work="$1"; sdk="$2"; out="$3"; mkdir -p "$work" "$out"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/91b69f91fb93e1cc790208fe3d2e1d3c08aa192a/scripts/adapt-engine-device-headers.py" -o "$work/adapter.py"
test "$(git hash-object "$work/adapter.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$work/adapter.py" "$sdk" "$out/public-headers.patch"
