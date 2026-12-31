// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#pragma once
#import <UIKit/UIKit.h>
NS_ASSUME_NONNULL_BEGIN
// Objective-C source port of Flutter 3.50.3 UIPressProxy.swift, not generated Swift.
API_AVAILABLE(ios(13.4))
@interface FlutterUIPressProxy : NSObject
- (instancetype)initWithPress:(UIPress*)press event:(UIEvent*)event;
- (instancetype)init;
- (nullable instancetype)initWithCoder:(NSCoder*)coder;
@property(nonatomic, readonly) UIPressPhase phase;
@property(nonatomic, readonly, nullable) UIKey* key;
@property(nonatomic, readonly) UIEventType type;
@property(nonatomic, readonly) NSTimeInterval timestamp;
@end
NS_ASSUME_NONNULL_END
