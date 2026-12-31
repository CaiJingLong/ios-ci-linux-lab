// Test-only dependencies measure production LaunchEngine behavior.
// No actual FlutterEngine execution or SDK behavior claimed.
#import "FlutterLaunchEngine.h"
#import "FlutterEngine.h"
#include <stdio.h>
static int creations, runs, projectCreations;
static BOOL validName, validProject, allowHeadless, restoration;
static BOOL runResult=YES;
@implementation FlutterDartProject
- (instancetype)init { self=[super init]; if(self) projectCreations++; return self; }
@end
@implementation FlutterEngine
- (instancetype)initWithName:(NSString*)name project:(FlutterDartProject*)project allowHeadlessExecution:(BOOL)headless restorationEnabled:(BOOL)restore {
  self=[super init];
  if(self) { creations++;validName=[name isEqualToString:@"io.flutter"];validProject=project!=nil;allowHeadless=headless;restoration=restore; }
  return self;
}
- (BOOL)run { runs++; return runResult; }
@end
static unsigned checks;
#define CHECK(x) do { ++checks; if(!(x)) { fprintf(stderr,"FAIL %s\n",#x);return 1; } } while(0)
int main(void) {
  @autoreleasepool {
    FlutterLaunchEngine* early=[FlutterLaunchEngine new];
    CHECK(creations==0 && runs==0);
    CHECK([early takeEngine]==nil);
    CHECK([early acquireEngine]==nil);
    CHECK([early takeEngine]==nil);
    CHECK(creations==0 && runs==0 && projectCreations==0);
    FlutterLaunchEngine* l=[FlutterLaunchEngine new];
    FlutterEngine* a=[l acquireEngine];
    CHECK(a!=nil);
    CHECK(creations==1 && runs==1 && projectCreations==1);
    CHECK(validName && validProject && allowHeadless && restoration);
    CHECK([l acquireEngine]==a);
    CHECK(creations==1 && runs==1);
    CHECK([l takeEngine]==a);
    CHECK([l acquireEngine]==nil && [l takeEngine]==nil);
    CHECK(creations==1 && runs==1);
    FlutterLaunchEngine* l2=[FlutterLaunchEngine new];
    runResult=NO;
    FlutterEngine* b=[l2 acquireEngine];
    CHECK(b!=nil && b!=a);
    CHECK([l2 acquireEngine]==b);
    CHECK(creations==2 && runs==2);
    CHECK([l2 takeEngine]==b && [l2 acquireEngine]==nil);
    printf("LAUNCH_COMPATIBILITY_TEST_PASS %u assertions\n",checks);
  }
  return 0;
}
