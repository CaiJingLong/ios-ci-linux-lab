// Native consumer of the genuine source-built Dart AOT VM. It expects the
// matching pure Dart snapshot dylib and verifies a Dart method return value.
// Never execute the iPhoneOS binary on the Linux build host.
#include "include/dart_api.h"
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static bool report_error(const char* stage, char* error) {
  if (!error) return false;
  fprintf(stderr, "%s: %s\n", stage, error);
  free(error);
  return true;
}

int main(int argc, char** argv) {
  if (argc != 2) {
    fprintf(stderr, "usage: %s <matched PureDartSnapshot dylib>\n", argv[0]);
    return 2;
  }
  void* snapshot = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
  if (!snapshot) {
    fprintf(stderr, "snapshot load: %s\n", dlerror());
    return 3;
  }
  auto* data = static_cast<const uint8_t*>(dlsym(snapshot, "kDartSnapshotData"));
  auto* text = static_cast<const uint8_t*>(dlsym(snapshot, "kDartSnapshotText"));
  if (!data || !text) {
    fprintf(stderr, "missing unified AOT snapshot exports\n");
    dlclose(snapshot);
    return 4;
  }
  if (report_error("Dart_SetVMFlags", Dart_SetVMFlags(0, nullptr))) {
    dlclose(snapshot);
    return 5;
  }
  Dart_InitializeParams params{};
  params.version = DART_INITIALIZE_PARAMS_CURRENT_VERSION;
  if (report_error("Dart_Initialize", Dart_Initialize(&params))) {
    dlclose(snapshot);
    return 6;
  }
  char* error = nullptr;
  Dart_Isolate isolate = Dart_CreateIsolateGroup(
      argv[1], "ios-ci-linux-pure-dart", data, text, nullptr,
      nullptr, nullptr, &error);
  if (!isolate) {
    report_error("Dart_CreateIsolateGroup", error);
    report_error("Dart_Cleanup", Dart_Cleanup());
    dlclose(snapshot);
    return 7;
  }
  Dart_EnterScope();
  Dart_Handle result = Dart_Invoke(Dart_RootLibrary(),
                                  Dart_NewStringFromCString("probeResult"),
                                  0, nullptr);
  int64_t actual = 0;
  int status = 0;
  if (Dart_IsError(result)) {
    fprintf(stderr, "Dart_Invoke: %s\n", Dart_GetError(result));
    status = 8;
  } else {
    Dart_Handle conversion = Dart_IntegerToInt64(result, &actual);
    if (Dart_IsError(conversion)) {
      fprintf(stderr, "Dart_IntegerToInt64: %s\n", Dart_GetError(conversion));
      status = 9;
    } else if (actual != 42) {
      fprintf(stderr, "unexpected Dart result\n");
      status = 10;
    }
  }
  Dart_ExitScope();
  Dart_ShutdownIsolate();
  if (report_error("Dart_Cleanup", Dart_Cleanup())) status = 11;
  dlclose(snapshot);
  if (!status) puts("DART_NATIVE_RUNTIME_42_PASS");
  return status;
}
