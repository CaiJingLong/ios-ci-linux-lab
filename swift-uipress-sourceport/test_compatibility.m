// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#import "FlutterUIPressProxy.h"
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <unistd.h>
// Only test doubles: UIKit does not expose public constructors for these inputs.
@interface EventDouble : NSObject
@property(nonatomic) UIEventType type;
@property(nonatomic) NSTimeInterval timestamp;
@end
@implementation EventDouble
@end
@interface PressDouble : NSObject
@property(nonatomic) UIPressPhase phase;
@property(nonatomic, nullable) UIKey* key;
@end
@implementation PressDouble
@end
@interface OverrideProxy : FlutterUIPressProxy
@end
@implementation OverrideProxy
- (UIPressPhase)phase { return UIPressPhaseEnded; }
- (UIEventType)type { return UIEventTypePresses; }
- (NSTimeInterval)timestamp { return 42.25; }
@end
#if !FATAL_MODE
static unsigned checks;
#endif
#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr,"FAIL %s\n",#x); return 1; } } while(0)
#if FATAL_MODE
static void on_abort(int sig) { (void)sig; const char message[]="EXPECTED_ABORT\n"; (void)write(1,message,sizeof(message)-1); _exit(0); }
#endif
int main(void) {
  @autoreleasepool {
#if FATAL_MODE
    signal(SIGABRT,on_abort);
    FlutterUIPressProxy* p = [FlutterUIPressProxy new];
#if FATAL_MODE == 1
    (void)p.phase;
#elif FATAL_MODE == 2
    (void)p.type;
#elif FATAL_MODE == 3
    (void)p.timestamp;
#elif FATAL_MODE == 4
    (void)p; (void)[[FlutterUIPressProxy alloc] initWithCoder:(NSCoder*)[NSObject new]];
#endif
    return 2;
#else
    PressDouble* press = [PressDouble new];
    EventDouble* event = [EventDouble new];
    NSObject* key = [NSObject new]; 
    press.phase=UIPressPhaseBegan;
    press.key=(UIKey*)key;
    event.type=UIEventTypePresses;
    event.timestamp=1.25;
    FlutterUIPressProxy* p=[[FlutterUIPressProxy alloc] initWithPress:(UIPress*)press event:(UIEvent*)event];
    CHECK(p.phase==UIPressPhaseBegan);
    CHECK((NSObject*)p.key==key);
    CHECK(p.type==UIEventTypePresses);
    CHECK(p.timestamp==1.25);
    press.phase=UIPressPhaseCancelled;
    press.key=nil;
    event.timestamp=33.5;
    CHECK(p.phase==UIPressPhaseCancelled);
    CHECK(p.key==nil);
    CHECK(p.timestamp==33.5);
    FlutterUIPressProxy* f=[FlutterUIPressProxy new];
    CHECK(f.key==nil);
    OverrideProxy* o=[OverrideProxy new];
    CHECK(o.phase==UIPressPhaseEnded);
    CHECK(o.type==UIEventTypePresses);
    CHECK(o.timestamp==42.25);
    CHECK(o.key==nil);
    printf("UIPRESS_COMPATIBILITY_TEST_PASS %u assertions\n",checks);
    return 0;
#endif
  }
}
