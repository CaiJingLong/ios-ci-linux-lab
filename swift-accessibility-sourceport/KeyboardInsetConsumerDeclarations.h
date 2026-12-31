// Consumer-only declarations derived from exact pinned KeyboardInsetManager.swift
// blob f21fd8df6b9b5ff8a6780a88e448f98f562f4f4c. NOT generated Swift,
// no implementation, no fake provider. ViewController object retains actual
// unresolved FlutterKeyboardInsetManager class until genuine port exists.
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
- (instancetype)initWithDelegate:(id<FlutterKeyboardInsetManagerDelegate>)delegate displayLinkManager:(FlutterDisplayLinkManager*)displayLinkManager;
@end
NS_ASSUME_NONNULL_END
