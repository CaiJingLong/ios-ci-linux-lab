// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license in UPSTREAM-LICENSE.
#import "FlutterSplashScreenManager.h"

@implementation FlutterSplashScreenManager {
  NSBundle *_bundle;
  UIView *_splashScreenView;
}
- (instancetype)initWithBundle:(NSBundle *)bundle {
  self = [super init];
  if (self) {
    _bundle = bundle;
  }
  return self;
}
- (instancetype)init {
  return [self initWithBundle:NSBundle.mainBundle];
}
- (UIView *)splashScreenView {
  return _splashScreenView;
}
- (void)setSplashScreenView:(UIView *)newView {
  if (newView == _splashScreenView) {
    return;
  }
  if (newView) {
    _splashScreenView = newView;
    newView.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
  } else {
    [self removeSplashScreenWithCompletion:nil];
  }
}
- (BOOL)loadDefaultSplashScreenView {
  id name = _bundle.infoDictionary[@"UILaunchStoryboardName"];
  if (![name isKindOfClass:NSString.class]) {
    return NO;
  }
  UIView *view = nil;
  if ([_bundle pathForResource:name ofType:@"storyboardc"]) {
    UIStoryboard *storyboard = [UIStoryboard storyboardWithName:name bundle:_bundle];
    view = [storyboard instantiateInitialViewController].view;
  }
  if (!view && [_bundle pathForResource:name ofType:@"nib"]) {
    UINib *nib = [UINib nibWithNibName:name bundle:_bundle];
    id first = [nib instantiateWithOwner:nil options:nil].firstObject;
    if ([first isKindOfClass:UIView.class]) {
      view = first;
    }
  }
  if (!view) {
    return NO;
  }
  self.splashScreenView = view;
  return YES;
}
- (void)removeSplashScreenWithCompletion:(void (^)(void))completion {
  UIView *splashScreen = _splashScreenView;
  if (!splashScreen) {
    if (completion) {
      completion();
    }
    return;
  }
  _splashScreenView = nil;
  [UIView animateWithDuration:0.2 animations:^{
    splashScreen.alpha = 0.0;
  } completion:^(BOOL finished) {
    [splashScreen removeFromSuperview];
    if (completion) {
      completion();
    }
  }];
}
- (void)installSplashScreenViewAsSubviewOf:(UIView *)parentView {
  UIView *splash = self.splashScreenView;
  if (splash) {
    splash.frame = parentView.bounds;
    [parentView addSubview:splash];
  }
}
@end
