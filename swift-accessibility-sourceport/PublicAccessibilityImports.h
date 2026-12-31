// Declaration-only compatibility surface; no platform implementation.
// UIKit names observed in Flutter's exact pre-Swift ViewController (f004160...),
// plus https://developer.apple.com/documentation/uikit/uiaccessibility/isvideoautoplayenabled?language=objc
// AX C declarations and symbol identities publicly documented by Apple:
// https://developer.apple.com/documentation/accessibility/axanimatedimagesenabled
// https://developer.apple.com/documentation/accessibility/axanimatedimagesenableddidchangenotification
// https://developer.apple.com/documentation/accessibility/axprefersnonblinkingtextinsertionindicator
// https://developer.apple.com/documentation/updates/accessibility?language=objc
// Non-blinking notification native name corroborated by independent open Chromium source:
// https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ui/native_theme/os_settings_provider_mac.mm
#pragma once
#import <Foundation/Foundation.h>
#ifdef FLUTTER_AX_HOST_TEST
#define AX_NEW_API(version)
#else
#define AX_NEW_API(version) __attribute__((availability(ios,introduced=version))) __attribute__((weak_import))
#endif
extern BOOL UIAccessibilityIsVoiceOverRunning(void);
extern NSNotificationName const UIAccessibilityVoiceOverStatusDidChangeNotification;
extern BOOL UIAccessibilityIsSwitchControlRunning(void);
extern NSNotificationName const UIAccessibilitySwitchControlStatusDidChangeNotification;
extern BOOL UIAccessibilityIsSpeakScreenEnabled(void);
extern NSNotificationName const UIAccessibilitySpeakScreenStatusDidChangeNotification;
extern BOOL UIAccessibilityIsInvertColorsEnabled(void);
extern NSNotificationName const UIAccessibilityInvertColorsStatusDidChangeNotification;
extern BOOL UIAccessibilityIsReduceMotionEnabled(void);
extern NSNotificationName const UIAccessibilityReduceMotionStatusDidChangeNotification;
extern BOOL UIAccessibilityIsBoldTextEnabled(void);
extern NSNotificationName const UIAccessibilityBoldTextStatusDidChangeNotification;
extern BOOL UIAccessibilityDarkerSystemColorsEnabled(void);
extern NSNotificationName const UIAccessibilityDarkerSystemColorsStatusDidChangeNotification;
extern BOOL UIAccessibilityIsOnOffSwitchLabelsEnabled(void);
extern NSNotificationName const UIAccessibilityOnOffSwitchLabelsDidChangeNotification;
extern BOOL UIAccessibilityIsVideoAutoplayEnabled(void);
extern NSNotificationName const UIAccessibilityVideoAutoplayStatusDidChangeNotification;
extern BOOL AXAnimatedImagesEnabled(void) AX_NEW_API(17.0);
extern NSNotificationName const AXAnimatedImagesEnabledDidChangeNotification AX_NEW_API(17.0);
extern BOOL AXPrefersNonBlinkingTextInsertionIndicator(void) AX_NEW_API(18.0);
extern NSNotificationName const AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification AX_NEW_API(18.0);

#undef AX_NEW_API
