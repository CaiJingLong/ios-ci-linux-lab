// Translated upstream acquire/release, unique IDs and error-code checks,
// plus superseded-connection and canonical Unicode regressions.
// This executes in the open-source compatibility runtime, not on an iPhone.
#import "FlutterConnectionCollection.h"
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"FAIL at %d: %s\n",__LINE__,#x); exit(1); } } while (0)

int main(void) {
  @autoreleasepool {
    FlutterConnectionCollection *c = [[FlutterConnectionCollection alloc] init];
    int64_t a = [c acquireConnectionForChannel:@"foo"];
    CHECK(a > 0);
    CHECK([[c cleanupConnectionWithID:a] isEqualToString:@"foo"]);
    CHECK([[c cleanupConnectionWithID:a] isEqualToString:@""]);
    int64_t b = [c acquireConnectionForChannel:@"foo"];
    int64_t d = [c acquireConnectionForChannel:@"bar"];
    CHECK(b != d && b > a);
    CHECK([[c cleanupConnectionWithID:b] isEqualToString:@"foo"]);
    CHECK([[c cleanupConnectionWithID:d] isEqualToString:@"bar"]);
    CHECK([FlutterConnectionCollection makeErrorConnectionWithErrorCode:55] == 55);
    CHECK([FlutterConnectionCollection makeErrorConnectionWithErrorCode:-55] == 55);
    CHECK([FlutterConnectionCollection makeErrorConnectionWithErrorCode:0] == 0);
    int64_t old = [c acquireConnectionForChannel:@"same"];
    int64_t fresh = [c acquireConnectionForChannel:@"same"];
    CHECK(fresh > old);
    CHECK([[c cleanupConnectionWithID:old] isEqualToString:@""]);
    CHECK([[c cleanupConnectionWithID:0] isEqualToString:@""]);
    CHECK([[c cleanupConnectionWithID:-fresh] isEqualToString:@""]);
    CHECK([[c cleanupConnectionWithID:fresh] isEqualToString:@"same"]);
    int64_t composed = [c acquireConnectionForChannel:@"\u00e9"];
    int64_t decomposed = [c acquireConnectionForChannel:@"e\u0301"];
    CHECK(decomposed > composed);
    CHECK([[c cleanupConnectionWithID:composed] isEqualToString:@""]);
    CHECK([[c cleanupConnectionWithID:decomposed] isEqualToString:@"\u00e9"]);
    puts("CONNECTION_COLLECTION_COMPATIBILITY_TEST_PASS");
  }
  return 0;
}
