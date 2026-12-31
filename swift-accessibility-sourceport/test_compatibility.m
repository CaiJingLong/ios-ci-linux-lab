// Explicit test-only system-provider doubles. Never included in native archive.
#import "FlutterAccessibilityFeatures.h"
#import "PublicAccessibilityImports.h"
#include <stdio.h>
static unsigned settings, calls[11];
BOOL UIAccessibilityIsVoiceOverRunning(void) { calls[0]++; return !!(settings & (1u<<0)); }
NSNotificationName const UIAccessibilityVoiceOverStatusDidChangeNotification=@"test-voiceOver";
BOOL UIAccessibilityIsSwitchControlRunning(void) { calls[1]++; return !!(settings & (1u<<1)); }
NSNotificationName const UIAccessibilitySwitchControlStatusDidChangeNotification=@"test-switchControl";
BOOL UIAccessibilityIsSpeakScreenEnabled(void) { calls[2]++; return !!(settings & (1u<<2)); }
NSNotificationName const UIAccessibilitySpeakScreenStatusDidChangeNotification=@"test-speakScreen";
BOOL UIAccessibilityIsInvertColorsEnabled(void) { calls[3]++; return !!(settings & (1u<<3)); }
NSNotificationName const UIAccessibilityInvertColorsStatusDidChangeNotification=@"test-invertColors";
BOOL UIAccessibilityIsReduceMotionEnabled(void) { calls[4]++; return !!(settings & (1u<<4)); }
NSNotificationName const UIAccessibilityReduceMotionStatusDidChangeNotification=@"test-reduceMotion";
BOOL UIAccessibilityIsBoldTextEnabled(void) { calls[5]++; return !!(settings & (1u<<5)); }
NSNotificationName const UIAccessibilityBoldTextStatusDidChangeNotification=@"test-boldText";
BOOL UIAccessibilityDarkerSystemColorsEnabled(void) { calls[6]++; return !!(settings & (1u<<6)); }
NSNotificationName const UIAccessibilityDarkerSystemColorsStatusDidChangeNotification=@"test-darkerSystemColors";
BOOL UIAccessibilityIsOnOffSwitchLabelsEnabled(void) { calls[7]++; return !!(settings & (1u<<7)); }
NSNotificationName const UIAccessibilityOnOffSwitchLabelsDidChangeNotification=@"test-onOffSwitchLabels";
BOOL UIAccessibilityIsVideoAutoplayEnabled(void) { calls[8]++; return !!(settings & (1u<<8)); }
NSNotificationName const UIAccessibilityVideoAutoplayStatusDidChangeNotification=@"test-videosAutoPlay";
BOOL AXAnimatedImagesEnabled(void) { calls[9]++; return !!(settings & (1u<<9)); }
NSNotificationName const AXAnimatedImagesEnabledDidChangeNotification=@"test-animatedImagesAutoPlay";
BOOL AXPrefersNonBlinkingTextInsertionIndicator(void) { calls[10]++; return !!(settings & (1u<<10)); }
NSNotificationName const AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification=@"test-deterministicCursor";
#define CHECK(x) do { if(!(x)) { fprintf(stderr,"FAIL %s at %d\n",#x,__LINE__); return 1; } } while(0)
int main(void) {
 @autoreleasepool {
  FlutterAccessibilityFeatures* f=[FlutterAccessibilityFeatures new];
  for (unsigned s=0; s<2048; s++) {
    settings=s;
    int32_t expected=0;
    if (s&3) expected|=1<<0;
    if (s&(1<<3)) expected|=1<<1;
    if (s&(1<<5)) expected|=1<<3;
    if (s&(1<<4)) expected|=1<<4;
    if (s&(1<<6)) expected|=1<<5;
    if (s&(1<<7)) expected|=1<<6;
    if (FLUTTER_AX_HOST_TEST>=18 && !(s&(1<<9))) expected|=1<<8;
    if (!(s&(1<<8))) expected|=1<<9;
    if (FLUTTER_AX_HOST_TEST>=18 && s&(1<<10)) expected|=1<<10;
    CHECK(f.flags==expected);
    CHECK([f isSpeakScreenEnabled]==!!(s&(1<<2)));
  }
  NSArray<NSString*>* expected=@[@"test-voiceOver",@"test-switchControl",@"test-speakScreen",@"test-invertColors",@"test-reduceMotion",@"test-boldText",@"test-darkerSystemColors",@"test-onOffSwitchLabels",@"test-videosAutoPlay"];
  if (FLUTTER_AX_HOST_TEST>=18) expected=[expected arrayByAddingObjectsFromArray:@[@"test-animatedImagesAutoPlay",@"test-deterministicCursor"]];
  CHECK([f.observedNotificationNames isEqualToArray:expected]);
  CHECK((calls[9]>0)==(FLUTTER_AX_HOST_TEST>=18));
  CHECK((calls[10]>0)==(FLUTTER_AX_HOST_TEST>=18));
  printf("ACCESSIBILITY_TEST_PASS version %d all 2048 combinations, %lu notifications\n",FLUTTER_AX_HOST_TEST,(unsigned long)expected.count);
 }
 return 0;
}
