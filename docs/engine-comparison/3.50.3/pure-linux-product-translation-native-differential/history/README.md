# Historical producer and actual proof

## Source-object stage

Linux and Mac-reference runs were in the same [workflow run53264792585](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53264792585), commit `9b0a728e9a28da4e95c0ae5436862911a6529ee7`. Linux artifact 18451814297 SHA `ab9946e02d4d36dbe93ecd171e72ad9609cb56b9dc6850baa6f234030e11b511`; reference-only Apple SDK facts artifact 18451144314 SHA `a36b738daafffe012ff55bc3c84f5fd4c3bf002db32acdcbf1da03325a805e6d`. [Five Linux objects, exact replacement order, references](pure-linux-translation-objects.json), [actual Apple-local provider facts](actual-mac-wrapper-numeric-provider-facts.json). Source path `engine-3503-translation-wrapper` at the producer commit. Four exact earlier Linux objects reused; corrected controller kept exact six official methods. Earlier run53264326487 had gate checking the wrong weak-reference initializer; original source had missed unavailable nib initializer override. Both are explained in producer README and preserved in original artifacts.

## Failed pre-link gates and actual final link

- [53265368289](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53265368289), commit `242bd1c9ebe36906c9551d508d1d19a808f6812c`: strict diagnostic pre-link parsing stop on Swift symbol names containing spaces. Does not count as a strict-link result.
- [53265668605](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53265668605), commit `3359e6909b5344eab08cb24b4fbfca7369913767`: literal provider install-name path typo caused pre-link gate stop. Does not count as a strict-link result.
- [53265928285](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53265928285), commit `de6d84993e269b5079d1f3e46008ca6efc3d5081`, job164955260125, artifact18452412813: exact native strict link and bounded AOT proof success. Producer [link.py](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/de6d84993e269b5079d1f3e46008ca6efc3d5081/engine-3503-product-pure-linux-translation-native-r1/link.py) corrected provider literal and retained 22 provider gates. ZIP 7,569,884 bytes SHA-256 `30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350`. [Exact link command](native-command.json), [link receipt](native-link-receipt.json), [coherent summary](coherent-product-summary.json), [C ABI replacements](exact-cabi-replacements.json), [member hashes](artifact-member-receipts.json).

## Actual bounded AOT feature proof

[Result](native-feature-proof--result.json), [actual App snapshot header](native-feature-proof--actual-app-snapshot-feature-header.json), [default AOT path](native-feature-proof--actual-AOT-default-feature-path.json), [negative JIT control](native-feature-proof--negative-JIT-feature-path.json), [source-backed snapshot call chain](native-snapshot-call-proof.json), [raw feature proof](raw-product-features-proof.json). Original App AOT snapshot version `6b959e9909a17b8e29b0663a6d99e646`, exact ten tokens. 102 actual linked ARM64 instructions executed at default null-isolate-group path; TextBuffer management intercepted only for argument observation. Original BSS memory reads three zero flags. JIT path produces different feature string. No nonnull-isolate or mutated runtime flag testing, no Apple system/runtime behavior, no physical device test.

All later packaging or actual full SDK validation is a separate stage and should be appended, not retroactively marked passed.

## Later validated static/packaging acceptance

[Separate acceptance record](acceptance/README.md): run53266684230 all three jobs pass, 924/924 actual provider and strength matches, both independently verified unsigned packages. No physical runtime. Original historical stages above remain unchanged.
