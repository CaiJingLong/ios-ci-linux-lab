// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// Source port of exact Flutter 3.50.3 AccessibilityFeatures.swift, not Swift generated.
#import "FlutterAccessibilityFeatures.h"
#import "PublicAccessibilityImports.h"
// The override is permitted only in a separate host test build; the device
// object uses the real system availability predicate.
#if defined(FLUTTER_AX_HOST_TEST)
#define FLUTTER_AX_IF_NEW if (FLUTTER_AX_HOST_TEST >= 18)
#else
#define FLUTTER_AX_IF_NEW if (@available(iOS 18.0, *))
#endif
@implementation FlutterAccessibilityFeatures
- (int32_t)flags {
  int32_t flags=0;
  if ([self isVoiceOverRunning] || [self isSwitchControlRunning]) flags |= 1<<0;
  if ([self isInvertColorsEnabled]) flags |= 1<<1;
  if ([self isBoldTextEnabled]) flags |= 1<<3;
  if ([self isReduceMotionEnabled]) flags |= 1<<4;
  if ([self isDarkerSystemColorsEnabled]) flags |= 1<<5;
  if ([self isOnOffSwitchLabelsEnabled]) flags |= 1<<6;
  if (![self isAnimatedImagesAutoPlayEnabled]) flags |= 1<<8;
  if (![self isVideosAutoPlayEnabled]) flags |= 1<<9;
  if ([self isDeterministicCursorEnabled]) flags |= 1<<10;
  return flags;
}
- (NSArray<NSString*>*)observedNotificationNames {
  NSMutableArray<NSString*>* names=[NSMutableArray arrayWithArray:@[
    [FlutterAccessibilityFeatures voiceOverStatusDidChangeNotification],
    [FlutterAccessibilityFeatures switchControlStatusDidChangeNotification],
    [FlutterAccessibilityFeatures speakScreenStatusDidChangeNotification],
    [FlutterAccessibilityFeatures invertColorsStatusDidChangeNotification],
    [FlutterAccessibilityFeatures reduceMotionStatusDidChangeNotification],
    [FlutterAccessibilityFeatures boldTextStatusDidChangeNotification],
    [FlutterAccessibilityFeatures darkerSystemColorsStatusDidChangeNotification],
    [FlutterAccessibilityFeatures onOffSwitchLabelsStatusDidChangeNotification],
    [FlutterAccessibilityFeatures videosAutoPlayStatusDidChangeNotification],
  ]];
  FLUTTER_AX_IF_NEW {
#if defined(FLUTTER_AX_HOST_TEST)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunguarded-availability-new"
#endif
    [names addObject:[FlutterAccessibilityFeatures animatedImagesAutoPlayStatusDidChangeNotification]];
    [names addObject:[FlutterAccessibilityFeatures deterministicCursorStatusDidChangeNotification]];
#if defined(FLUTTER_AX_HOST_TEST)
#pragma clang diagnostic pop
#endif
  }
  return [names copy];
}
+ (NSString*)voiceOverStatusDidChangeNotification { return UIAccessibilityVoiceOverStatusDidChangeNotification; }
- (BOOL)isVoiceOverRunning { return UIAccessibilityIsVoiceOverRunning(); }
+ (NSString*)switchControlStatusDidChangeNotification { return UIAccessibilitySwitchControlStatusDidChangeNotification; }
- (BOOL)isSwitchControlRunning { return UIAccessibilityIsSwitchControlRunning(); }
+ (NSString*)speakScreenStatusDidChangeNotification { return UIAccessibilitySpeakScreenStatusDidChangeNotification; }
- (BOOL)isSpeakScreenEnabled { return UIAccessibilityIsSpeakScreenEnabled(); }
+ (NSString*)invertColorsStatusDidChangeNotification { return UIAccessibilityInvertColorsStatusDidChangeNotification; }
- (BOOL)isInvertColorsEnabled { return UIAccessibilityIsInvertColorsEnabled(); }
+ (NSString*)reduceMotionStatusDidChangeNotification { return UIAccessibilityReduceMotionStatusDidChangeNotification; }
- (BOOL)isReduceMotionEnabled { return UIAccessibilityIsReduceMotionEnabled(); }
+ (NSString*)boldTextStatusDidChangeNotification { return UIAccessibilityBoldTextStatusDidChangeNotification; }
- (BOOL)isBoldTextEnabled { return UIAccessibilityIsBoldTextEnabled(); }
+ (NSString*)darkerSystemColorsStatusDidChangeNotification { return UIAccessibilityDarkerSystemColorsStatusDidChangeNotification; }
- (BOOL)isDarkerSystemColorsEnabled { return UIAccessibilityDarkerSystemColorsEnabled(); }
+ (NSString*)onOffSwitchLabelsStatusDidChangeNotification { return UIAccessibilityOnOffSwitchLabelsDidChangeNotification; }
- (BOOL)isOnOffSwitchLabelsEnabled { return UIAccessibilityIsOnOffSwitchLabelsEnabled(); }
+ (NSString*)videosAutoPlayStatusDidChangeNotification { return UIAccessibilityVideoAutoplayStatusDidChangeNotification; }
- (BOOL)isVideosAutoPlayEnabled { return UIAccessibilityIsVideoAutoplayEnabled(); }
+ (NSString*)animatedImagesAutoPlayStatusDidChangeNotification { return AXAnimatedImagesEnabledDidChangeNotification; }
- (BOOL)isAnimatedImagesAutoPlayEnabled { FLUTTER_AX_IF_NEW {
#if defined(FLUTTER_AX_HOST_TEST)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunguarded-availability-new"
#endif
   return AXAnimatedImagesEnabled();
#if defined(FLUTTER_AX_HOST_TEST)
#pragma clang diagnostic pop
#endif
  }
  return YES; }
+ (NSString*)deterministicCursorStatusDidChangeNotification { return AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification; }
- (BOOL)isDeterministicCursorEnabled { FLUTTER_AX_IF_NEW {
#if defined(FLUTTER_AX_HOST_TEST)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunguarded-availability-new"
#endif
   return AXPrefersNonBlinkingTextInsertionIndicator();
#if defined(FLUTTER_AX_HOST_TEST)
#pragma clang diagnostic pop
#endif
  }
  return NO; }
@end
