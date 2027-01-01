#!/usr/bin/env bash
set -euo pipefail
w="$RUNNER_TEMP/typed-ax-framework-v3"; o="$GITHUB_WORKSPACE/lab-output/typed-ax-framework-v3"
mkdir -p "$w" "$o" "$w/prior-consumer" "$o/corrected"
exec > >(tee "$o/probe.log") 2>&1
fetch_art() {
 local id="$1" run="$2" size="$3" head="$4" hash="$5" name="$6"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" > "$o/$name-artifact.json"
 jq -e --argjson id "$id" --argjson run "$run" --argjson size "$size" --arg head "$head" --arg digest "sha256:$hash" '.id==$id and .workflow_run.id==$run and .size_in_bytes==$size and .workflow_run.head_sha==$head and .digest==$digest and .expired==false' "$o/$name-artifact.json"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$w/$name.zip"
 echo "$hash  $w/$name.zip" | sha256sum -c
 unzip -tq "$w/$name.zip"
}
fetch_art 18415615027 53172012619 12130102 487f48fcac1d6879d8effe690114a669d833b66e 5f055cbeca6b0d2d846c7e6d72d94c4f68e9c4c39d6648f6e4920a52837bed77 candidate
fetch_art 18415126557 53172012619 4397121 487f48fcac1d6879d8effe690114a669d833b66e b4b4aac8b6ce86ff5c8e830a66abd309e612de5b44014084292adb9ace88ca1e diagnostic
fetch_art 18335261027 52977216181 526449 0e1c31d823a3dc98d2d09859b09236aa619cce5d 5077d775c4eb3ca6766b4112e82963185044b5ef3a9f50507d6c5a184a5802dc package
fetch_art 18334948484 52977545472 2209 f1c9ed6d24c06b8c77d6afd3c04da72f77a3a305 81e0827824feadb3b51a4b145db80773c453293d30c98af99372de9350fbf920 readback
fetch_art 18335389157 52979538345 21556 0ade685ca75f22b191168bddb77ec176397392e7 2113cd15e90dc3628c125fc23495a3e837c45fd028542de3dd90839a6a19bad8 umbrella
fetch_art 18380820822 53086372611 6471932 6c6da89097183f207a81237e63aa84ab699109b7 2187708bff80e3ebbc2738f55f24be88522f7d5c87c71bb5b359adcc2b1540d6 prior-package
fetch_art 18381960308 53089184288 499390 e457d19ed19929e8f7d3381c8a08c1949bc722ec 1f2b6c9c1418a72a9496d606b9b44faff06efd6a7ef8b157bcd2af6dee4fe49c shader-18381960308
fetch_art 18381002926 53089184288 134446 e457d19ed19929e8f7d3381c8a08c1949bc722ec 1520da679aac4d79775fea60153e8bdc3c588451316ceb06acb5db6a43df8cbd shader-18381002926
fetch_art 18380979767 53089184288 81007 e457d19ed19929e8f7d3381c8a08c1949bc722ec 68665e401e3a8da2a52c00b4264a051b537c35796c0620a4cd522b9ea7719be6 shader-18380979767
fetch_art 18331725750 52968301946 578187 72f287159f73f58cb8f38da279b03c3158595245 b03a11db7256cdaeee19bd1b2c545e2a5708d05a44ac27811cd80210f5d5c8ea shader-18331725750
fetch_art 18330114286 52966591466 145025 73daf4c834396f5f388d6aa6be046cd00ab4c0a1 db34ec2dcb2f61ee58b29a36c2fd95752c354549f9e482a9f0800d1cc118ba2b shader-18330114286
fetch_art 18331250033 52966746748 81166 e1e94eb2d8f3667de45829896f3ddb4d53402f63 f6a2d4ad4063004f17c095f7295e5ec3f8d33e24f103cacdf54fbc415c1fc5ea shader-18331250033
fetch_art 18382060815 53090020916 6430527 ae98995f42db21f56c80cc8236b41bb37058753f bf9393f6184a239c439bd0ec0e95d034f15c6bf1b4d3e9698c0eff41255b0e91 prior-typed-package
unset GH_TOKEN GITHUB_TOKEN
python3 - "$w/prior-typed-package.zip" "$w/prior-consumer" <<'PY'
import pathlib,sys,zipfile,hashlib
p=pathlib.Path(sys.argv[2])
with zipfile.ZipFile(sys.argv[1]) as z:
 b=z.read("corrected/diagnostic-static-gate.json");assert hashlib.sha256(b).hexdigest()=="4915f919d14ebb35d753cbdc72591ccd68c13fc0ee88f8ad57d19c7e092362a9"
 (p/"prior-typed-static-gate.json").write_bytes(b)
PY
# Copy just prior consumer original source, native object and proof. Do not
# extract older hybrid framework binary from the package archive.
python3 - "$w/prior-package.zip" "$w/prior-consumer" <<'PY'
import pathlib,sys,zipfile,hashlib
p=pathlib.Path(sys.argv[2])
with zipfile.ZipFile(sys.argv[1]) as z:
 for n,new,sha in [
  ("baseline/PublicConsumer.o","PublicConsumer.o","578bdd5315fd6695a13b81e541999df7030243c7112f9931aa5a52437bb912e5"),
  ("baseline/PublicConsumer.m","PublicConsumer.m","7a51cc7d694877ee61e3b9b6969427119f3c9b33d5aa8a7144633c7856ea6814"),
  ("baseline/diagnostic-static-gate.json","diagnostic-static-gate.json","fc860a48202cdcccc5781885c13374b7d9bf2c075b5e794f0a433dfc67f0747c"),
  ("corrected/diagnostic-static-gate.json","prior-corrected-static-gate.json","012566e96c5373152bea3dcf844d2f4947878e10816b23bc4518ea296ce40307")]:
   b=z.read(n);assert hashlib.sha256(b).hexdigest()==sha;(p/new).write_bytes(b)
PY
clang="$w/llvm";mkdir -p "$clang"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o "$w/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $w/clang.zip" | sha256sum -c
unzip -q "$w/clang.zip" -d "$clang"
"$clang/bin/clang" --version | tee "$o/compiler-version.txt"
# Reused actual prior native public consumer object; no SDK headers or runtime download.
test "$(git hash-object "$GITHUB_WORKSPACE/typed-ax-framework-v3/prior_assemble.py")" = d0a78f1a61fdeaf6ee9d58b4774e9f83d9ab0477
python3 -B "$GITHUB_WORKSPACE/typed-ax-framework-v3/gate.py" "$w" "$o/corrected" "$w/no-sdk-needed-reused-native-consumer" "$clang/bin" corrected "$w/prior-consumer"
