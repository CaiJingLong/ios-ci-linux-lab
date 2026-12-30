// Experimental Objective-C bridge for Flutter DisplayLinkManager.swift.
// Derived from Flutter revision 95122026668d749d712dbdb069255e7385e5029f.
// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by the BSD-style license in UPSTREAM-LICENSE.
#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

__attribute__((objc_subclassing_restricted))
@interface FlutterDisplayLinkManager : NSObject
@property(class, nonatomic, readonly) FlutterDisplayLinkManager *shared;
@property(nonatomic, readonly) BOOL maxRefreshRateEnabledOnIPhone;
@property(nonatomic) double displayRefreshRate;
- (instancetype)init NS_UNAVAILABLE;
+ (instancetype)new NS_UNAVAILABLE;
@end

NS_ASSUME_NONNULL_END
