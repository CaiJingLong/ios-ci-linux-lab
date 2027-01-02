# Reproduce locally

Run from repository root (Python 3.10+, pip dependencies pinned in `docs/engine-comparison/tools/requirements.txt`). This procedure fetches public official release and prior resource package **locally**, obtains actual producer ZIP through authorized GitHub access, and constructs a temporary comparison-only tar containing exactly the prior resource package files with only `Flutter.framework/Flutter` replaced by the checked native object. It never commits/distributes an official archive or SDK.

```sh
set -eu
python3 -m pip install -r docs/engine-comparison/tools/requirements.txt
mkdir -p /tmp/flutter3503-native-differential
cd /tmp/flutter3503-native-differential
gh api repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/18449730809/zip > producer.zip
curl --fail --location --retry 2 'https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-framework-r1/hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz' -o prior.tar.gz
curl --fail --location --retry 2 'https://storage.googleapis.com/flutter_infra_release/flutter/95122026668d749d712dbdb069255e7385e5029f/ios-release/artifacts.zip' -o official.zip
python3 /path/to/repo/docs/engine-comparison/3.50.3/coherent-product-native-differential/commands/reproduce.py --producer producer.zip --prior prior.tar.gz --official official.zip --out ./results
```

The producer ZIP SHA, previous resource package SHA, official ZIP SHA and actual native member SHA are enforced. The script creates a fresh local tar and corresponding temporary config because tar/gzip container metadata can vary; original recorded comparison container hash remains immutable in `config.json`. The exact framework, official binary/dSYM and previous resource hashes are the identity constraints. `compare.py --full` recreates unabridged name lists and hash digests. No output is uploaded automatically. Compare against tracked method counts, named differences and digests. 
