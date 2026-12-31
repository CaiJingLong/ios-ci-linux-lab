// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#pragma once
#import <Foundation/Foundation.h>
#include <stdint.h>
NS_ASSUME_NONNULL_BEGIN
@interface FlutterAccessibilityFeatures : NSObject
@property(nonatomic, readonly) int32_t flags;
@property(nonatomic, readonly) NSArray<NSString*>* observedNotificationNames;
+ (NSString*)voiceOverStatusDidChangeNotification;
- (BOOL)isVoiceOverRunning;
+ (NSString*)switchControlStatusDidChangeNotification;
- (BOOL)isSwitchControlRunning;
+ (NSString*)speakScreenStatusDidChangeNotification;
- (BOOL)isSpeakScreenEnabled;
+ (NSString*)invertColorsStatusDidChangeNotification;
- (BOOL)isInvertColorsEnabled;
+ (NSString*)reduceMotionStatusDidChangeNotification;
- (BOOL)isReduceMotionEnabled;
+ (NSString*)boldTextStatusDidChangeNotification;
- (BOOL)isBoldTextEnabled;
+ (NSString*)darkerSystemColorsStatusDidChangeNotification;
- (BOOL)isDarkerSystemColorsEnabled;
+ (NSString*)onOffSwitchLabelsStatusDidChangeNotification;
- (BOOL)isOnOffSwitchLabelsEnabled;
+ (NSString*)videosAutoPlayStatusDidChangeNotification;
- (BOOL)isVideosAutoPlayEnabled;
+ (NSString*)animatedImagesAutoPlayStatusDidChangeNotification __attribute__((availability(ios,introduced=18.0)));
- (BOOL)isAnimatedImagesAutoPlayEnabled;
+ (NSString*)deterministicCursorStatusDidChangeNotification __attribute__((availability(ios,introduced=18.0)));
- (BOOL)isDeterministicCursorEnabled;
@end
NS_ASSUME_NONNULL_END
