// Semantic tests of the Objective-C bridge against the open-source isim runtime.
#import "FlutterDisplayLinkManager.h"
#import <UIKit/UIApplication.h>
#import <UIKit/UIScreen.h>
#import <dispatch/dispatch.h>
#import <stdio.h>
#import <stdlib.h>

@interface FlutterDisplayLinkManager (Testing)
- (instancetype)initWithMaxRefreshRateEnabled:(BOOL)enabled refreshRate:(double)refreshRate;
@end

static void check(BOOL condition, const char *description) {
  if (!condition) {
    fprintf(stderr, "FAIL: %s\n", description);
    exit(1);
  }
  printf("PASS: %s\n", description);
}

static void expectNotificationRefresh(FlutterDisplayLinkManager *manager,
                                      NSNotificationName name, id object,
                                      const char *description) {
  // Use a sentinel not equal to the device screen's observed maximum. This proves the
  // real observer callback ran, rather than simply checking a previously positive value.
  double expected = (double)UIScreen.mainScreen.maximumFramesPerSecond;
  manager.displayRefreshRate = expected + 1000.0;
  [NSNotificationCenter.defaultCenter postNotificationName:name object:object];
  NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:2.0];
  while (manager.displayRefreshRate != expected && [deadline timeIntervalSinceNow] > 0) {
    [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.01]];
  }
  check(manager.displayRefreshRate == expected, description);
}

int main(void) {
  @autoreleasepool {
    FlutterDisplayLinkManager *fast = [[FlutterDisplayLinkManager alloc]
        initWithMaxRefreshRateEnabled:YES refreshRate:120.0];
    check(fast.maxRefreshRateEnabledOnIPhone && fast.displayRefreshRate == 120.0,
          "injected true flag and 120-Hz rate");
    FlutterDisplayLinkManager *normal = [[FlutterDisplayLinkManager alloc]
        initWithMaxRefreshRateEnabled:NO refreshRate:60.0];
    check(!normal.maxRefreshRateEnabledOnIPhone && normal.displayRefreshRate == 60.0,
          "injected false flag and 60-Hz rate");
    normal.displayRefreshRate = 120.0;
    check(normal.displayRefreshRate == 120.0, "setter/getter round trip");

    FlutterDisplayLinkManager *shared = FlutterDisplayLinkManager.shared;
    check(shared != nil && shared == FlutterDisplayLinkManager.shared,
          "shared is a genuine singleton");
    check(shared.displayRefreshRate > 0 &&
          shared.displayRefreshRate == (double)UIScreen.mainScreen.maximumFramesPerSecond,
          "production singleton reads actual compatibility-screen maximum");
    expectNotificationRefresh(shared, UIScreenModeDidChangeNotification, UIScreen.mainScreen,
                              "screen mode observer updates cached rate");
    expectNotificationRefresh(shared, NSProcessInfoPowerStateDidChangeNotification, nil,
                              "power state observer updates cached rate");
    expectNotificationRefresh(shared, NSProcessInfoThermalStateDidChangeNotification, nil,
                              "thermal state observer updates cached rate");
    expectNotificationRefresh(shared, UIApplicationDidBecomeActiveNotification, nil,
                              "foreground observer updates cached rate");
    check(normal.displayRefreshRate == 120.0,
          "testing initializer intentionally does not subscribe to notifications");

    // Exercise actual NSLock-backed property from background workers.
    dispatch_group_t group = dispatch_group_create();
    dispatch_queue_t queue = dispatch_get_global_queue(QOS_CLASS_DEFAULT, 0);
    for (int i = 0; i < 4; ++i) {
      const double rate = i % 2 ? 60.0 : 120.0;
      dispatch_group_async(group, queue, ^{
        for (int j = 0; j < 1000; ++j) {
          normal.displayRefreshRate = rate;
          double observed = normal.displayRefreshRate;
          if (observed != 60.0 && observed != 120.0) {
            fprintf(stderr, "FAIL: unexpected concurrent cached rate %.17g\n", observed);
            abort();
          }
        }
      });
    }
    check(dispatch_group_wait(group, dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC)) == 0,
          "background readers/writers finish without deadlock");
    puts("DISPLAY_LINK_MANAGER_COMPATIBILITY_TEST_PASS");
  }
  return 0;
}
