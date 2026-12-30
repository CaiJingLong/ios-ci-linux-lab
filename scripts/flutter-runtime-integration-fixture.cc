// Real link-only fixture. These functions are never executed by this experiment.
// No Dart VM state, snapshots, or OS APIs are simulated.
#include "flutter/runtime/dart_vm_initializer.h"
extern "C" __attribute__((visibility("default")))
void LabFlutterRuntimeInitialize(Dart_InitializeParams* params, bool enable_timeline,
                                 bool trace_systrace) {
  DartVMInitializer::Initialize(params, enable_timeline, trace_systrace);
}
extern "C" __attribute__((visibility("default")))
void LabFlutterRuntimeCleanup() {
  DartVMInitializer::Cleanup();
}
