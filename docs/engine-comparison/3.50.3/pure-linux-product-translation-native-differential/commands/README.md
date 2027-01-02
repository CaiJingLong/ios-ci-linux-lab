# Reproduce locally

Run in an isolated temporary directory; install dependencies from repository `docs/engine-comparison/tools/requirements.txt`. An authenticated authorized GitHub CLI download is shown, not a requirement to store any credential in the repo. The official binary/dSYM and CI binaries remain local caches only.

```sh
mkdir -p /tmp/flutter3503-pure-differential
cd /tmp/flutter3503-pure-differential
gh api repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/18452412813/zip > pure.zip
gh api repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/18449730809/zip > hybrid.zip
curl --fail --location --retry 2 'https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-hybrid-framework-r1/hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz' -o prior.tar.gz
curl --fail --location --retry 2 'https://storage.googleapis.com/flutter_infra_release/flutter/95122026668d749d712dbdb069255e7385e5029f/ios-release/artifacts.zip' -o official.zip
python3 /path/to/repo/docs/engine-comparison/3.50.3/pure-linux-product-translation-native-differential/commands/reproduce.py --pure pure.zip --hybrid hybrid.zip --prior prior.tar.gz --official official.zip --out ./results
```

The commands verify all input archive byte sizes and SHA-256, both native candidate member SHA-256s, checks ZIP CRC, build two local comparison tar containers from the same exact prior framework members (one binary substitution each), repeat the common comparison with `--full`, and then use the same reusable parsers for the direct two-candidate delta. Gzip container timestamps may vary, so a fresh temporary config uses each actual local tar hash; the historical original comparison container hash remains immutable. Symbol lists/digests and the actual member identities are the reproducibility constraints.

The full generated arrays remain local. No binaries or SDK bytes are uploaded.
