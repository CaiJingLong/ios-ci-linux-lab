// Copyright 2013 The Flutter Authors. All rights reserved.
// Derived from pinned Flutter KeyboardInsetManager.swift (BSD-style license).
// The original source/fixture blob checks are performed by the workflow.
// This is a C-ABI policy split prototype. It does not define UIKit/CoreGraphics,
// does not provide original ObjC symbols, and does not use any Apple SDK.
// The platform facade owns notifications, object identities, CGRect evaluation,
// UIScreen, CADisplayLink, animation scheduling and all object lifetime.
// Primitive flags are 0=false, nonzero=true. Keyboard modes preserve upstream
// FlutterKeyboardMode raw values: 0 hidden, 1 docked, 2 floating.

@_cdecl("flutter_keyboard_policy_should_ignore")
public func shouldIgnore(_ willHide: Int32, _ willChange: Int32,
                         _ keyboardFrameIsZero: Int32, _ keyboardFrameIsEmpty: Int32,
                         _ differentView: Int32) -> Int32 {
  // KeyboardInsetManager.shouldIgnoreKeyboardNotification, original ordering.
  if willHide != 0 { return 0 }
  if willChange != 0 && keyboardFrameIsZero != 0 { return 1 }
  if keyboardFrameIsEmpty != 0 { return 0 }
  if differentView != 0 { return 1 }
  return 0
}

@_cdecl("flutter_keyboard_policy_multitasking_adjustment")
public func multitaskingAdjustment(_ hasDelegate: Int32, _ viewLoaded: Int32,
                                    _ isSlideOverOrStageManager: Int32, _ screenHeight: Double,
                                    _ keyboardBottom: Double, _ convertedViewBottom: Double) -> Double {
  // KeyboardInsetManager.calculateMultitaskingAdjustment.
  guard hasDelegate != 0 else { return 0 }
  if viewLoaded == 0 { return 0 }
  if isSlideOverOrStageManager != 0 {
    if screenHeight == keyboardBottom { return 0 }
    let offset = screenHeight - convertedViewBottom
    if offset > 0 { return offset }
  }
  return 0
}

@_cdecl("flutter_keyboard_policy_attach_mode")
public func attachMode(_ hasDelegate: Int32, _ willHide: Int32,
                       _ keyboardFrameIsZero: Int32, _ keyboardFrameIsEmpty: Int32,
                       _ hasScreen: Int32, _ intersectionHeight: Double,
                       _ intersectionWidth: Double, _ adjustedKeyboardBottom: Double,
                       _ screenHeight: Double) -> Int32 {
  // KeyboardInsetManager.calculateKeyboardAttachMode.
  // The facade must calculate adjustedKeyboardFrame and its intersection
  // with the real screen bounds, after applying multitaskingAdjustment.
  guard hasDelegate != 0 else { return 0 }
  if willHide != 0 { return 0 }
  if keyboardFrameIsZero != 0 { return 2 }
  if keyboardFrameIsEmpty != 0 { return 0 }
  guard hasScreen != 0 else { return 0 }

  // Swift stdlib rounding .toNearestOrAwayFromZero is the same tie rule as
  // upstream round() on these scalar finite CGRect-derived quantities.
  if intersectionHeight.rounded(.toNearestOrAwayFromZero) > 0 && intersectionWidth > 0 {
    if adjustedKeyboardBottom.rounded(.toNearestOrAwayFromZero) < screenHeight {
      return 2
    }
    return 1
  }
  return 0
}

@_cdecl("flutter_keyboard_policy_inset")
public func inset(_ keyboardMode: Int32, _ hasDelegate: Int32, _ viewLoaded: Int32,
                  _ portionOfKeyboardInView: Double, _ scale: Double) -> Double {
  // KeyboardInsetManager.calculateKeyboardInset. The facade provides the
  // *original* keyboardFrame.intersection(convertedViewRect).height and the
  // screen scale (0 when screen is unavailable), not the adjusted frame.
  if keyboardMode != 1 { return 0 }
  guard hasDelegate != 0 && viewLoaded != 0 else { return 0 }
  return portionOfKeyboardInView * scale
}

@_cdecl("flutter_keyboard_policy_animation_transition")
public func animationTransition(_ keyboardMode: Int32, _ calculatedInset: Double,
                                 _ duration: Double, _ targetViewInsetBottom: Double,
                                 _ beginY: Double, _ endY: Double,
                                 _ keyboardAnimationIsShowing: Int32,
                                 _ hasVSyncClient: Int32, _ hasSpringAnimation: Int32) -> Int32 {
  // KeyboardInsetManager.handleKeyboardNotification AFTER delegate/ignore guards.
  // 0 unchanged: no state change, no side effect.
  // 1 hideImmediately: original hide method handles cleanup/reset; do not
  //   update keyboardAnimationIsShowing before this call.
  // 2/3 start hide/show; 4/5 compound-retarget hide/show (spring present);
  // 6/7 compound-keep hide/show (spring absent).
  // For 2...7 the caller FIRST assigns targetViewInsetBottom = calculatedInset
  // and keyboardAnimationIsShowing = (result & 1) != 0, then performs action.
  if keyboardMode == 0 && calculatedInset == 0.0 && duration == 0.0 { return 1 }
  if targetViewInsetBottom == calculatedInset { return 0 }
  let keyboardWillShow = beginY > endY
  let keyboardAnimationIsCompounding =
    (keyboardAnimationIsShowing != 0) == keyboardWillShow && hasVSyncClient != 0
  if !keyboardAnimationIsCompounding { return keyboardWillShow ? 3 : 2 }
  if hasSpringAnimation != 0 { return keyboardWillShow ? 5 : 4 }
  return keyboardWillShow ? 7 : 6
}
