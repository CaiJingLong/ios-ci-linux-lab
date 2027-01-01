// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license in UPSTREAM-LICENSE.
#import <UIKit/UIKit.h>
NS_ASSUME_NONNULL_BEGIN
__attribute__((objc_subclassing_restricted))
@interface FlutterSplashScreenManager : NSObject
@property(nonatomic, strong, nullable) UIView *splashScreenView;
- (instancetype)initWithBundle:(NSBundle *)bundle NS_DESIGNATED_INITIALIZER;
- (instancetype)init;
- (BOOL)loadDefaultSplashScreenView;
- (void)removeSplashScreenWithCompletion:(void (^ _Nullable)(void))completion;
- (void)installSplashScreenViewAsSubviewOf:(UIView *)parentView;
@end
NS_ASSUME_NONNULL_END
