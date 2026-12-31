// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be found
// in the LICENSE file. Genuine source port of exact KeyboardInsetManager.swift.
#pragma once
#import <UIKit/UIKit.h>
@class FlutterEngine, FlutterFMLTaskRunner, FlutterDisplayLinkManager, FlutterVSyncClient, SpringAnimation, CAAnimation;
typedef NS_ENUM(NSInteger,FlutterKeyboardMode) { FlutterKeyboardModeHidden, FlutterKeyboardModeDocked, FlutterKeyboardModeFloating };
typedef void (^FlutterKeyboardAnimationCallback)(CFTimeInterval targetTime);
NS_ASSUME_NONNULL_BEGIN
@protocol FlutterKeyboardInsetManagerDelegate <NSObject>
- (void)updateViewportMetricsWithInset:(CGFloat)inset;
- (CGFloat)physicalViewInsetBottom;
- (nullable FlutterFMLTaskRunner*)uiTaskRunner;
- (UIView*)view;
- (nullable FlutterEngine*)engine;
- (nullable UIScreen*)flutterScreenIfViewLoaded;
- (BOOL)isPadInSlideOverOrStageManagerMode;
- (CGRect)convertViewRectToScreen:(CGRect)rect;
- (BOOL)isViewLoaded;
@end
@protocol FlutterKeyboardInsetManagerProtocol <NSObject>
@property(nonatomic, weak, nullable) id<FlutterKeyboardInsetManagerDelegate> delegate;
@property(nonatomic) CGFloat targetViewInsetBottom;
@property(nonatomic) BOOL isKeyboardInOrTransitioningFromBackground;
@property(nonatomic, readonly, nullable) FlutterVSyncClient* keyboardAnimationVSyncClient;
- (void)handleKeyboardNotification:(NSNotification*)notification;
- (void)hideKeyboardImmediately;
- (void)invalidate;
- (void)invalidateKeyboardAnimationVSyncClient;
- (void)startKeyBoardAnimation:(NSTimeInterval)duration;
@property(nonatomic, readonly, nullable) UIView* keyboardAnimationView;
@property(nonatomic, readonly, nullable) SpringAnimation* keyboardSpringAnimation;
- (void)setUpKeyboardSpringAnimationIfNeeded:(nullable CAAnimation*)keyboardAnimation;
- (BOOL)shouldIgnoreKeyboardNotification:(NSNotification*)notification;
- (void)setUpKeyboardAnimationVsyncClient:(nullable FlutterKeyboardAnimationCallback)animationCallback;
- (FlutterKeyboardMode)calculateKeyboardAttachMode:(NSNotification*)notification;
- (void)ensureViewportMetricsIsCorrect;
@end
@interface FlutterKeyboardInsetManager : NSObject<FlutterKeyboardInsetManagerProtocol>
@property(nonatomic, weak, nullable) id<FlutterKeyboardInsetManagerDelegate> delegate;
@property(nonatomic) CGFloat targetViewInsetBottom;
@property(nonatomic) BOOL isKeyboardInOrTransitioningFromBackground;
@property(nonatomic, strong, nullable) FlutterVSyncClient* keyboardAnimationVSyncClient;
@property(nonatomic, strong, nullable) UIView* keyboardAnimationView;
@property(nonatomic, strong, nullable) SpringAnimation* keyboardSpringAnimation;
@property(nonatomic) BOOL keyboardAnimationIsShowing;
- (BOOL)isKeyboardNotificationForDifferentView:(NSNotification*)notification;
- (CGFloat)calculateMultitaskingAdjustment:(CGRect)screenRect keyboardFrame:(CGRect)keyboardFrame;
- (CGFloat)calculateKeyboardInset:(CGRect)keyboardFrame keyboardMode:(FlutterKeyboardMode)keyboardMode;
- (void)handleKeyboardAnimationCallbackWithTargetTime:(CFTimeInterval)targetTime;
- (void)removeKeyboardAnimationView;
- (instancetype)initWithDelegate:(id<FlutterKeyboardInsetManagerDelegate>)delegate displayLinkManager:(FlutterDisplayLinkManager*)displayLinkManager;
@end
NS_ASSUME_NONNULL_END
