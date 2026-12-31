// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// Port profile based on the historic ObjC FlutterUIPressProxy implementation
// and updated to the exact current Swift contract, including nil fatal behavior.
#import "FlutterUIPressProxy.h"
#include <stdlib.h>
@interface FlutterUIPressProxy ()
@property(nonatomic, strong, nullable) UIPress* press;
@property(nonatomic, strong, nullable) UIEvent* event;
@end
@implementation FlutterUIPressProxy
- (instancetype)initWithPress:(UIPress*)press event:(UIEvent*)event {
  self = [super init];
  if (self) { _press = press; _event = event; }
  return self;
}
- (instancetype)init {
  self = [super init];
  if (self) { _press = nil; _event = nil; }
  return self;
}
- (instancetype)initWithCoder:(NSCoder*)coder {
  (void)coder;
  abort();
}
- (UIPressPhase)phase {
  if (!_press) abort();
  return _press.phase;
}
- (UIKey*)key { return _press.key; }
- (UIEventType)type {
  if (!_event) abort();
  return _event.type;
}
- (NSTimeInterval)timestamp {
  if (!_event) abort();
  return _event.timestamp;
}
@end
