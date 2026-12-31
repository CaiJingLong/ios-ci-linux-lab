// Compatibility host tests: real UIView/CGRect/notifications + isolated
// dependency doubles. Not an actual iPhone keyboard or engine runtime.
#import "FlutterKeyboardInsetManager.h"
#import "FlutterEngine.h"
#import "FlutterFMLTaskRunner.h"
#import "FlutterDisplayLinkManager.h"
#import "FlutterVSyncClient.h"
#import "flutter/third_party/spring_animation/spring_animation.h"
#include <stdio.h>
#include <math.h>
@implementation FlutterEngine
@end
@implementation FlutterFMLTaskRunner
@end
@implementation FlutterDisplayLinkManager
@end
@implementation FlutterVSyncClient
- (instancetype)initWithTaskRunner:(FlutterFMLTaskRunner*)taskRunner isVariableRefreshRateEnabled:(BOOL)enabled maxRefreshRate:(double)rate callback:(void (^)(CFTimeInterval,CFTimeInterval))callback {
 self=[super init]; if(self){ _variable=enabled;_rate=rate;_allowPauseAfterVsync=YES; } return self;
}
- (void)await { _awaited=YES; }
- (void)invalidate { _invalidated=YES; }
@end
@interface TestScreen : NSObject
@property(nonatomic) CGRect bounds;
@property(nonatomic) CGFloat scale;
@end
@implementation TestScreen
@end
@interface TestDelegate : NSObject<FlutterKeyboardInsetManagerDelegate>
@property(nonatomic,strong) UIView* realView;
@property(nonatomic,strong) FlutterEngine* realEngine;
@property(nonatomic,strong) FlutterFMLTaskRunner* runner;
@property(nonatomic,strong) TestScreen* screen;
@property(nonatomic) CGRect convertedRect;
@property(nonatomic) BOOL loaded;
@property(nonatomic) BOOL slide;
@property(nonatomic) CGFloat lastInset;
@property(nonatomic) NSUInteger updates;
@end
@implementation TestDelegate
- (void)updateViewportMetricsWithInset:(CGFloat)inset { _lastInset=inset;_updates++; }
- (CGFloat)physicalViewInsetBottom { return _lastInset; }
- (FlutterFMLTaskRunner*)uiTaskRunner { return _runner; }
- (UIView*)view { return _realView; }
- (FlutterEngine*)engine { return _realEngine; }
- (UIScreen*)flutterScreenIfViewLoaded { return (UIScreen*)_screen; }
- (BOOL)isPadInSlideOverOrStageManagerMode { return _slide; }
- (CGRect)convertViewRectToScreen:(CGRect)rect { return _convertedRect; }
- (BOOL)isViewLoaded { return _loaded; }
@end
@interface Probe : FlutterKeyboardInsetManager
@property(nonatomic) NSUInteger animationStarts;
@end
@implementation Probe
- (void)startKeyBoardAnimation:(NSTimeInterval)duration {
 _animationStarts++;
 [self invalidateKeyboardAnimationVSyncClient];
 [self setUpKeyboardAnimationVsyncClient:^(CFTimeInterval t){}];
}
@end
static NSNotification* event(NSString* name, CGRect begin, CGRect end, double duration, id local) {
 NSMutableDictionary* i=[@{UIKeyboardFrameBeginUserInfoKey:[NSValue valueWithCGRect:begin],
 UIKeyboardFrameEndUserInfoKey:[NSValue valueWithCGRect:end],UIKeyboardAnimationDurationUserInfoKey:@(duration)} mutableCopy];
 if(local) i[UIKeyboardIsLocalUserInfoKey]=local;
 return [NSNotification notificationWithName:name object:nil userInfo:i];
}
#define CHECK(x) do{++checks;if(!(x)){fprintf(stderr,"FAIL %s line %d\n",#x,__LINE__);return 1;}}while(0)
int main(void) {
 @autoreleasepool {
 unsigned checks=0;
 TestDelegate* d=[TestDelegate new]; d.realView=[[UIView alloc] initWithFrame:CGRectMake(0,0,500,1000)];
 d.realEngine=[FlutterEngine new];d.realEngine.viewController=d;
 d.runner=[FlutterFMLTaskRunner new];d.screen=[TestScreen new];d.screen.bounds=CGRectMake(0,0,500,1000);d.screen.scale=2;
 d.convertedRect=d.realView.bounds;d.loaded=YES;
 FlutterDisplayLinkManager* dm=[FlutterDisplayLinkManager new];dm.maxRefreshRateEnabledOnIPhone=YES;dm.displayRefreshRate=120;
 Probe* p=[[Probe alloc] initWithDelegate:d displayLinkManager:dm];
 CGRect hidden=CGRectMake(0,1000,500,300), dock=CGRectMake(0,700,500,300), floatRect=CGRectMake(100,450,200,200);
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillShowNotification,hidden,dock,.25,@YES)]==FlutterKeyboardModeDocked);
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillShowNotification,hidden,floatRect,.25,@YES)]==FlutterKeyboardModeFloating);
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillHideNotification,dock,dock,.25,@NO)]==FlutterKeyboardModeHidden);
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillShowNotification,hidden,CGRectZero,.25,@YES)]==FlutterKeyboardModeFloating);
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillShowNotification,hidden,hidden,.25,@YES)]==FlutterKeyboardModeHidden);
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillShowNotification,hidden,CGRectMake(0,700,500,299.7),.25,@YES)]==FlutterKeyboardModeDocked);
 CHECK([p calculateKeyboardInset:dock keyboardMode:FlutterKeyboardModeDocked]==600);
 CHECK([p calculateKeyboardInset:dock keyboardMode:FlutterKeyboardModeFloating]==0);
 CHECK(![p shouldIgnoreKeyboardNotification:event(UIKeyboardWillHideNotification,dock,hidden,0,@NO)]);
 CHECK([p shouldIgnoreKeyboardNotification:event(UIKeyboardWillChangeFrameNotification,dock,CGRectZero,.25,@YES)]);
 CHECK([p shouldIgnoreKeyboardNotification:event(UIKeyboardWillShowNotification,hidden,dock,.25,@NO)]);
 CHECK(![p shouldIgnoreKeyboardNotification:event(UIKeyboardWillShowNotification,hidden,dock,.25,nil)]);
 d.realEngine.viewController=nil;
 CHECK([p shouldIgnoreKeyboardNotification:event(UIKeyboardWillShowNotification,hidden,dock,.25,@YES)]);
 d.realEngine.viewController=d;
 d.loaded=NO;CHECK([p calculateKeyboardInset:dock keyboardMode:FlutterKeyboardModeDocked]==0);d.loaded=YES;
 d.slide=YES;d.convertedRect=CGRectMake(0,0,500,850);
 CHECK([p calculateMultitaskingAdjustment:d.screen.bounds keyboardFrame:CGRectMake(0,550,500,300)]==150);
 CHECK([p calculateMultitaskingAdjustment:d.screen.bounds keyboardFrame:dock]==0);
 d.slide=NO;d.convertedRect=d.realView.bounds;
 TestScreen* screen=d.screen;d.screen=nil;
 CHECK([p calculateKeyboardAttachMode:event(UIKeyboardWillShowNotification,hidden,dock,.25,@YES)]==FlutterKeyboardModeHidden);
 d.screen=screen;
 [p handleKeyboardNotification:event(UIKeyboardWillShowNotification,hidden,dock,.25,@YES)];
 CHECK(p.animationStarts==1 && p.targetViewInsetBottom==600);
 FlutterVSyncClient* v=p.keyboardAnimationVSyncClient;
 CHECK(v.awaited && v.variable && v.rate==120 && !v.allowPauseAfterVsync);
 [p handleKeyboardNotification:event(UIKeyboardWillShowNotification,hidden,dock,.25,@YES)];
 CHECK(p.animationStarts==1 && p.keyboardAnimationVSyncClient==v);
 p.keyboardSpringAnimation=[[SpringAnimation alloc] initWithStiffness:100 damping:10 mass:1 initialVelocity:0 fromValue:0 toValue:600];
 CGRect higher=CGRectMake(0,600,500,400);
 [p handleKeyboardNotification:event(UIKeyboardWillChangeFrameNotification,dock,higher,.25,@YES)];
 CHECK(p.animationStarts==1 && p.keyboardAnimationVSyncClient==v && p.targetViewInsetBottom==800 && p.keyboardSpringAnimation.toValue==800);
 [p handleKeyboardNotification:event(UIKeyboardWillHideNotification,higher,hidden,0,@NO)];
 CHECK(v.invalidated && p.keyboardAnimationVSyncClient==nil && p.targetViewInsetBottom==0 && p.keyboardSpringAnimation==nil && d.lastInset==0 && d.updates>0);
 [p setUpKeyboardAnimationVsyncClient:nil];
 CHECK(p.keyboardAnimationVSyncClient==nil);
 d.runner=nil;
 [p setUpKeyboardAnimationVsyncClient:^(CFTimeInterval t){}];
 CHECK(p.keyboardAnimationVSyncClient==nil);
 d.runner=[FlutterFMLTaskRunner new];
 [p setUpKeyboardAnimationVsyncClient:^(CFTimeInterval t){}];
 CHECK(p.keyboardAnimationVSyncClient!=nil);
 [p invalidate];
 CHECK(p.keyboardAnimationVSyncClient==nil);
 printf("KEYBOARD_INSET_COMPATIBILITY_PASS %u assertions\n",checks);
 return 0;
 }
}
