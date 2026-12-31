// Adapted fixture values from pinned FlutterViewControllerTest.mm (BSD-style).
// These are native Linux Swift host policy tests using open-source Foundation
// CGRect geometry. They do not run XCTest/UIKit or emulate device APIs.
import Foundation

var completed = 0
func check<T: Equatable>(_ actual: T, _ expected: T, _ label: String) {
  precondition(actual == expected, "\(label): \(actual) != \(expected)")
  completed += 1
  print("PASS \(label)")
}
func flag(_ b: Bool) -> Int32 { return b ? 1 : 0 }

// Actual setUpMockScreen mock bounds: iPhone 14 pixels, scale 1.
let screen = CGRect(x: 0, y: 0, width: 1170, height: 2532)
let W = screen.width
let H = screen.height
func ignored(_ hide: Bool, _ change: Bool, _ frame: CGRect, _ different: Bool) -> Int32 {
  shouldIgnore(flag(hide), flag(change), flag(frame == .zero), flag(frame.isEmpty), flag(different))
}
func mode(_ frame: CGRect, hide: Bool = false, hasDelegate: Bool = true,
          hasScreen: Bool = true, adjustment: Double = 0) -> Int32 {
  var adjusted = frame
  adjusted.origin.y += adjustment
  let intersection = adjusted.intersection(screen)
  return attachMode(flag(hasDelegate),flag(hide),flag(frame == .zero),flag(frame.isEmpty),
                    flag(hasScreen), Double(intersection.height),Double(intersection.width),
                    Double(adjusted.maxY),Double(H))
}
func calculatedInset(_ frame: CGRect, _ m: Int32, view: CGRect = screen, scale: Double = 1,
                     hasDelegate: Bool = true, viewLoaded: Bool = true) -> Double {
  inset(m,flag(hasDelegate),flag(viewLoaded),Double(frame.intersection(view).height),scale)
}
let zero = CGRect.zero
let zeroHeight = CGRect(x: 0, y: 0, width: W, height: 0)
let docked = CGRect(x: 0, y: H - 320, width: W, height: 320)
let floating = CGRect(x: 0, y: 0, width: 320, height: 320)

// testShouldIgnoreKeyboardNotification: five actual expectations.
check(ignored(true,false,docked,true),0,"original.filter.hide_nonlocal")
check(ignored(false,true,zero,false),1,"original.filter.dragged_zero")
check(ignored(false,true,zeroHeight,true),0,"original.filter.empty_nonlocal")
check(ignored(false,true,docked,true),1,"original.filter.valid_nonlocal")
check(ignored(false,true,docked,false),0,"original.filter.valid_local")
// Added guard-order cases: actual raw platform flags, no platform side effects.
check(ignored(false,false,zero,true),0,"extra.filter.show_zero")
check(ignored(true,true,zero,true),0,"extra.filter.hide_priority")
check(ignored(false,false,docked,true),1,"extra.filter.different_controller")

// testCalculateKeyboardAttachMode: nine exact geometry cases.
check(mode(zero,hide:true),0,"original.mode.hide")
check(mode(zero),2,"original.mode.zero_shortcuts")
check(mode(zeroHeight),0,"original.mode.empty")
check(mode(floating),2,"original.mode.floating")
check(mode(CGRect(x: 0, y: 0, width: W, height: 320)),2,"original.mode.undocked")
check(mode(docked),1,"original.mode.docked")
let decimalHeight = 320.666666666666666
check(mode(CGRect(x: 0,y: H-decimalHeight,width: W,height: decimalHeight)),1,"original.mode.rounded_docked")
check(mode(CGRect(x: 0,y: H-0.0000001,width: W,height: decimalHeight)),0,"original.mode.rounded_hidden")
check(mode(CGRect(x: 0,y: H,width: W,height: 320)),0,"original.mode.hidden")
// Additional exact policy boundaries.
check(mode(docked,hasDelegate:false),0,"extra.mode.no_delegate")
check(mode(zero,hasScreen:false),2,"extra.mode.zero_before_screen")
check(mode(docked,hasScreen:false),0,"extra.mode.no_screen")
check(mode(CGRect(x: W,y: H-320,width: 100,height: 320)),0,"extra.mode.no_horizontal_overlap")
check(mode(CGRect(x: 0,y: H-0.49,width: W,height: 320)),0,"extra.mode.less_than_half_pixel")
check(mode(CGRect(x: 0,y: H-0.5,width: W,height: 320)),1,"extra.mode.half_pixel")
check(mode(CGRect(x: 0,y: H-320,width: W,height: 319.51)),1,"extra.mode.rounds_bottom")
check(mode(CGRect(x: 0,y: H-320,width: W,height: 319.49)),2,"extra.mode.floating_fraction")

// testCalculateMultitaskingAdjustment / testCalculateKeyboardInset use
// actual UIScreen at test runtime; the relative values and expected
// 20/300*scale are preserved here with the pinned mock bounds.
let converted = CGRect(x: 0,y: 0,width: 320,height: H-20)
let multitaskKeyboard = CGRect(x: 20,y: H-320,width: W,height: 300)
let adjustment = multitaskingAdjustment(1,1,1,Double(H),Double(multitaskKeyboard.maxY),Double(converted.maxY))
check(adjustment,20.0,"original.adjustment.slide_over")
check(mode(multitaskKeyboard,adjustment:adjustment),1,"extra.mode.slide_over_adjusted_docked")
check(multitaskingAdjustment(1,1,1,Double(H),Double(H),Double(converted.maxY)),0.0,"extra.adjustment.stage_at_bottom")
check(multitaskingAdjustment(1,0,1,Double(H),Double(multitaskKeyboard.maxY),Double(converted.maxY)),0.0,"extra.adjustment.view_unloaded")
check(multitaskingAdjustment(0,1,1,Double(H),Double(multitaskKeyboard.maxY),Double(converted.maxY)),0.0,"extra.adjustment.no_delegate")
check(multitaskingAdjustment(1,1,0,Double(H),Double(multitaskKeyboard.maxY),Double(converted.maxY)),0.0,"extra.adjustment.regular")
check(multitaskingAdjustment(1,1,1,Double(H),Double(multitaskKeyboard.maxY),Double(H+20)),0.0,"extra.adjustment.negative_offset")
for scale in [1.0,2.0,3.0] {
  check(calculatedInset(multitaskKeyboard,1,view:converted,scale:scale),300.0 * scale,"original.inset.unadjusted_intersection.scale\(scale)")
}
check(calculatedInset(docked,2),0.0,"extra.inset.floating")
check(calculatedInset(docked,0),0.0,"extra.inset.hidden")
check(calculatedInset(docked,1,hasDelegate:false),0.0,"extra.inset.no_delegate")
check(calculatedInset(docked,1,viewLoaded:false),0.0,"extra.inset.view_unloaded")
check(calculatedInset(docked,1,scale:0),0.0,"extra.inset.no_screen_scale")

// testKeyboardAnimationIsShowingAndCompounding uses these four exact frame
// pairs. The upstream test checks showing state; here we additionally check
// the actual policy action (start vs compound) under supplied client/spring
// presence flag values, without creating native animation objects.
let frames: [(CGRect,CGRect,Int32)] = [
  (CGRect(x:0,y:H,width:W,height:250),CGRect(x:0,y:H-250,width:W,height:500),3),
  (CGRect(x:0,y:H-250,width:W,height:250),CGRect(x:0,y:H-500,width:W,height:500),5),
  (CGRect(x:0,y:H-500,width:W,height:250),CGRect(x:0,y:H-250,width:W,height:500),2),
  (CGRect(x:0,y:H-250,width:W,height:250),CGRect(x:0,y:H,width:W,height:500),4)
]
var target = 0.0
var showing: Int32 = 0
var hasClient: Int32 = 0
for (index, (begin,end,expected)) in frames.enumerated() {
  let m = mode(end)
  let newInset = calculatedInset(end,m)
  let action = animationTransition(m,newInset,0.25,target,Double(begin.minY),Double(end.minY),showing,hasClient,1)
  check(action,expected,"original.transition.action\(index+1)")
  target = newInset
  showing = action & 1
  hasClient = 1
  check(showing,index<2 ? 1 : 0,"original.transition.showing\(index+1)")
  check(target,[250.0,500.0,250.0,0.0][index],"original.transition.target\(index+1)")
}

// testHandleKeyboardNotification: docked keyboard inset 320 * screen.scale;
// the pure policy requests start, real creation of VSync client remains untested.
let showInset = calculatedInset(docked,mode(docked))
check(showInset,320.0,"original.handle.inset")
check(animationTransition(1,showInset,0.25,0,Double(H),Double(docked.minY),0,0,0),3,"original.handle.start")
// testStopKeyBoardAnimationWhenReceivedWillHideNotificationAfterWillShowNotification:
check(animationTransition(mode(docked,hide:true),0.0,0.0,showInset,Double(docked.minY),Double(H),1,1,1),1,"original.transition.immediate_hide")
check(animationTransition(0,0,0,0,Double(H),Double(H),1,1,1),1,"extra.transition.hide_priority_over_equal")
check(animationTransition(1,320,0.25,320,0,50,1,1,1),0,"extra.transition.unchanged")
check(animationTransition(1,500,0.25,250,Double(H-250),Double(H-500),1,1,0),7,"extra.transition.compound_without_spring_show")
check(animationTransition(1,250,0.25,500,Double(H-500),Double(H-250),0,1,0),6,"extra.transition.compound_without_spring_hide")
check(animationTransition(1,500,0.25,250,Double(H-250),Double(H-500),1,0,1),3,"extra.transition.no_vsync_starts")

print("KEYBOARD_POLICY_HOST_CASES \(completed)")
