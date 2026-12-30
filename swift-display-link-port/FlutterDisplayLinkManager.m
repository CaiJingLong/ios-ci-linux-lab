// Experimental Objective-C bridge for Flutter DisplayLinkManager.swift.
// Derived from Flutter revision 95122026668d749d712dbdb069255e7385e5029f.
// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by the BSD-style license in UPSTREAM-LICENSE.
#import "FlutterDisplayLinkManager.h"
#import <UIKit/UIApplication.h>
#import <UIKit/UIScreen.h>
#import <dispatch/dispatch.h>

@interface FlutterDisplayLinkManager ()
@property(nonatomic, readonly) NSLock *refreshRateLock;
@property(nonatomic, copy) NSArray<id<NSObject>> *observers;
- (instancetype)initFromSystem;
- (instancetype)initWithMaxRefreshRateEnabled:(BOOL)enabled refreshRate:(double)refreshRate;
- (void)startObservingDisplayConfigurationChanges;
@end

@implementation FlutterDisplayLinkManager {
  double _displayRefreshRate;
}

+ (FlutterDisplayLinkManager *)shared {
  static FlutterDisplayLinkManager *shared;
  static dispatch_once_t once;
  dispatch_once(&once, ^{ shared = [[FlutterDisplayLinkManager alloc] initFromSystem]; });
  return shared;
}

- (instancetype)initFromSystem {
  NSAssert(NSThread.isMainThread, @"DisplayLinkManager.shared must first be accessed on the main thread.");
  id setting = [NSBundle.mainBundle objectForInfoDictionaryKey:@"CADisableMinimumFrameDurationOnPhone"];
  // Swift's conditional NSNumber-to-Bool conversion does not accept arbitrary nonzero numbers.
  BOOL enabled = [setting isKindOfClass:[NSNumber class]] && [setting isEqualToNumber:@YES];
  self = [self initWithMaxRefreshRateEnabled:enabled refreshRate:(double)UIScreen.mainScreen.maximumFramesPerSecond];
  if (self) {
    [self startObservingDisplayConfigurationChanges];
  }
  return self;
}

// Equivalent to Swift's non-@objc testing initializer. It intentionally does not subscribe.
- (instancetype)initWithMaxRefreshRateEnabled:(BOOL)enabled refreshRate:(double)refreshRate {
  self = [super init];
  if (self) {
    _maxRefreshRateEnabledOnIPhone = enabled;
    _displayRefreshRate = refreshRate;
    _refreshRateLock = [[NSLock alloc] init];
    _observers = @[];
  }
  return self;
}

- (double)displayRefreshRate {
  [self.refreshRateLock lock];
  double result = _displayRefreshRate;
  [self.refreshRateLock unlock];
  return result;
}

- (void)setDisplayRefreshRate:(double)displayRefreshRate {
  [self.refreshRateLock lock];
  _displayRefreshRate = displayRefreshRate;
  [self.refreshRateLock unlock];
}

- (void)startObservingDisplayConfigurationChanges {
  __weak FlutterDisplayLinkManager *weakSelf = self;
  void (^handleChange)(NSNotification *) = ^(NSNotification *notification) {
    FlutterDisplayLinkManager *strongSelf = weakSelf;
    if (!strongSelf) {
      return;
    }
    strongSelf.displayRefreshRate = (double)UIScreen.mainScreen.maximumFramesPerSecond;
  };
  NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
  NSOperationQueue *queue = NSOperationQueue.mainQueue;
  self.observers = @[
    [center addObserverForName:UIScreenModeDidChangeNotification
                        object:UIScreen.mainScreen queue:queue usingBlock:handleChange],
    [center addObserverForName:NSProcessInfoPowerStateDidChangeNotification
                        object:nil queue:queue usingBlock:handleChange],
    [center addObserverForName:NSProcessInfoThermalStateDidChangeNotification
                        object:nil queue:queue usingBlock:handleChange],
    [center addObserverForName:UIApplicationDidBecomeActiveNotification
                        object:nil queue:queue usingBlock:handleChange],
  ];
}
@end
