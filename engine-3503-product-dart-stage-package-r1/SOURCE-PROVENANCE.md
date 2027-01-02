# Flutter 3.50.3 PRODUCT Dart AOT stage candidate

Source stage: run 53249791335, job 164904183821, artifact 18446980606 at lab commit 73085d5957591edcb16c93e344bf80e0e93d01d9. Ubuntu x86_64 compiled actual ARM64 iPhoneOS15 source objects with pinned Linux Clang 24. Not an iPhone app or full Engine framework and not an Apple SDK redistribution. The actual archive contains 495 raw target objects (233 Dart VM, 28 Dart runtime library, 22 runtime platform, 1 generated version, 8 double-conversion, 203 ICU) plus one original Dart AOT archive and five build metadata files; 157 raw objects changed and 338 match prior bytes. 39 unwanted prior targets removed from actual 3038-slot fresh GN graph. All six original archive memberships remain unchanged.

## Source and notices

Build source pins: Flutter 95122026668d749d712dbdb069255e7385e5029f, Dart a1c36d80a694895d4174b7229251261d7d524d2d, ICU Chromium dependency 5aa526207171ecadf31597f0980a7b7ad8872f33, libcxx bd557f6f764d1e40b62528a13b124ce740624f8f, libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726. Vendored double-conversion is included in the exact Dart source. Original Dart and Flutter notices, vendored double-conversion, full ICU notice, LLVM exception notices and isim Apache2 LICENSE / NOTICE are retained. No Swift overlay source or implementation from isim is included; the compatibility declarations were used as compilation inputs only.

Pinned Linux Clang source 07d67299a15ce03b053736e2d31a668ee0576987, GN 81b24e01531ecf0eff12ec9359a555ec3944ec4e, isim compatibility archive v0.36.0 SHA256 d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520. Compiler/toolchain executables, compatibility headers, SDK, source snapshots and launch/device binaries are not shipped.

Exact public lab modifications are available in source: https://github.com/CaiJingLong/ios-ci-linux-lab/tree/73085d5957591edcb16c93e344bf80e0e93d01d9
- scripts/adapt-engine-device-headers.py blob a6fc52d069dfdaa24a88057636627f08b488744a
- scripts/adapt-dart-device-headers.py blob 652727d64113f32cf0f316db0235c3c8b6bb7a43
- patches/dart-runtime-ios-port.patch blob 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
- patches/flutter-engine-linux-host-gn.patch blob 4feccda3beab780840d21a8861f9bf4a08f5e053

Dart adapter cites public declarations from XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea, Libc 71bbe350ab79eef58113991d817ccc6165061a64, libplatform 2512ffd8bb5c6caff3c8ea83331ab8a0adc820c3, libpthread 42d026df5b07825070f60134b980a1ec2552dfee and Libinfo 39b70c515baee5b609e7e91693edbd934b6845a1. Their exact public license texts and header-specific leading license/copyright comment extracts are retained, not headers or implementations. XNU and file-specific libpthread/libplatform notices specify APSL2; the Libinfo grp.h notice separately contains Berkeley/USL terms; libplatform root license is Apache2 and Libinfo root includes APSL1.1. Corresponding source URLs and digests are supplied to recover declarations and adapter edits. The base engine adapter references four main-branch public header URLs (libplatform setjmp, Libc langinfo/types, libpthread pthread); historical upstream revision is not recorded. Exact cited interfaces were independently located at the listed pinned public revisions, but this does not prove historical identical provenance. No copied third-party header/source file is bundled; only license text and leading license notices. This is a conservative attribution and reproducibility inventory, not a legal opinion.

This stage is not the official Flutter binary or SDK. Full Engine relinking, product IO repair evidence and device gates are separate. Public release is not performed by the packaging workflow; publication requires review of these notices.
