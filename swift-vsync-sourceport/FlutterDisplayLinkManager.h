// Copyright 2013 The Flutter Authors. All rights reserved.
// BSD-style license in UPSTREAM-LICENSE.
// Explicit source-derived Objective-C alternative, NOT compiler-generated Swift.
// Matches old Flutter3.47.9 static public class surface.
#pragma once
#import <Foundation/Foundation.h>
NS_ASSUME_NONNULL_BEGIN
@interface FlutterDisplayLinkManager : NSObject
@property(class, nonatomic, readonly) BOOL maxRefreshRateEnabledOnIPhone;
@property(class, nonatomic, readonly) double displayRefreshRate;
@end
NS_ASSUME_NONNULL_END
