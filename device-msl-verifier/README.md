# Runtime MSL verifier (all 64 exact upstream iOS Impeller shaders)

Native iPhoneOS ARM64 app produced by Linux. No proprietary SDK, prebuilt Flutter engine, Scion, or compiled Metal library is bundled. Exact iOS-generated MSL and reflection from engine revision `95122026668d749d712dbdb069255e7385e5029f`. Linux proves source and native link only. Real iPhone validates MSL runtime compilation and Metal function/pipeline state.

## Installation

Use a valid Apple development identity, device UDID provisioning and registered bundle ID on your own Mac. Pair device and enable Developer Mode. Extract Actions artifact:

```sh
shasum -a 256 -c SHA256SUMS
tar -xzf MSLRuntimeVerifier.app.tar.gz
bash sign-msl-runtime-verifier.sh ./MSLRuntimeVerifier.app /path/development.mobileprovision 'Apple Development: ...' your.registered.bundle.id
xcrun devicectl list devices
xcrun devicectl device install app --device DEVICE_ID ./MSLRuntimeVerifier.app
xcrun devicectl device process launch --device DEVICE_ID your.registered.bundle.id
```

Default bundle ID is `com.example.ioscilinuxlab.mslverifier`; use a registered ID covered by your profile. Do not install unsigned IPA directly. No signing credentials go to GitHub.

## Device validation

Keep the app visible until COMPLETE. The UI appears before the background worker starts the 64 tests and updates after each result; copy selectable text or retrieve `msl-report.txt` under the app in the Files app (Documents file sharing is enabled). Intermediate reports are saved atomically to leave diagnostics even if the process is interrupted.

- Independent actual Metal compute positive control checks a GPU writes 0x1234abcd.
- Each of 64 original sources is compiled using `newLibraryWithSource:options:nil:error:` on device, analogous to the exact upstream Impeller [runtime shader registration](https://github.com/flutter/flutter/blob/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/impeller/renderer/backend/metal/shader_library_mtl.mm#L92-L133). The expected entrypoint is from the matching impellerc reflection JSON. The created Metal function must have the expected name and vertex/fragment/kernel type. Every compile error or warning is reported.
- Monotonic times report per-library compile latency, summed compiler call time, overall loop time including resource read, report saves and UI updates. These are first/this-launch measurements (Metal may cache); repeat launches may be faster.
- The actual source-generated `solid_fill.vert` / `solid_fill.frag` pair is tested via real render-pipeline creation with verified vec2 vertex position layout. If either shader fails, pipeline test is skipped. No draw or pixel-rendering equivalence is claimed.

Success means actual source compilation/function lookup (and, separately, pipeline state creation); it does not prove full engine linking, graphics feature equivalence, or that all engine build modes can substitute source for metallib. Linux hosted build artifact itself does not prove any phone runtime test passed.
