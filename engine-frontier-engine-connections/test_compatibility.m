#import "FlutterConnectionCollection.h"
#include <stdio.h>
#include <stdlib.h>
static int passes;
static void check(BOOL b, const char* name) {
  if (!b) { fprintf(stderr, "FAIL: %s\n",name); exit(1); }
  ++passes; printf("PASS: %s\n",name);
}
int main(void) {
  @autoreleasepool {
    FlutterConnectionCollection* a=[FlutterConnectionCollection new];
    check([[a cleanupConnectionWithID:0] isEqualToString:@""],"zero invalid");
    check([[a cleanupConnectionWithID:-1] isEqualToString:@""],"negative invalid");
    check([[a cleanupConnectionWithID:7] isEqualToString:@""],"unknown positive");
    int64_t one=[a acquireConnectionForChannel:@"alpha"];
    int64_t two=[a acquireConnectionForChannel:@"beta"];
    int64_t three=[a acquireConnectionForChannel:@"alpha"];
    check(one==1 && two==2 && three==3,"positive monotonically increasing and replace same channel");
    check([[a cleanupConnectionWithID:one] isEqualToString:@""],"old same-channel ID invalid");
    check([[a cleanupConnectionWithID:two] isEqualToString:@"beta"],"matching other channel removed");
    check([[a cleanupConnectionWithID:two] isEqualToString:@""],"cleanup idempotence");
    check([[a cleanupConnectionWithID:three] isEqualToString:@"alpha"],"latest same-channel ID returns channel");
    check([a acquireConnectionForChannel:@"alpha"]==4,"counter not reused after cleanup");
    int64_t empty=[a acquireConnectionForChannel:@""];
    check(empty==5 && [[a cleanupConnectionWithID:empty] isEqualToString:@""],"empty channel preserved");
    FlutterConnectionCollection* independent=[FlutterConnectionCollection new];
    check([independent acquireConnectionForChannel:@"alpha"]==1,"independent instance counter");
    check([FlutterConnectionCollection makeErrorConnectionWithErrorCode:-7]==7,"negative error magnitude");
    check([FlutterConnectionCollection makeErrorConnectionWithErrorCode:7]==7,"positive error magnitude");
    check([FlutterConnectionCollection makeErrorConnectionWithErrorCode:0]==0,"zero error magnitude");
    check([FlutterConnectionCollection makeErrorConnectionWithErrorCode:INT64_MAX]==INT64_MAX,"max error magnitude");
    printf("CONNECTION_COLLECTION_COMPATIBILITY_TEST_PASS %d assertions\n",passes);
  }
  return 0;
}
