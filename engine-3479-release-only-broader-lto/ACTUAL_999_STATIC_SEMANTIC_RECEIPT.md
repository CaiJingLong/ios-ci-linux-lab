# Actual 999-slot broader mixed LTO: failed named-global gate and independent static verification

[Run 53190453534](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53190453534) / job 164714373704 / producer commit `8717f71eb4f038f6a54e960f5fb21fb82a70966b`. Genuine result artifact 18422127511, 8,665,756-byte ZIP, SHA-256 `8df0a9f4cd41409d239ae91d6f67962bd74a1d2d5edb302353e9378c556dac0e`, CRC 29 members. Exact same-run native baseline and ordered original input graph verified. Strict linker exit zero, zero undefined/errors, no SDK/no source compilation/no ephemeral Actions input, actual 999 BC/2070 native, raw 344,790,992 B, native 794,182,176 B (+4 genuine native support objects and two genuine supplementary runtime inputs). Original six archives include all 78 actual raw members. The CI run is correctly marked failed because its original checker required three named private length globals to survive, and they do not. **Do not rewrite that result as a successful original gate.**

| Metric | Native control | 317 BC | 999 BC |
|---|---:|---:|---:|
| Actual dylib bytes | 17,030,632 |16,926,848|16,412,952|
| Actual __text bytes |7,849,056|7,832,532|7,748,324|
| Actual guarded elapsed (same respective native control was 0.634 s / 0.426 s)|0.426 s|15.587 s|56.151 s|
| Actual max RSS (/usr/bin/time, KiB)|989200|1648928|3032100|
| Required source ABI exports |57/57|57/57|57/57|
| All actual exports|567|567|567|
| Dynamic imports (weak)|931 (9)|931 (9)|930 (9)|

Actual 999 dylib SHA-256 `789665cdb1fcb95bbb0f12a97d026ec82cd68dd3a4453d30fdc0be717320b06a`, ARM64 iPhoneOS minimum15, install name @rpath/Flutter.framework/Flutter. Reduction 617,680 B (-3.63%) vs native, 513,896 B vs 317; __text changes are real. Resource guards stayed below 12GB/600s. All actual source-required/public exported names unchanged. Exact three data symbols/payload SHA and length values in consumers proved independently offline.

## Why the original shader-length gate failed, and why the exact output can be statically admitted

Independent direct readback of original selected generated producer ZIPs (not used as link input) and their exact raw bitcode:
- Entity artifact 18383990079, raw 234416 B SHA `ac4914ab032b9242afe0a85d2eeaf1f52f7974e1496ed3012f5040ffa9d80a8c`; generated source SHA `b0dfe439c074633b608924504f740f5d7b09acdb46bce488a8a93819c2567594`, actual declaration `const unsigned long impeller_entity_shaders_length = 231339;`. Producer raw disassembly proof `hidden local_unnamed_addr constant i64 231339`.
- Modern artifact 18383600841, raw23184 B SHA `30c630051159ef8ca500328426d80b7c211f88b9628e4b449b0d3f80bcf10188`; generated source SHA `f238f00653128064ad78870cabe65d976e84ffc03d2466c48dab6f224b31dd22`, actual declaration `const unsigned long impeller_modern_shaders_length = 20105;`, raw proof `hidden local_unnamed_addr constant i64 20105`.
- Framebuffer artifact 18383865480, raw14176 B SHA `30bf5320a1cdd3915511feb4ccfac154960e974a230aea7157a361b9343a06af`; generated source SHA `5f1ddc21d5998b71c65981b2f922b296f26aefc56ab4a9c97a1ff8e4b2d24eeb`, actual declaration `const unsigned long impeller_framebuffer_blend_shaders_length = 10996;`, raw proof `hidden local_unnamed_addr constant i64 10996`.

Actual old pinned Flutter engine source 89c39edfdfae2949f6806e4a315c0c08522238b7: FlutterDarwinContextMetalImpeller.mm blob350ab38654575d369e064d72d22711ef15cecad8 and embedder_surface_metal_impeller.mm blob87244db0d2da5941da1f3df169ab72d895d653fd each constructs `std::make_shared<fml::NonOwnedMapping>(..._shaders_data,..._shaders_length)` for all three. Actual mapping.cc blob5892136149050cb63d5994987b1a246dafacfcf9 constructor stores data_ and size_. The lengths are hidden internal constants, not part of the exported source/public ABI.

The exact earlier same-path native baseline artifact 18420688018 was read back with exact ZIP and binary hashes. Full __text ADR/ADRP+ADD/LDR scan finds exactly 12 original direct references: two functions each use 3 data and 3 length names; native actual 64-bit length words match all three declared values. In actual optimized 999 image, same scan finds exactly six data references and no length globals; no direct ADR variant found. The two source consumers remain in actual function map (the embedder constructor is now inlined in the callback's closure). All six use x1 for named correct data and w2 MOVZ/MOVK giving exact original length, then BL to same specialized NonOwnedMapping allocator at 0x6fa404; actual MOV x19,x2 / MOV x20,x1 / STP x20,x19,[x0,#32] stores data and size. Exact PCs:
- Darwin context entity 0x6f9e5c → 0x6f9e70; modern 0x6f9e80→0x6f9e90; framebuffer 0x6f9ea8→0x6f9eb8.
- Embedder closure entity 0x6ffad0→0x6ffae4; modern 0x6ffaf4→0x6ffb04; framebuffer 0x6ffb1c→0x6ffb2c.
- Entity data 0x88e260 SHA4ac23e7d... 231339 B, modern 0x8c6a10 SHAe94fe523... 20105 B, framebuffer 0x8cb8a0 SHA245eb346... 10996 B. All exact source-derived data hashes independently verified.

This is bounded ISA-pattern proof for this exact binary and known source consumers, not a generic arbitrary binary verifier. The exact offline script verify_actual_999_static_candidate.py independently ran successfully over both producer ZIPs, checks full byte digests, native U64 values, six data references/length immediates/call/storage and exact output metadata. No new runner or binary modification was needed. It reports `exact_999_static_semantic_gate: true` while retaining `old_named_length_gate_failed: true`.

## Only import delta

Strong libSystem `_exit` removed (Mach-O C `exit`, distinct from still-present `__exit` C `_exit`). Full direct B/BL scan in old native control finds sole call to its stub 0x782124 at 0x7474e0 in native local `_error_exit` from actual libjpeg.a(libjpeg.jerror.o). Native `_jpeg_std_error`, `_error_exit`, its `_exit` stub and non-lazy pointer disappear from the broad mixed map. This establishes measured symbol liveness elimination, not runtime JPEG behavior. No required/exported ABI removal, no new import, no change to any of the remaining provider/ordinal/strength pairs; actual strict link zero unresolved.

**Disposition:** the already-produced 999 output passes this independent exact static semantic gate, but remains an experimental optimized diagnostic. It does not replace earlier native framework/IPA, no physical GPU/device validation or full LTO claim. 
