// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#pragma once
#import <Foundation/Foundation.h>
@class FlutterEngine;
NS_ASSUME_NONNULL_BEGIN
// Source-port alternative to current Swift LaunchEngine; not generated Swift.
__attribute__((objc_subclassing_restricted))
@interface FlutterLaunchEngine : NSObject
- (nullable FlutterEngine*)acquireEngine;
- (nullable FlutterEngine*)takeEngine;
@end
NS_ASSUME_NONNULL_END
