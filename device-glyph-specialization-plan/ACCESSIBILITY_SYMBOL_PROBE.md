# Future diagnostic: actual Accessibility providers on the paired physical iPhone

This is a design-only addition for the next meaningful combined verifier, not a change to the existing v2 app, its signing instructions, or the production Flutter Engine. It does not assert that a provider exists.

## Exact read-only probes

Use `dlopen("/System/Library/Frameworks/Accessibility.framework/Accessibility", RTLD_LAZY | RTLD_LOCAL)` on a supported OS. Record the requested path, running OS version, returned handle/status, and `dlerror()` separately from individual symbol results. No substitute framework, guessed string constant, or fallback lookup that conceals provenance. Before each `dlsym`, clear `dlerror()`; after it, check the returned error and pointer. Pass the bare C symbol name (no Mach-O leading underscore). For a found address, independently call `dladdr` and report actual provider path and symbol name if returned; do not assume a successful handle establishes provider ownership.

| Symbol | Public availability | Permitted observation |
|---|---|---|
| AXAnimatedImagesEnabled | iOS 17.0 | exact public BOOL function, optional invocation only on supported OS with confirmed provider |
| AXPrefersNonBlinkingTextInsertionIndicator | iOS 18.0 | exact public BOOL function, optional invocation only on supported OS with confirmed provider |
| AXAnimatedImagesEnabledDidChangeNotification | iOS 17.0 | existence and provider only; exported data address |
| AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification | iOS 18.0 | existence/provider control; previously observed official weak import |

Public Apple reference: [Accessibility](https://developer.apple.com/documentation/accessibility). These function names are the exact public C APIs, not inferred from Swift spelling.

If the provider is confirmed (including the actual path reported by `dladdr`), a supported OS permits a separate probe of each function through exact `BOOL (*)(void)` typing. Record successful invocation and returned boolean independently: FALSE is a legitimate user's setting, not lookup failure. No invocation for a missing address, unsupported OS, or unexpected ownership. Notification symbols are addresses of exported **storage**, not notification objects: do not dereference them, observe/post notifications, invent notification strings, or mutate settings. This experiment is read-only.

Use independent states per symbol: found-and-provider-confirmed, found-but-unexpected-provider, missing, handle unavailable, skipped-unavailable, invocation failed/not attempted, and returned true/false if independently invoked. A complete report is not aggregate PASS. No actual physical-device result exists until the owner runs the signed verifier and returns evidence; absence of an app result, a docs declaration, or an observed symbol in another binary is not proof. No app build or packaging is triggered by this document.
