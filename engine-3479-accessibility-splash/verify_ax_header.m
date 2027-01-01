#import AX_HEADER
int32_t VerifyFlags(FlutterAccessibilityFeatures *f) {
  return f.flags + [f isVoiceOverRunning] + [f isSwitchControlRunning] + [f isSpeakScreenEnabled] + [f isInvertColorsEnabled] + [f isReduceMotionEnabled] + [f isBoldTextEnabled] + [f isDarkerSystemColorsEnabled] + [f isOnOffSwitchLabelsEnabled] + [f isAnimatedImagesAutoPlayEnabled] + [f isVideosAutoPlayEnabled] + [f isDeterministicCursorEnabled];
}
NSArray *VerifyNames(FlutterAccessibilityFeatures *f) {
  NSArray *names=f.observedNotificationNames;
  (void)[FlutterAccessibilityFeatures voiceOverStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures switchControlStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures speakScreenStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures invertColorsStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures reduceMotionStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures boldTextStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures darkerSystemColorsStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures onOffSwitchLabelsStatusDidChangeNotification];
  (void)[FlutterAccessibilityFeatures videosAutoPlayStatusDidChangeNotification];
  if (@available(iOS 18.0,*)) {
    (void)[FlutterAccessibilityFeatures animatedImagesAutoPlayStatusDidChangeNotification];
    (void)[FlutterAccessibilityFeatures deterministicCursorStatusDidChangeNotification];
  }
  return names;
}
