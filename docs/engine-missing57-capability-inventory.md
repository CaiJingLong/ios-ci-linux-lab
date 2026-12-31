# Exact remaining 57 original iPhoneOS ARM64 link targets

This is a **read-only inventory of the canonical 3020/3077 snapshot**, not a new build. Source index: artifact 18295300536, SHA256 `2913fa5480d02d408b36bed86c0d89fadd0857a37c0e85907af957e1accb782f`. [Latest strict partial replay](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52948195700) selected 3017 actual objects, omitted 57 missing and 3 proof-only, and reports one unresolved symbol under an independent-provider/source-backed interface diagnostic. No complete framework, binary or SDK was built. The 57 omitted original objects may introduce additional link dependencies.

| Capability group | Exact missing targets |
|---|---:|
| direct-generated-swift-header-dependency | 19 |
| remaining-ios-objective-cxx | 18 |
| original-device-swift | 11 |
| offline-metal-shader-generated-embed | 4 |
| dart-darwin-runtime | 3 |
| darwin-graphics-embedding | 2 |
| **Total** | **57** |

Direct generated-Swift-header source evidence: [pinned source/package audit](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/f3c363f60eb83a90fae41e2e1956c282eb07dbc0/SWIFT_BRIDGE_PACKAGING_CHECKPOINT.md). These categories are a routing map; the absence of a direct import does not prove absence of transitive Swift or other blockers. Later experimental objects and compatibility profiles do not change canonical retention until their exact identity/provenance is accepted.

## direct-generated-swift-header-dependency (19)

- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterAppDelegate.o` — Common + iOS
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterChannelKeyResponder.o` — iOS
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterDartProject.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterDartVMServicePublisher.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterEngine.o` — Common + iOS
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterMetalLayer.o` — Common + iOS
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformPlugin.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformViewsController.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPluginAppLifeCycleDelegate.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextInputPlugin.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextureRegistryRelay.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterViewController.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.UIViewController+FlutterScreenAndSceneIfLoaded.o` — Common
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.vsync_waiter_ios.o` — iOS
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_context.o` — Common
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface.o` — Common
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.platform_view_ios.o` — Common + iOS
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.rendering_api_selection.o` — Common
- `obj/flutter/shell/platform/darwin/common/framework/Source/framework_common.FlutterBinaryMessengerRelay.o` — Common

## remaining-ios-objective-cxx (18)

- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterEmbedderKeyResponder.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterEngineGroup.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterHeadlessDartRunner.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterKeyboardManager.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterOverlayView.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformViews.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSceneLifeCycle.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSemanticsScrollView.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterView.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.SemanticsObject+UIFocusSystem.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.SemanticsObject.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.TextInputSemanticsObject.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.accessibility_bridge.o`
- `obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.overlay_layer_pool.o`
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_context_metal_impeller.o`
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_texture_metal.o`
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_view_embedder.o`
- `obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_metal_impeller.o`

## original-device-swift (11)

- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/AccessibilityFeatures.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/ConnectionCollection.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/DisplayLinkManager.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/KeyboardInsetManager.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/LaunchEngine.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/SplashScreenManager.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/TranslateViewController.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/UIPressProxy.o`
- `obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/VSyncClient.o`
- `obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Logger.o`
- `obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Tracing+TraceScope.o`

## offline-metal-shader-generated-embed (4)

- `obj/BUILD_DIR/gen/flutter/impeller/renderer/mtl/embed_mtl_compute_shaders.compute_shaders.o`
- `obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_entity_shaders.entity_shaders.o`
- `obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_framebuffer_blend_entity_shaders.framebuffer_blend_shaders.o`
- `obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_modern_entity_shaders.modern_shaders.o`

## dart-darwin-runtime (3)

- `obj/flutter/third_party/dart/runtime/bin/common_embedder_dart_io.process_macos.o`
- `obj/flutter/third_party/dart/runtime/bin/common_embedder_dart_io.security_context_macos.o`
- `obj/flutter/third_party/dart/runtime/bin/libdart_builtin.thread_macos.o`

## darwin-graphics-embedding (2)

- `obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalImpeller.o`
- `obj/flutter/shell/platform/embedder/embedder_as_internal_library.embedder_surface_metal_impeller.o`
