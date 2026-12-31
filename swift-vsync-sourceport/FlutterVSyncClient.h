// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be found in UPSTREAM-LICENSE.
// Experimental Objective-C source port of Flutter 3.50.3 VSyncClient.swift.
// Not a generated Swift header, not an Apple SDK header.
#pragma once
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>
#import "FlutterFMLTaskRunner.h"

NS_ASSUME_NONNULL_BEGIN
@interface FlutterVSyncClient : NSObject
@property(nonatomic, readonly, nullable) CADisplayLink* displayLink;
@property(nonatomic, readonly) double refreshRate;
@property(nonatomic) BOOL allowPauseAfterVsync;
- (instancetype)initWithTaskRunner:(FlutterFMLTaskRunner*)taskRunner
      isVariableRefreshRateEnabled:(BOOL)isVariableRefreshRateEnabled
                    maxRefreshRate:(double)maxRefreshRate
                          callback:(void (^)(CFTimeInterval, CFTimeInterval))callback;
// All interactions with the link, except invalidation, occur on the owning runner.
- (void)setMaxRefreshRate:(double)requestedRate;
- (void)await;
- (void)pause;
- (void)invalidate;
- (void)onDisplayLink:(CADisplayLink*)link;
@end
NS_ASSUME_NONNULL_END
