// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be found in UPSTREAM-LICENSE.
// Experimental source port from Flutter 3.50.3's full VSyncClient.swift. The CADisplayLink
// primitives also exist in the original Flutter 3.32.8 vsync_waiter_ios.mm, but this
// port deliberately preserves 3.50.3 task scheduling, weak relay and timestamp policy.
#import "FlutterVSyncClient.h"
#import "FlutterTracing.h"
#import "FlutterVSyncPolicy.h"

@interface FlutterVSyncClientRelay : NSObject
- (instancetype)initWithTarget:(FlutterVSyncClient*)target;
- (void)onDisplayLink:(CADisplayLink*)link;
@end

@implementation FlutterVSyncClientRelay {
  __weak FlutterVSyncClient* _target;
}
- (instancetype)initWithTarget:(FlutterVSyncClient*)target {
  if ((self = [super init])) _target = target;
  return self;
}
- (void)onDisplayLink:(CADisplayLink*)link {
  [_target onDisplayLink:link];
}
@end

@interface FlutterVSyncClient ()
@property(nonatomic, readwrite, nullable) CADisplayLink* displayLink;
@end

@implementation FlutterVSyncClient {
  FlutterFMLTaskRunner* _taskRunner;
  BOOL _isVariableRefreshRateEnabled;
  void (^_callback)(CFTimeInterval, CFTimeInterval);
  double _currentRefreshRate;
}

- (instancetype)initWithTaskRunner:(FlutterFMLTaskRunner*)taskRunner
      isVariableRefreshRateEnabled:(BOOL)isVariableRefreshRateEnabled
                    maxRefreshRate:(double)maxRefreshRate
                          callback:(void (^)(CFTimeInterval, CFTimeInterval))callback {
  if ((self = [super init])) {
    _taskRunner = taskRunner;
    _isVariableRefreshRateEnabled = isVariableRefreshRateEnabled;
    _currentRefreshRate = maxRefreshRate;
    _callback = [callback copy];
    _allowPauseAfterVsync = YES;
    FlutterVSyncClientRelay* relay = [[FlutterVSyncClientRelay alloc] initWithTarget:self];
    CADisplayLink* link = [CADisplayLink displayLinkWithTarget:relay selector:@selector(onDisplayLink:)];
    link.paused = YES;
    _displayLink = link;
    [self setMaxRefreshRate:maxRefreshRate];

    // Preserve the original weak capture: no link registration when owner vanished.
    __weak FlutterVSyncClient* weakSelf = self;
    [_taskRunner postTask:^{
      FlutterVSyncClient* strongSelf = weakSelf;
      [strongSelf.displayLink addToRunLoop:NSRunLoop.currentRunLoop forMode:NSRunLoopCommonModes];
    }];
  }
  return self;
}

- (void)dealloc {
  [self invalidate];
}

- (double)refreshRate {
  return FlutterVSyncEffectiveRate(_currentRefreshRate);
}

- (void)setMaxRefreshRate:(double)requestedRate {
  if (!_isVariableRefreshRateEnabled) return;
  CADisplayLink* link = self.displayLink;
  if (!link) return;

  FlutterVSyncFrameRange range = FlutterVSyncRequestedRange(requestedRate);
  if (@available(iOS 15.0, *)) {
    // Same public C structure fields as the exact upstream Swift memberwise initializer.
    link.preferredFrameRateRange = (CAFrameRateRange){.minimum=(float)range.minimum,
                                                     .maximum=(float)range.maximum,
                                                     .preferred=(float)range.preferred};
  } else {
    link.preferredFramesPerSecond = (NSInteger)range.maximum;
  }
}

- (void)await {
  self.displayLink.paused = NO;
}
- (void)pause {
  self.displayLink.paused = YES;
}
- (void)invalidate {
  CADisplayLink* link = self.displayLink;
  if (!link) return;
  self.displayLink = nil;
  if ([_taskRunner runsTasksOnCurrentThread]) {
    [link invalidate];
  } else {
    [_taskRunner postTask:^{
      [link invalidate];
    }];
  }
}
- (void)onDisplayLink:(CADisplayLink*)link {
  // Only read the monotonic clock if the actual display timestamp is zero.
  double timestamp = link.timestamp;
  double now = timestamp == 0.0 ? CACurrentMediaTime() : timestamp;
  FlutterVSyncFrame frame = FlutterVSyncNormalizeFrame(timestamp, link.targetTimestamp,
                                                      now, self.refreshRate);
  [FlutterTracing tracePlatformVsyncWithStartTime:frame.start targetTime:frame.target];
  _currentRefreshRate = FlutterVSyncUpdatedRate(frame, _currentRefreshRate);
  if (self.allowPauseAfterVsync) link.paused = YES;
  _callback(frame.start, frame.target);
}
@end
