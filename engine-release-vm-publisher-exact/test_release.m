// Test of untouched original release-only implementation, not debug mDNS.
#import "FlutterDartVMServicePublisher.h"
#include <stdio.h>
int main(void) {
  @autoreleasepool {
    FlutterDartVMServicePublisher* yes=[[FlutterDartVMServicePublisher alloc] initWithEnableVMServicePublication:YES];
    FlutterDartVMServicePublisher* no=[[FlutterDartVMServicePublisher alloc] initWithEnableVMServicePublication:NO];
    if(!yes || !no || yes.url!=nil || no.url!=nil) return 1;
    printf("RELEASE_PUBLISHER_ACTUAL_NO_SERVICE_PASS 4 assertions\n");
  }
  return 0;
}
