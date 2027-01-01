#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "FlutterDisplayLinkManager.h"
#include <assert.h>
#include <stdio.h>
extern BOOL FlutterOldDisplayLinkBoolForTest(id value);
@interface TestTarget : NSObject
+ (void)onDisplayLink:(CADisplayLink*)link;
@end
@implementation TestTarget
+ (void)onDisplayLink:(CADisplayLink*)link {(void)link;}
@end
int main(void) {
 @autoreleasepool {
  assert(FlutterOldDisplayLinkBoolForTest(@YES));
  assert(!FlutterOldDisplayLinkBoolForTest(@NO));
  assert(FlutterOldDisplayLinkBoolForTest(@1));
  assert(FlutterOldDisplayLinkBoolForTest(@1.0));
  assert(!FlutterOldDisplayLinkBoolForTest(@0));
  assert(!FlutterOldDisplayLinkBoolForTest(@2));
  assert(!FlutterOldDisplayLinkBoolForTest(@-1));
  assert(!FlutterOldDisplayLinkBoolForTest(@0.5));
  assert(!FlutterOldDisplayLinkBoolForTest(@"true"));
  assert(!FlutterOldDisplayLinkBoolForTest([NSNull null]));
  assert(!FlutterOldDisplayLinkBoolForTest(nil));
  id p=[NSBundle.mainBundle objectForInfoDictionaryKey:@"CADisableMinimumFrameDurationOnPhone"];
  assert(FlutterDisplayLinkManager.maxRefreshRateEnabledOnIPhone==FlutterOldDisplayLinkBoolForTest(p));
  CADisplayLink *l=[CADisplayLink displayLinkWithTarget:TestTarget.class selector:@selector(onDisplayLink:)];
  l.paused=YES;
  double expected=l.preferredFramesPerSecond!=0?l.preferredFramesPerSecond:UIScreen.mainScreen.maximumFramesPerSecond;
  assert(FlutterDisplayLinkManager.displayRefreshRate==expected);
  assert(FlutterDisplayLinkManager.displayRefreshRate==expected);
  printf("OLD_DISPLAY_LINK_STATIC_PROFILE_PASS 14 assertions\n");
 }
 return 0;
}
