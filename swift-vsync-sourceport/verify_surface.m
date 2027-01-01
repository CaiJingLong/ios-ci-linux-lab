// Call contract expressed from actual current vsync_waiter_ios.mm + VSyncClient.swift.
// Compile only, not a replacement for compiling the full upstream TUs.
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>
#import "FlutterFMLTaskRunner.h"
#import VSYNC_HEADER
FlutterVSyncClient* construct(FlutterFMLTaskRunner* runner, BOOL variable, double max,
                              void (^callback)(CFTimeInterval,CFTimeInterval)) {
  return [[FlutterVSyncClient alloc] initWithTaskRunner:runner isVariableRefreshRateEnabled:variable
                                       maxRefreshRate:max callback:callback];
}
double exercise(FlutterVSyncClient* client, CADisplayLink* link) {
  client.allowPauseAfterVsync = NO;
  [client setMaxRefreshRate:120];
  [client await];
  [client onDisplayLink:link];
  [client pause];
  double fps = client.refreshRate;
  CADisplayLink* current = client.displayLink;
  if (current) [client invalidate];
  return fps;
}
