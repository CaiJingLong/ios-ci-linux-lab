// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// Derived from real pre-Swift FlutterLaunchEngine, aligned with current
// LaunchEngine.swift state machine and its main-actor requirement.
#import "FlutterLaunchEngine.h"
#import "FlutterEngine.h"
#include <stdlib.h>
typedef NS_ENUM(NSUInteger, LaunchState) { LaunchUninitialized, LaunchCreated, LaunchTaken };
@interface FlutterLaunchEngine () {
  LaunchState _state;
  FlutterEngine* _engine;
}
@end
@implementation FlutterLaunchEngine
static void requireMainActor(void) {
  if (![NSThread isMainThread]) abort();
}
- (instancetype)init {
  requireMainActor();
  self=[super init];
  if (self) _state=LaunchUninitialized;
  return self;
}
- (FlutterEngine*)acquireEngine {
  requireMainActor();
  switch (_state) {
    case LaunchUninitialized: {
      FlutterEngine* newEngine=[[FlutterEngine alloc] initWithName:@"io.flutter"
                                                           project:[[FlutterDartProject alloc] init]
                                            allowHeadlessExecution:YES
                                                restorationEnabled:YES];
      if (!newEngine) abort(); // nonnull current FlutterEngine initializer contract
      [newEngine run];
      _engine=newEngine;
      _state=LaunchCreated;
      return newEngine;
    }
    case LaunchCreated: return _engine;
    case LaunchTaken: return nil;
  }
  abort();
}
- (FlutterEngine*)takeEngine {
  requireMainActor();
  FlutterEngine* result = _state == LaunchCreated ? _engine : nil;
  _engine=nil;
  _state=LaunchTaken;
  return result;
}
@end
