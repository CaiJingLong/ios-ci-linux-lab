#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/product-stage"
out="$root/lab-output/product-stage"
mkdir -p "$work" "$out" "$work/tools"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446305793" > "$work/18446305793.json"
jq -e '.id==18446305793 and .workflow_run.id==53249277593 and .workflow_run.head_sha=="ac4565245ee1c7c19ba2098472beae6ecf24bb5c" and .size_in_bytes==26501827 and .digest=="sha256:dcaf5bc2264dfd17ac1742d2cc1c03960e2eb6f8fd10536cb66f5f6ddceaa20d" and .expired==false' "$work/18446305793.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446305793/zip" > "$work/18446305793.zip"
echo "dcaf5bc2264dfd17ac1742d2cc1c03960e2eb6f8fd10536cb66f5f6ddceaa20d  $work/18446305793.zip" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18445393579" > "$work/18445393579.json"
jq -e '.id==18445393579 and .workflow_run.id==53249277593 and .workflow_run.head_sha=="ac4565245ee1c7c19ba2098472beae6ecf24bb5c" and .size_in_bytes==42314089 and .digest=="sha256:46cf4494689947816dc22bdc4ebfcf560d33f7f1539ce105d354a3e3760e9024" and .expired==false' "$work/18445393579.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18445393579/zip" > "$work/18445393579.zip"
echo "46cf4494689947816dc22bdc4ebfcf560d33f7f1539ce105d354a3e3760e9024  $work/18445393579.zip" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18445348601" > "$work/18445348601.json"
jq -e '.id==18445348601 and .workflow_run.id==53249277593 and .workflow_run.head_sha=="ac4565245ee1c7c19ba2098472beae6ecf24bb5c" and .size_in_bytes==28607752 and .digest=="sha256:7a7855310bf0daed3a09c6a579d9c9b80877f492b9ddfeb91d41559cdfa1a17a" and .expired==false' "$work/18445348601.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18445348601/zip" > "$work/18445348601.zip"
echo "7a7855310bf0daed3a09c6a579d9c9b80877f492b9ddfeb91d41559cdfa1a17a  $work/18445348601.zip" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18444739246" > "$work/18444739246.json"
jq -e '.id==18444739246 and .workflow_run.id==53249277593 and .workflow_run.head_sha=="ac4565245ee1c7c19ba2098472beae6ecf24bb5c" and .size_in_bytes==29967423 and .digest=="sha256:c6307bc4dcd0ad6fed9e689d7e14e6c444720120adcbafb682b8975a1b1e7f1b" and .expired==false' "$work/18444739246.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18444739246/zip" > "$work/18444739246.zip"
echo "c6307bc4dcd0ad6fed9e689d7e14e6c444720120adcbafb682b8975a1b1e7f1b  $work/18444739246.zip" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18444444823" > "$work/18444444823.json"
jq -e '.id==18444444823 and .workflow_run.id==53248878993 and .workflow_run.head_sha=="f2ce3a427226dd79a7c5ee9191a2400b2f51fb41" and .size_in_bytes==2177695 and .digest=="sha256:476e20ccd665e9167d328e904f476dd74e985a1dc8bb30c75167b56a1bf5e4db" and .expired==false' "$work/18444444823.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18444444823/zip" > "$work/18444444823.zip"
echo "476e20ccd665e9167d328e904f476dd74e985a1dc8bb30c75167b56a1bf5e4db  $work/18444444823.zip" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446345175" > "$work/18446345175.json"
jq -e '.id==18446345175 and .workflow_run.id==53248317688 and .workflow_run.head_sha=="db73f7580af80e596a78a3d8f4a3d2d42401a1cc" and .size_in_bytes==1449757 and .digest=="sha256:16f2554e1f6e006f1af91ef144abf3fa53d99eff7468ac464889ceb4e2b1e595" and .expired==false' "$work/18446345175.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18446345175/zip" > "$work/18446345175.zip"
echo "16f2554e1f6e006f1af91ef144abf3fa53d99eff7468ac464889ceb4e2b1e595  $work/18446345175.zip" | sha256sum -c
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$work/tools"
"$work/tools/bin/llvm-ar" --version > "$out/llvm-ar-version.txt"
python3 "$root/engine-3479-product-stage/assemble.py" "$work" "$out" "$work/tools/bin/llvm-ar"
# Collect exact notice candidates only, not proprietary SDK material.
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 180 git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin 89c39edfdfae2949f6806e4a315c0c08522238b7
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter/build/secondary/flutter/third_party/libcxx/config
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = 89c39edfdfae2949f6806e4a315c0c08522238b7
python3 "$root/engine-3479-product-aot-closure/fetch-deps.py" "$checkout" "$out"
python3 - "$checkout" "$out" <<'PY'
import pathlib,sys,subprocess,re,hashlib,json
P=pathlib.Path;root,out=map(P,sys.argv[1:]);rec=[]
for p in [root]+[root/'engine/src'/r['path'] for r in json.loads((out/'dependency-pins.json').read_text())]:
 pin=subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
 names=subprocess.check_output(['git','-C',str(p),'ls-tree','-r','--name-only',pin],text=True).splitlines()
 # root names, third-party double-conversion etc notice candidates; include
 # any license under Dart runtime/third_party (source object scope).
 picks=[n for n in names if re.fullmatch(r'(?i)(LICENSE.*|COPYING.*|NOTICE.*|PATENTS.*)',n.rsplit('/',1)[-1]) and ('/' not in n or (p.name=='dart' and n.startswith(('runtime/','third_party/double-conversion/'))) or (p==root and n.startswith('engine/src/flutter/') and n.count('/')<=4))]
 assert picks,(p,pin)
 for n in picks:
  b=subprocess.check_output(['git','-C',str(p),'show',pin+':'+n],timeout=60)
  dest=out/'notice-candidates'/str(p.relative_to(root))/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
  rec.append({'repository':str(p.relative_to(root)),'pin':pin,'path':n,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'candidate_only':True})
(out/'notice-candidate-manifest.json').write_text(json.dumps(rec,indent=2)+'\n')
PY
cp "$root/engine-3479-product-stage/README.md" "$out/README.md"
(cd "$out"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum -c SHA256SUMS)
