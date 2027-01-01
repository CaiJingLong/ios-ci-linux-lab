// Copyright 2013 The Flutter Authors. All rights reserved.
// BSD-style license in UPSTREAM-LICENSE.
// Source-derived old stateless DisplayLinkManager: no modern singleton/cached rate.
#import "FlutterDisplayLinkManager.h"
#import <QuartzCore/QuartzCore.h>
#import <UIKit/UIKit.h>
static BOOL FlutterOldConditionalBool(id value) {
  // Swift Foundation's public conditional NSNumber Boolean bridge accepts
  // one/zero only, returning false for zero, nonnumber, other numeric values.
  return [value isKindOfClass:NSNumber.class] && [(NSNumber*)value isEqualToNumber:[NSNumber numberWithInt:1]];
}
#ifdef FLUTTER_OLD_DISPLAYLINK_TEST
BOOL FlutterOldDisplayLinkBoolForTest(id value) { return FlutterOldConditionalBool(value); }
#endif
@implementation FlutterDisplayLinkManager
+ (BOOL)maxRefreshRateEnabledOnIPhone {
  return FlutterOldConditionalBool([NSBundle.mainBundle objectForInfoDictionaryKey:@"CADisableMinimumFrameDurationOnPhone"]);
}
+ (double)displayRefreshRate {
  CADisplayLink *displayLink=[CADisplayLink displayLinkWithTarget:self selector:@selector(onDisplayLink:)];
  displayLink.paused=YES;
  NSInteger preferredFPS=displayLink.preferredFramesPerSecond;
  if (preferredFPS!=0) return (double)preferredFPS;
  return (double)UIScreen.mainScreen.maximumFramesPerSecond;
}
+ (void)onDisplayLink:(CADisplayLink*)link {(void)link;}
@end
