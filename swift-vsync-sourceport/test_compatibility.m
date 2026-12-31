// Host compatibility behavior only. The real CADisplayLink and UIApplication
// come from the public isim runtime. TestTaskRunner and trace recorder are
// explicitly test doubles for engine FML scheduling/tracing (not device inputs).
#import "FlutterVSyncClient.h"
#import "FlutterTracing.h"
#import <UIKit/UIKit.h>
#import <dispatch/dispatch.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static unsigned passed;
static void check(BOOL ok, const char* name) {
  if (!ok) { fprintf(stderr, "FAIL: %s\n", name); exit(1); }
  printf("PASS: %s\n", name); fflush(stdout); ++passed;
}
static CFTimeInterval lastTraceStart, lastTraceTarget;
static int traceCount;
@implementation FlutterTracing
+ (void)tracePlatformVsyncWithStartTime:(NSTimeInterval)startTime targetTime:(NSTimeInterval)targetTime {
  ++traceCount; lastTraceStart = startTime; lastTraceTarget = targetTime;
}
+ (void)traceAsyncBegin:(NSString*)name eventID:(int64_t)eventID { abort(); }
+ (void)traceAsyncEnd:(NSString*)name eventID:(int64_t)eventID { abort(); }
+ (void)beginSection:(NSString*)name { abort(); }
+ (void)endSection:(NSString*)name { abort(); }
@end
@interface TestTaskRunner : NSObject
@property(nonatomic) BOOL deferred, current;
@property(nonatomic, strong) NSMutableArray* pending;
- (void)postTask:(void (^)(void))task;
- (BOOL)runsTasksOnCurrentThread;
- (void)drain;
@end
@implementation TestTaskRunner
- (instancetype)init {
  if ((self = [super init])) { _current = YES; _pending = [NSMutableArray new]; }
  return self;
}
- (void)postTask:(void (^)(void))task {
  if (self.deferred) [self.pending addObject:[task copy]];
  else task();
}
- (BOOL)runsTasksOnCurrentThread { return self.current; }
- (void)drain {
  NSArray* work = [self.pending copy];
  [self.pending removeAllObjects];
  for (void (^task)(void) in work) task();
}
@end
static FlutterVSyncClient* create(TestTaskRunner* runner, BOOL variable, double rate,
                                 void (^callback)(CFTimeInterval, CFTimeInterval)) {
  // No fake production FML class: only substitute the two required selectors
  // in this test process by Objective-C dynamic dispatch.
  return [[FlutterVSyncClient alloc] initWithTaskRunner:(FlutterFMLTaskRunner*)(id)runner
                 isVariableRefreshRateEnabled:variable maxRefreshRate:rate callback:callback];
}

static void runTests(void) {
  TestTaskRunner* queued = [TestTaskRunner new];
  queued.current = NO; queued.deferred = YES;
  __weak FlutterVSyncClient* gone;
  @autoreleasepool {
    FlutterVSyncClient* temp = create(queued, NO, 60, ^(double a,double b){abort();});
    gone = temp;
    check(queued.pending.count == 1 && temp.displayLink.paused, "registration dispatched, initially paused");
    temp = nil;
  }
  check(gone == nil && queued.pending.count == 2, "unregistered owner released and invalidation queued");
  [queued drain];
  check(queued.pending.count == 0 && gone == nil, "weak registration task and deferred invalidation drained");

  TestTaskRunner* runner = [TestTaskRunner new];
  __weak FlutterVSyncClient* registered;
  @autoreleasepool {
    FlutterVSyncClient* temp = create(runner, NO, 60, ^(double a,double b){abort();});
    registered = temp;
    check(temp.displayLink != nil, "actual link registration completed synchronously on test runner");
    temp = nil;
  }
  check(registered == nil, "registered owner released without retain cycle");

  __block double probeStart = -1, probeTarget = -1;
  FlutterVSyncClient* zero = create(runner, NO, 0, ^(double a,double b){
    probeStart = a; probeTarget = b;
  });
  check(zero.refreshRate == 60 && zero.allowPauseAfterVsync, "zero refresh and default one-shot behavior");
  CADisplayLink* zeroLink = zero.displayLink;
  [zero onDisplayLink:zeroLink];
  check(probeStart > 0 && probeTarget > probeStart && isfinite(probeTarget), "actual paused link produces positive finite timing");
  if (zeroLink.timestamp == 0 && zeroLink.targetTimestamp == 0)
    check(fabs((probeTarget-probeStart)-1.0/60.0) < 0.0001, "actual zero timestamp fallback is 60 Hz");
  else
    printf("NOTE: isim initial link timestamps are not both zero; C timing tests cover that case.\n");
  [zero invalidate];
  [zero invalidate];
  check(zero.displayLink == nil, "idempotent invalidate clears link");
  [zero await]; [zero pause];

  FlutterVSyncClient* disabled = create(runner, NO, 120, ^(double a,double b){abort();});
  CAFrameRateRange before = disabled.displayLink.preferredFrameRateRange;
  [disabled setMaxRefreshRate:144];
  CAFrameRateRange after = disabled.displayLink.preferredFrameRateRange;
  check(before.minimum == after.minimum && before.maximum == after.maximum &&
         before.preferred == after.preferred, "disabled variable rate remains unchanged");
  [disabled invalidate];

  __block int events = 0, traceBefore = traceCount;
  __block double start = -1, target = -1;
  FlutterVSyncClient* client = create(runner, YES, 120, ^(double a,double b) {
    if (!(traceCount == traceBefore + events + 1 && lastTraceStart == a && lastTraceTarget == b &&
          a > 0 && b > a)) { fprintf(stderr,"FAIL: trace order or callback timestamps\n"); exit(1); }
    ++events; start = a; target = b;
  });
  CAFrameRateRange range = client.displayLink.preferredFrameRateRange;
  check(fabs(range.minimum-60)<0.1 && fabs(range.maximum-120)<0.1 &&
         fabs(range.preferred-120)<0.1, "enabled 120 Hz variable range");
  [client setMaxRefreshRate:30];
  range = client.displayLink.preferredFrameRateRange;
  check(fabs(range.minimum-60)<0.1 && fabs(range.maximum-60)<0.1 &&
         fabs(range.preferred-60)<0.1, "sub-60 request clamped");
  check(client.displayLink.paused, "starts paused");
  [client await];
  check(!client.displayLink.paused, "await resumes real display link");
  [client pause];
  check(client.displayLink.paused, "pause stops real display link");
  [client await];
  dispatch_after(dispatch_time(DISPATCH_TIME_NOW,500*NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
    check(events == 1 && client.displayLink.paused, "actual first tick pauses one-shot");
    check(target > start && start > 0 && client.refreshRate > 0 &&
          fabs(client.refreshRate-round(1.0/(target-start))) < 0.1, "actual callback and measured refresh policy");
    client.allowPauseAfterVsync = NO;
    [client await];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,500*NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
      check(events > 2 && !client.displayLink.paused, "continuous mode produces multiple real ticks");
      [client pause];
      int count = events;
      dispatch_after(dispatch_time(DISPATCH_TIME_NOW,200*NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
        check(events == count, "paused real link stops callbacks");
        // Force the original async invalidation branch using the test runner.
        runner.current = NO; runner.deferred = YES;
        [client invalidate];
        check(client.displayLink == nil && runner.pending.count == 1, "off-runner invalidation is posted");
        [runner drain];
        check(runner.pending.count == 0, "deferred invalidation task executed");
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,200*NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
          check(events == count, "invalidated real link stops callbacks");
          printf("VSYNC_COMPATIBILITY_TEST_PASS %u assertions; %d actual display ticks\n",passed,events);
          fflush(stdout); exit(0);
        });
      });
    });
  });
}

@interface VSyncLabDelegate : UIResponder <UIApplicationDelegate>
@property(nonatomic,strong) UIWindow* window;
@end
@implementation VSyncLabDelegate
- (BOOL)application:(UIApplication*)application didFinishLaunchingWithOptions:(NSDictionary*)options {
  self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
  self.window.rootViewController = [UIViewController new];
  [self.window makeKeyAndVisible];
  dispatch_async(dispatch_get_main_queue(), ^{ runTests(); });
  dispatch_after(dispatch_time(DISPATCH_TIME_NOW,12*NSEC_PER_SEC), dispatch_get_main_queue(), ^{
    fprintf(stderr,"FAIL: compatibility watchdog\n"); exit(1);
  });
  return YES;
}
@end
int main(int argc, char** argv) {
  @autoreleasepool { return UIApplicationMain(argc,argv,nil,NSStringFromClass(VSyncLabDelegate.class)); }
}
