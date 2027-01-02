# Flutter 3.47.9 coherent PRODUCT, independent same-pin differential

Comparison only, not a device compatibility or Release signing claim. Official pin 89c39edfdfae2949f6806e4a315c0c08522238b7; official GCS ios-release/artifacts.zip SHA256 74ae4aafa7dcef5a96d0a7bddd727fb8c2bf73617d45cb01440c5820952cbf43, arm64 device executable SHA 6ea9b99400feb60dd0638c92a4375955d0e02b5ce22be4b4147cc00cf1af6fff, UUID4C4C445B55553144A197ADB2A127B333; matching dSYM SHA 4d10206dd151873c066b695715db56a74abc4d91f062cdd249f19db87ea2efd6. Candidate actual run53254020897/art18447848141 ZIP SHA7becfa4bf9b459b98b566176c92de48dd40c79b00128323dc64d36643fe39d37; extracted 16,033,016B dylib SHA7a0ec59704ff455ed056fb935dc6ed07a24f14cd3ec19d9a506661de285dfad3 UUID4C4C442F55553144A1B1E7A85333DCC8. Both arm64 iPhoneOS min15; official sdk26.2, candidate15.0 diagnostic.

| metric | official | old pre-PRODUCT | coherent PRODUCT |
|---|---:|---:|---:|
| export trie | 348 | 567 | 254 |
| common exports | -- |228|228|
| candidate-only exports | -- |339|26|
| imports nlist |1032|931|924|
| candidate-only imports |--|49|42|
| dSYM defined names |38300|50657|47504|
| common defined names |--|33798|33798|
| dSYM code names |27114|41771|39303|
| common code names |--|26606|26609|
| official-only code names |--|508|505|
| candidate-only code names |--|15165|12694|
| matching Metal metadata tables |6|0|6|

All 313 Dart-only excess exports removed. 120 official-only exports exclusively internal Swift. Previously observed four vs six column ClassTable mismatch is repaired, exact four-column name exists and no six-column template or AllocationProfilePrintJSON in candidate defined/code name lists. Artifact producer also has actual linked AddString("product") proof, stored separately. This independent comparison does not claim physical runtime.

All 3 MTLB groups: public+private metadata entire sections equal exact official bytes; ordered NAME/TYPE/VERS and offsets equal. 65 generated AIR hashes distinct. Objective-C classes105/105 shared104 (private Swift VSyncClientRelay vs alternate ObjC class); categories7/7, protocols49/49. Instance methods1743/1739 shared1736, class methods96/96 all shared; same types on common selectors. Two preexisting ivar layouts differences: Splash same sizes/offsets; VSync callback is different source-port representation, not cross-language ABI equivalence.

Candidate bind records2129/924 names/9 weak vs official2252/1031 distinct/37 weak; nlist official additionally dyld_stub_binder. Shared providers all match; only os_unfair_lock_lock/unlock weaken flag differs. Official43 sections vs candidate42; __text 7,114,732 vs 7,292,184B. Binary size not comparable without matching strip/debug/LTO.

Actual dSYM CU attribution of 505 names: Swift388, Skia60, Flutter embedder22, third-party21, unknown7, Impeller3, Dart3, DisplayList2, FML1. Dart three exact names are global log.cc init suffix, DeleteFilter suffix, PatchableCallHandler::NewICDataWithTarget; suffix or optimizer differences possible, not proven missing functionality. Swift source-port functionality is largest remaining unvalidated category. Need device/GPU, actual API/semantic tests, and SDK confirmation before any production claim.

Scripts in prior versioned comparison 06-reproducibility rerun on exact binary with LIEF0.17.1 and pyelftools0.32. Independent logs and exact symbol lists in this archive; no official binaries or code/data payload included. Official symbol names/diff facts only. No remote publication.
